# Conditional Retrieval Before Selecting topK and Per-Backend Support

In a **SPRING_AI_RAG** application, finding the vectors closest to a question is not enough to build a valid evidence set. A chunk may closely match the question yet belong to another tenant, a user group lacking read permissions, an expired document version, or a disallowed document type. Conditional (filtered) retrieval combines semantic similarity with metadata conditions to select the right eligible document pool before choosing the `topK` results.

Spring AI represents retrieval conditions via `SearchRequest.filterExpression`. The unified API lets applications write filters in a single DSL, while each backend translates that expression into its own engine mechanism. You therefore need to understand both layers: **the logical conditions requested by the application** and **how the vector database executes those conditions within its search algorithm**. This distinction determines result count, recall, latency, and data isolation.

## 1. What Is Conditional Retrieval?

Standard vector retrieval takes a question, builds an embedding, finds the nearest vectors, and returns up to `topK` Documents. If a knowledge base holds multiple tenants, document types, or versions, the semantically closest results may not be permissible to use.

For example, a user asks “What is the production access provisioning procedure?”. The vector store holds similar chunks across:

- Internal policies of the current tenant.
- Public documentation from another project.
- Unapproved drafts.
- Expired policy editions.
- Guidelines restricted to the security operations team.

Conditional retrieval requires candidates to satisfy metadata conditions prior to ranking and selecting the target result count. Conditions typically cover tenant, ACL, publication status, version, language, effective timeframe, document type, or product scope.

```mermaid
flowchart TD
    A[Question and authenticated identity] --> B[Build metadata conditions]
    B --> C[SearchRequest: query + filter + topK]
    C --> D[Backend applies filter during query]
    D --> E[Find nearest vectors within eligible set]
    E --> F[Select topK and apply similarity threshold]
    F --> G[Documents permitted for context]
    G --> H[Prompt and answer generation model]
```

Metadata filters answer **“which documents are eligible to be searched?”**. Embedding similarity answers **“among eligible documents, which ones are closest in meaning to the question?”**. The two steps complement each other.

## 2. Distinguishing Hard and Soft Conditions

Not every condition carries the same level of enforcement. Categorize them before building filters:

| Condition Type | Examples | How to Handle |
| --- | --- | --- |
| Hard security constraints | `tenant_id`, ACL, access group, data classification | Must be enforced at retrieval or via a dedicated partition/namespace; never relax automatically |
| Hard validity constraints | `status = PUBLISHED`, effective timeframe, active revision | Must hold before content enters the prompt |
| Hard business constraints | Explicitly requested `product_id`, `region`, `document_type` | Filter per question scope and business rules |
| Soft preferences | Preferred language, preferred content type, recency | Can use filters, query fallbacks, or reranking if policy permits |

For example, `tenant_id` and permission groups must never be dropped simply because a query returned too few results. If a user prefers Vietnamese while the knowledge base only has English documentation, the application may also retrieve English documentation and ask the model to reply in Vietnamese, if business rules allow. That is a fallback on a soft condition.

Do not turn soft conditions into accidental hard barriers. For instance, strictly filtering `language = 'vi-VN'` could exclude `vi` or `en` documents holding necessary evidence. Define an explicit language fallback policy and evaluate it on real queries.

## 3. Why Filter Before Selecting topK?

Suppose a vector store contains 10,000 chunks, of which only 800 belong to the current tenant. If you find the top 5 across the entire index and only afterward discard wrong-tenant chunks, you might end up with just 1 or 2 chunks even though those 800 valid chunks contain plenty of relevant evidence.

```text
Example topK = 5 across the entire index:

Global vector ranking:     A  B  C  D  E  F  G  H
Valid tenant:              x     x        x  x
After post-filter:         A     C        F  G

Only 4 results remain, even though other valid chunks might rank higher
if compared solely within the tenant's document set.
```

When the backend applies filters during search, the algorithm can find all `topK` nearest results inside the qualifying set. If the application post-filters after the backend has already picked `topK`, dropped slots are not automatically backfilled with the next candidates. The system may return fewer results, degrading context and answer quality.

With multi-tenant data, filtering after topK also poses severe risk if the application forgets to strip results before building the prompt. Never send unauthorized chunks to the model. Tenant and ACL filtering must be enforced in server-side retrieval, or via separate partitions, namespaces, or indexes to isolate data.

## 4. How Spring AI Represents Filters in SearchRequest

Spring AI offers two ways to create metadata filters:

1. A string expression via `SearchRequest.Builder.filterExpression(String)`.
2. A typed expression tree via `FilterExpressionBuilder` and `Filter.Expression`.

String filter example:

```java
SearchRequest request = SearchRequest.builder()
        .query("Production access provisioning procedure")
        .topK(8)
        .similarityThreshold(0.72)
        .filterExpression(
                "tenant_id == 'tenant-42' && status == 'PUBLISHED'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Typed DSL example:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("tenant_id", "tenant-42"),
        b.eq("status", "PUBLISHED")
).build();

SearchRequest request = SearchRequest.builder()
        .query("Production access provisioning procedure")
        .topK(8)
        .filterExpression(filter)
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

The DSL supports comparisons such as `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, logical combinators `and`, `or`, `not`, and set operators such as `in`, `nin`. Actual support for each operator depends on the adapter; `IS NULL` and `IS NOT NULL` are not implemented across every vector store. See [Spring AI Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html).

Prefer the typed DSL when building dynamic filters from application data. Avoid concatenating user-entered strings directly into filter expressions. If using strings, allow only fields from an allowlist and encode/validate values according to the DSL syntax.

## 5. Example: Filtering by Tenant, Permission, Status, and Effective Time

A production RAG query often needs to combine multiple conditions. The following example retrieves only documents belonging to the authenticated tenant, an authorized user group, a published version, Vietnamese language, and currently effective at query time:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class ConditionalRetriever {

    private final VectorStore vectorStore;

    public ConditionalRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String question,
            String authenticatedTenantId,
            String authorizedAccessGroup,
            Instant asOf) {

        long timestamp = asOf.toEpochMilli();
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression filter = b.and(
                b.eq("tenant_id", authenticatedTenantId),
                b.and(
                        b.eq("access_group", authorizedAccessGroup),
                        b.and(
                                b.eq("status", "PUBLISHED"),
                                b.and(
                                        b.eq("language", "vi-VN"),
                                        b.and(
                                                b.lte("valid_from_epoch_ms", timestamp),
                                                b.gt("valid_until_epoch_ms", timestamp)
                                        )
                                )
                        )
                )
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(12)
                .similarityThreshold(0.70)
                .filterExpression(filter)
                .build();

        return this.vectorStore.similaritySearch(request);
    }
}
```

The parameters `authenticatedTenantId` and `authorizedAccessGroup` must be resolved by the backend application layer from the authenticated principal, security context, or authorization service. Never pull them from the question, query parameters, or metadata inside user-uploaded files. `asOf` should also be generated server-side or taken from an authorized historical request.

The example uses a half-open effective interval `[valid_from, valid_until)`: at exact `valid_from`, the document is already in effect; at exact `valid_until`, it is no longer in effect. If a system has no end timestamp, use a consistent sentinel convention in metadata rather than putting `null` into filters.

`similarityThreshold(0.70)` is illustrative only. Calibrate it against your embedding model, distance metric, adapter score conversion, and evaluation question set. Similarity score is not answer correctness probability. If the threshold is too high, the query may return fewer than `topK` results even when the filter matches.

## 6. TopK, Similarity Threshold, and Candidate Count

Three parameters serve distinct roles:

| Parameter | Meaning | How to Choose |
| --- | --- | --- |
| Filter expression | Defines the eligible document set | Enforce tenant, ACL, status, version, and business rules before the model sees content |
| `topK` | Maximum number of nearest results to return | Choose by evidence coverage and context budget; do not set arbitrarily large |
| `similarityThreshold` | Drops results scoring below threshold | Calibrate per model, metric, and backend; may yield fewer than topK results |

`SearchRequest` currently defines `DEFAULT_TOP_K = 4` and `SIMILARITY_THRESHOLD_ACCEPT_ALL = 0.0`. If omitted, the application uses these defaults. In production, configure them explicitly to control quality and cost. <https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html>

Some backends expose internal parameters such as `numCandidates`, `efSearch`, `nprobe`, `num_candidates`, or `fetch_k` to control how many candidates the ANN algorithm inspects before returning topK. These parameters are not identical to Spring AI's `topK`. For example, MongoDB Atlas uses `numCandidates`; Elasticsearch uses `num_candidates`; pgvector uses `hnsw.ef_search` or `ivfflat.probes`. Increasing candidate count generally improves recall at the cost of higher latency and CPU.

In RAG, it helps to distinguish `retrievalTopK` from `contextTopK`: retrieve enough eligible chunks to evaluate/rerank, then pick only the chunks fitting the prompt budget. With a simple `VectorStore` call, `topK` caps the retrieval step; reranking and context selection can run afterward.

## 7. Distinguishing Pre-Filter, In-Search Filter, and Post-Filter

Backends apply filter conditions at different stages:

| Execution Mode | Description | Impact |
| --- | --- | --- |
| Pre-filter | Filters the record set before computing nearest neighbors | Guarantees topK comes from the valid set; can be costly if the filter matches most data and requires scanning many records |
| In-search filter | ANN algorithm integrates the filter while traversing the graph/index | Balances recall and latency; requires dedicated indexes or filter strategies |
| Post-filter | Finds topK vectors first, then discards results failing conditions | May return fewer than topK and miss valid chunks ranked lower in global search |

Do not conclude a backend performs pre-filtering merely because its adapter accepts `filterExpression`. Spring AI provides a portable logical expression, while the adapter translates it into a native query. Filter placement in the native query and ANN execution behavior vary by backend, engine version, and index type.

### Post-Filter Scenario

Suppose `topK = 10`, where the top 10 global candidates contain 7 wrong-tenant chunks and 3 right-tenant chunks. If the backend grabs 10 global candidates and filters afterward, only 3 remain. Meanwhile, searching strictly within the valid tenant pool could have found all 10 high-similarity chunks.

Post-filtering can be acceptable for soft conditions, low-selectivity conditions, or post-query display filtering. For tenant, ACL, and data-classification constraints, ensure unauthorized results are excluded before prompt assembly; better yet, push filters into the backend or isolate indexes/namespaces.

## 8. Metadata Filter Support by Backend

Spring AI 2.1.0 documentation provides examples translating `Filter.Expression` or filter strings into native dialects across adapters. The table below summarizes common adapters and points to configure/verify:

| Backend | Filter Support in Spring AI | Key Considerations |
| --- | --- | --- |
| PostgreSQL + PGVector | Yes; translates to PostgreSQL JSON path expression | With HNSW/IVFFlat approximate indexes, pgvector may filter after scanning the index and return fewer results; consider iterative index scans, partial indexes, or partitioning |
| Qdrant | Yes; translates to payload filter | Filters are coordinated during search; create payload indexes on frequently filtered fields to support filterable HNSW and selectivity estimation |
| Redis | Yes; translates to RediSearch query | Declare metadata fields and TAG/TEXT/NUMERIC types in schema; Redis picks KNN filter strategies such as BATCHES or ADHOC_BF |
| Elasticsearch | Yes; translates to Query String Query | In native kNN, filters inside `knn.filter` act as pre-filters; filters placed outside kNN may act as post-filters. Inspect the adapter/version native query |
| OpenSearch | Yes; translates to Query String Query | Filtering depends on engine and placement in k-NN queries; `post_filter` always runs after search. Verify engine/index type and actual query |
| MongoDB Atlas | Yes; translates to `$vectorSearch` filter | Declare `metadata-fields-to-filter`; native `$vectorSearch` filter is a pre-filter; `numCandidates` affects ANN quality/cost |
| Chroma | Yes; translates to `where` expression | Use scalar metadata and Chroma-supported operators; test data types and operators on your deployed Chroma version |
| Pinecone | Yes; translates to metadata filter | Namespaces can act as data boundaries; verify metadata filters against field types and index limits |
| Typesense | Yes; translates to Typesense Search Filters | Fields must match schema and `filter_by` capabilities; verify field types and collection filter syntax |
| Milvus | Yes; translates to Milvus filter expression | Watch metadata types on readback: integers may deserialize as `Long`, decimals as `Double` |
| Apache Cassandra | Yes; translates to CQL | Metadata columns must be primary keys or SAI-indexed to be searchable |
| MariaDB Vector | Yes; translates to JSON path expression | Verify metadata types and JSON indexing/querying capabilities of your schema |
| Neo4j | Yes; translates to `WHERE` clause | Metadata fields map to node properties; check indexes and types for common conditions |
| Couchbase | Yes; translates to SQL++ filter | Verify field paths, data types, and indexes matching the query |

Official adapter links: [PGVector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html), [Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html), [Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html), [Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html), [OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html), [MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html), [Chroma](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html), [Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html), [Typesense](https://docs.spring.io/spring-ai/reference/api/vectordbs/typesense.html), [Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html), [Cassandra](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html), [MariaDB](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html), [Neo4j](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html), and [Couchbase](https://docs.spring.io/spring-ai/reference/api/vectordbs/couchbase.html).

This list reflects support documented in Spring AI 2.1.0. Custom adapters, older releases, or backends deployed with different schemas may behave differently. Verify against your exact release train and run integration tests on your live setup.

## 9. Key Considerations When Using PGVector

PGVector converts metadata filters into JSON path expressions inside SQL queries. With exact nearest neighbor search, SQL conditions can narrow the dataset before sorting. However, when using approximate HNSW or IVFFlat indexes, pgvector may scan a batch of candidates from the vector index first and then apply the `WHERE` filter.

For example, if a filter matches only 5% of rows, a single ANN scan might not return all `topK` results even when plenty of valid records exist. This is a property of filtered approximate search, not necessarily a `SearchRequest` bug.

Approaches to handle this:

- Enable iterative index scans in pgvector where supported by your version and configuration so scanning continues until enough results are found or scan limits are hit.
- Create partial HNSW indexes when queries routinely filter by a fixed value or small set of values.
- Partition tables by tenant or data scope if your access pattern fits.
- Compare filtered ANN recall against exact search on a test set to separate missing results caused by filters from those caused by ANN.

The pgvector documentation details post-index filtering and iterative scans at [pgvector Filtering](https://github.com/pgvector/pgvector#filtering). Spring AI uses JSON path filters for PGVector; evaluate both the generated SQL query and HNSW/IVFFlat settings.

## 10. Filter-Aware Search in Qdrant and Redis

### Qdrant

Qdrant integrates payload filters during search. Payload indexes identify qualifying points, estimate match counts, and build filterable HNSW links. Create payload indexes prior to ingestion on frequently filtered fields such as `tenant_id`, `status`, `language`, or `access_group`.

When combining several highly selective conditions, HNSW recall can drop if points satisfying all criteria are poorly connected in the graph. Qdrant offers ACORN to improve strict multi-filter searches, though search cost rises. Compare against exact search on a representative query suite before enabling. See [Qdrant Filtering](https://qdrant.tech/documentation/search-design/vector-search-filtering/).

### Redis

Redis Search expresses hybrid queries with pre-filter syntax followed by KNN, shaped like `{filter query}=>[KNN ...]`. Redis chooses strategies like BATCHES or ADHOC_BF based on selectivity and index structure. This lets filters participate in KNN execution rather than merely stripping results in application code.

In Spring AI, metadata fields must be declared so Redis builds the proper schema. String fields typically use TAG, full-text search fields use TEXT, and numbers use NUMERIC. Stored fields omitted from schema declarations may not appear in search results or behave as expected. See [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/) and [Spring AI Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html).

## 11. Elasticsearch, OpenSearch, and MongoDB Atlas

### Elasticsearch

Elasticsearch supports metadata filters via Spring AI and translates portable filters into Query String Queries. In native kNN queries, filter placement matters: a `filter` inside the `knn` clause applies during approximate kNN search; filters placed elsewhere in Query DSL may act as post-filters and reduce final hits below `k`.

If pre-filtering must be guaranteed, inspect the native request emitted by the adapter in your version or use the native client to place conditions inside `knn.filter`. See [Elasticsearch kNN pre-filter and post-filter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query).

### OpenSearch

OpenSearch supports multiple k-NN engines and implementations. Filters inside k-NN queries can be processed efficiently depending on engine/index; `post_filter` is explicitly defined to run after search results are retrieved. Never place security filters in `post_filter` assuming they restricted candidates before topK.

When native pre-filtering is needed, verify the filter sits within the k-NN structure supported by your engine and check docs for your index type (Lucene, Faiss, or active engine). See [OpenSearch k-NN filtering](https://docs.opensearch.org/latest/vector-search/filter-search-knn/post-filtering/) and [OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html).

### MongoDB Atlas

MongoDB Atlas Vector Search provides a `filter` field inside `$vectorSearch` to pre-filter metadata before returning nearest neighbors. In Spring AI, declare filterable metadata fields via `metadata-fields-to-filter`. If a field is missing from configuration/index, filtered queries may fail or behave unexpectedly.

`numCandidates` governs how many ANN candidates are examined to choose results; too low a value lowers recall, while high values raise cost. This is an Atlas vector index parameter, distinct from `SearchRequest`'s `topK`. See [MongoDB Vector Search pre-filter](https://www.mongodb.com/docs/atlas/atlas-search/operators-collectors/vectorsearch/) and [Spring AI MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html).

## 12. Designing Metadata and Index Fields for Filtering

Filters work reliably only when metadata is stored consistently and the backend has a matching schema. Design fields around retrieval purposes:

| Field | Recommended Type | Purpose |
| --- | --- | --- |
| `tenant_id` | String | Tenant partitioning |
| `access_group` | String | Group- or role-based ACL |
| `status` | String enum | `PUBLISHED`, `DRAFT`, `WITHDRAWN` |
| `document_version` | String or Integer | Revision selection |
| `language` | String | Locale such as `vi-VN`, `en-US` |
| `valid_from_epoch_ms` | Long | Effective start time condition |
| `valid_until_epoch_ms` | Long | Effective end time condition |
| `document_type` | String | Policy, manual, FAQ, runbook |
| `product_id` | String | Product scope |

Fields used in filters should be scalar and consistently typed across every chunk. Avoid storing `version_seq` sometimes as a number and other times as a string; avoid mixing epoch timestamps with ISO strings. Do not rely on `null` to mean “unbounded” when backends treat nulls differently; establish an explicit convention.

Some backends require declaring or indexing metadata fields:

- Redis: declare `MetadataField` with the right type in the schema.
- MongoDB Atlas: declare `metadata-fields-to-filter` and configure the vector search index.
- Cassandra: metadata columns need to be primary keys or SAI-indexed.
- Qdrant: create payload indexes on frequently filtered fields.
- Elasticsearch/OpenSearch: use proper mappings, such as keyword for exact match and numeric/date for ranges.
- Typesense: fields must match the filter-query schema.

Maintain an allowlist of filterable fields and validate schemas in CI/deployment. Never let clients supply arbitrary metadata field names in queries.

## 13. Handling Queries with Insufficient Results

After applying filters, results may be empty or fewer than `topK`. Diagnose the cause before relaxing conditions:

1. **No documents match the filter**: check ingestion metadata, tenant, status, version, language, and effective window.
2. **Filter too tight**: check soft conditions like language or document type; apply business-approved fallbacks.
3. **ANN did not find enough candidates**: inspect candidate counts, `efSearch`, `nprobe`, `numCandidates`, iterative scans, or filter-aware indexes.
4. **Similarity threshold too high**: inspect score distributions and lower the threshold if evaluation justifies it.
5. **Unsuitable embeddings**: inspect model, language, preprocessing, and chunk contents.

A fallback can query Vietnamese first, then add `vi` or multilingual documents if evidence is lacking. When merging results across queries, deduplicate by chunk ID and preserve source metadata.

Never automatically drop `tenant_id`, ACL, data classification, or valid status just to reach `topK`. If no eligible evidence exists, the application should reply that no matching documents were found rather than expanding into unauthorized data.

## 14. Evaluating and Testing Filtered Retrieval

Build a test query suite covering both cases with matching documents and cases without. Each test should define tenant, user/permission group, query timestamp, language, and allowed sources.

| Test Case | Setup | Expected Result |
| --- | --- | --- |
| Right tenant | Two tenants with similar content | Returns only chunks belonging to the current tenant |
| ACL | Two groups with different permissions | Returns zero chunks outside allowed groups |
| Status | Contains `PUBLISHED`, `DRAFT`, `WITHDRAWN` | Returns only policy-permitted statuses |
| Validity | Contains past, current, and future editions | Returns only editions active at `asOf` |
| Language | Contains `vi-VN`, `vi`, `en-US` | Results obey defined locale and fallback rules |
| High-selectivity filter | Only a small fraction of the index matches | Measure result count, recall, and latency |
| TopK | Many eligible chunks exist | Returns at most K closest chunks within the valid set |
| Threshold | All results fall below threshold | Returns empty list without auto-relaxing conditions |
| Missing field | Chunk lacks required metadata | Ingestion blocked or chunk excluded from retrieval |
| Post-filter | Compare native pre-filter vs post-topK filter | Detect underfill and recall gaps |
| Backend migration | Same query set run across two adapters | Compare semantics, results, and performance |

Metrics to monitor:

- `Recall@K` and `Precision@K` on the filtered document set.
- Share of queries returning full K, fewer than K, and zero results.
- Filtered ANN recall compared against exact search under identical conditions.
- p50/p95 latency, internal candidate counts, and query cost.
- Rate of results dropped during post-processing and drop reasons.
- Tenant/ACL violation count; target must be 0.

When changing vector stores or upgrading adapters, re-run filter tests. A portable expression does not guarantee every backend shares identical performance, null handling, data types, or execution order.

## 15. Pipeline Observability and Security

To investigate queries returning missing or wrong documents, structured logs should record:

- Request ID, backend/adapter, and index/collection/namespace name.
- `topK`, threshold, filter version, or applied policy name.
- Eligible document count, candidate count found, and final result count.
- Query embedding duration, vector search duration, and post-processing duration.
- Filter categories (tenant, ACL, status, language, date) and execution status, without necessarily logging sensitive values.
- Chunk IDs and permitted source references for citation verification.

Never log raw access tokens, personal data, or full chunk contents. Avoid placing high-cardinality tenant/ACL values in metric labels; use controlled traces/logs instead. Ensure filters are constructed server-side after authentication and never let the model decide tenant or access permissions.

If the system shares a single vector index across multiple tenants, apply the tenant filter on every query—including fallback, rerank, or MMR queries. For strict isolation needs, consider separate namespaces, partitions, collections, or indexes per tenant. Metadata filtering is a retrieval control layer; it does not replace authorization on source-document download APIs.

## 16. Implementation Workflow in Spring AI RAG

1. Identify hard and soft conditions for each question category.
2. Normalize metadata across every chunk before writing to the vector store.
3. Design backend schemas/indexes for filterable fields.
4. Obtain tenant and permissions from the security context, never from user content.
5. Build `Filter.Expression` via the DSL and pass it into `SearchRequest` with `topK` and threshold.
6. Verify whether the backend executes filters in-search or post-filter; use native queries/partitions when pre-filtering must be guaranteed.
7. Measure filtered recall, result counts, latency, and cost on a representative question set.
8. Design fallbacks strictly for soft conditions; never relax security constraints.
9. Re-verify citations and access permissions when opening source documents.
10. Run integration tests after every adapter, schema, index, or Spring AI version change.

Conditional retrieval helps the system select evidence within the right data scope and access boundaries. When filters are enforced prior to topK selection per backend semantics, Spring AI RAG can reduce noise, prevent post-filter underfill, preserve tenant boundaries, and supply cleaner context to the model.

## References

- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, `topK`, similarity threshold, and metadata filter DSL.
- [Spring AI 2.1.x — SearchRequest API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html): default topK, threshold, and filter expression.
- [Spring AI 2.1.x — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): comparison operators and filter expression composition.
- [Spring AI — PGVector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): metadata JSON path filter.
- [pgvector — Filtering](https://github.com/pgvector/pgvector#filtering): filtering with approximate indexes and iterative index scans.
- [Spring AI — Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html) and [Qdrant — Vector Search Filtering](https://qdrant.tech/documentation/search-design/vector-search-filtering/): payload filters, payload indexes, and filter-aware HNSW.
- [Spring AI — Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html) and [Redis — Query Syntax](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/): filters combined with KNN.
- [Spring AI — Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html) and [Elasticsearch — kNN Filter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query): pre-filter and post-filter.
- [Spring AI — OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html) and [OpenSearch — k-NN Filtering](https://docs.opensearch.org/latest/vector-search/filter-search-knn/post-filtering/): k-NN query filtering and post-filtering.
- [Spring AI — MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html) and [MongoDB — Vector Search Filter](https://www.mongodb.com/docs/atlas/atlas-search/operators-collectors/vectorsearch/): metadata fields and pre-filter.
- [Spring AI — Chroma](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html), [Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html), [Typesense](https://docs.spring.io/spring-ai/reference/api/vectordbs/typesense.html), [Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html), [Cassandra](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html), [MariaDB](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html), [Neo4j](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html), and [Couchbase](https://docs.spring.io/spring-ai/reference/api/vectordbs/couchbase.html): per-adapter metadata filter syntax.
