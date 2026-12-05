# Elasticsearch and OpenSearch When Leveraging Existing Search Infrastructure

Not every system needs to deploy a separate vector database. If an organization already operates Elasticsearch or OpenSearch for indexing content, full-text search, metadata filtering, log analytics, or providing search APIs, you can extend that infrastructure to store embeddings and run semantic search. This approach lets you combine lexical search, vector search, and business data on a single platform.

Spring AI provides two separate implementations: `ElasticsearchVectorStore` and `OpenSearchVectorStore`. Both implement the `VectorStore` abstraction, allowing applications to add `Document`s, perform similarity search, delete, and upsert according to each implementation's capabilities. However, Elasticsearch and OpenSearch have evolved into two independent ecosystems; mappings, clients, k-NN engines, filters, and advanced features cannot be assumed to be interchangeable.

Within the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, this lesson focuses on choosing an engine, configuring Spring AI, designing indexes, using metadata filters, and extending into hybrid search when a system needs to combine BM25 with vector ranking.

## 1. Why Use Elasticsearch or OpenSearch for Vector Search?

Elasticsearch and OpenSearch are fundamentally document-oriented search engines. Beyond vectors, they store text content, structured fields, metadata, and data serving other business queries.

A single search index can simultaneously support:

- **Lexical search:** keywords, phrases, fuzzy matching, analyzers, synonyms, and BM25.
- **Dense vector search:** finding documents close to a query embedding using k-NN.
- **Sparse/neural search:** retrieval based on sparse representations or semantic models depending on engine and version.
- **Metadata filtering:** scoping by tenant, status, category, timestamp, access permissions, or business fields.
- **Aggregations and facets:** summarizing results by type, status, label, or time range.
- **Hybrid search:** combining lexical and semantic results into a unified ranked list.

For example, an internal documentation portal can use BM25 to match the exact error code `ERR-1042`, use vector search to match differently worded questions with the same meaning, and combine both into a single result list.

### 1.1. When Are They a Good Fit?

Elasticsearch/OpenSearch are typically worth considering when:

- The system already has a cluster along with operations, backup, monitoring, and access control processes.
- Existing search APIs already rely on analyzers, synonyms, field boosting, aggregations, or query DSL.
- The application needs lexical, vector, and structured filtering within the same request.
- The team wants a shared search platform across applications, catalogs, knowledge bases, and other workloads.
- You need native capabilities beyond the `VectorStore` contract, such as hybrid retrievers, ranking pipelines, script scoring, or search templates.

### 1.2. When Should You Consider a Dedicated Vector Database?

If the workload is primarily vector search and requires deep optimization for ANN, collection isolation, vector-specific operations, or operating an independent vector store, also compare PGvector, Qdrant, and Milvus. Do not pick Elasticsearch/OpenSearch simply because they already store logs; measure memory, index size, query latency, recall, write throughput, and cluster cost on your actual corpus.

## 2. Where the Two Engines Fit in Spring AI Architecture

Spring AI provides adapters to map `Document`s and embeddings to each engine's index. Business services can depend on `VectorStore` when only common vector operations are needed.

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

A typical deployment configures one backend as the default `VectorStore` bean. If the application must run both engines side by side for migration or comparison, assign explicit bean names/qualifiers and ensure services do not inject an ambiguous bean.

Spring AI handles embedding generation and `Document` mapping at the adapter layer. The engine remains responsible for storing the index, building vector indexes, executing queries, and applying filters. Engine-specific features such as RRF retrievers, search pipelines, custom analyzers, or multi-branch queries require the engine's native client.

## 3. How Do Elasticsearch and OpenSearch Differ?

OpenSearch originated as a fork of Elasticsearch and now has its own APIs, plugins, clients, and release lifecycle. Similar terminology does not mean mappings or request bodies can be swapped directly.

| Aspect | Elasticsearch | OpenSearch |
|---|---|---|
| Vector field | `dense_vector` | `knn_vector` in the k-NN plugin |
| ANN | HNSW and index options/strategies by Elastic version | k-NN plugin with engines such as Lucene, Faiss; NMSLIB is deprecated |
| Exact search | `script_score` or version-appropriate search paths | Exact/brute-force k-NN via Spring AI config or native query |
| Similarity config | `cosine`, `l2_norm`, `dot_product` on dense vector | `cosinesimil`, `l1`, `l2`, `linf`, `innerproduct` depending on engine |
| Metadata filter | Query DSL/filters and filters inside kNN | Query DSL; efficient k-NN filtering depends on engine/method/version |
| Hybrid search | Retriever tree, RRF, linear retriever, and semantic workflows | `hybrid` query, normalization processor, score ranker/RRF depending on version |
| Spring AI adapter | `ElasticsearchVectorStore` | `OpenSearchVectorStore` |
| Native client | Elasticsearch Java API Client | OpenSearch Java Client |

Do not assume an Elasticsearch client can fully manage OpenSearch, or vice versa. Use the starter and client matching your running server and verify the compatibility matrix for that specific version.

## 4. Dense Vectors and Dimensions

An embedding is a fixed-length array of floating-point numbers. If `EmbeddingModel` outputs 1,536-dimensional vectors, the index vector field must accept exactly 1,536 elements. Query vectors and document vectors must also belong to the same embedding space.

Elasticsearch uses the `dense_vector` field. Native mapping example:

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

`dims` represents the actual model dimensions, not a fixed default to copy blindly. Elasticsearch can automatically choose a vector index strategy based on version and element type; `index_options` enables finer configuration on supported versions.

OpenSearch uses the `knn_vector` field. Example mapping with HNSW and the Lucene engine:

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

These are two illustrative mappings for two different engines. Do not copy an Elasticsearch `dense_vector` mapping into OpenSearch or a `knn_vector` mapping into Elasticsearch.

### 4.1. Choosing a Similarity Function

Select a metric based on how the embedding model was trained and its provider documentation:

| Engine | Common Values | Meaning |
|---|---|---|
| Elasticsearch | `cosine` | Angular similarity; commonly a starting point for text embeddings. |
| Elasticsearch | `l2_norm` | Euclidean distance; lower distance values mean closer matches. |
| Elasticsearch | `dot_product` | Dot product; must follow engine/model normalization requirements. |
| OpenSearch | `cosinesimil` | Cosine similarity. |
| OpenSearch | `l2` | Euclidean distance. |
| OpenSearch | `innerproduct` | Inner product. |
| OpenSearch | `l1`, `linf` | Manhattan and Chebyshev distances. |

Do not treat raw scores from the two engines as sharing the same scale. Each engine may convert distance into `_score` using its own rules; compare ranking order and retrieval quality on the same query set instead.

## 5. Adding Spring AI Dependencies

Spring AI 2.1 provides a separate starter for each backend. Manage versions via the Spring AI BOM compatible with your project's Spring Boot version; do not mix artifact versions manually.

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

Both starters require a configured `EmbeddingModel` bean. The vector store starter does not supply an embedding model on its own.

## 6. Configuring ElasticsearchVectorStore

The Elasticsearch client uses `spring.elasticsearch.*` properties; vector store settings reside under `spring.ai.vectorstore.elasticsearch.*`.

Example:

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

Key properties:

| Property | Meaning |
|---|---|
| `spring.elasticsearch.uris` | List of Elasticsearch endpoints. |
| `spring.elasticsearch.username/password` | Client authentication credentials. |
| `spring.elasticsearch.connection-timeout` | Connection timeout. |
| `spring.elasticsearch.socket-timeout` | Socket timeout. |
| `spring.ai.vectorstore.elasticsearch.index-name` | Index name storing `Document`s and embeddings. |
| `spring.ai.vectorstore.elasticsearch.dimensions` | Vector dimensions. |
| `spring.ai.vectorstore.elasticsearch.similarity` | `cosine`, `l2_norm`, or `dot_product`. |
| `spring.ai.vectorstore.elasticsearch.embedding-field-name` | Vector field name. |
| `spring.ai.vectorstore.elasticsearch.initialize-schema` | Allows the adapter to automatically create the index/schema. |

In Spring AI 2.1, schema initialization is opt-in and defaults to `false`. When the index is already provisioned through a separate template/migration, keep `initialize-schema: false`. If you want Spring AI to create a basic mapping automatically, set it to `true` and verify the generated mapping matches your model's dimensions and metric.

If you need custom analyzers, custom fields, nested objects, or specific vector index options, create the index with the Elasticsearch client before connecting the adapter. An existing index's custom mapping is not rewritten merely by changing application properties.

## 7. Configuring OpenSearchVectorStore

OpenSearch configures both connection and vector store settings under `spring.ai.vectorstore.opensearch.*`.

Self-managed example:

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

`aws.enabled: false` is helpful for self-managed clusters if the AWS SDK is on the classpath via another dependency. Otherwise, auto-configuration may select the AWS authentication branch based on classpath/configuration conditions.

Main properties:

| Property | Meaning |
|---|---|
| `uris` | OpenSearch endpoint(s). |
| `username/password` | Basic authentication if the cluster uses it. |
| `index-name` | Name of the index storing vectors. |
| `dimensions` | Dimensions used for validation and mapping. |
| `similarity-function` | `cosinesimil`, `l1`, `l2`, `linf`, `innerproduct`. |
| `use-approximate-knn` | Enables HNSW approximate k-NN; `false` uses exact brute-force depending on implementation. |
| `mapping-json` | Custom JSON mapping used when the adapter creates a new index. |
| `initialize-schema` | Allows the adapter to automatically create the mapping/index. |
| `connect-timeout/read-timeout` | Connection and response timeouts. |
| `path-prefix` | Prefix when the API sits behind a reverse proxy. |
| `ssl-bundle` | SSL bundle managed by Spring Boot. |
| `aws.*` | Configuration for accessing Amazon OpenSearch Service. |

In Spring AI 2.1, `initialize-schema` defaults to `false`; `use-approximate-knn` defaults to `false`. If you want ANN HNSW, enable it explicitly and verify which engine/method the resulting mapping uses. If you want exact search on small datasets or as a baseline, keep exact mode.

### 7.1. Notes on mapping-json

`mapping-json` lets you control index mappings when `OpenSearchVectorStore` creates an index. If the mapping already specifies a fixed dimension, the `dimensions` property must match that value; the property does not overwrite a hardcoded dimension inside the JSON mapping. If you want the adapter to substitute a dimension placeholder, use the placeholder syntax supported by your Spring AI version's documentation.

Custom mappings are only applied when the adapter creates the index. They do not modify mappings on an existing index. For production indexes with data, changing field types or dimensions typically requires a new index and migration/reindexing.

## 8. Using the Common VectorStore API

Once a backend is configured, services can depend on `VectorStore`:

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
                "Spring AI provides VectorStore to store and query embeddings.",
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

`add` accepts content and metadata; the adapter uses the configured `EmbeddingModel` to generate vectors and write them to the index. When searching with query text, the adapter generates a query embedding and executes the vector query. Keep the same model/version, dimensions, and preprocessing between ingestion and querying.

The example above assumes a single `VectorStore` bean. If both Elasticsearch and OpenSearch are configured in the same application context, define explicitly qualified beans or use profiles to select the backend.

## 9. Metadata Filtering

Spring AI provides `FilterExpressionBuilder` and string-based filter expressions. Both adapters translate portable expressions into engine-specific filter queries.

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

For Elasticsearch, Spring AI translates portable filters into an Elasticsearch query string query over metadata. For OpenSearch, the adapter likewise translates filters into the corresponding query string query.

These expressions let you share basic filtering logic, but they do not guarantee every native filter capability of each engine is exposed. For instance, OpenSearch supports efficient k-NN filtering with certain engines/methods/versions when the filter sits inside the `knn` clause. Translating a filter through the `VectorStore` abstraction does not imply the application is utilizing all of those native optimizations.

`authenticatedTenantId` must be obtained from the server-side principal/security context. Never accept raw tenant IDs, roles, or filter expressions directly from the client. Metadata filtering does not replace authorization; verify read permissions against the authoritative source before returning chunks or passing them to an LLM.

## 10. Exact k-NN vs. Approximate k-NN

Both engines support exact and approximate search paths, though property names and implementations differ.

### 10.1. Elasticsearch

Elasticsearch stores dense vectors in `dense_vector`. Vectors can be used in `script_score` to compute exact similarity by scanning a filtered set of documents. For ANN, the vector field is indexed and queried via kNN search.

Indexing vectors incurs CPU, memory, and ingestion time overhead. Index options, quantization, and internal algorithms depend on Elastic version and vector type. Do not assume an index mapping created on an older version uses the same physical strategy as a newer version.

### 10.2. OpenSearch

The OpenSearch k-NN plugin supports exact and approximate search. `OpenSearchVectorStore` uses `use-approximate-knn` to select the mode according to its implementation. For ANN, the `knn_vector` mapping can specify a method/engine such as HNSW with Lucene or Faiss.

OpenSearch offers different ways to apply filters:

- Efficient k-NN filtering: the filter is applied during ANN search; support depends on engine, method, and version.
- Post-filter: filtering happens after ANN generates candidates; fewer than K results may be returned if the filter is too restrictive.
- Scoring script: pre-filters first and then computes exact similarity over the subset; can be slow when the subset is large.

For example, OpenSearch currently supports efficient filtering with Lucene HNSW from 2.4+, Faiss HNSW from 2.9+, and Faiss IVF from 2.10+. NMSLIB is deprecated. Check your specific server version and engine before designing queries.

### 10.3. Choosing a Mode Based on Workload

| Workload | Recommended Starting Point |
|---|---|
| Small corpus requiring ground truth | Exact search. |
| Large corpus prioritizing latency | ANN HNSW or an appropriate engine, measuring Recall@K. |
| Highly selective filters | Check filter execution mode and candidate count; exact search over the subset may be faster. |
| Hybrid keyword + vector | The engine's native hybrid/retriever API. |
| Quality benchmarking | Exact search as the baseline, ANN for candidate retrieval. |

Do not enable ANN just because the index supports it. Compare latency, recall, memory, indexing cost, and post-filter result counts.

## 11. Hybrid Search: Combining BM25 and Vectors

Vector search captures semantic meaning but can struggle with exact matches on codes, proper names, SKUs, versions, or technical strings. BM25/lexical search excels at tokens, phrases, analyzers, and synonyms but can miss differently phrased questions. Hybrid search executes both branches and merges the results.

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

Do not sum BM25 scores and vector scores directly without normalization, as the two scores have different distributions and meanings. Reciprocal Rank Fusion (RRF) is a solid starting point: it merges based on rank within each branch rather than comparing raw scores.

### 11.1. Hybrid Search on Elasticsearch

Elasticsearch supports a retriever tree to combine a `standard` lexical query and a `knn` retriever. RRF example:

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
                "query": "ERR-1042 unable to connect to database",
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

The vector in this example only illustrates request shape; replace it with a query embedding matching your index dimensions. `rank_window_size` controls how many results from each branch enter fusion; `rank_constant` affects how much lower-ranked documents contribute.

Elasticsearch also offers linear retrievers for combining normalized scores along with other semantic/hybrid workflows. Choose RRF when you lack a basis for score calibration; switch to weighted/linear fusion only once you have an evaluation set and understand each branch's impact.

### 11.2. Hybrid Search on OpenSearch

OpenSearch supports the `hybrid` query combining multiple query clauses. A search pipeline can use `normalization-processor` to normalize scores before combining them; `score-ranker-processor` supports RRF on versions with the appropriate plugin.

Create a search pipeline using min-max normalization and arithmetic mean:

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

Execute the hybrid query:

```json
GET knowledge-os/_search?search_pipeline=knowledge-hybrid-pipeline
{
  "query": {
    "hybrid": {
      "queries": [
        {
          "multi_match": {
            "query": "ERR-1042 unable to connect to database",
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

OpenSearch hybrid queries were introduced in 2.11. `normalization-processor` has been available since 2.10; the RRF score ranker processor arrived in 2.19. Newer releases introduce additional fusion modes and capability changes per release. Choose a fusion approach compatible with your server version instead of copying queries from latest docs onto an older cluster.

### 11.3. Spring AI's Role in Hybrid Search

`VectorStore.similaritySearch()` focuses on vector retrieval. It is not a portable API for expressing every Elasticsearch/OpenSearch query DSL construct, search pipeline, or retriever tree.

When hybrid search is required:

1. Use Spring AI's `EmbeddingModel` to generate the query embedding if the engine does not compute embeddings itself.
2. Use the native Elasticsearch/OpenSearch client to send the hybrid request.
3. Encapsulate native calls inside a dedicated adapter/service.
4. Map native results to a shared application DTO.
5. Preserve lexical score, vector score, per-branch rank, and final score for debugging.

Do not cram entire query DSL structures into metadata filters or force `VectorStore` to cover every search feature.

## 12. Upserts and ID Management

Spring AI's Elasticsearch and OpenSearch adapters support `upsert(List<EmbeddedDocument>)` in version 2.1. This API takes a `Document` along with precomputed embeddings from the application; writing with the same ID replaces the existing document under conditions supported by the implementation.

For OpenSearch, upserts rely on `manageDocumentIds=true` (the default). If OpenSearch generates IDs automatically, the adapter cannot replace a document by a business ID not managed by the application.

IDs should be deterministic/stable, for example:

```text
sourceId + ":" + sourceRevision + ":" + chunkIndex
```

Or use deterministic UUIDs/content hashes according to your application's strategy. Stable IDs prevent accidental duplicates on ingestion retries and make it straightforward to delete chunks belonging to a specific revision.

If you need to ingest vectors generated by another pipeline, call `upsert` with `EmbeddedDocument` where supported by the backend. When calling `add`, the adapter generates embeddings using the configured `EmbeddingModel`.

## 13. Index, Mapping, and Migration Management

Search engine indexes are schemas with a lifecycle. Some changes, such as adding fields, can be applied in place; changing field types, vector dimensions, or vector index configurations typically requires a new index and reindexing.

### 13.1. Versioning Indexes

A safe pattern is using versioned indexes:

```text
knowledge-chunks-v1
knowledge-chunks-v2
knowledge-chunks-current  -> alias
```

Migration workflow:

1. Create index `v2` with the verified new mapping, dimensions, and similarity metric.
2. Rebuild chunks/embeddings, or copy data if the vector space remains compatible.
3. Run query, filter, aggregation, and authorization tests.
4. Compare recall, latency, and hybrid results against the current index.
5. Switch the `knowledge-chunks-current` alias to `v2` using an atomic alias operation.
6. Monitor after cutover and retain `v1` during the rollback window.
7. Delete `v1` after the retention period expires and you confirm no consumers still use it.

Aliases let the application target a stable name while the physical index changes underneath. Consider separate read and write aliases if ingestion and querying have different requirements.

### 13.2. Bulk Ingestion and Refreshing

Avoid indexing chunks one by one in individual HTTP requests when batching is possible. Use a batching strategy aligned with token/payload counts, embedding provider limits, and cluster bulk request limits.

Refreshing makes new documents searchable, but refreshing too frequently increases segment and merge overhead. During bulk ingestion, you can temporarily adjust the refresh interval or use appropriate bulk practices, then trigger a refresh when index visibility is needed. Avoid setting `refresh=wait_for` per document in high-throughput pipelines unless immediate read-after-write is strictly required.

### 13.3. Mappings Do Not Change Automatically via Properties

If an index already exists, updating `dimensions`, `similarity`, or `mapping-json` in `application.yml` will not alter the existing mapping. Create a new index or perform an engine-supported migration. Never write vectors of a different dimension into an old field.

## 14. Security and Access Control

Elasticsearch and OpenSearch often store diverse shared datasets. Design index-, document-, and field-level permissions appropriate for your engine, license, and deployment model.

- Enforce TLS in transit and authenticate using dedicated service accounts.
- Apply least privilege: ingestion needs index write permissions; query services only need read/search permissions when separable.
- Never allow clients to supply arbitrary index names, tenant filters, or query DSL.
- Derive `tenantId` and access scopes from the authenticated server-side identity.
- Store metadata for filtering, yet still verify permissions against the authoritative source before returning content.
- Avoid committing API keys or passwords in YAML files; use a secret manager or environment variables.
- Restrict access to native clients, since native APIs allow broader operations than `VectorStoreRetriever`.
- Treat snapshots, backups, and search logs as sensitive data, as they may contain document contents and metadata.

For Amazon OpenSearch Service, authentication/signing and endpoints can differ from self-managed clusters. Spring AI's configuration includes a dedicated AWS branch; do not assume basic username/password is always the sole connection mechanism.

## 15. Testing and Observability

Integration tests should run against the exact engine and version your application deploys. Testing with mocks or `SimpleVectorStore` only checks generic logic; it does not validate mappings, query DSL, filters, or native ANN engines.

Recommended test coverage:

| Category | Checks |
|---|---|
| Schema | Index exists; vector field has the right type, dimensions, and similarity. |
| Ingestion | Add/upsert creates documents, metadata, and expected IDs. |
| Retrieval | Queries return expected sources/chunks within Top K. |
| Filter | Tenant, category, status, and range filters work accurately. |
| Update/delete | Retries with stable IDs do not create duplicates; deletes target exact chunks. |
| Hybrid | Lexical-only, vector-only, and hybrid paths produce sensible rankings. |
| Security | Users/tenants cannot access documents outside their scope. |
| Performance | Measure p95/p99 latency, throughput, memory, refresh/merge impact, and recall. |
| Migration | Alias switching and rollback complete without data loss. |

Monitor at minimum:

- Request rate, p50/p95/p99 latency, and error rate.
- Embedding latency, quotas/rate limits, and retries.
- Indexing throughput, bulk failures, and refresh duration.
- Search thread pools, rejected tasks, queues, and node heap.
- Vector index size, segment/merge activity, or k-NN graph memory per engine.
- Post-filter result counts, empty-result rate, and Recall@K on an evaluation set.

Spring AI provides observability for `VectorStore` operations; engine metrics still need to be monitored separately. Adapter metrics do not replace monitoring nodes, shards, JVM, disk, and search thread pools.

## 16. Choosing an Engine Based on Requirements

| Need | Recommended Direction |
|---|---|
| Organization already standardized on Elastic Stack and Elastic Cloud | `ElasticsearchVectorStore` to integrate with existing indexes/search. |
| Desire Apache 2.0 platform and OpenSearch ecosystem | `OpenSearchVectorStore`. |
| Need lexical + vector + RRF/retriever trees in Elastic | Use the Elasticsearch native retriever API alongside Spring AI. |
| Need hybrid queries/search pipelines in OpenSearch | Use native hybrid queries and pipelines supported by your version/plugins. |
| Need basic vector CRUD API with minimal engine coupling | Use the `VectorStore` abstraction. |
| Need native ANN filters, custom mappings, or specific plugins | Use a native client adapter and engine-specific integration tests. |
| Need only vector storage/search without a full-text ecosystem | Compare PGvector, Qdrant, and Milvus against your workload before picking a general search engine. |

Do not decide based on product name or generic benchmarks. Compare both engines using the same corpus, model, dimensions, query set, filters, and SLOs.

## 17. Common Pitfalls

- **Using the wrong starter or client:** Elasticsearch and OpenSearch have separate adapters. Match the artifact to your server.
- **Treating both engines as fully compatible:** `dense_vector` and `knn_vector` have different mappings; hybrid APIs differ too. Manage schemas and clients separately.
- **Omitting explicit dimension configuration:** Model and index may mismatch. Verify dimensions prior to ingestion.
- **Changing mappings via application properties on an existing index:** Existing mappings do not auto-update. Create a versioned index and reindex.
- **Assuming `initialize-schema` is enabled automatically:** Spring AI 2.1 disables automatic schema initialization by default. Enable it explicitly or manage DDL/mappings separately.
- **Leaving ANN disabled when needed:** The OpenSearch adapter defaults `use-approximate-knn=false`. Choose your mode intentionally and benchmark.
- **Enabling ANN without measuring recall:** Latency may drop while missing relevant results. Compare ANN against an exact baseline.
- **Expecting portable filters to trigger all native filter optimizations:** The filter converter cannot represent every engine capability. Use native queries when efficient k-NN filtering is needed.
- **Adding BM25 scores and vector scores directly:** Their scales differ. Use RRF or evaluated score normalization.
- **Assuming `VectorStore` provides portable hybrid search:** Hybrid retrievers and search pipelines are native capabilities. Place them in a dedicated adapter/service.
- **Failing to manage OpenSearch IDs:** Upserts require application-managed IDs. Use stable IDs and verify `manageDocumentIds`.
- **Triggering AWS auto-configuration on self-managed clusters:** Having the AWS SDK on the classpath can activate the AWS branch. Set `aws.enabled=false` when needed.
- **Creating excessive indexes/aliases without lifecycle policies:** Increases shard overhead and complicates management. Define retention and rollover policies.
- **Testing solely with `SimpleVectorStore`:** Misses mapping, query DSL, filter, and plugin errors. Run integration tests against a real server.
- **Ignoring refresh/merge overhead and heap usage:** Vector indexing consumes significant memory/CPU. Monitor both cluster metrics and query SLOs.

## 18. Implementation Checklist

- [ ] Decide explicitly between Elasticsearch and OpenSearch based on your operating ecosystem.
- [ ] Use the Spring AI BOM and the starter matching your backend and version.
- [ ] Configure `EmbeddingModel` and verify model, version, and dimensions.
- [ ] Create the appropriate mapping: `dense_vector` for Elasticsearch or `knn_vector` for OpenSearch.
- [ ] Choose a similarity function matching your embedding model.
- [ ] Decide between exact and approximate k-NN and benchmark Recall@K.
- [ ] Set `initialize-schema` intentionally; never expect it to alter existing mappings.
- [ ] Design metadata and filters derived from server-side identity.
- [ ] Use stable document IDs and verify upsert behavior.
- [ ] Use the native client for hybrid search, RRF, and specialized query DSL.
- [ ] Evaluate refresh intervals, bulk indexing, memory, and index lifecycle.
- [ ] Maintain integration tests against the exact engine, plugins, and version.
- [ ] Monitor latency, throughput, error rates, node health, and retrieval quality.
- [ ] Establish plans for index versioning, alias switching, and rollback.

Elasticsearch and OpenSearch fit best when vector search is part of a broader search platform. Spring AI standardizes `Document` lifecycles and core vector operations, while each engine's native API remains essential for hybrid search, ranking, and deep query optimization. Keeping that boundary clear lets your application leverage existing search infrastructure while maintaining control over dimensions, mappings, recall, latency, and upgrade paths.

## References

- [Spring AI 2.1 Reference: Elasticsearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html)
- [Spring AI 2.1 Reference: OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html)
- [Elasticsearch Documentation: Dense vector field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Elasticsearch Documentation: Hybrid search](https://www.elastic.co/docs/solutions/search/hybrid-search)
- [Elasticsearch Documentation: RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever)
- [OpenSearch Documentation: k-NN vector search](https://docs.opensearch.org/latest/vector-search/)
- [OpenSearch Documentation: Filtering vector search results](https://docs.opensearch.org/latest/vector-search/filter-search-knn/)
- [OpenSearch Documentation: Hybrid search](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/)
- [OpenSearch Documentation: Normalization processor](https://docs.opensearch.org/latest/search-plugins/search-pipelines/normalization-processor/)
