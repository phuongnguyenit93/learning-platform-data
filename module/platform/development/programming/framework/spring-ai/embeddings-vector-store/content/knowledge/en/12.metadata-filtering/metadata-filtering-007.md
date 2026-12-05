# Distinguishing Pre-Filtering from Post-Filtering and Impact on Result Count

Vector search ranks documents by proximity between the query embedding and stored embeddings. In real-world applications, not every document in the store is permitted or relevant to participate in a query. A system may need to restrict by tenant, document type, language, effective status, or update time. Where the filter condition is applied directly affects the candidate set, returned result count, latency, and data protection.

Two commonly discussed approaches are **pre-filtering** and **post-filtering**. Pre-filtering restricts the eligible document set before selecting the nearest vectors. Post-filtering retrieves a set of nearest candidates first, then removes documents that fail the condition. If post-filtering starts from only a small candidate pool, the final result count may be less than `topK` even when the store still contains many documents matching the filter.

In Spring AI, `SearchRequest` can carry `filterExpression` to pass filter conditions down to `VectorStore`. However, how the backend executes that condition depends on each vector store and index type. You must distinguish the logical meaning of a filter condition from how the search engine physically traverses the vector index.

## 1. The Filtering Problem in Similarity Search

Suppose an application's knowledge base holds 10,000 chunks across multiple customers. A user belonging to tenant A asks: "What are the refund conditions?". The store contains 1,000 chunks for tenant A, 4,000 chunks for tenant B, and the remainder for other tenants.

The application needs passages semantically close to the question within tenant A's scope. If vector search runs over the entire store first and only afterward discards results not belonging to tenant A, some top positions may be occupied by other tenants' documents. Then the application receives fewer results than requested, even though tenant A has plenty of documents.

Filter conditions can serve many purposes:

- **Tenant isolation:** retrieve only data belonging to the authenticated user's tenant.
- **Content classification:** search only within policies, guides, FAQs, or technical docs.
- **Language:** restrict documents to the language matching the query.
- **Status:** search only active or approved documents.
- **Time:** restrict by time range or business version.
- **Permission scope:** include in search only documents the user is permitted to view.

Filter conditions must originate from business rules and a trusted context. For tenant and access permissions, the application must determine conditions server-side based on the authenticated identity.

## 2. Pre-Filtering

Pre-filtering restricts the eligible dataset before selecting the nearest vectors. You can picture the workflow:

1. Apply metadata conditions to determine the eligible document set.
2. Find the vectors nearest to the query within the eligible set.
3. Rank and return up to `topK` results, while applying other constraints such as similarity threshold.

For example, if a query may only search within tenant A, the candidate pool for the search is restricted to documents with `tenantId` equal to `tenant-a`. Vectors from other tenants do not compete for slots in the result list.

### 2.1. Characteristics of Pre-Filtering

- The nearest results are selected within the filtered scope.
- If the eligible set contains at least `topK` documents matching the query and the backend finds them, the system can return the full `topK`.
- If the filter is too narrow or no documents match, the result count can still be below `topK` or zero.
- Executing the filter inside the backend can reduce the amount of data transferred back to the application.
- For authorization-scoped queries, filtering in the backend helps constrain which data participates in retrieval and reduces the risk of out-of-scope content reaching the application layer.

Pre-filtering does not automatically guarantee exact search or full result counts. With approximate nearest neighbor (ANN) indexes, the backend may traverse a number of candidates from the index and apply metadata conditions during the search. If the index or configuration does not inspect enough candidates, results can still be fewer than `topK`. Verify how your backend combines filtering with indexing.

## 3. Post-Filtering

Post-filtering retrieves a set of nearest vectors from the store first, and only afterward applies metadata conditions:

1. Find `candidateK` vectors nearest to the query across the dataset visible to the initial search.
2. Receive the candidate documents.
3. Discard documents failing the metadata condition.
4. Return up to `topK` remaining documents.

For example, the application fetches the top 5 nearest results across the entire store and then filters for tenant A. If only one of those 5 results belongs to tenant A, the final list has only one document. The store may hold hundreds of matching documents for tenant A, yet because they fell outside the initial 5 candidates, they are never considered.

### 3.1. Characteristics of Post-Filtering

- Can be straightforward to implement in the application layer when the backend lacks the needed filter support.
- Can serve as an additional verification step after backend retrieval.
- Post-filter result count is always less than or equal to the initial candidate count.
- Carries the risk of missing relevant documents outside the fetched candidate pool.
- May require fetching more candidates, increasing query cost, network transfer, and processing time.

Post-filtering should not serve as the primary authorization boundary. If the backend already returned cross-tenant documents into the application process before filtering, that content has already passed through a layer where it could be logged, metered, or mishandled. For isolated data, push access-control conditions down to the backend and verify that the backend actually enforces them in the query.

## 4. Comparing Pre-Filtering and Post-Filtering

| Criterion | Pre-filter | Post-filter |
|---|---|---|
| Filtering timing | Restricts eligible set before selecting nearest results | Filters after fetching a pool of nearest candidates |
| Ranked set | Documents satisfying the filter condition | Initial candidate pool, which may include non-matching documents |
| Result count | Can reach `topK` if enough matching documents exist and the backend finds them | Cannot exceed fetched candidates; often falls short of `topK` |
| Risk of missing relevant docs | Depends on how the backend combines filter and index | Higher when relevant documents fall outside the initial candidate pool |
| Cost | Can shrink candidate data; performance depends on backend and selectivity | Can increase the number of candidates fetched and processed |
| Authorization | Better suited when the backend reliably executes the filter | Should not be used as the sole authorization mechanism |
| Implementation | Filter expression or vector store query predicate | Fetch results, then filter in the application or an outer query layer |

The core difference is which set of documents participates in selecting the nearest vectors. With pre-filtering, ranking is determined inside the filtered set. With post-filtering, the application merely retains matching documents from a previously ranked list.

## 5. Impact on Result Count

Suppose a user requests `topK` equal to 5. Across the whole store, 20% of documents belong to the querying tenant.

If post-filtering fetches exactly 5 global nearest candidates, the number of documents belonging to the tenant can be very small. Under the illustrative assumption that tenant distribution among nearest candidates mirrors the overall store proportion, the average remaining result count is only around:

\[
5 \times 20\% = 1
\]

This is only an intuitive estimate. Documents close to the question might cluster within a specific tenant, so actual counts do not necessarily follow overall store ratios.

With pre-filtering, the system selects the 5 nearest documents within the restricted tenant set. If that set has enough documents and the backend locates suitable candidates, the result can reach all 5.

### 5.1. Count Example

| Step | Post-filter | Pre-filter |
|---|---:|---:|
| Documents in store | 10,000 | 10,000 |
| Documents matching tenant A filter | 2,000 | 2,000 |
| Candidates fetched pre/post filter | 5 global candidates | Search within 2,000 eligible documents |
| Candidates belonging to tenant A | 1 | Not applicable |
| Final results | 1 | Up to 5 |

If post-filtering initially fetches 50 candidates, it may obtain more than 1 tenant A document. Still, there is no guarantee 50 candidates will contain 5 matching documents. When a filter is highly selective, you must increase candidate count or perform filtering inside the backend.

### 5.2. Estimation Formula When Over-Fetching Candidates

Let:

- K be the number of results desired by the application.
- C be the number of candidates fetched before post-filtering.
- s be the fraction of documents satisfying the filter within the candidate pool.

Under a simple distributional assumption, the expected remaining result count is approximately:

\[
E[\text{results}] \approx C \times s
\]

To expect at least K results, you can estimate:

\[
C \approx \frac{K}{s}
\]

For example, needing 5 results when estimating only 10% of candidates pass the filter suggests starting around 50 candidates. This is not a statistical guarantee per query. The pass rate among vectors near the question can differ from the store-wide ratio; measure on real data.

Over-fetching candidates reduces result shortages, yet it does not fundamentally resolve post-filtering's limitations. It can raise latency, data transfer cost, and memory usage. If `candidateK` exceeds backend or application limits, redesign the query instead of continuing to raise the count.

## 6. Using filterExpression in Spring AI

Spring AI allows passing metadata conditions via `SearchRequest`. Example searching for up to 5 documents in tenant A and the policy group:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("What are the conditions for a refund?")
    .topK(5)
    .filterExpression(
        "tenantId == 'tenant-a' && documentType == 'policy'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

When the backend supports filter expressions, the condition is passed to the vector store to execute with the query. This is the preferred approach when constraining the dataset right at the store.

Key considerations:

- Supported filter expression syntax and operators depend on the Spring AI version and vector store.
- Metadata data types must match how the expression compares them.
- Tenant values must come from the server-side security context.
- Never concatenate filter strings directly from user input; build expressions from validated fields and escape per the backend parser.
- Verify whether the backend actually applies the filter during search or merely filters traversed candidates.

If the backend does not support the expression or required filter type, choose an adapter, native query, or another controllable strategy. Never assume every `VectorStore` implementation has identical metadata support.

## 7. Illustrating Application-Layer Post-Filtering

Post-filtering can be written by fetching more candidates than `topK`, then filtering metadata in Java:

~~~java
import java.util.List;
import java.util.Objects;

public List<Document> searchWithPostFilter(
        String question,
        String authorizedTenantId,
        int requestedK,
        int candidateK) {

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(candidateK)
        .build();

    List<Document> candidates =
        vectorStore.similaritySearch(request);

    return candidates.stream()
        .filter(document -> Objects.equals(
            document.getMetadata().get("tenantId"),
            authorizedTenantId
        ))
        .limit(requestedK)
        .toList();
}
~~~

This example illustrates the impact of post-filtering. `authorizedTenantId` must come from the security context or a trusted authorization service. Never use a client-submitted tenant value directly. In multi-tenant systems with sensitive data, do not use this pattern in place of backend filtering.

If you fetch `candidateK` equal to `requestedK`, the filtered list will frequently lack results whenever part of the candidate pool belongs to other tenants. Raising `candidateK` can improve counts but does not guarantee full results and can increase cost.

Additionally, the example assumes metadata contains a string `tenantId` field. If stored as another type, normalize and compare with matching types. If metadata can be null, guard safely before accessing it.

## 8. Filter Conditions in PostgreSQL/PGvector Queries

With PGvector, metadata conditions can be expressed in the SQL query alongside the vector distance operator. A general example using the cosine distance operator `<=>`:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'tenantId' = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;
~~~

In SQL logical semantics, `WHERE` restricts eligible rows before `ORDER BY` and `LIMIT` determine the results. This is a query form with pre-filtering semantics.

Table names, embedding columns, metadata columns, and vector binding must match the application's actual schema. This example illustrates the query idea; it is not a fixed table name across all `PGvectorStore` configurations.

### 8.1. Notes When Using ANN Indexes

SQL logical semantics do not imply that a vector index always scans the entire filtered set before finding nearest neighbors. With approximate indexes such as HNSW or IVFFlat, the backend may traverse candidates from the index and apply metadata conditions during or after traversal. When the filter is highly selective, remaining rows can be fewer than `LIMIT`.

PGvector provides options and iterative index scan mechanisms in supported versions, allowing continued scanning for more candidates when filtering leaves too few results. Configuration and behavior depend on the extension version, index type, and search parameters. Read the documentation for your exact version, measure on real data, and inspect actual returned counts.

Therefore, when evaluating pre-filtering with PGvector, examine all of:

- Whether the SQL query includes metadata conditions in the query.
- Which execution plan PostgreSQL chooses.
- Whether the vector index performs an exact scan or an approximate scan.
- How many candidates are scanned and how many rows remain after filtering.
- Whether iterative scan settings or search parameters apply.
- Latency, resource utilization, and recall on an evaluation set.

Do not conclude that simply having a `WHERE` clause guarantees every ANN query will always return a full `topK` of matching documents.

## 9. Pre-Filtering, Post-Filtering, and Approximate Search Accuracy

Pre-filtering and post-filtering are two concepts about logical ordering. When an ANN index is present, physical backend execution can be more nuanced:

1. **Exact search over the filtered set:** the backend evaluates vectors within the eligible set and ranks exactly under the chosen metric. Given enough data, this provides a clear basis for obtaining `topK` within the filtered set.
2. **ANN with integrated filtering:** the backend traverses the approximate index while incorporating metadata conditions. Depending on implementation, filtering may retain only a subset of candidates.
3. **ANN followed by post-filtering:** the backend fetches nearest candidates first, then discards those failing the condition.
4. **Iterative filtering/scan:** the backend continues scanning additional candidates until reaching the target count or hitting a configured limit.

A system may accept a filter expression at the API layer yet use an ANN mechanism at the index layer whose behavior resembles post-filtering. Hence, distinguish:

- **Filter semantics:** which documents are allowed to appear in the final results.
- **Execution strategy:** in what order the backend applies the filter and traverses the vector index.

Filter semantics must be guaranteed for every query. Execution strategy must be evaluated to control recall, result counts, and performance.

## 10. High-Selectivity vs. Low-Selectivity Filters

Selectivity describes the proportion of documents in the dataset matching the condition. A high-selectivity filter keeps only a small fraction of the store; a low-selectivity filter keeps most of the store.

| Example filter | Characteristics | Impact to consider |
|---|---|---|
| `language = 'vi'` when most of the store is Vietnamese | Low selectivity | Likely minimal impact on candidate count |
| `documentType = 'policy'` in a store with diverse types | Medium selectivity | Measure remaining candidate count |
| `tenantId = 'tenant-a'` when tenant A has little data | High selectivity | Post-filtering easily drops below `topK`; ANN may need extra scanning |
| `status = 'active'` when most documents are expired | High selectivity | Check whether enough matching records exist to return `topK` |
| Combining tenant, language, type, and status | Potentially very high | Evaluate combined filter and supporting indexes |

Individual filters may have low selectivity while their combination has very high selectivity. Do not estimate from individual fields in isolation; measure how many records satisfy the actual combined predicate.

## 11. Combining Filters with similarityThreshold and topK

The final result count is typically shaped simultaneously by:

- The set of documents satisfying the filter.
- How many candidates the backend can scan.
- The `topK` limit.
- The `similarityThreshold`.
- How the backend implements exact search or ANN.

For example, `topK` of 5 and `similarityThreshold` of 0.75 do not guarantee 5 results. If only 3 documents satisfy the filter and clear the threshold, the maximum result count is 3. If ANN finds only 2 eligible candidates, results may drop to 2 even when the store holds more relevant documents.

When fewer results arrive than expected, check in order:

1. Do enough records match the filter?
2. Does the filter match the metadata data types and values?
3. Is the similarity threshold too high?
4. Is `topK` capped by the backend?
5. Does the ANN index traverse enough candidates after filtering?
6. Has the data been fully ingested and marked with the current version?

Never automatically drop authorization filters or lower thresholds enough to pull out-of-scope documents into results just to hit a target count.

## 12. Checking Result Quantity and Quality

Build a labeled evaluation query set covering broad filters, narrow filters, combined filters, and zero-match cases. For each query, record:

- `requestedTopK`: number of results requested by the application.
- `candidateCount`: number of candidates returned by the backend or first retrieval step, if observable.
- `eligibleCount`: number of candidates remaining after filtering.
- `returnedCount`: final result count.
- `filterSelectivity`: fraction of store or candidate records matching the filter.
- `latency`: query duration.
- `recallAtK` and `precisionAtK`: search quality on the labeled set.

Useful comparisons:

| Experiment | Purpose |
|---|---|
| Exact search with filter on a small set | Establish reference results within the eligible set |
| ANN with filter | Measure speed and closeness to reference results |
| ANN with post-filtering and increasing `candidateK` | Measure result shortages and over-fetch cost |
| Broad filter vs. narrow filter | Observe selectivity impact |
| Single filter vs. combined filter | Spot compound conditions shrinking result counts |
| Same query with varying thresholds | Separate candidate shortages caused by filtering vs. threshold |

If the backend does not expose `candidateCount` or scanned candidate metrics, record what the application can observe and use backend admin tools or query plans for deeper analysis. Do not guess internal candidate counts from final result counts.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Fetching a small `topK` then filtering by tenant | Final results fall short despite matching data in store | Push filter to backend or increase `candidateK` with measurement |
| Treating `filterExpression` as always physical pre-filter | May misjudge ANN behavior | Check backend execution strategy and index behavior |
| Using post-filtering as an authorization boundary | Out-of-scope content can enter the application layer | Enforce permission filters in the backend and re-check before returning |
| Increasing `candidateK` without measuring | Higher latency and cost while still risking shortages | Measure selectivity and yield at each `candidateK` level |
| Using mismatched metadata types | Filter fails to match or backend errors | Normalize data types at ingestion |
| Ignoring threshold when analyzing empty/low results | Confusing metadata filtering with similarity filtering | Inspect each condition separately |
| Failing to test combined filters | Compound predicates may eliminate nearly all data | Measure records matching the entire predicate |
| Assuming SQL `WHERE` guarantees ANN returns full `topK` | Overlooking how the index traverses and filters candidates | Check version, indexes, and iterative scan behavior |

## 14. Workflow for Choosing and Testing a Filtering Strategy

The decision flow can be structured as follows:

~~~mermaid
flowchart TD
    A["Receive query and permission context"] --> B["Build metadata predicate on server"]
    B --> C{"Does backend support in-query filter?"}
    C -->|Yes| D["Pass filterExpression to VectorStore"]
    C -->|No| E["Evaluate another adapter or backend"]
    D --> F["Inspect how the index executes the filter"]
    F --> G{"Do result count and recall meet requirements?"}
    G -->|Yes| H["Return scope-verified results"]
    G -->|No| I["Tune ANN scan, candidates, or filtering strategy"]
    I --> F
    E --> J["If post-filtering, fetch bounded excess candidates"]
    J --> K["Filter on server and measure remaining result count"]
    K --> L["Verify permissions before returning"]
    L --> H
~~~

When choosing a strategy:

1. Identify which filters are authorization conditions and which only improve search quality.
2. Prefer executing authorization conditions inside the backend.
3. Verify whether the backend uses exact search, ANN, integrated filtering, or index-level post-filtering.
4. Measure selectivity of individual filters and combined filters.
5. Test multiple `topK`, threshold, and search configuration values.
6. If post-filtering is necessary, pick a bounded `candidateK` and measure result-sufficiency rates.
7. Verify content, tenant, and version of every result before feeding into RAG.

## 15. Principles for Applying with Spring AI VectorStore

When distinguishing pre-filtering and post-filtering, keep in mind:

1. Pre-filtering restricts the eligible document set before selecting nearest vectors.
2. Post-filtering removes documents after fetching a candidate pool; final result counts can drop below `topK`.
3. Over-fetching candidates can reduce result shortages but increases cost and does not guarantee a full `topK`.
4. Use `SearchRequest.filterExpression` when the backend supports it, while verifying how the implementation executes filters.
5. Do not equate logical `WHERE` conditions with an ANN index always filtering prior to candidate traversal.
6. Measure the impact of selectivity, `topK`, threshold, index type, and iterative scan configuration.
7. Construct tenant and access-control conditions from a trusted server-side context.
8. Never use application-layer post-filtering as the sole security boundary.
9. Evaluate quantity, quality, latency, and permission scope of results together.

In Spring AI, `VectorStore` and `SearchRequest` provide a unified interface for passing queries alongside metadata conditions. Still, filter effectiveness and execution order depend on the backend. Understanding pre-filtering, post-filtering, and how approximate indexes handle filter predicates helps applications return sufficient relevant results, control costs, and enforce proper data boundaries.
