# Metadata Payloads, Filter Indexes, and Search in Qdrant

A vector store does not store embeddings alone. When retrieving documents, applications often need to restrict results by tenant, document type, publication status, effective date, or data source. These attributes are stored alongside each point as a **payload** in Qdrant. For fast filtering, Qdrant allows creating a **payload index** per field; the search engine combines payload indexes with the vector index to select an appropriate query strategy.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, Spring AI's `QdrantVectorStore` helps store `Document` instances, generate embeddings via `EmbeddingModel`, and run similarity search. Qdrant manages collections, vector indexes, and payload indexes at the database layer. Understanding how to design payloads, choose index types, construct filters, and verify results helps applications both find the right content and constrain data by business rules.

## 1. What Is a Payload?

In Qdrant, a **point** is the unit of data stored in a collection. A point typically consists of three parts:

- **ID:** the point identifier.
- **Vector:** one or more numeric vectors used for similarity search.
- **Payload:** a JSON object containing attributes describing the point.

Example point for a document chunk:

```json
{
  "id": "hr-policy-v3-chunk-0007",
  "vector": [0.012, -0.084, 0.031],
  "payload": {
    "doc_content": "Employees submit leave requests to their direct manager.",
    "tenantId": "acme",
    "department": "hr",
    "documentType": "policy",
    "status": "PUBLISHED",
    "publishedYear": 2025,
    "sourceId": "hr-leave-policy",
    "page": 7
  }
}
```

The vector in the example has only three elements to illustrate structure; real vectors must match the exact dimensions of the collection and `EmbeddingModel`. The payload can store text to return to the application, alongside metadata used for filtering or traceability.

When using Spring AI `QdrantVectorStore`, document content is stored by default in the `doc_content` payload field; this can be renamed via `content-field-name` or `contentFieldName(...)` when integrating an existing collection with a predefined schema. `Document` metadata entries become payload fields for filtering. For example, if `metadata` has a `tenantId` key, Spring AI filters use the key `tenantId` directly without adding a `metadata.` prefix as some backends that nest metadata under a sub-object do.

### Configuring QdrantVectorStore in Spring AI

Add the Qdrant starter matching the Spring AI BOM used by your project:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>
```

Example connection configuration in `application.yml`:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: ${QDRANT_HOST:localhost}
        port: ${QDRANT_GRPC_PORT:6334}
        api-key: ${QDRANT_API_KEY:}
        collection-name: knowledge
        content-field-name: doc_content
        use-tls: ${QDRANT_USE_TLS:false}
        dimensions: 1536
        initialize-schema: false
```

`port` in this configuration is the gRPC port. `dimensions` must match the vectors produced by `EmbeddingModel`. `initialize-schema` defaults to `false`; if the collection does not exist yet, create it beforehand via the Qdrant API or enable initialization intentionally in the appropriate environment. In production, manage collections and payload indexes via a separate deployment process.

`initialize-schema` lets `QdrantVectorStore` create the collection with vector settings; it does not replace declaring payload indexes for each metadata field that needs filtering. The payload index creation commands in later sections still must be executed for the target collection.

## 2. Distinguishing Payload Indexes from Vector Indexes

Qdrant uses two index groups working together:

| Index Group | Optimized For | Examples |
|---|---|---|
| Vector index | Finding vectors close to the query vector | HNSW for nearest-neighbor search |
| Payload index | Finding points matching metadata conditions | `tenantId`, `status`, `publishedYear` |

The vector index enables semantic search; the payload index quickly identifies the set of points matching filters. Having only a vector index is insufficient to guarantee efficient filtering. Qdrant also uses payload indexes to estimate cardinality — the expected number of points matching a condition — and choose the best execution strategy.

For example, the query "leave request procedure" might match many nearby vectors. Filtering by `tenantId == 'acme'` and `status == 'PUBLISHED'` restricts results to published documents belonging to the current tenant. Vector ranking still determines closeness within the valid candidate set.

## 3. Choosing Payload Index Types by Data Type

Qdrant supports multiple payload index types. The index type must match the value type and the filtering operations your application uses.

| Index Type | Suitable Data | Commonly Supported Conditions | Example Fields |
|---|---|---|---|
| `keyword` | Strings requiring exact matching | Match, substring, and optional prefix | `tenantId`, `status`, `documentType` |
| `integer` | Integers | Match and range | `publishedYear`, `page`, `priority` |
| `float` | Floating-point numbers | Range | `price`, `score`, `weight` |
| `bool` | Booleans | Match | `isPublic`, `isArchived` |
| `datetime` | Timestamps | Time-based range | `publishedAt`, `expiresAt` |
| `geo` | Geographic coordinates | Bounding box, radius | `location` |
| `text` | Strings searched by words/phrases | Full-text filtering | `title`, `summary` |
| `uuid` | UUIDs | Optimized matching for UUIDs | `sourceUuid` |

Two string types must be distinguished:

- `keyword` is for exact whole-value matching, such as `status = PUBLISHED` or `tenantId = acme`.
- `text` is a full-text index; content is tokenized to search for words or phrases according to the tokenizer configuration.

Do not use `text` instead of `keyword` when you need exact matching on IDs, statuses, or classification codes. Conversely, do not use `keyword` if you need to search for words inside a long description.

## 4. Designing a Payload Schema for RAG Documents

A good payload schema is stable, strongly typed, and reflects real retrieval conditions. Example:

| Field | Payload Type | Used For |
|---|---|---|
| `tenantId` | `keyword` | Data isolation per tenant |
| `department` | `keyword` | Scoping by department |
| `documentType` | `keyword` | Classifying policy, guide, FAQ |
| `status` | `keyword` | Retrieving only published documents |
| `publishedYear` | `integer` | Filtering by year range |
| `publishedAt` | `datetime` | Filtering by effective timestamp |
| `isPublic` | `bool` | Filtering public documents |
| `sourceId` | `keyword` or `uuid` | Traceability and deletion by source |
| `title` | `text` or `keyword` | Full-text or exact title matching depending on needs |

Standardize field names and data types before ingesting large document volumes. If the same field is written sometimes as a number and other times as a numeric string, range filters or payload indexes may fail to behave as expected.

Do not index every metadata field just because it exists. Index only fields that actually appear in filters or require full-text search. Payloads can still hold unindexed fields; they can be returned with results, though filtering on unindexed fields may be slow or rejected when strict mode is enabled.

## 5. Creating Payload Indexes via the REST API

Qdrant creates payload indexes per collection and field. Example creating a `keyword` index for `tenantId`:

If the collection does not exist yet, create it first with the appropriate vector size and distance metric:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge" \
  -H "Content-Type: application/json" \
  -d '{
    "vectors": {
      "size": 1536,
      "distance": "Cosine"
    }
  }'
```

The example uses a single unnamed vector. If the collection uses named vectors or multiple vector fields, collection configuration and vector writes must match that schema; do not use this single-vector configuration for a multi-vector collection.

```bash
curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "tenantId",
    "field_schema": "keyword"
  }'
```

Create indexes for fields commonly used in document retrieval:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "status",
    "field_schema": "keyword"
  }'

curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "publishedYear",
    "field_schema": "integer"
  }'
```

The `wait=true` parameter asks the API to wait until index creation finishes before returning. In production, authenticate with an API key or appropriate endpoint protection; never expose Qdrant's administrative REST API to the Internet without protection.

If a field is inside a nested object, Qdrant supports dot notation such as `attributes.tenantId`. However, with payloads created by Spring AI `QdrantVectorStore` from a flat metadata map, check the actual payload structure before using nested paths; metadata keys are usually placed at the top level of the payload.

## 6. Creating Payload Indexes Before Data Ingestion

Index creation order impacts HNSW's filtered search capability. Qdrant recommends creating payload indexes after creating the collection and before ingesting points. When payload indexes already exist as data is inserted, Qdrant can build additional filter-aware edges in the HNSW graph.

If payload indexes are created after data has already been loaded, the payload index can still serve filters and query planning. However, the existing HNSW graph will not automatically gain all edges built from the new index. To leverage filter-aware edges, you must rebuild the HNSW index according to Qdrant's operational documentation.

Recommended workflow:

1. Create the collection with vector size and distance metric matching the embedding model.
2. Create payload indexes for primary filter fields such as `tenantId`, `status`, and `documentType`.
3. Ingest documents and metadata via `VectorStore.add(...)`.
4. Inspect the actual payload schema and indexed point count.
5. Run filtered queries and measure latency, recall, and result counts.

Do not create indexes for every field you speculate might be used in the future. Each payload index consumes CPU, memory, and storage. Choose fields with high filter frequency and strong result-narrowing power.

## 7. How Does the Query Planner Use Payload Indexes?

When receiving a filtered query, Qdrant estimates how many points match each condition. With multiple conditions, the query planner can prioritize the most selective index first.

Example:

```text
tenantId = "acme"          -> 1.5% of points
status = "PUBLISHED"       -> 80% of points
documentType = "policy"    -> 12% of points
```

In this example, `tenantId` narrows the candidate set much more strongly than `status`. Indexes help Qdrant identify matching points and choose a search strategy over the vector index. Actual behavior depends on cardinality, segment count, HNSW settings, and Qdrant version; do not assume the planner always uses the exact same order or algorithm.

Payload indexes have a cost. Indexing a field with very few distinct values where nearly every point shares the same value yields low candidate reduction. Use filter statistics and benchmarks to decide which fields are worth indexing.

## 8. Combining Filters with Similarity Search

Qdrant supports three main clauses:

- `must`: every condition must be true, equivalent to AND.
- `should`: at least one condition must be true, equivalent to OR.
- `must_not`: excludes points matching the listed conditions.

Native Qdrant filter example:

```json
{
  "must": [
    { "key": "tenantId", "match": { "value": "acme" } },
    { "key": "status", "match": { "value": "PUBLISHED" } },
    { "key": "publishedYear", "range": { "gte": 2024 } }
  ],
  "must_not": [
    { "key": "documentType", "match": { "value": "draft" } }
  ]
}
```

Conditions can be nested to form complex expressions. Qdrant also supports match, range, geo, full-text, null/empty checks, and ID conditions depending on query type. Important filter fields should have corresponding payload indexes.

## 9. Using FilterExpressionBuilder with Spring AI

Spring AI provides portable metadata filters. `QdrantVectorStore` translates portable expressions into Qdrant-specific filters. Example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> searchPublished(String query, String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression filter = b.and(
            b.eq("tenantId", tenantId),
            b.and(
                b.eq("status", "PUBLISHED"),
                b.gte("publishedYear", 2024)
            )
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Here, `tenantId`, `status`, and `publishedYear` must exist in the document payload. The filter expression only describes the condition; for efficient querying, the collection needs `keyword` payload indexes for the two string fields and an `integer` index for `publishedYear`.

`tenantId` in this example must come from a server-side authenticated principal, never directly from unverified client input. Metadata filters help restrict the retrieval set, but they do not replace application authentication, authorization, or ACLs.

## 10. Inspecting Payload Indexes via Collection Info

You can inspect a collection's payload schema using the collection info API:

```bash
curl "http://localhost:6333/collections/knowledge" \
  -H "api-key: ${QDRANT_API_KEY}"
```

In the response, the `payload_schema` section shows indexed fields and their data types. Example:

```json
{
  "payload_schema": {
    "tenantId": { "data_type": "keyword" },
    "status": { "data_type": "keyword" },
    "publishedYear": { "data_type": "integer" }
  }
}
```

This check confirms that field names and types match the filters sent by the application. If `publishedYear` was accidentally indexed as `keyword`, range conditions may not behave as expected.

## 11. Strict Mode and Filtering on Unindexed Fields

Qdrant can execute filters on unindexed payload fields by reading the payloads of candidate points. This can be slow and resource-intensive, especially in large collections.

Strict mode allows rejecting filter queries on unindexed fields via `unindexed_filtering_retrieve: false`. This catches missing payload indexes early instead of silently letting a slow query degrade other requests.

When enabling strict mode:

- Verify all filter fields are indexed with the right types.
- Add tests for new filters before deployment.
- Monitor query errors caused by unindexed fields.
- Update schemas/indexes in a controlled way when adding business fields.

Do not enable rejection of unindexed filters without a complete inventory of existing queries; otherwise, working queries may start failing once the configuration takes effect.

## 12. Nested Payloads and Same-Element Conditions

Payloads can contain nested objects or arrays. For example, a document might have a list of access permissions:

```json
{
  "access": [
    { "role": "manager", "department": "hr" },
    { "role": "employee", "department": "it" }
  ]
}
```

If a condition requires the same array element to have `role = manager` and `department = hr`, use a nested filter to preserve the relationship between fields within the same object. If you only use two flat filters, one condition could match the first element and the other match the second element, yielding semantically wrong results.

For high-performance nested filtering, Qdrant supports per-element payload indexes for fields in object arrays in supported versions. Use this only when your actual schema and nested conditions require it; standard indexes on individual fields may only narrow candidates while Qdrant still reads payloads to verify same-element matches.

## 13. Full-Text Index vs. Keyword Index

If you want to search for words within `title` or `summary`, Qdrant supports a full-text payload index of type `text`. You can configure tokenizers, lowercasing, stemming, stopwords, and phrase matching as needed.

Example creating a full-text index:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "title",
    "field_schema": {
      "type": "text",
      "tokenizer": "word",
      "lowercase": true
    }
  }'
```

`keyword` fits `title = 'Spring AI Guide'` when exact string matching is required. `text` fits conditions searching for words or phrases inside the title. The two index types solve different requirements; do not create both unless the application performs both kinds of queries.

## 14. How Payload Indexes Affect HNSW

Qdrant can build additional filter-aware edges in HNSW based on payload indexes. This aids search when filters restrict a subset of data in the graph.

If payload indexes are created prior to ingestion, HNSW can leverage those fields while building the graph. If payload indexes are added afterward, consider rebuilding HNSW to gain filter-aware edges. Index rebuilds consume resources and time, so schedule them operationally and monitor status.

With very tight filter combinations or many conditions, the graph may still struggle to traverse enough matching regions. Qdrant provides the ACORN search algorithm for certain challenging filtered search scenarios; this is an advanced setting that should be benchmarked per dataset and version rather than enabled blindly on every collection.

## 15. When to Use the Native Qdrant Client?

`VectorStore` and `FilterExpressionBuilder` provide a portable API for common operations. However, Qdrant-specific capabilities such as creating payload indexes, advanced index settings, nested conditions, per-element indexes, or ACORN may require the native client or REST API.

Spring AI's `QdrantVectorStore` provides `getNativeClient()` to access `QdrantClient` when the underlying bean is `QdrantVectorStore`:

```java
import java.util.Optional;

import io.qdrant.client.QdrantClient;
import org.springframework.ai.vectorstore.qdrant.QdrantVectorStore;

public class QdrantNativeOperations {

    private final QdrantVectorStore qdrantVectorStore;

    public QdrantNativeOperations(QdrantVectorStore qdrantVectorStore) {
        this.qdrantVectorStore = qdrantVectorStore;
    }

    public void inspectNativeClient() {
        Optional<QdrantClient> nativeClient = qdrantVectorStore.getNativeClient();

        if (nativeClient.isPresent()) {
            QdrantClient client = nativeClient.get();
            // Use the native API for payload indexes or Qdrant-specific features.
        }
    }
}
```

If indexes must be created during deployment, separate migration/index provisioning from runtime request handling. Grant index administration privileges to deployment credentials; application credentials should only have the necessary read/write and query permissions.

## 16. Payload Index Design Workflow

A deployment workflow can proceed in this order:

1. List filters across search use cases: tenant, status, document type, date, department.
2. Standardize field names and data types in `Document.metadata`.
3. Create the collection with vector size and distance metric matching `EmbeddingModel`.
4. Create payload indexes for key filter fields before ingesting points.
5. Ingest a sample set of documents via `VectorStore.add(...)`.
6. Inspect actual payloads and `payload_schema`.
7. Run unfiltered and filtered similarity search to compare results.
8. Measure latency, recall, and post-filter result counts.
9. Enable strict mode if you want to enforce indexed-field queries, after verifying all query paths.
10. Monitor payload index sizes and adjust indexed fields according to workload.

## 17. Testing Metadata Filtering

Prepare test data with distinct values to prove that filters actually restrict the point set accurately:

| ID | tenantId | status | documentType | publishedYear |
|---|---|---|---|---:|
| `p1` | `acme` | `PUBLISHED` | `policy` | 2025 |
| `p2` | `acme` | `DRAFT` | `policy` | 2025 |
| `p3` | `acme` | `PUBLISHED` | `guide` | 2023 |
| `p4` | `globex` | `PUBLISHED` | `policy` | 2025 |

The query `tenantId = acme AND status = PUBLISHED AND publishedYear >= 2024` must return only `p1`. The test suite should verify:

- Results do not include points from another tenant.
- Points with status `DRAFT` are excluded.
- Range conditions use proper numeric/date types.
- Filters do not drop valid results due to wrong schema or index types.
- Unindexed fields are caught in strict-mode environments.
- Unfiltered queries still return similarity results matching the baseline.

Beyond correctness, measure p50/p95 latency and result counts per filter group. Payload indexes add storage and update overhead; keep only indexes that deliver measurable value for real workloads.

## 18. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Creating only HNSW without payload indexes | Filters may have to read payloads across many points | Create payload indexes for frequently filtered fields |
| Creating payload indexes after data ingestion | Existing HNSW lacks filter-aware edges | Consider rebuilding HNSW per Qdrant documentation |
| Using `text` for tenant/status | Tokenization breaks exact-match semantics | Use `keyword` |
| Using `keyword` for numeric ranges | True numeric range comparisons are unsupported | Use `integer` or `float` |
| Indexing every metadata field | Wastes memory, disk, and update overhead | Index only fields actually queried |
| Filter key mismatches payload | No results or query errors | Verify payload field names and Spring AI mapping |
| Treating filters as the sole authorization mechanism | Risk of cross-tenant access if server builds filter wrong | Derive tenant/ACL from principal and enforce at application layer |
| Enabling strict mode before auditing queries | Existing queries may be rejected | Test and add missing indexes before enabling |

## 19. Conclusion

A payload is the JSON metadata attached to each point in Qdrant; payload indexes accelerate filtering and provide cardinality estimates to the query planner. Choose the index type that fits your data: `keyword` for exact matching, `integer`/`float` for ranges, `bool` for flags, `datetime` for timestamps, `geo` for locations, and `text` for full-text filtering. Create payload indexes prior to ingestion so HNSW can build filter-aware edges. In Spring AI, use `FilterExpressionBuilder` for portable conditions; when specialized features are needed, access the native Qdrant client. Designing stable metadata, securing tenant filters server-side, and measuring retrieval quality let Qdrant find the right points at reasonable cost.

## Official References

- [Spring AI Qdrant VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Qdrant Payload](https://qdrant.tech/documentation/manage-data/payload/)
- [Qdrant Indexing and Payload Index](https://qdrant.tech/documentation/manage-data/indexing/)
- [Qdrant Filtering](https://qdrant.tech/documentation/search/filtering/)
- [Qdrant Search and Query Planning](https://qdrant.tech/documentation/search/search/)
