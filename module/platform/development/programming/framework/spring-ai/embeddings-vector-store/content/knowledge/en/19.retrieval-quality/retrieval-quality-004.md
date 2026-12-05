# Comparing ANN Results with Exact Search on the Same Dataset

Exact vector search (exact nearest-neighbor search) examines every vector within the query scope to find the nearest neighbors according to the chosen metric. Approximate search (approximate nearest-neighbor search, ANN) uses index structures such as HNSW or IVFFlat to reduce the number of candidates examined, at the trade-off of potentially missing some results from the exact top K.

To know whether ANN improves speed with an acceptable quality drop, you must compare it against an exact baseline on **the same dataset**. The comparison must hold vectors, model, metric, filters, queries, and K constant, changing only the search algorithm. If you simultaneously change the model, chunking, filters, or data, you cannot conclude that any difference came from the ANN algorithm.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, **EmbeddingModel** generates vectors for documents and queries, while **VectorStore** provides a unified retrieval API. Exact search and ANN are typically configured at the specific backend or adapter level. Therefore, an evaluation must record the actual index configuration, how the baseline was produced, and a query-plan verification plan to ensure both branches actually execute the intended algorithm.

## 1. Where do exact search and ANN differ?

### 1.1. Exact nearest-neighbor search

For each query, exact search computes the distance between the query vector and every vector in the filtered dataset, then sorts by the metric and returns the first K results.

If the candidate set has N vectors of D dimensions each, distance computation cost typically scales with N × D, excluding the cost of reading data, filtering, sorting, and returning results. When N is large, scanning everything can be expensive in CPU and I/O. In exchange, exact search provides the true top K for the metric, data snapshot, and query conditions.

Exact search serves as the baseline answering the question: *if no candidates were dropped by an ANN algorithm, which Document IDs would appear in the top K under this metric?*

### 1.2. Approximate nearest-neighbor search

ANN uses specialized indexes to focus search in regions likely to contain vectors close to the query. Common algorithms include:

- **HNSW:** traverses a multi-layer graph to find nearest neighbors.
- **IVFFlat:** clusters vectors into inverted lists and probes only a subset of lists according to the probe count.
- **Vector compression variants:** reduce memory using lower-precision representations, potentially requiring reranking with original vectors.

ANN usually lowers query time at large data scales. However, it may fail to return the full exact top K. Parameters such as `ef_search`, `ef_runtime`, `probes`, or the number of probed lists control the trade-off among recall, latency, and resource usage.

### 1.3. Do not equate recall with semantic relevance

There are two separate questions:

1. Does ANN recover the vectors that exact search identifies as closest?
2. Are those closest `Document`s actually relevant and able to answer the user's question?

**Recall@K against exact** answers the first question. It measures ANN fidelity against the algorithmic baseline. It does not prove that the exact top K is the most business-relevant document set. If the embedding model or chunking is poor, both exact and ANN may return unhelpful documents.

To evaluate end-to-end retrieval quality, add relevance labels produced by humans or an evaluation process, then compute Precision@K, Recall@K, MRR, or nDCG against those labels.

## 2. Building an exact baseline

The baseline must find the top K under the exact metric across all vectors within the query scope. It can be implemented using:

- Backend exact scan, such as FLAT in Redis.
- Sequential-scan SQL queries in PostgreSQL with pgvector.
- A standalone evaluator that reads the same vector snapshot and computes distances directly.
- A separately maintained exact index cross-checked against the ANN index.

If a managed vector store does not offer an exact mode, export the same vector snapshot to an offline evaluator. What matters is that the evaluator uses the exact same vectors, metric, filters, and ID set as the ANN branch.

### 2.1. Freezing the data snapshot

Before running a benchmark, lock a reproducible snapshot:

- List of Document IDs and corresponding sources/versions.
- Vectors generated for each Document.
- Metadata and record statuses.
- Embedding model, version, and vector generation options.
- Chunker version and preprocessing configuration.
- Metric and vector data type.

During measurement, prevent ingestion, updates, or deletions from causing the two branches to see different datasets. Use a read-only data replica or a fixed generation. If data changes between runs, regenerate both the baseline and ANN branch from the same snapshot.

### 2.2. Freezing query vectors

Embed each question once with the same `EmbeddingModel`, and reuse that exact vector for both exact and ANN. Never invoke two different models or model versions across the two branches.

For a given query, keep constant:

- Normalized question text.
- Query embedding and dimensionality.
- Metric and vector normalization rules.
- `topK`.
- Metadata filters and tenant scope.
- Exclusion rules for records, status, or version.

If you change the model or preprocessing, that is a separate experiment. Never mix results from two experiments in the same Recall@K computation.

### 2.3. Fixing metric and ordering

Exact and ANN must use the same metric, such as cosine distance or L2 distance. For distance-based metrics, smaller values typically indicate closer vectors. For inner product, apply the backend's exact sign convention.

If multiple vectors tie at distance boundary K, their relative ordering may be unstable. Record a tie-break rule (such as Document ID) in the evaluator and note that ANN may return a different tied vector. For strict benchmarks, consider tied sets at cutoff K or define a consistent tie-handling rule.

## 3. ANN Recall@K against exact search

Let:

- E_K(q): the set of Document IDs in the exact top K for query q.
- A_K(q): the set of Document IDs in the ANN top K for the same query.

Recall@K against exact:

\[
\operatorname{Recall@K}(q)=
\frac{|A_K(q)\cap E_K(q)|}{|E_K(q)|}
\]

If exact returns a full K results, the denominator equals K. If exact returns fewer than K due to a narrow filter scope or sparse data, use the actual size of E_K(q). If the exact set is empty, do not compute Recall@K for that query; log it separately as a no-candidate case.

For example, exact returns:

~~~text
E_K = [doc-01, doc-02, doc-03, doc-04, doc-05]
~~~

ANN returns:

~~~text
A_K = [doc-01, doc-03, doc-04, doc-08, doc-09]
~~~

Three IDs overlap, so:

\[
\operatorname{Recall@5}=\frac{3}{5}=0.6
\]

ANN recovered 60% of the exact top 5 results. The remaining two results may be nearby neighbors that fall outside the exact top 5.

### 3.1. Average Recall@K across a query set

Across Q queries with exact results:

\[
\operatorname{MeanRecall@K}=
\frac{1}{Q}\sum_{q=1}^{Q}\operatorname{Recall@K}(q)
\]

Report per-query distributions rather than just a single mean. Individual queries can suffer very low recall even when the dataset-wide mean remains high.

### 3.2. Overlap and precision against exact

You can also compute:

\[
\operatorname{Overlap@K}=
\frac{|A_K\cap E_K|}{K}
\]

When both branches return exactly K unique items, Overlap@K and Recall@K share the same denominator. If ANN returns fewer than K, report the actual returned count and use the recall formula with the exact result count as the denominator.

Do not label this Precision@K without specifying whether precision is measured against exact IDs or relevance labels. Call it *overlap with exact* to avoid confusion with Precision@K from relevance judgments.

## 4. Running exact and ANN on the same dataset with pgvector

pgvector performs exact nearest-neighbor search by default when no ANN index is used. Creating an HNSW or IVFFlat index switches eligible queries to approximate search and can change the result set.

Example benchmark table using cosine distance:

~~~sql
CREATE TABLE retrieval_benchmark (
    id          text PRIMARY KEY,
    tenant_id   text NOT NULL,
    content     text NOT NULL,
    embedding   vector(1536) NOT NULL
);

CREATE INDEX retrieval_benchmark_hnsw_cosine
ON retrieval_benchmark
USING hnsw (embedding vector_cosine_ops);
~~~

`vector(1536)` is only an example. The dimension must match the actual `EmbeddingModel`. Both exact and ANN read from the same table and the same vector snapshot.

### 4.1. Exact baseline via sequential scan

When the table has an HNSW index, you can disable index scans inside the benchmark transaction to force PostgreSQL not to use the ANN index for that query:

~~~sql
BEGIN;

SET LOCAL enable_indexscan = off;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id,
       embedding <=> CAST(:query_vector AS vector) AS distance
FROM retrieval_benchmark
WHERE tenant_id = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;

COMMIT;
~~~

Inspect the query plan to confirm the exact path actually executed. The plan may use a sequential scan or a metadata index to narrow rows matching the filter before sorting; what you must verify is that it does not use HNSW/IVFFlat for approximation and evaluates every eligible row in the query scope. If the plan still uses the ANN index or scans an incomplete candidate set, the output is not a reliable exact baseline.

Another option is to maintain a benchmark table/snapshot with no ANN index created. This avoids relying on planner settings, though you must ensure the table holds the exact same vectors and metadata as the ANN branch.

### 4.2. ANN query with HNSW

On the same table and the same query vector:

~~~sql
BEGIN;

SET LOCAL hnsw.ef_search = 100;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id,
       embedding <=> CAST(:query_vector AS vector) AS distance
FROM retrieval_benchmark
WHERE tenant_id = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;

COMMIT;
~~~

To ensure the ANN branch uses HNSW, verify that the plan shows an Index Scan using `retrieval_benchmark_hnsw_cosine`. `hnsw.ef_search = 100` is only a test setting; measure multiple values tailored to your workload and recall requirements.

### 4.3. Comparing with metadata filters

The `tenant_id` predicate must be identical in both branches. With an ANN index, pgvector may apply filters after scanning part of the index, so fewer than `topK` results can be returned. Starting with pgvector 0.8.0, iterative index scans can continue scanning when filters discard many candidates:

~~~sql
BEGIN;

SET LOCAL hnsw.ef_search = 100;
SET LOCAL hnsw.iterative_scan = strict_order;

SELECT id,
       embedding <=> CAST(:query_vector AS vector) AS distance
FROM retrieval_benchmark
WHERE tenant_id = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;

COMMIT;
~~~

Measure filter groups with different selectivities separately. Dropping the filter in one branch or post-filtering in application code on the other makes the comparison unfair and risks violating tenant data boundaries.

## 5. Comparing exact and ANN with Redis

Redis supports two key algorithms enabling direct comparison:

- **FLAT:** brute-force exact search.
- **HNSW:** multi-layer graph-based ANN search.

You can build two separate indexes over two copies containing identical vectors, IDs, and metadata:

~~~text
Dataset snapshot S
    ├── Redis index FLAT  -> exact top K
    └── Redis index HNSW  -> approximate top K
~~~

Both indexes must share the same:

- Record count and set of Document IDs.
- Vectors and dimensions.
- Distance metric.
- Metadata filters and query scope.
- Query vectors, `topK`, and tie-breaking rules.

Change only the FLAT/HNSW algorithm and HNSW parameters between the two branches. Never ingest new data into one index while the other still runs on an old snapshot.

FLAT can become slower as data grows because it compares the query against every vector. HNSW is typically faster but may omit part of the exact top K. Compare returned IDs to compute Recall@K while also measuring latency and memory.

## 6. When the vector store does not provide an exact mode

Some managed services only offer ANN or hide the underlying search algorithm. In that case, do not assume a Spring AI parameter can enable exact search.

You can build an independent exact evaluator:

1. Export a snapshot containing Document IDs, vectors, and metadata from the same generation.
2. Persist query vectors generated by the same `EmbeddingModel`.
3. Apply the same filters and tenant scope.
4. Compute distances across all eligible vectors.
5. Sort by the same metric and select the top K.
6. Compare IDs against results from the managed vector store.

The evaluator can run offline via a benchmark program or a vector store supporting exact scan. If using a different backend, verify equivalent metric semantics, vector precision, normalization, and tie handling. Numerical or vector-type discrepancies must be isolated from ANN differences.

Never use vectors regenerated by a different model as ground truth for the index under evaluation. If original vectors cannot be exported due to service constraints, document that limitation and compare only on subsets where identical vectors can be verified.

## 7. Designing a fair benchmark

A reproducible benchmark requires controlling data, queries, environment, and load.

### 7.1. Preparing the corpus

Record:

- Total Document/chunk count.
- Valid vector count and excluded vector count.
- Embedding model, version, dimensions, and normalization.
- Chunker version, source version, and snapshot timestamp.
- Metadata filters, tenant scope, and fraction of records matching filters.
- Backend, index type, metric, and ANN configuration.

If the index contains NULL vectors, zero vectors rejected by the metric, or records with indexing errors, define clearly whether they belong in the benchmark set. Apply the same rule to both branches.

### 7.2. Preparing the query set

The query set should represent how real users use the system:

- Conceptual questions.
- Queries using different phrasing than the documents.
- Queries with API names, error codes, or exact identifiers.
- Vietnamese questions and other supported languages.
- Short queries, long queries, and contextual queries.
- Queries scoped by tenant, knowledge base, or metadata filter.
- Queries with no matching documents.

Store normalized query text, query vectors, filters, and `topK`. Regenerating query vectors independently between branches can accidentally introduce embedding variance into the ANN comparison.

### 7.3. Warm-up and repetition

Before measuring, run a warm-up phase to reduce effects from connection initialization, cold caches, or data loading. Then:

1. Run the same query set against exact and ANN.
2. Alternate execution order across rounds to reduce load or cache bias.
3. Repeat enough times to obtain a stable latency distribution.
4. Run both sequential mode and production-like concurrency levels.
5. Log errors, timeouts, and actual result counts.
6. Keep resource allocation identical throughout each comparison.

Do not compare exact on a powerful machine against ANN on a weaker machine, or measure one branch while idle and the other during heavy ingestion load.

### 7.4. Metrics to record

| Category | Metrics | Purpose |
|---|---|---|
| ANN fidelity | Recall@K, Overlap@K | Measure how well ANN recovers exact top K |
| Business relevance | Precision@K, labeled Recall@K, nDCG@K | Evaluate whether documents help answer questions |
| Ranking | MRR, rank of first relevant result | Check placement of good documents |
| Performance | p50, p95, p99 latency | Measure response time and tail latency |
| Throughput | QPS, concurrency | Measure load capacity |
| Resources | CPU, RAM, I/O, index size | Evaluate operational cost |
| Stability | Timeout, error rate, empty result rate | Detect failures or missing results |

For ANN, report Recall@K alongside latency on the same configuration. A configuration with high recall whose latency breaches SLA may be unsuitable; an ultra-fast configuration with unacceptably low recall fails quality requirements.

## 8. Java example computing Recall@K

Suppose both adapters have returned ranked ID lists for the same query vector. You can compute recall and overlap with an independent utility:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class AnnEvaluation {

    private AnnEvaluation() {
    }

    public static double recallAtK(
            List<String> exactIds,
            List<String> annIds
    ) {
        Set<String> exact = new HashSet<>(exactIds);
        if (exact.isEmpty()) {
            return Double.NaN;
        }

        Set<String> ann = new HashSet<>(annIds);
        ann.retainAll(exact);

        return (double) ann.size() / exact.size();
    }

    public static double overlapAtK(
            List<String> exactIds,
            List<String> annIds,
            int k
    ) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        Set<String> exact = new HashSet<>(exactIds);
        Set<String> ann = new HashSet<>(annIds);
        exact.retainAll(ann);

        return (double) exact.size() / k;
    }
}
~~~

Example:

~~~java
List<String> exact = List.of(
        "doc-01", "doc-02", "doc-03", "doc-04", "doc-05"
);

List<String> ann = List.of(
        "doc-01", "doc-03", "doc-04", "doc-08", "doc-09"
);

double recall = AnnEvaluation.recallAtK(exact, ann); // 0.6
double overlap = AnnEvaluation.overlapAtK(exact, ann, 5); // 0.6
~~~

The methods above evaluate ID sets without considering rank order. To evaluate ordering, use MRR or nDCG with relevance judgments. If duplicate IDs appear in results, handle them according to the backend's contract; vector stores normally expect unique IDs within an index/namespace.

In multi-query benchmarks, compute recall per query and report mean, median, p10/p90, or relevant percentiles. Do not simply sum matching IDs across the whole dataset, as queries with more results would outweigh queries with fewer.

## 9. Using Spring AI in the evaluation workflow

Spring AI provides the **VectorStore** and **SearchRequest** abstractions to run queries on the configured adapter:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalRunner {

    private final VectorStore annVectorStore;

    public RetrievalRunner(VectorStore annVectorStore) {
        this.annVectorStore = annVectorStore;
    }

    public List<Document> searchAnn(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .build();

        return annVectorStore.similaritySearch(request);
    }
}
~~~

This example illustrates the ANN branch through a configured adapter. The exact baseline may require a JDBC repository, a Redis FLAT index, or a custom evaluator because the generic `VectorStore` API does not guarantee a portable flag to disable ANN across all backends.

Define a dedicated benchmark interface so both branches can be invoked under the same contract:

~~~java
import java.util.List;

public interface RankedRetriever {
    List<String> retrieveIds(
            float[] queryVector,
            String filterProfile,
            int topK
    );
}
~~~

One implementation calls the exact evaluator, and the other calls the ANN adapter. Both receive the same query vector, filter profile, and `topK`. During benchmark runs, log backend name, index version, metric, ANN parameters, and snapshot ID alongside results.

If the `VectorStore` API accepts query text and embeds it internally, ensure both instances share the exact same `EmbeddingModel`/configuration. For tighter control, use native APIs or a dedicated repository accepting precomputed query vectors.

## 10. Analyzing results and tuning ANN

Once you have an exact baseline, tune ANN parameters one by one to find the balance point:

### HNSW

- Increasing `ef_search` or `EF_RUNTIME` generally inspects more candidates, which can improve recall while increasing latency.
- Increasing `ef_construction` improves graph quality at build time, at the cost of index build time and resources.
- Increasing `M` creates a denser graph, which can boost recall while increasing memory usage.

### IVFFlat

- Increasing `probes` searches more inverted lists per query, typically increasing both recall and latency.
- Quality depends on training/clustering data and when the index was built.
- When data shifts significantly, re-evaluate configuration and clustering quality.

### Filtering

With highly selective filters, ANN may return fewer results because filters drop candidates after index traversal. Measure recall per filter profile and check iterative scan support or partitioning/partial index strategies appropriate for your backend.

Never change multiple parameters simultaneously. Execute a controlled experiment matrix while holding snapshot and query set fixed. Pick a configuration that meets the minimum recall threshold while satisfying p95 latency, throughput, and memory budgets.

## 11. Interpreting benchmark results properly

A useful report presents both quality and performance:

| Configuration | Recall@10 vs. exact | p95 latency | RAM/index size | Notes |
|---|---:|---:|---:|---|
| Exact | 1.00 | Baseline | Per backend | Full scan |
| HNSW config A | 0.91 | Lower than exact | Medium | Consider recall trade-off |
| HNSW config B | 0.97 | Higher than A | Higher than A | Better recall |
| IVFFlat config C | 0.88 | Low | Lower than HNSW | Test higher probes |

Numbers in this table only illustrate presentation format and are not measurements from a real system.

Interpretation:

- Low Recall@K: ANN is missing many IDs present in the exact top K.
- High recall but low relevance: embedding model, data, chunking, or exact top K itself may not meet business needs.
- Low latency but high error rate: inspect timeouts, load limits, and backend failures.
- Recall drops sharply when filters are enabled: inspect selectivity, iterative scans, and data partitioning.
- High variance across runs: inspect shifting data, background load, caches, replicas, or unstable configuration.

Do not publish only a single average recall number. Save the query set, snapshot, index configuration, and software versions so others can reproduce the measurement.

## 12. Common comparison pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Branches use different snapshots | Matching/differing IDs do not reflect the algorithm | Freeze the same snapshot |
| Different model or query embedding | Embedding drift gets misattributed as ANN error | Reuse the exact same query vector |
| Different metrics | Two top Ks optimize different orderings | Fix metric and normalization |
| Different filters | Candidate sets do not match | Use identical tenant/filter in both branches |
| Different `topK` | Recall cannot be compared directly | Fix K per workload |
| Exact query accidentally uses ANN index | Ground truth is no longer exact | Inspect `EXPLAIN`/query plan or use FLAT |
| ANN runs once while exact runs many times | Latency is skewed by caches and load | Warm up, alternate order, and repeat |
| Measuring only average latency | Hides tail latency | Report p50/p95/p99 |
| Calling overlap "relevance precision" | Confuses ANN fidelity with semantic quality | Separate overlap metrics from relevance labels |
| Ignoring empty-result queries | Skews recall or no-result statistics | Log exact-empty queries separately |

## 13. Execution checklist

- Freeze the snapshot and save the Document ID list.
- Use identical document vectors, query vectors, model, and preprocessing.
- Fix metric, normalization, filters, tenant scope, and `topK`.
- Build an exact baseline via FLAT, sequential scan, or a brute-force evaluator.
- Verify the query plan actually executes exact or ANN as intended.
- Run the exact same query set on both branches.
- Compute Recall@K/Overlap@K per query.
- Evaluate relevance separately using Precision@K, Recall@K, MRR, or nDCG.
- Measure p50/p95/p99 latency, QPS, CPU, RAM, and index size.
- Analyze filter profiles and query groups separately.
- Tune one ANN parameter group at a time.
- Archive snapshot ID, model, metric, index version, and parameters for reproducibility.

## 14. Conclusion

Comparing ANN with exact search directly measures the trade-off between speed and recovering the exact top K. Exact search establishes the baseline by inspecting every vector in the query scope; ANN uses an index to narrow candidates and may miss some results.

The comparison is meaningful only when both branches share the exact same snapshot, vectors, queries, metric, filters, and `topK`. **Recall@K against exact** measures ANN algorithmic fidelity, whereas metrics built on relevance labels show whether documents actually help users. Measure latency, throughput, and resource usage as well to assess each configuration's cost.

In Spring AI, **VectorStore** runs the retrieval branch through an adapter, while how you construct the exact baseline depends on the backend. With pgvector, you can use exact scan and inspect query plans; with Redis, you can compare FLAT and HNSW; with managed ANN-only services, use an independent evaluator on the same vector snapshot. With a reproducible benchmark process, development teams can select an ANN configuration that simultaneously satisfies recall, latency, and cost requirements.

## References

- [pgvector – Exact and approximate nearest-neighbor search](https://github.com/pgvector/pgvector#indexing)
- [pgvector – Monitoring recall](https://github.com/pgvector/pgvector#monitoring)
- [Redis – Vector search concepts](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Spring AI – Vector databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
