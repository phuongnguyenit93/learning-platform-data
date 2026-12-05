# Limitations on Pagination, Sorting, and Stability in Vector Search

Vector search typically returns the documents closest to the question according to a distance or similarity metric. In Spring AI, `SearchRequest` lets you limit the number of results with `topK`, set a similarity threshold, and filter metadata. However, top-k search is not equivalent to pagination like a list query in a relational database.

When building a `SPRING_AI_EMBEDDINGS_VECTOR_STORE` application, you need to understand the limitations of the `VectorStore` abstraction: results are usually ordered by vector proximity, while offsets, cursors, multi-field sorting, and snapshot guarantees depend on each vector database. If you design a multi-page UI without accounting for these limitations, users may encounter duplicate records, skipped records, or changing order between page loads.

## 1. topK Is a Result Count Limit, Not Pagination

A typical similarity query has three main components:

- A query vector generated from the question using an embedding model.
- A distance or similarity metric used to compare the query vector against stored vectors.
- A maximum number of results to return (`topK`), optionally accompanied by a threshold and filter conditions.

Example with Spring AI:

```java
SearchRequest request = SearchRequest.builder()
    .query("How to revoke access when an employee leaves?")
    .topK(10)
    .similarityThreshold(0.70)
    .filterExpression("category == 'identity-lifecycle'")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
```

`topK(10)` requests at most 10 most relevant results. If only 6 documents exceed the threshold or match the filter, fewer than 10 results may be returned. `similarityThreshold` can also exclude results below the cutoff; thus `topK` is an upper bound, not a guarantee of always returning the full count.

In Spring AI's abstract `SearchRequest`/`VectorStoreRetriever` API, common query parameters include query, topK, similarity threshold, and metadata filter. The general API does not define a universal pagination contract with `page`, `offset`, `pageSize`, `Sort`, or continuation tokens. A specific vector database may support such features through its own API, but that capability is not automatically available across every `VectorStore` implementation.

## 2. Why Is Vector Pagination Harder Than Standard List Pagination?

With relational lists, the application typically sorts by a stable column and fetches a slice using `LIMIT` and `OFFSET`. With vector search, order depends on the distance between the query vector and each data vector. Each question can produce an entirely different ordering.

Furthermore, many vector databases use approximate nearest neighbor (ANN) search to reduce latency. ANN finds a set of nearest candidates via an index structure, such as HNSW or IVF, and ranks the found candidates. Results are typically very useful for retrieval, yet are not guaranteed to be the exact global top-k across the entire dataset.

Factors making pagination hard to guarantee include:

- **No universal offset:** the standard Spring AI interface does not provide offsets or page tokens across all backends.
- **ANN candidate sets:** querying deeper on later pages may require more candidates; merely incrementing an offset does not guarantee finding the exact next neighbors.
- **Data mutations:** adding, updating, or deleting vectors can shift rankings between two page loads.
- **Index changes:** rebuilding an index, changing ANN search parameters, or backend maintenance can alter the candidate set.
- **Filter conditions:** metadata filters may run before or after the ANN step depending on the backend, affecting result counts and retrieval quality.
- **Tied scores:** two documents with the same distance or similarity score require a secondary key to establish deterministic ordering.

Therefore, do not assume that calling the same query repeatedly with increasing `topK` values will always yield seamless consecutive pages.

## 3. Default Ordering of Similarity Search

Vector search generally prioritizes documents closest to the query vector. However, results may be represented as a *distance* or a *similarity score*:

| Quantity | Meaning | Common Sort Direction |
|---|---|---|
| Cosine distance | Angular distance between two vectors | Ascending; smaller values are closer |
| Euclidean/L2 distance | Geometric distance between two vectors | Ascending; smaller values are closer |
| Similarity score | Similarity calculated or normalized by the backend | Usually descending; larger values are better matches |

Do not take a number from a backend and assume larger values are always better. Check the vector store documentation and configured metric. The same numeric value can mean different things across cosine similarity, cosine distance, inner product, or a normalized score.

In Spring AI, `similarityThreshold` is a condition filtering results by the similarity threshold defined by the abstraction. This threshold is neither a way to specify arbitrary sorting nor a quality standard portable unchanged across backends. Evaluate the threshold on your system's dataset and queries.

## 4. Why Can Results Change Across Queries?

Even when the user submits the exact same question, the result list can still change if any input or search environment factor changes.

### Data and Embedding Changes

- New documents are added with vectors closer to the question.
- Existing documents are updated, re-chunked, or deleted.
- The embedding model, model version, dimensions, or text preprocessing rules change.
- The query vector is generated by a different model or configuration than the one used during indexing.

When changing the embedding model, the same question string can produce a different vector. If the index still holds vectors created by the old model, search results can lose consistency or become meaningless.

### Index and ANN Parameter Changes

Backends supporting HNSW, IVF, or another ANN algorithm may expose parameters controlling candidate count, search effort, or compute budget. Changing these parameters can trade recall, latency, and result order. Rebuilding the index can also alter the search structure.

For an ANN query, top-k consists of the best results among the candidates found by the backend under the current configuration. If strictly exact results are required, inspect the backend's exact-search mode or evaluate recall against an exact query on a test dataset.

### Ties and Non-Deterministic Ordering

Two vectors may have equal distance after rounding or due to duplicate content. If the backend does not apply a secondary key, ordering among tied results can fluctuate. Multi-page interfaces should use a deterministic tie-breaker, usually a unique document ID.

## 5. Why Is Increasing topK and Slicing Not a Good Pagination Solution?

A simple approach is to call `topK(10)` first, then `topK(20)` next and drop the first 10 results to display page two. This can work for small, static sets, but has several drawbacks:

1. The backend must search and return all results from earlier pages on every call.
2. If data or the index changes, the first 10 results of the second call may differ from the first; slicing 10 items can cause duplicates or omissions.
3. Some backends cap maximum results or do not guarantee ANN returns deep neighbors accurately.
4. Increasing `topK` increases query cost, data transfer, and application processing.
5. The application must hold the entire large list just to display one small page.

Thus, increasing `topK` and slicing the list should only be a temporary workaround when the dataset is small, static throughout the search session, and the backend returns stable results. Do not use it as a general pagination contract.

## 6. Sorting by Business Fields Differs from Similarity

Users may want to find documents relevant to a question and then sort by update date, priority, source, or document title. These are two distinct goals:

- **Vector ranking:** selects documents semantically close to the question.
- **Business sorting:** orders results by business rules, such as newest first or highest priority first.

If you fetch the top 20 by similarity and then sort those 20 documents by `updatedAt`, the application can only reorder the 20 received candidates. It cannot guarantee that the 20 newest documents across the entire matching corpus appeared in the top 20 by similarity.

Common options:

| Need | Suitable Approach |
|---|---|
| Prioritize semantic relevance | Use the default similarity search ordering |
| Search only within a document group | Use metadata filters before or during the query if supported by the backend |
| Want newest among relevant documents | Fetch a sufficiently broad candidate set then sort by time; clearly state this sorts within the candidate set |
| Want combined relevance and freshness ranking | Use a reranker or a combined ranking formula evaluated on real data |
| Want all records sorted by a column | Use a database/search backend query supporting exact filtering and sorting instead of relying solely on the vector API's `topK` |

If combined ranking is needed, you can fetch more candidates than the displayed `topK`, then apply a reranker or composite score. Conceptually:

\[
S(d,q) = \alpha \cdot R(d,q) + \beta \cdot F(d) + \gamma \cdot P(d)
\]

Where `R(d,q)` is query relevance, `F(d)` is freshness score, and `P(d)` is business priority score. Scores must be normalized to compatible scales; weights must be chosen through evaluation rather than set arbitrarily and assumed optimal.

## 7. Appropriate Pagination Strategies

There is no single strategy for every scale and backend. Choose based on stability, result count, and latency requirements.

### 7.1. Limiting Results for a Single Query

If the UI only needs to show a short list of the most relevant documents, use `topK` as the result count limit. This best fits the abstract vector store API and avoids building a pagination mechanism not guaranteed by the backend.

```java
List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(8)
        .similarityThreshold(0.68)
        .build()
);
```

Set `topK` to the number of passages the application can use in context, rather than fetching hundreds of results only to discard most of them.

### 7.2. Over-Fetching and Sorting Within the Candidate Set

If you need to display a few small pages ordered by date or priority while starting from vector search, you can fetch a larger candidate set, apply business sorting within that set, and paginate in the application layer.

```java
import java.util.Comparator;
import java.util.List;

import org.springframework.ai.document.Document;

List<Document> candidates = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(100)
        .similarityThreshold(0.65)
        .build()
);

List<Document> orderedCandidates = candidates.stream()
    .sorted(Comparator
        .comparing((Document document) ->
            document.getMetadata().get("updatedAt").toString())
        .reversed()
        .thenComparing(Document::getId))
    .toList();
```

This example illustrates ordering by `updatedAt` descending and then by ID. In real applications, verify metadata data types, handle null fields, and parse timestamps into `Instant` or an appropriate temporal type instead of arbitrary string comparison.

The application can then slice a page from `orderedCandidates`. However, results are only paginated within the 100 fetched candidates, not the entire store. If deeper pages are needed, increase the candidate set or use a backend pagination mechanism.

### 7.3. Cursor/Keyset Pagination in the Backend

If the backend supports cursor or keyset queries, use a cursor containing the last sort keys from the previous page. For ascending distance and ascending ID, the cursor can consist of `(distance, id)`.

With PostgreSQL/PGvector, an illustrative SQL query for exact distance search might look like:

```sql
SELECT id, content, metadata,
       embedding <=> CAST(:query_embedding AS vector) AS distance
FROM vector_store
WHERE metadata ->> 'category' = :category
  AND (embedding <=> CAST(:query_embedding AS vector), id)
      > (CAST(:last_distance AS double precision), :last_id)
ORDER BY embedding <=> CAST(:query_embedding AS vector) ASC, id ASC
LIMIT :page_size;
```

`<=>` is the cosine distance operator in pgvector; smaller distances rank earlier. `id` is a tie-breaker so two results with the same distance still have deterministic order. The query above illustrates fetching the next page; the first page runs the same filter and `ORDER BY` without the cursor comparison condition. The cursor for the next page stores the last `distance` and `id` of the previous page together with the query vector, filter, and query version.

This SQL is an illustrative example of the keyset concept, not a drop-in statement for every Spring AI configuration. Table/column names, metadata types, vector binding, and cursor syntax must match the actual schema. With an ANN index, cursor conditions and query ordering can affect the execution plan or fail to guarantee exact pagination; check the execution plan and the documentation of PGvector/your backend. Exact search can suit cases needing exact ordering, though at higher cost on large datasets.

### 7.4. Snapshots or Search Sessions for Multi-Page UIs

If users need to browse multiple pages with stable ordering, you can create a search session:

1. Receive the question, filter, and model configuration.
2. Retrieve a budget-bounded result set.
3. Store the list of IDs along with ranks or cursors in a cache/session with a TTL.
4. Serve each page by reading sequentially from that snapshot.
5. When the session expires, require a fresh search and build a new ranking.

This strategy keeps ordering consistent within a browsing session even if the data store continues changing. In return, you must manage memory, TTL, access permissions, and the cap on stored results.

## 8. Ensuring Deterministic Order on Tied Scores

If the backend allows query customization, add a unique field as a tie-breaker. Common rule:

1. Sort by distance ascending or similarity score descending.
2. If two results have the same relevance value, sort by ID ascending.

Do not sort solely by timestamp if multiple documents share the same update time. Add a unique key to establish a total order.

In the abstract Spring AI API, there is no universal secondary sort parameter forcing every backend to apply a tie-breaker. If your application requires this guarantee, use backend-specific features or a dedicated SQL/search API query. Sorting the returned list in Java only reorders the already received results and does not fix the global order the backend used when selecting `topK`.

## 9. Preserving Query Conditions Across Pages

A cursor is meaningful only when subsequent pages use the same search context. Bind the cursor to:

- The question text or a hash of the query vector.
- Provider, embedding model, and embedding configuration version.
- Metadata filter and access permission scope.
- Distance metric, similarity threshold, and candidate count.
- Index version or data snapshot if supported by the backend.
- Sort keys and last values from the previous page.

Never let clients arbitrarily modify the cursor to bypass tenant filters or access permissions. You can sign the cursor token with HMAC or store the cursor server-side and return only an unguessable reference token. Every subsequent page request must still authenticate the user and re-apply the appropriate permission scope.

If the user changes the question, filter, embedding model, or sort, start a new search session. Reusing an old cursor with new conditions can cause duplicate, missing, or misordered results.

## 10. Testing Stability and Pagination Quality

To evaluate, build a test suite with fixed questions and controlled data. Run multiple times with the same query, filter, model, and index, then compare:

- Result IDs and order at each position.
- Number of returned results when a threshold is applied.
- Count of duplicate IDs across pages.
- Count of omitted IDs when combining all pages compared to a reference result set.
- Recall@k, MRR, or nDCG of relevant results.
- Latency, number of candidates processed by the backend, and query cost.

Also test these scenarios:

- Two or more documents with identical content or equal similarity scores.
- Adding or deleting a vector between two page loads.
- Updating metadata so a document enters or leaves the filter.
- Rebuilding the ANN index or changing search parameters.
- Queries with no results exceeding the threshold.
- A final page with fewer results than the page size.

If the application does not need deep pagination, cap the result count and measure `topK` quality. If true pagination is needed, test on a production-like backend and clearly establish which guarantees come from the API and which are built by the application.

## 11. Common Misconceptions

**"topK is page size."** `topK` caps the maximum results for a single query. It does not provide offsets, cursors, or snapshots for the next page.

**"Calling a larger topK and dropping earlier items is stable pagination."** This repeats work, hits backend limits, and can shift whenever data or the ANN index changes.

**"Higher similarity score is always better."** A backend may return a distance, where smaller values are closer. Always determine the metric and result semantics clearly.

**"Sorting by date after similarity search yields the newest results in the entire store."** Application-side sorting applies only to the retrieved candidate set. Global sorting requires the backend to execute the appropriate combination of filtering, ranking, and sorting.

**"VectorStoreRetriever guarantees stable ordering by itself."** The interface provides retrieval operations; stability depends on the backend, index, data, and tie-breakers.

**"ANN topK is always the exact global topK."** ANN trades some accuracy for speed. Measure recall or use exact search if business requirements demand exact rankings.

## 12. Design Selection Workflow

1. Determine whether the UI only needs a top-k list or genuinely requires multiple pages.
2. If only a small set of relevant documents is needed, use `SearchRequest.topK` and threshold.
3. If business sorting is needed, decide whether sorting applies only within the candidate set or across all data.
4. If deep pagination is needed, check cursor/offset APIs and backend semantics; do not assume the Spring AI abstraction provides them out of the box.
5. Design a unique tie-breaker, a cursor bound to query/filter/model, and a snapshot or TTL policy.
6. Test mutating data, tied scores, ANN recall, duplicates/omissions, and cost.
7. Clearly document result boundaries in the application API so clients know whether they are receiving top-k, a candidate page, or a snapshot page.

Vector search is optimized for finding semantically relevant content. Pagination, business sorting, and stability guarantees are additional requirements that must be designed around backend capabilities. By separating these three layers clearly, a Spring AI application can deliver a consistent search experience without promising guarantees that the vector store API does not provide.

## References

- [Spring AI – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – SearchRequest API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [pgvector – Querying and approximate indexes](https://github.com/pgvector/pgvector)
