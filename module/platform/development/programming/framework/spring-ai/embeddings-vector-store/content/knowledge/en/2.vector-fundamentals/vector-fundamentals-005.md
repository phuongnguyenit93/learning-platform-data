# Exact and Approximate Nearest Neighbor Search: k-NN and ANN

When an application needs to find content chunks close to a question, the vector store must compare the query vector against stored vectors and select a set of closest results. That task is commonly called *nearest neighbor search*. When requesting `k` results, it is called a *k-nearest neighbors* (k-NN) query.

There are two main approaches. *Exact nearest neighbor search* examines all qualifying vectors to guarantee that the top results are truly the `k` nearest neighbors under the chosen metric. *Approximate Nearest Neighbor (ANN)* search uses index structures and probing strategies to quickly search a smaller candidate set; in return, the results may miss a few of the true nearest neighbors.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, understanding these two search methods helps you choose a PGvector configuration suited to your data scale, latency, quality requirements, and operating cost. `EmbeddingModel` generates vectors representing content and questions; `VectorStore` provides storage and search operations; PGvector executes queries on PostgreSQL using vector operators and corresponding indexes.

## 1. k-NN is the problem; exact and ANN are the solutions

Suppose a data store holds vectors `x₁, x₂, ..., xₙ`, and a question has been converted into a query vector `q`. The system selects the `k` vectors with the smallest distance to `q` according to a defined metric.

```text
                    query vector q
                           *
                         / | \
                        /  |  \
             x7 *      * x2   * x9
                  \   /          \
                   * x4            * x5

        k-NN returns the k vectors with the smallest distance to q.
```

For example, a system has one million document chunks. When a user asks "how to configure a PostgreSQL connection", the application generates an embedding for the question. A k-NN query finds the `k = 5` nearest chunks under the configured metric, then returns the content and metadata for downstream processing.

**k-NN describes the desired result:** the `k` nearest neighbors. The term itself does not state whether the system uses exact or approximate search. Both exact k-NN and ANN serve nearest-neighbor queries, but with different accuracy guarantees.

### 1.1. Exact search

In the simplest approach, the system computes the distance from `q` to every vector in the dataset, then selects the `k` results with the smallest distances. This is often called *brute-force search* or *exact flat search* via sequential scan.

General workflow:

1. Retrieve records satisfying any filter conditions.
2. Compute `d(q, xᵢ)` for each vector in that set.
3. Sort or maintain a structure selecting the `k` smallest distances.
4. Return the corresponding records.

If there are `N` vectors, each of dimensionality `d`, distance computation costs roughly `O(N × d)`. Selecting and sorting results also adds implementation-dependent overhead. As data grows, computing distances against every vector for every query can consume significant CPU, memory bandwidth, and time.

The strength of exact search is that its results can serve as a reference baseline: given the same data, query vector, metric, and filters, the system can determine the exact nearest neighbors. It is especially useful when datasets are still small, when high precision is required, or when building ground truth sets to evaluate ANN.

### 1.2. Approximate search (ANN)

ANN builds an index structure to avoid comparing the query against every vector. Depending on the algorithm, the system may traverse a graph of neighboring vectors, or select a subset of clusters likely to contain matches and search only within those clusters.

ANN typically reduces the number of vectors inspected and improves query latency at large scale. However, the algorithm might fail to visit a region containing one of the true nearest neighbors. Thus, the returned result set can differ from the exact k-NN set.

ANN is a tunable trade-off. Increasing the number of explored candidates usually improves accuracy, at the cost of higher latency and resource usage. Reducing exploration is usually faster, but may miss more results. There is no single optimal configuration for all datasets and query patterns.

## 2. Comparing exact k-NN and ANN

| Criterion | Exact k-NN | ANN |
|---|---|---|
| Results | Finds the exact `k` nearest neighbors in the qualifying dataset. | Finds approximate neighbors; may miss some exact results. |
| Search method | Typically computes distances across all candidate vectors. | Uses indexes and probing strategies to reduce vectors inspected. |
| Latency | Can grow sharply with vector count and dimensionality. | Usually lower at large scale when index and parameters are tuned appropriately. |
| Resources | Costs distance computation and data reads per query; no ANN index needed. | Costs index storage, build/update overhead, and probing resources. |
| Result completeness | Can serve as ground truth for the same metric and filter. | Evaluated by how closely it matches the exact result set. |
| Suitable scenarios | Small data, strict accuracy requirements, testing, and generating ground truth. | Large data, high query traffic, needing a recall-latency balance. |

Do not decide solely based on record count. Embedding dimensionality, update rate, filter selectivity, hardware, concurrent queries, and tolerance for missed results all influence the choice. A dataset of tens of thousands of vectors might still need ANN under strict latency budgets; a larger dataset might use exact search if queries are infrequent and quality requirements are high.

## 3. Two common ANN structures in PGvector

PGvector supports exact search by default and provides ANN indexes such as HNSW and IVFFlat. Creating an ANN index allows PostgreSQL to use an approximate search strategy when the query matches the required pattern and the query planner selects that index.

### 3.1. HNSW: searching on a multi-layer graph

HNSW (*Hierarchical Navigable Small World*) organizes vectors into a graph with links between neighboring points. The graph has multiple layers: upper layers are sparser for fast traversal across broad regions; lower layers are denser for fine-grained search around areas likely to contain matches.

When querying, the algorithm starts from an entry point on an upper layer, moves toward points with better distances, and descends to lower layers to locate candidates close to the query. The graph structure reduces the number of vectors inspected compared to a full scan.

Common parameters:

- `m`: the maximum number of connections maintained per node across graph layers. Larger values can improve connectivity and recall, but increase index size and build cost.
- `ef_construction`: the width of the candidate set considered during index construction. Larger values generally produce a higher-quality graph but slow down index creation.
- `ef_search`: the width of the candidate set considered during a query. Increasing this value typically improves recall while making queries slower.

Example creating an HNSW index for cosine distance:

```sql
CREATE INDEX documents_embedding_hnsw
ON documents
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

Adjusting the search width for a single transaction:

```sql
BEGIN;

SET LOCAL hnsw.ef_search = 100;

SELECT id, content,
       1 - (embedding <=> '[0.12, 0.34, 0.56]'::vector) AS cosine_similarity
FROM documents
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

COMMIT;
```

The numbers in these examples are merely starting points for experimentation. Choose `m`, `ef_construction`, and `ef_search` based on your production system's recall, latency, index size, and ingestion time.

HNSW typically delivers strong retrieval quality and low latency when tuned properly, though index construction can consume significant time and memory. The index must also be stored, backed up, and factored into database deployment planning.

### 3.2. IVFFlat: clustering then searching selected clusters

IVFFlat (*Inverted File with Flat vectors*) partitions the vector set into clusters based on centroids. When querying, the system finds the centroids closest to the query vector, then computes distances against vectors inside a selected number of those clusters.

Common parameters:

- `lists`: the number of clusters created during index construction. Too few clusters leave many vectors per cluster, reducing the benefit of narrowing the search region; too many clusters can make cluster selection less effective or cause missed results.
- `probes`: the number of clusters probed during a query. Increasing probes usually improves recall, at the cost of checking more vectors.

Example creating an IVFFlat index for cosine distance:

```sql
CREATE INDEX documents_embedding_ivfflat
ON documents
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

Adjusting the number of probed clusters:

```sql
BEGIN;

SET LOCAL ivfflat.probes = 10;

SELECT id, content
FROM documents
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

COMMIT;
```

IVFFlat needs representative data to form meaningful clusters. Therefore, load a suitable amount of data before creating the index and re-check quality if the data distribution shifts substantially. If there is too little or non-representative data, the cluster structure may not help queries.

IVFFlat generally incurs lower memory and build costs than HNSW in many situations, though quality and speed depend heavily on the number of clusters, probes, and data distribution. Benchmark on your real workload before choosing.

### 3.3. How do HNSW and IVFFlat differ?

| Criterion | HNSW | IVFFlat |
|---|---|---|
| Structure | Multi-layer neighbor graph. | Vector clusters and lists of vectors within each cluster. |
| Query method | Traverses the graph to expand candidates near the query. | Picks clusters nearest the query centroid and searches within them. |
| Primary query parameter | `ef_search`. | `probes`. |
| Primary build parameters | `m`, `ef_construction`. | `lists`. |
| Data at index creation | Does not require a prior cluster training step. | Needs suitable data to form clusters. |
| Common trade-off | Uses more memory and build time; can achieve high recall with proper tuning. | Can be lighter to build; recall depends strongly on clustering and probes. |

These are common tendencies, not guarantees for every workload. Benchmarking on the same data, same metric, and same query set reveals which structure fits best.

## 4. Metrics and distance operators must be consistent

An ANN index must use an operator class matching the query metric. For PGvector's `vector` type, commonly used operators are:

| Operator | Metric | Corresponding operator class |
|---|---|---|
| `<->` | Euclidean distance (L2). | `vector_l2_ops` |
| `<#>` | Negative inner product. | `vector_ip_ops` |
| `<=>` | Cosine distance. | `vector_cosine_ops` |
| `<+>` | Manhattan distance (L1). | `vector_l1_ops` |

The `<#>` operator returns the negative of the inner product so it can be sorted ascending in best-first order. Accordingly, interpret the operator's meaning carefully when reading scores.

Example creating an HNSW index for L2:

```sql
CREATE INDEX documents_embedding_l2_hnsw
ON documents
USING hnsw (embedding vector_l2_ops);
```

Example querying by L2:

```sql
SELECT id, content
FROM documents
ORDER BY embedding <-> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

If the embedding model and system are designed for cosine distance, both the index and the query must use cosine. When switching metrics, re-evaluate retrieval quality and update index configurations accordingly. Never compare scores directly across different metrics or models as though they shared the same scale.

## 5. Exact search and ANN in PGvector

This example table stores three-dimensional embeddings to illustrate SQL syntax. In a real application, replace `vector(3)` with the dimensionality returned by your embedding model.

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE documents (
    id bigserial PRIMARY KEY,
    content text NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(3) NOT NULL
);

INSERT INTO documents (content, metadata, embedding)
VALUES
    ('Configuring PostgreSQL for the application', '{"tenantId":"tenant-a"}', '[0.10, 0.20, 0.30]'),
    ('Vector search with PGvector', '{"tenantId":"tenant-a"}', '[0.12, 0.25, 0.35]'),
    ('User interface design', '{"tenantId":"tenant-b"}', '[0.80, 0.70, 0.60]');
```

### 5.1. Exact queries as a baseline

When no matching ANN index exists, PostgreSQL can compute distances across all qualifying vectors. To establish a clean baseline when benchmarking, you can use a reference dataset without an ANN index. If testing on a table that already has an index, you can disable index scans within a transaction and check the execution plan to confirm the query performs a sequential scan.

```sql
BEGIN;

SET LOCAL enable_indexscan = off;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content,
       embedding <=> '[0.11, 0.21, 0.31]'::vector AS distance
FROM documents
WHERE metadata @> '{"tenantId":"tenant-a"}'::jsonb
ORDER BY embedding <=> '[0.11, 0.21, 0.31]'::vector
LIMIT 5;

COMMIT;
```

`EXPLAIN (ANALYZE, BUFFERS)` lets you inspect which plan PostgreSQL executed and how many buffers were read. Inspect the `EXPLAIN` output; do not assume you are measuring exact search simply because you ran the SQL. Disabling index scans is a benchmarking technique, not a default runtime configuration for an application.

### 5.2. Creating an ANN index and keeping the query form compatible

Example creating a cosine HNSW index:

```sql
CREATE INDEX IF NOT EXISTS documents_embedding_hnsw
ON documents
USING hnsw (embedding vector_cosine_ops);
```

The query should sort directly by the distance operator and limit the number of results:

```sql
SELECT id, content,
       1 - (embedding <=> '[0.11, 0.21, 0.31]'::vector) AS cosine_similarity
FROM documents
ORDER BY embedding <=> '[0.11, 0.21, 0.31]'::vector
LIMIT 5;
```

The `ORDER BY` clause uses the ascending distance expression to match the index. If rewritten as `ORDER BY 1 - (embedding <=> query_vector) DESC`, the query planner might not recognize the query pattern supported by the vector index. Check the execution plan after creating the index.

The presence of an ANN index does not mean every query will automatically use it. PostgreSQL may choose a different plan depending on table size, filters, statistics, and estimated costs. The expression shape, operator class, and metric must also match the index.

## 6. ANN combined with metadata filters

In production applications, queries are often allowed to search only within a scoped slice of data—such as tenant, document type, language, or version. Filters alter the set of valid vectors and affect both search quality and speed.

For example:

```sql
SELECT id, content
FROM documents
WHERE metadata @> '{"tenantId":"tenant-a"}'::jsonb
ORDER BY embedding <=> '[0.11, 0.21, 0.31]'::vector
LIMIT 5;
```

Under some ANN execution plans, the system first finds a set of candidates near the query and then applies the filter condition. If only a small fraction of candidates belong to the requested tenant, the final result count may be fewer than `LIMIT` or miss some of the best neighbors within that tenant. This effect is particularly noticeable when filters are highly selective.

Approaches to consider:

- Measure recall and post-filter result counts using representative queries.
- Increase ANN exploration or over-fetch candidates, then apply the filter and re-select results; this can increase cost and does not automatically guarantee completeness.
- For stably partitioned datasets, consider table partitioning or partial indexes to narrow the search space up front.
- Check iterative index scan capabilities in your deployed PGvector version; availability and configuration depend on the version.
- For highly selective filters or small post-filter subsets, compare against an exact scan over the filtered set.

Tenant conditions and access permissions must be constructed from authenticated server-side identity. Never let a client dictate tenant filters to access another user's data. ANN quality does not replace authorization controls.

## 7. Measuring ANN quality with Recall@K

To know whether ANN is missing significant results, compare it against exact k-NN on the same data and same queries. The exact result set serves as ground truth for measuring ANN fidelity.

Let:

- `E_K`: the set of `K` results from exact search.
- `A_K`: the set of `K` results from ANN.

Recall@K of ANN relative to exact search is computed as:

\[
\operatorname{Recall@K} = \frac{|A_K \cap E_K|}{K}
\]

For example, exact search returns 10 IDs: `{A, B, C, D, E, F, G, H, I, J}`. ANN returns `{A, B, C, E, F, H, K, L, M, N}`. There are 6 overlapping IDs, so Recall@10 equals `6/10 = 0.6`, or 60% under this set-overlap measure.

Recall@K in this comparison measures how closely ANN reproduces exact search results; it differs from evaluating whether those chunks are genuinely useful to the user. A system can achieve high recall relative to exact search while both return irrelevant content if the embeddings, chunking, or source data are of poor quality.

### 7.1. A repeatable benchmarking workflow

1. Prepare a fixed dataset already populated with embeddings and metadata.
2. Build a representative query set, saving the raw query vectors or ensuring the exact same `EmbeddingModel` and version are used across every run.
3. Run exact search with the same metric, filters, and K to generate ground truth.
4. Run ANN across different index configurations and parameter settings.
5. Compute Recall@K while also measuring median and p95 latency, throughput, index memory, and build time.
6. Repeat across different filter levels, including highly selective filters.
7. Record the PostgreSQL/PGvector version, embedding model, dimensionality, metric, dataset, index configuration, and query parameters.

When comparing, hold all other conditions constant. If you swap the embedding model between runs, results may differ because the vectors changed rather than because of the ANN algorithm. If filters or datasets change, the old ground truth is no longer valid.

### 7.2. Metrics to monitor

| Metric | Meaning | How to use |
|---|---|---|
| Recall@K vs. exact | Fraction of ANN results matching exact top K. | Measures missed results introduced by ANN. |
| Latency p50 / p95 | Response time at the median and slow query tail. | Checks real-world UX and latency tails. |
| Throughput | Number of queries processed per unit time. | Evaluates capacity under concurrent load. |
| Index size | Storage size of the index. | Estimates memory and storage cost. |
| Build time | Time to create or rebuild the index. | Assesses deployment and data refresh overhead. |
| Ingestion/update cost | Cost to insert, delete, or modify vectors. | Assesses suitability for frequently updated data. |
| Filtered recall | Recall on queries with filters. | Detects ANN missing results within allowed data scopes. |

Compare multiple configuration points rather than picking just one. For instance, plot or tabulate Recall@K against p95 latency to visualize the trade-off curve. Pick a point that satisfies both your product's quality requirements and latency budget.

## 8. Connecting concepts to Spring AI VectorStore

In Spring AI, an application typically submits a question and search parameters through the `VectorStore` abstraction. The configured backend embeds the query (according to its integration) and queries the vector store.

For example:

```java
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
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

This snippet expresses a request to find up to five similar documents through the abstraction. It does not directly choose exact search or ANN. With PGvector, actual execution also depends on the indexes created, operator classes, the SQL shape generated by the integration version, and the plan chosen by PostgreSQL. To verify whether ANN is being used, inspect the query and `EXPLAIN (ANALYZE, BUFFERS)` in the database.

This keeps responsibilities clear: Spring AI provides the integration interface for the application; PGvector and PostgreSQL decide how search executes at the storage layer. When you need to benchmark or tune HNSW/IVFFlat, you must understand the database configuration beneath the abstraction.

## 9. Choosing exact or ANN for a system?

Start from product requirements and real data:

| Scenario | Starting direction | Reason |
|---|---|---|
| Small data, low query volume | Exact search | Simple, exact results, without ANN index build overhead. |
| Need reference results for evaluation | Exact search | Serves as ground truth when measuring ANN Recall@K. |
| Large data, low latency needed | Benchmark ANN, test HNSW and IVFFlat | Reduces the number of vectors examined per query. |
| Continuously updated data | Benchmark both write/update cost and search | Indexes have different build, maintenance, and update costs. |
| Highly selective filters | Compare post-filter exact scan against filtered ANN | ANN may return too few results after filtering candidates. |
| Cannot afford to miss results within query scope | Exact search or appropriate guarantee design | Standard ANN does not guarantee returning all exact top K. |

A practical workflow can start with exact search to confirm embeddings, data, and metrics work properly. Once latency or load becomes an issue, add an ANN index, benchmark parameters, and establish an acceptable minimum Recall@K. Then continue monitoring recall, p95 latency, index size, and update cost as data grows.

## 10. Common mistakes

- **Thinking k-NN is always exact:** k-NN is the problem of retrieving `k` neighbors; the executing algorithm can be exact or approximate. Verify the guarantees of your backend and index.
- **Comparing two configurations on two different datasets:** ground truth no longer matches. Freeze the data snapshot and query vectors during benchmarks.
- **Using the wrong operator class:** index built for cosine while the query uses L2. Choose an operator class matching the distance operator.
- **Writing incompatible ORDER BY expressions:** planner fails to recognize the ANN-supported query pattern. Sort directly by the distance operator ascending and verify the execution plan.
- **Setting `ef_search` or `probes` too low:** fast queries but poor recall. Measure across multiple parameter values rather than looking only at latency.
- **Creating IVFFlat before data is representative:** formed clusters fail to reflect the data distribution. Create the index after loading representative data and re-evaluate when distributions shift.
- **Ignoring filters:** ANN results can come up short after applying metadata filters. Measure recall and result counts separately under highly selective filters.
- **Equating Recall@K with semantic quality:** recall vs. exact only measures agreement between two algorithms. You also need a labeled query set to evaluate relevance to user needs.
- **Skipping query plan checks:** having an index does not mean PostgreSQL uses it. Check `EXPLAIN (ANALYZE, BUFFERS)` on real queries.

## 11. Self-assessment checklist

- [ ] Can explain that k-NN is the problem of finding the `k` nearest neighbors.
- [ ] Can distinguish exact search from ANN in terms of search method, result guarantees, and cost.
- [ ] Can explain why exact search is suitable for generating ground truth.
- [ ] Can describe how HNSW uses a multi-layer graph and the roles of `m`, `ef_construction`, and `ef_search`.
- [ ] Can describe how IVFFlat uses clusters and the roles of `lists` and `probes`.
- [ ] Can select the right operator class for L2, inner product, or cosine distance in PGvector.
- [ ] Know how to verify whether PostgreSQL uses an ANN index with `EXPLAIN (ANALYZE, BUFFERS)`.
- [ ] Can compute Recall@K when comparing ANN results against exact top K.
- [ ] Can evaluate the impact of metadata filters on the quantity and quality of ANN results.
- [ ] Know how to choose a configuration based on recall, p95 latency, throughput, index size, and update cost.

Once you master these topics, you can inspect and tune vector search configurations in PGvector, explain differences between exact and ANN results, and make data-driven decisions when integrating `VectorStore` in a Spring AI application.
