# Exhaustive vector search mechanism and the role of the exact baseline

When a Spring AI application searches a vector store, the system can either compute distances against every eligible vector or use an approximate index to quickly select a candidate set. The first approach is commonly called exact nearest-neighbor search; the second is approximate nearest-neighbor search (ANN).

Exact search plays a crucial role because it provides a baseline for evaluating the quality of HNSW, IVFFlat, or other ANN indexes. When you know the exact top K for the same embedding, metric, and filter, the development team can measure how many true results ANN recovers, and at what trade-off in latency and resources. An exact baseline also helps separate embedding/corpus errors from search index errors.

## 1. What is exhaustive vector search?

Exhaustive search computes the distance from the query vector to every vector in the eligible dataset, then sorts by the metric and selects the K nearest results.

Suppose:

- \(D\) is the set of documents with stored vectors.
- \(F(d)\) is the filter condition; if there is no filter, every document is eligible.
- \(q\) is the query vector.
- \(dist(q,d)\) is the distance between the query vector and the document vector.
- \(K\) is the number of results to retrieve.

The exact result set is:

\[
R_{exact} = TopK_{d \in D,\ F(d)=true}\big(dist(q,d)\big)
\]

With distance, smaller values usually indicate closer proximity. With inner product, the score representation may be negative inner product so that sorting remains ascending. What matters is using the same metric and the same sort convention when comparing two methods.

Exhaustive search skips no vector in the eligible set. Therefore, for a fixed dataset, vectors, and metric, it produces the exact nearest neighbors according to the mathematical definition of that metric.

### 1.1. Exact search does not guarantee semantically right answers

Exact only describes how neighbors are found in vector space. It does not guarantee that:

- The embedding model properly represented the document's meaning.
- Chunking preserved enough context.
- Documents in the corpus are still valid or accurate.
- The chosen metric suits the model.
- The metadata filter accurately reflects permissions and data scope.
- Top K contains sufficient evidence to answer the question.

If the embedding model places an irrelevant document in the closest position, exact search still returns it faithfully according to the vector and metric. Thus, the exact baseline isolates search quality within vector space; evaluating semantic relevance still requires labeled query sets and content inspection.

## 2. How do exact search and ANN differ?

| Criterion | Exact / exhaustive search | Approximate nearest-neighbor search |
|---|---|---|
| Vectors examined | All eligible vectors | A subset of vector space explored by the index |
| Results | Exact top K per metric and filter set | Approximate top K; may miss true neighbors |
| Recall vs. ground truth | 100% under the same definition, barring data/tie issues | Usually less than or equal to 100% |
| Latency on large corpora | Typically grows with vector count | Usually lower when the index is properly configured |
| Resources | Computes distances across many vectors; can leverage parallel scans | Consumes memory and index build/maintenance overhead |
| Role | Baseline, small corpora, highly selective filtered queries | Large-scale retrieval balancing speed and recall |

ANN trades off some recall to reduce the number of vectors examined. This is a performance choice, not a change to the embedding model. For the same query vector and the same metric, exact search shows the reference results that ANN should strive to reproduce.

~~~mermaid
flowchart TD
    A[Query embedding] --> B{Search strategy}
    B -->|Exact| C[Scan all eligible vectors]
    C --> D[Compute distance for each vector]
    D --> E[Select exact top K]
    B -->|ANN| F[Traverse index structure]
    F --> G[Explore candidate set]
    G --> H[Evaluate candidates and select top K]
    E --> I[Ground truth]
    H --> J[ANN results]
    I --> K[Compare Recall@K / latency]
    J --> K
~~~

## 3. Why is an exact baseline needed?

A vector search system typically has many parameters: embedding model, dimension, metric, chunk size, filter, HNSW search breadth, or IVFFlat probes. Just eyeballing a few results makes it very difficult to tell whether an index change lost important neighbors.

An exact baseline solves this by generating ground truth for the same queries and the same eligible document set.

### 3.1. Measuring ANN recall

Let:

- \(G_K\) be the set of K exact results.
- \(A_K\) be the set of ANN results.

If there are at least K eligible documents, Recall@K can be computed as:

\[
Recall@K = \frac{|A_K \cap G_K|}{|G_K|}
\]

If fewer than K documents are eligible, the denominator is the actual count of exact results, namely \(\min(K, |D_F|)\). When comparing, use the exact same query, corpus snapshot, filter, vectors, and metric.

Example:

| Exact top 5 | ANN top 5 | Overlapping results | Recall@5 |
|---|---|---:|---:|
| A, B, C, D, E | A, B, C, D, E | 5 | 100% |
| A, B, C, D, E | A, B, C, X, Y | 3 | 60% |
| A, B, C, D, E | B, D, X, Y, Z | 2 | 40% |

Recall@K measures how well ANN recovers items from the exact top K. It does not directly measure whether the content answers the question correctly. You also need to evaluate relevance, precision, MRR, nDCG, or RAG answer quality.

### 3.2. Distinguishing embedding errors from index errors

If exact search returns irrelevant results, the cause may lie in:

- The query embedding failing to represent intent well.
- Document embeddings degraded by chunking or text extraction.
- Mismatched embedding models/versions between queries and documents.
- Unsuitable metric or normalization.
- Missing documents in the corpus or incorrect metadata filters.

If exact search returns good results but ANN misses many items from the exact top K, examine the index and ANN parameters such as HNSW ef_search or IVFFlat probes. This separation avoids tweaking chunking or models to fix what is actually an index problem.

### 3.3. Setting evidence-based performance targets

A baseline enables comparing configurations under identical conditions:

- Does Recall@K meet business thresholds?
- How much do p50, p95, and p99 latencies drop compared to exact?
- How much memory and storage does the index consume?
- How long do index creation and updates take?
- When filtering, do results frequently come back with fewer than K items?
- As concurrency rises, how do throughput and latency behave?

A much faster index whose recall drops too low may be unsuitable for the business. Conversely, exact search can be a sensible choice for small corpora or very small post-filter datasets.

## 4. Exact nearest-neighbor search in pgvector

pgvector performs exact nearest-neighbor search by default when a query does not use an ANN index. Once an HNSW or IVFFlat index is created and the planner uses it, the query switches to ANN and may return different results from exact search.

### 4.1. Common distance operators

| Operator | Meaning | Sort order |
|---|---|---|
| <-> | L2 / Euclidean distance | Ascending |
| <=> | Cosine distance | Ascending |
| <#> | Negative inner product | Ascending so larger inner products rank first |
| <+> | L1 / taxicab distance | Ascending |

The operator must match the metric used when evaluating embeddings. Do not compare exact L2 against ANN cosine and conclude ANN lost recall; the two measures can produce different neighbor orderings.

### 4.2. Exact query with SQL

Example vector table:

~~~sql
CREATE TABLE knowledge_vectors (
    id bigint PRIMARY KEY,
    content text NOT NULL,
    tenant_id text NOT NULL,
    embedding vector(3) NOT NULL
);
~~~

Querying the 5 nearest neighbors by cosine distance:

~~~sql
SELECT
    id,
    content,
    embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM knowledge_vectors
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
~~~

If no ANN index is used for the distance expression, PostgreSQL computes distances across all rows matching the WHERE condition and selects the closest results. A B-tree index on tenant_id can still help locate the eligible rows; exact here means every vector in that row set is evaluated, without necessarily scanning every tenant in the table.

The vector literal in the example has only three dimensions for readability. In a real application, the vector must match the exact dimension of your `EmbeddingModel`.

### 4.3. Exact search does not always mean scanning the whole table

If a query has filters like tenant_id, status, or category, PostgreSQL can use a metadata index to fetch matching rows first, then compute distances across all rows in that subset. This is still exact search within the eligible set.

Example metadata index:

~~~sql
CREATE INDEX IF NOT EXISTS knowledge_vectors_tenant_idx
ON knowledge_vectors (tenant_id);
~~~

A B-tree index on tenant_id is not an ANN index. It helps PostgreSQL quickly locate rows matching the filter, while distance calculations are still performed for every qualifying vector.

### 4.4. Checking the query plan to confirm

Use EXPLAIN ANALYZE and BUFFERS:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM knowledge_vectors
ORDER BY embedding <=> '[0.12,0.34,0.56]'::vector
LIMIT 5;
~~~

For an exact scan, the plan typically shows a Seq Scan or a metadata index scan, followed by a sort/top-N step to pick results. When an ANN index is used, the plan shows an Index Scan on the HNSW or IVFFlat index.

The query plan depends on table size, statistics, filters, and planner settings. Do not infer behavior solely from the SQL text; inspect the plan on a representative database and dataset.

## 5. Creating an exact baseline when the table already has an ANN index

If the benchmark table already has an HNSW or IVFFlat index, the planner may choose the ANN index. To obtain a reliable baseline, you must actively control the query plan.

Common approaches:

1. Create a benchmark copy without ANN indexes, keeping identical vectors and metadata.
2. Run a benchmark transaction with index scans disabled locally, then verify via EXPLAIN.
3. Run exact SQL on the filtered dataset using an exact scan plan.

Example forcing the benchmark to avoid index scans within a transaction:

~~~sql
BEGIN;

SET LOCAL enable_indexscan = off;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM knowledge_vectors
ORDER BY embedding <=> '[0.12,0.34,0.56]'::vector
LIMIT 5;

COMMIT;
~~~

This is a benchmarking technique, not a setting to apply globally in production. Disabling index scans can also affect metadata indexes and other queries in the transaction; inspect the plan to verify the access path still meets your benchmark requirements.

The easiest approach to control is a benchmark table or database loaded with the same data snapshot but without HNSW/IVFFlat indexes. Never drop production ANN indexes just to run a baseline.

## 6. Complexity and cost of exhaustive search

Suppose:

- \(N\) is the number of eligible vectors.
- \(d\) is the vector dimensionality.
- \(K\) is the number of results to fetch.

Exact search must compute distances for N vectors. Distance computation cost grows roughly linearly with \(N \times d\). Afterward, the system selects top K, using a top-N algorithm or sort depending on the execution plan.

Intuitive model:

\[
T_{exact} \approx T_{scan}(N,d) + T_{select}(N,K)
\]

Thus, as N or d grows, computation and data-reading time generally increase. Caching, parallel workers, filter indexes, row width, storage, and concurrent load also significantly affect real-world timing.

### 6.1. When exact search is suitable

- Small or medium corpora where latency stays within budget.
- Small post-filter datasets, such as a single tenant or a specific document group.
- Generating ground truth to benchmark ANN.
- Validating a change in model, metric, or index.
- Queries with very strict recall requirements and acceptable exact cost.
- Offline tasks, evaluations, or reconciliations that do not need immediate interactive responses.

### 6.2. When to consider ANN

- Large corpora where exact scans exceed the latency budget.
- High query concurrency where distance calculations become a bottleneck.
- HNSW/IVFFlat meets measured recall targets.
- Sufficient memory/storage and index build/update processes are in place.
- An exact baseline and representative query set exist to track quality.

Do not choose ANN solely because a corpus has many vectors. Measure exact search on your actual dataset and workload; a highly selective filter can make exact search faster than expected.

## 7. Role of metric and normalization in the baseline

An exact baseline is only meaningful when its metric matches the metric of the system under evaluation.

### 7.1. Cosine distance

Cosine distance is commonly expressed as:

\[
d_{cos}(a,b)=1-\frac{a\cdot b}{\|a\|\|b\|}
\]

This metric compares vector direction and is largely independent of vector magnitude. In pgvector, the <=> operator returns cosine distance; cosine similarity can be computed as 1 minus cosine distance.

### 7.2. L2 distance

Euclidean distance:

\[
d_{L2}(a,b)=\sqrt{\sum_{i=1}^{d}(a_i-b_i)^2}
\]

This metric computes the direct geometric distance between two points in vector space.

### 7.3. Inner product

Inner product:

\[
a\cdot b=\sum_{i=1}^{d}a_i b_i
\]

pgvector uses <#> to return the negative inner product so it supports ascending ORDER BY. If vectors are normalized to unit length 1, inner product and cosine similarity are directly related; if unnormalized, vector magnitude also affects ranking.

### 7.4. Parameters to hold constant

- Same embedding model and model version.
- Same vector dimensionality.
- Same preprocessing and normalization.
- Same distance metric.
- Same dataset and metadata state.
- Same filter conditions.
- Same handling of null vectors or excluded documents.

If you change any of these factors, the previous ground truth is no longer an equivalent baseline.

## 8. Exact baseline in Spring AI

Spring AI provides the `VectorStore` abstraction so applications can search without writing SQL per backend. With `PgVectorStore`, the application builds a `SearchRequest` and calls `similaritySearch`.

~~~java
import java.util.List;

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

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(10)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

This code illustrates the search flow through the abstraction. It does not guarantee exact search on its own: the execution plan depends on PostgreSQL, pgvector indexes, filters, and the planner. To establish an exact baseline using `PgVectorStore`, use a benchmark table without ANN indexes or inspect the plan of the SQL emitted by the adapter.

### 8.1. Using the same query embedding for exact and ANN

When comparing two methods, the query embedding must be identical. If two search calls generate embeddings from different models/versions or settings, the recall comparison no longer isolates index impact.

A benchmark harness can:

1. Generate the query embedding once using the chosen `EmbeddingModel`.
2. Record the model/version, dimension, and metric.
3. Reuse that same vector for both exact SQL and ANN SQL.
4. Use the same filter and corpus snapshot.
5. Save result IDs and distances to compute Recall@K.

If the `VectorStore` API only accepts query text, you can build the exact baseline using JDBC/SQL in a dedicated benchmark suite. There is no need to alter production APIs just for measurement.

### 8.2. Example JDBC exact query

The following snippet accepts a precomputed query vector, converts it into a pgvector literal, and runs exact SQL. The benchmark table in this example has no ANN index; if an ANN index exists, check EXPLAIN to confirm the query uses an exact plan.

~~~java
import java.util.StringJoiner;

import org.springframework.jdbc.core.JdbcTemplate;

public class ExactVectorBaseline {

    private final JdbcTemplate jdbcTemplate;

    public ExactVectorBaseline(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public String toVectorLiteral(float[] vector) {
        if (vector == null || vector.length == 0) {
            throw new IllegalArgumentException("Query vector is required");
        }

        StringJoiner values = new StringJoiner(",", "[", "]");
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Vector values must be finite");
            }
            values.add(Float.toString(value));
        }
        return values.toString();
    }

    public java.util.List<Long> searchExact(float[] queryVector, int topK) {
        if (topK < 1 || topK > 100) {
            throw new IllegalArgumentException("topK is outside the allowed range");
        }

        String vector = toVectorLiteral(queryVector);
        String sql = """
                SELECT id
                FROM knowledge_vectors
                ORDER BY embedding <=> CAST(? AS vector)
                LIMIT ?
                """;

        return jdbcTemplate.query(
                sql,
                (rs, rowNum) -> rs.getLong("id"),
                vector,
                topK
        );
    }
}
~~~

This example returns only IDs to simplify ground-truth generation. Ensure the input vector dimensionality matches the embedding column. In a real system, filters must be passed into SQL via parameter binding and tenant/ACL scopes must be enforced before results leave the database. Never concatenate query text or dynamic filters directly into SQL.

## 9. Benchmarking exact vs. ANN fairly

A benchmark is only valid when exact and ANN run under identical conditions.

### 9.1. Preparing a corpus snapshot

Create a stable snapshot with:

- The same set of documents/chunks.
- The same embedding vectors and model version.
- The same metadata and validity status.
- The same filters.
- The same dimension and distance metric.

Do not ingest or delete documents between measurement runs. If data changes, regenerate ground truth or explicitly record the snapshot/version being evaluated.

### 9.2. Preparing a labeled query set

The query set should represent how users actually search:

- Broad questions and detailed questions.
- Queries containing product names, error codes, or identifiers.
- Vietnamese queries with synonyms and different phrasing.
- Queries with tenant, document type, or status filters.
- Queries with no matching results.
- Queries with many semantically close documents.

For each query, store the query vector, filter, K, and exact results. When evaluating business relevance, add independent labels indicating which documents are truly relevant.

### 9.3. Measuring timing properly

- Warm up connection pools and caches before taking main measurements.
- Run multiple iterations and record p50, p95, and p99 instead of single runs.
- Separate query embedding latency from vector search latency.
- Measure both single-query latency and throughput under concurrency.
- Record hardware specs, PostgreSQL, pgvector, index, and memory settings.
- Use EXPLAIN (ANALYZE, BUFFERS) to understand the query plan.
- Measure both index size and build/rebuild duration.

If the goal is comparing indexes, measure retrieval latency separately after the query embedding is ready. When measuring end-to-end, state clearly that embedding provider latency is included.

### 9.4. Sample results table

| Method | Recall@10 | p50 | p95 | Index size | Notes |
|---|---:|---:|---:|---:|---|
| Exact scan | 100% | Measure | Measure | No ANN index | Ground truth |
| HNSW config A | Measure | Measure | Measure | Measure | Low search breadth config |
| HNSW config B | Measure | Measure | Measure | Measure | Increased search breadth |
| IVFFlat config A | Measure | Measure | Measure | Measure | Low probe count |
| IVFFlat config B | Measure | Measure | Measure | Measure | Increased probe count |

Never present placeholder figures as real results. Run benchmarks on your project's actual workload and infrastructure.

## 10. Impact of filters on exact and ANN

When a WHERE clause is present, exact search computes distances across all rows matching the filter. A B-tree index on metadata helps PostgreSQL quickly locate qualifying rows before computing vector distances.

~~~sql
CREATE INDEX IF NOT EXISTS knowledge_vectors_tenant_idx
ON knowledge_vectors (tenant_id);

SELECT id
FROM knowledge_vectors
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12,0.34,0.56]'::vector
LIMIT 10;
~~~

With an ANN index, pgvector may apply filters after scanning part of the index. If the fraction of rows matching the filter is low, fewer than K results may be returned. pgvector supports iterative index scans to continue exploring the index when needed, though results remain ANN and bounded by scan limits.

For example, with HNSW:

~~~sql
SET hnsw.iterative_scan = strict_order;
~~~

This setting enables iterative scanning in strict distance order. It can examine more candidates and improve recall/fill rate at extra cost. It does not turn HNSW into an exhaustive exact search.

For a fair comparison, the exact baseline must use the same filter and qualifying row set as ANN. Do not take exact top 10 over the whole corpus and compare it against ANN top 10 for a single tenant.

## 11. Interpreting results when ANN differs from exact

When ANN misses some IDs from the exact top K, check in this order:

1. **Query vector:** Did both measurements use the exact same query vector?
2. **Corpus snapshot:** Are the vectors and metadata identical?
3. **Metric:** Do exact and ANN use the same operator and operator class?
4. **Filter:** Do both queries have the same conditions and metadata types?
5. **Candidate budget:** Are HNSW ef_search or IVFFlat probes large enough?
6. **Filter scan:** Is an iterative scan or a partitioned/partial index needed?
7. **Query plan:** Did the planner actually use the index the benchmark intended?
8. **Ties:** Are there multiple vectors with identical distances at the K boundary?

If there is a tie at position K, multiple result sets may all be equally valid by distance. When evaluating, define a tie-breaking rule or compare distances within tolerance instead of treating every ID difference as an ANN error.

## 12. Common mistakes when building a baseline

| Mistake | Consequence | How to fix |
|---|---|---|
| Using different embedding models across runs | Recall no longer isolates index impact | Reuse the exact same query and document vectors |
| Comparing different metrics | Neighbor ordering changes | Use the same operator, metric, and operator class |
| Forgetting filters | Ground truth comes from a different subset | Apply identical filters in exact and ANN |
| Assuming HNSW presence guarantees HNSW usage | Benchmark might actually be an exact scan | Verify with EXPLAIN ANALYZE |
| Assuming no index hint in SQL means exact | Planner and settings can alter the plan | Inspect the actual plan and index configuration |
| Measuring a single query | Results easily skewed by cache and load | Use a query set, warm-up, and multiple runs |
| Mixing embedding latency with search latency | Unclear whether bottleneck is provider or DB | Measure each phase separately plus end-to-end |
| Comparing on a mutating corpus | Unstable ground truth | Use a fixed snapshot or version |
| Treating recall as semantic relevance | ANN may match exact well while exact is still off-topic | Add relevance labels and evaluate final answers |
| Treating iterative scan as exact | Misjudges guarantee level | Note that it remains ANN within scan limits |
| Dropping production indexes to benchmark | Impacts live queries and causes disruption | Use a benchmark copy or controlled plan in a transaction |

## 13. Procedure for establishing an exact baseline

1. **Lock the embedding model:** record provider, model/version, dimension, and normalization.
2. **Lock the metric:** choose cosine, L2, or inner product matching the embedding setup.
3. **Lock the corpus:** create a snapshot containing vectors, metadata, and document statuses.
4. **Lock the query set:** collect representative queries and specify filters/K per query.
5. **Build the exact path:** use a table without ANN indexes or SQL verified as exact via query plan.
6. **Generate ground truth:** save top K IDs and distances for each query.
7. **Build the ANN index:** test HNSW or IVFFlat on the same corpus snapshot.
8. **Re-run the query set:** use the exact same query vectors, metric, filters, and K.
9. **Compute quality metrics:** Recall@K, precision, rank overlap, and relevance metrics.
10. **Measure performance:** latency percentiles, throughput, buffers, index size, and build time.
11. **Tune the index:** adjust search breadth/probes or change index strategy based on data.
12. **Store the baseline:** version query sets, ground truth, configs, and results for future comparisons.

## 14. Checklist before using exact search as a baseline

- [ ] Query and document vectors come from the same model/version and dimension.
- [ ] Metric and normalization match the target system configuration.
- [ ] Corpus snapshot remains fixed throughout the entire benchmark.
- [ ] Filters and access controls match between exact and ANN.
- [ ] Exact query genuinely evaluates all eligible vectors.
- [ ] EXPLAIN (ANALYZE, BUFFERS) confirmed the query plan.
- [ ] Exact results, IDs, and distances are saved as ground truth.
- [ ] Tie-breaking rules at position K are defined.
- [ ] ANN runs against the same query vectors, filters, and K.
- [ ] Recall@K and relevance metrics are clearly separated.
- [ ] p50/p95/p99 latencies and throughput are measured across multiple runs.
- [ ] Index size, build time, and operational overhead are recorded.
- [ ] Benchmarking does not modify or drop production indexes.

## 15. Key takeaways

- Exact search computes distances against all vectors in the eligible set and selects top K.
- pgvector performs exact nearest-neighbor search by default; HNSW and IVFFlat provide ANN when used by the planner.
- An exact baseline produces ground truth to measure ANN Recall@K and separate index issues from embedding/corpus issues.
- Exact search is only exact with respect to vectors and metrics; it does not prove documents are business-relevant.
- Keep model, dimension, normalization, metric, corpus snapshot, filters, and query vectors constant when benchmarking.
- EXPLAIN (ANALYZE, BUFFERS) confirms whether PostgreSQL is using an exact scan or an ANN index.
- With filters, exact search evaluates every qualifying row; ANN may return too few results due to candidate scanning and require iterative scans or tailored indexing.
- Measure recall alongside latency, throughput, index size, and relevance to pick the right balance.

Exact search is the baseline for understanding vector retrieval quality. With stable ground truth, development teams can quantify how much recall is traded for speed, choose appropriate HNSW/IVFFlat settings, and detect quality shifts after model, data, or index updates.

## References

- pgvector README – Querying, Indexing, Exact Search, and Approximate Search: https://github.com/pgvector/pgvector
- Spring AI Reference – PGvector VectorStore: https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html
- PostgreSQL – EXPLAIN: https://www.postgresql.org/docs/current/sql-explain.html
- PostgreSQL – Query Planning Configuration: https://www.postgresql.org/docs/current/runtime-config-query.html
