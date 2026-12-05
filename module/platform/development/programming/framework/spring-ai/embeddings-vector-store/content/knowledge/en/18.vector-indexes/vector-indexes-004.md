# IVFFlat principles and data prerequisites for building a suitable index

IVFFlat is an Approximate Nearest Neighbor (ANN) index in pgvector. It partitions existing vectors into multiple clusters (*lists*) using the k-means algorithm. At query time, PostgreSQL identifies the clusters closest to the query vector and scans only a subset of those clusters instead of comparing against every vector in the table.

IVFFlat builds quickly and typically uses less memory than HNSW, but retrieval quality depends heavily on the data used to train the clusters, the number of `lists`, and the number of clusters probed per query (`probes`). Consequently, data readiness and index creation timing directly affect recall. Creating IVFFlat too early on an empty table or with only a handful of vectors usually leads to unrepresentative clusters and unstable search results.

Within the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, this lesson helps you understand IVFFlat's structure, prepare a sufficiently representative corpus, pick initial `lists`/`probes` starting points, create the index with the right metric, and evaluate it using exact search alongside `EXPLAIN`.

## 1. What problem does IVFFlat solve?

Without an ANN index, pgvector performs exact nearest-neighbor search by default. PostgreSQL computes distances from the query vector to vectors in the matching dataset, sorts them, and returns the Top K. This delivers full recall under the metric, but cost increases as the number of vectors grows.

IVFFlat reduces the number of vectors examined. Rather than scanning the entire table, it groups vectors and searches only within a few groups near the query vector. This trades off some recall to reduce query work.

| Characteristic | Exact search | IVFFlat |
|---|---|---|
| Comparison scope | All vectors matching query conditions. | Selected lists during the probe step. |
| Recall | Full with respect to metric and query dataset. | May miss true neighbors. |
| Query cost | Grows with the number of vectors requiring distance computation. | Can be lower when scanning only a fraction of data. |
| Requires training data | No. | Yes; k-means needs existing vectors to form lists/centroids. |
| Key parameters | Parallelism, filters, query plan. | `lists` at index build time and `probes` at query time. |
| Best fit | Small corpora, highly selective filters, ground-truth generation. | Large corpora where ANN is acceptable and recall/latency trade-offs are measured. |

IVFFlat is not automatically better than exact search. For small tables or filters selecting a tiny subset, exact search can be faster and complete. Measure before adding an ANN index.

## 2. How does IVFFlat work?

IVFFlat stands for *Inverted File with Flat vectors*. Index construction uses k-means to find cluster centers (centroids). Each vector is assigned to the list with the nearest centroid. At query time, pgvector locates the centroids closest to the query vector and probes vectors inside the selected lists.

```mermaid
flowchart TD
    A["Loaded vector corpus"] --> B["K-means clustering"]
    B --> C["Generate centroids"]
    C --> D["Assign each vector to nearest list"]
    D --> E["IVFFlat index"]
    Q["Query embedding"] --> R["Find centroids closest to query"]
    E --> R
    R --> P["Select lists according to probes"]
    P --> S["Scan vectors in selected lists"]
    S --> T["Compute distances and return Top K"]
```

For example, if `lists = 100`, the index has 100 vector groups. When `ivfflat.probes = 5`, a query searches the 5 lists closest to the query. If relevant vectors reside in other lists, they are not examined and may be missed.

IVFFlat still stores full vectors inside the lists; the word "Flat" emphasizes that searching within selected lists still computes distances over those actual vectors rather than replacing them with centroids. Quality depends on whether clustering groups nearby vectors into appropriate lists.

## 3. Why must data exist before creating IVFFlat?

K-means must observe the vector distribution to determine centroids. If the index is created while the table is empty, or with only a small unrepresentative sample, the centroids fail to describe the real corpus. When larger data is loaded later, new vectors are assigned to existing centroids; the index does not automatically retrain all clusters after every insert.

pgvector recommends creating IVFFlat after the table already contains data. If an index is created with too little data relative to the list count, the index may exhibit low recall or the planner may skip it. When this happens, load more data and recreate the index with an appropriate list count.

### 3.1. Data prerequisites to prepare

Before creating the index, verify the following prerequisites:

- **Sufficient initial corpus:** existing vectors must be plentiful enough to form meaningful clusters. Do not create more lists than the data can support.
- **Representative data:** vectors used to build the index should reflect the topics, languages, document types, tenants, and content distribution of queried workloads.
- **Same embedding space:** vectors must come from compatible models/versions and preprocessing; never mix vectors from different models just because their dimensions match.
- **Consistent dimensions:** all vectors in the column must match the `vector(n)` type and embedding model dimensionality.
- **Defined metric:** the operator class used at index creation must match the distance operator used in queries.
- **No invalid vectors:** handle `NULL`s, corrupted data, and non-finite vectors before indexing.
- **Note on cosine with zero vectors:** pgvector does not index zero vectors for cosine distance; such rows cannot appear in cosine ANN results.
- **Required metadata present:** if queries filter by tenant/category/status, retain complete metadata to evaluate recall across realistic subsets.

### 3.2. Small corpora do not always need IVFFlat

If you only have a few hundred or a few thousand chunks, exact search may be fast enough. IVFFlat adds management overhead and risks poor clustering if data is too scarce relative to `lists`.

Keep exact search as your baseline. Switch to IVFFlat only after measuring that exact search fails latency requirements and the workload is large enough for ANN to pay off. There is no need to create an index merely because the application uses a vector database.

## 4. Checking vector quality before building the index

A corpus can have many rows yet still be unsuitable for training IVFFlat if vectors are empty, broken, or severely skewed.

Example table check for a vector column:

```sql
-- Total rows and rows with valid embeddings
SELECT
    COUNT(*) AS total_rows,
    COUNT(embedding) AS non_null_embeddings
FROM vector_store;

-- Check rows missing embeddings
SELECT COUNT(*) AS missing_embeddings
FROM vector_store
WHERE embedding IS NULL;

-- Count zero vectors (cosine example; replace 1536 with actual dimension)
SELECT COUNT(*) AS zero_vectors
FROM vector_store
WHERE embedding = array_fill(0::real, ARRAY[1536])::vector;
```

The zero-vector check expression above is only an example for a specific `vector` type and dimension; verify the actual data type, cast, and dimension of your schema. If using `halfvec` or another representation, adjust the check accordingly.

Beyond SQL, sample vectors and verify:

1. Dimensions returned by `EmbeddingModel`.
2. Embedding model/version and generation settings.
3. Percentage of records missing content or embeddings.
4. Non-finite values if the pipeline permits direct vector writes.
5. Distribution across tenants, categories, languages, and document sources.

Do not coerce zero vectors or broken records into dummy vectors just to inflate row counts. Fix the source pipeline or exclude invalid rows from the search corpus.

## 5. Choosing the number of lists

`lists` is the number of clusters IVFFlat creates during k-means. More lists make each list smaller, requiring queries to probe enough lists for good recall. Too many lists on a small corpus leave each cluster with too few vectors and unstable centroids.

pgvector suggests a starting heuristic:

- Up to 1 million rows: `lists` approximately `rows / 1000`.
- Over 1 million rows: `lists` approximately `sqrt(rows)`.

This is a starting point for benchmarking, not an optimal formula for every vector distribution.

| Existing vector count | Initial `lists` heuristic |
|---:|---:|
| 10,000 | 10 |
| 50,000 | 50 |
| 100,000 | 100 |
| 500,000 | 500 |
| 1,000,000 | 1,000 |
| 4,000,000 | 2,000 |
| 10,000,000 | approx. 3,162 |

Example creating an index with 100 lists:

```sql
CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

Choose `lists` based on the number of rows with valid indexed embeddings, not raw total rows if many rows lack vectors or are excluded from the index. As the corpus grows substantially, re-measure recall and vector distribution across lists; consider rebuilding the index when volume or distribution diverges markedly from creation time.

## 6. Choosing the operator class for your metric

The IVFFlat operator class must match the query's distance operator.

| Metric | pgvector query operator | IVFFlat operator class |
|---|---|---|
| L2 / Euclidean | `<->` | `vector_l2_ops` |
| Inner product | `<#>` | `vector_ip_ops` |
| Cosine distance | `<=>` | `vector_cosine_ops` |
| L1 / Manhattan | `<+>` | `vector_l1_ops` |

Example for cosine:

```sql
CREATE INDEX vector_store_embedding_ivfflat_cos_idx
ON vector_store
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

SELECT id, content
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

The example vector has three dimensions strictly for illustration. In a real system, substitute a vector matching the column's dimension. Keep queries in the form `ORDER BY embedding <distance operator> query_vector ASC LIMIT K` so the planner recognizes the nearest-neighbor access path.

If you need to support multiple metrics, you typically must create a separate index for each operator class used by the workload. Do not create a cosine index and expect it to serve L2 or inner product queries equally well.

## 7. Choosing probes at query time

`ivfflat.probes` is the number of nearest lists searched per query. The default is `1`. Raising probes causes queries to inspect more lists, usually improving recall while increasing latency and distance computations.

A starting point from pgvector documentation is:

\[
probes \approx \sqrt{lists}
\]

For example, if `lists = 100`, you can start by testing `probes = 10`:

```sql
BEGIN;

SET LOCAL ivfflat.probes = 10;

SELECT id, content
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

COMMIT;
```

`SET LOCAL` scopes the change to the current transaction, which suits connection-pooled environments. Using session-level `SET` can persist across reused connections and affect other requests.

### 7.1. Trade-off between recall and latency

| probes | Behavior | Typical outcome |
|---|---|---|
| 1 | Searches only the single closest list. | Fast, but may miss many neighbors. |
| `sqrt(lists)` | Searches a fraction of clusters. | Balanced starting point for benchmarking. |
| Higher values | Searches additional lists. | Recall usually increases; latency and work increase. |
| Equal to `lists` | Searches all lists. | Equivalent to exact search in scope; planner will skip the IVFFlat index. |

When `probes` equals `lists`, PostgreSQL skips the IVFFlat index because searching all lists is requested. This is useful as a verification benchmark, though it offers no ANN speedup.

## 8. Building the index after bulk load and ingestion workflow

For initial data, load the corpus first and then build IVFFlat. General workflow:

1. Create the extension and table with the proper vector dimension.
2. Ingest documents, generate chunks and embeddings.
3. Load a representative initial volume of data.
4. Inspect valid embedding counts, metadata distribution, and zero vectors.
5. Choose initial `lists` and the matching operator class.
6. Create the IVFFlat index.
7. Run `ANALYZE` so PostgreSQL updates statistics.
8. Benchmark queries and tune `probes`.

Example DDL:

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS vector_store (
    id uuid PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

-- Ingest initial data before creating IVFFlat.

CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

ANALYZE vector_store;
```

`1536` and `lists=100` are examples. Use your model's dimension and actual vector count to choose parameters. In environments with live write traffic, consider `CREATE INDEX CONCURRENTLY` to minimize blocking writes; this command cannot run inside a transaction block. Check your migration tool's behavior because some migration runners wrap each migration in a transaction by default.

## 9. Avoiding empty-table IVFFlat creation via auto-initialization

Spring AI `PgVectorStore` supports configuring `index-type: IVFFlat`. However, schema initialization can create the table and index at application startup. If the index is created while the table is still empty, k-means has no representative corpus to train on.

In Spring AI 2.1, schema initialization is opt-in and defaults to `false`. For workflows requiring data to be loaded first, you can:

1. Create the extension and table via migration.
2. Configure the store not to auto-initialize schema.
3. Ingest initial data via `VectorStore.add`.
4. Create IVFFlat via migration/SQL once data is ready.
5. Run `ANALYZE` and benchmark.

Example connection configuration:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: IVFFlat
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
```

With `initialize-schema: false`, the application must ensure the table and extension already exist. The `index-type` property describes the index type for store/schema configuration; actual index creation in this workflow happens via DDL after bulk loading. Once created in the database, the PostgreSQL planner can use that index for compatible queries.

If you choose `initialize-schema: true` so Spring AI creates the index, ensure the table already contains data before index creation; if you cannot control that ordering, use manual migrations and rebuild IVFFlat after loading data. Avoid enabling `remove-existing-vector-store-table` on data you intend to keep.

## 10. Data changes after the index is built

Once IVFFlat is built, new vectors are assigned to existing lists. Centroids are formed at index build/rebuild time; they do not automatically retrain across all clusters on every batch of new data.

This leads to several scenarios:

- Corpus grows gradually while maintaining the same distribution: the index can continue performing well; measure periodically.
- New data sources introduce markedly different topics or languages: old centroids may stop being representative.
- Embedding model changes: new vectors may lie in a different embedding space; regenerate vectors uniformly and rebuild the index.
- Chunking changes substantially: vector distribution and counts shift; re-evaluate `lists` and recall.
- Heavy deletes or updates: data distribution and valid vector counts shift; measure and consider reindexing.

When clusters need retraining on the updated corpus, rebuild the index:

```sql
REINDEX INDEX vector_store_embedding_ivfflat_idx;
ANALYZE vector_store;
```

`REINDEX` rebuilds the index from the vectors currently in the table. Check locks/blocking and rollout plans in your environment; when minimizing traffic impact is required, evaluate `REINDEX INDEX CONCURRENTLY` for your PostgreSQL version.

## 11. Combining IVFFlat with metadata filters

Queries can combine vector similarity with metadata filtering:

```sql
SELECT id, content
FROM vector_store
WHERE metadata::jsonb ->> 'tenantId' = 'tenant-a'
  AND metadata::jsonb ->> 'status' = 'PUBLISHED'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

With approximate indexes, filters are applied after the index scan generates candidates. If a filter is highly selective, a large share of probed vectors may be discarded, leaving fewer than Top K final results. Since pgvector 0.8.0, iterative index scans can keep probing additional lists until enough results are found or `ivfflat.max_probes` is reached.

Example:

```sql
BEGIN;

SET LOCAL ivfflat.probes = 10;
SET LOCAL ivfflat.iterative_scan = strict_order;
SET LOCAL ivfflat.max_probes = 100;

SELECT id, content
FROM vector_store
WHERE metadata::jsonb ->> 'tenantId' = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Iterative scans are available only in pgvector 0.8.0 and later. On older versions, adjust probes, metadata indexes, partitioning, or query strategies. Metadata filters also never replace application authorization; tenant identity must come from an authenticated principal and permissions must be verified against an authoritative source.

## 12. Monitoring IVFFlat build progress

PostgreSQL provides `pg_stat_progress_create_index` to observe `CREATE INDEX` progress. For IVFFlat, the main phases are:

1. `initializing`
2. `performing k-means`
3. `assigning tuples`
4. `loading tuples`

Progress query:

```sql
SELECT
    phase,
    round(100.0 * tuples_done / NULLIF(tuples_total, 0), 1) AS percent_done
FROM pg_stat_progress_create_index;
```

The percentage is populated only during the `loading tuples` phase; in earlier phases, `percent_done` may be `NULL`. Do not interpret `NULL` as a hung index build. Also monitor PostgreSQL logs, phase durations, and CPU/I/O usage.

## 13. Evaluating IVFFlat using exact search as ground truth

Because IVFFlat is ANN, compare its results against exact search over the same corpus and queries to measure recall. pgvector lets you disable index scans within a test transaction:

```sql
BEGIN;

SET LOCAL enable_indexscan = off;

SELECT id
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

Re-run the same query with index scans enabled and your chosen `ivfflat.probes`. Compare the Top K ID sets:

\[
Recall@K = \frac{|ANN\_TopK \cap Exact\_TopK|}{K}
\]

For instance, if exact search returns 10 IDs and IVFFlat matches 8 of them, Recall@10 is 0.8. This measures a specific query/corpus; use a broad labeled query set across varied tenants and categories for reliable evaluation.

Record at least:

- Recall@K or nDCG@K across a representative query set.
- p50/p95/p99 latency.
- Actual returned count after filtering.
- `lists`, `probes`, dimension, and metric.
- Index build time and index storage size.
- Database CPU, I/O, and resource consumption during queries.

## 14. Using EXPLAIN to verify index usage

After building the index, inspect the query plan:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content
FROM vector_store
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

When the planner uses IVFFlat, the plan typically shows an `Index Scan` on the IVFFlat index name and `Order By` with the corresponding distance operator. If you see `Seq Scan` and `Sort`, the planner may consider sequential scan cheaper, the table may still be small, the query may not match the operator class, or the index may not be eligible.

Do not force the planner to use an index before understanding why it was skipped. On small corpora, a sequential scan can genuinely be faster. After bulk loads or major data changes, run `ANALYZE vector_store` to refresh statistics.

## 15. When should you choose IVFFlat?

IVFFlat fits well when:

- The corpus already has a sufficiently large, relatively stable volume of vectors for clustering.
- A bulk-load workflow or clear reindexing schedule exists.
- Lower build time and lower memory footprint than HNSW are desired for the workload.
- Tuning `lists` and `probes` to balance recall and latency is acceptable.
- An evaluation query set exists to track ANN quality.

HNSW may be a better fit when a stronger speed-recall trade-off is needed and higher build/memory cost is acceptable; HNSW requires no centroid training step so it can be created before data loading. Exact search suits small corpora, highly selective filters, or generating reference baselines.

Do not choose IVFFlat based solely on row count. Vector distribution, tenant count, filters, update rate, dimensionality, hardware resources, and query SLOs all shape the decision.

## 16. Common mistakes

- **Creating IVFFlat on an empty table:** k-means lacks a representative corpus. Load data first or rebuild the index after bulk loading.
- **Creating too many lists relative to vector count:** each cluster holds too few points and recall degrades. Use the heuristic as a starting point and benchmark.
- **Using total row count instead of valid vectors:** `NULL`s and zero vectors under cosine are not indexed. Count vectors actually eligible for indexing.
- **Unrepresentative training corpus:** incoming data differs in distribution from initial centroids. Rebuild the index when the corpus shifts noticeably.
- **Confusing lists with probes:** `lists` is the cluster count at build time; `probes` is the cluster count searched at query time. Tune both separately.
- **Leaving default probes too low:** queries inspect too few clusters and miss results. Benchmark increasing probes toward your recall target.
- **Setting probes equal to lists and expecting ANN speedup:** the planner skips IVFFlat when scanning all lists. Use a smaller value when ANN is the goal.
- **Wrong operator class:** index metric does not match query operator. Match the distance operator with its opclass.
- **Using auto-initialization to create the index before ingestion:** schema gets created on an empty table. Manage DDL in ingest-then-index order.
- **Skipping ANALYZE:** the planner may misestimate costs after bulk loads. Refresh statistics.
- **Not checking recall:** latency drops while quality quietly degrades. Compare against exact ground truth.
- **Ignoring filters causing short Top K:** ANN pulls candidates first and filters discard them. Use iterative scans from pgvector 0.8.0+ or adjust probes/partitioning.
- **Benchmarking with a single query:** fails to capture diverse data subsets and filters. Use a representative query suite.

## 17. Pre- and post-index creation checklist

- [ ] Embedding model, version, dimension, and metric are confirmed.
- [ ] Sufficiently representative initial vectors are loaded before creating IVFFlat.
- [ ] Counts of `NOT NULL` vectors, zero vectors (especially for cosine), and bad records are checked.
- [ ] All vectors are confirmed to share the same embedding space.
- [ ] Operator class matches the query distance operator.
- [ ] Initial `lists` is chosen using the heuristic with a benchmarking plan.
- [ ] Index is built after bulk load, not trained on an empty table.
- [ ] `ANALYZE` is run after index creation or large loads.
- [ ] `probes` is tuned for recall and latency rather than left unmeasured at default.
- [ ] `SET LOCAL` inside a transaction is used when varying probes per request.
- [ ] Metadata filter impact and iterative scans (if on pgvector 0.8.0+) are tested.
- [ ] Query plan is verified with `EXPLAIN (ANALYZE, BUFFERS)`.
- [ ] ANN is compared against exact search across a representative query set.
- [ ] A rebuild plan is in place for major shifts in model, chunking, or corpus distribution.

IVFFlat performs well when centroids are learned from a sufficiently large corpus representative of future queries. Prepare valid vectors, build the index after loading data, tune `lists` and `probes` through benchmarks, and verify against exact search. This sequence lets you control recall and latency rather than merely creating an index that exists on paper.

## References

- [pgvector README: IVFFlat indexing, lists and probes](https://github.com/pgvector/pgvector#ivfflat)
- [pgvector README: Indexing progress and performance](https://github.com/pgvector/pgvector#ivfflat)
- [Spring AI Reference: PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI API: PgVectorStore.PgIndexType](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/pgvector/PgVectorStore.PgIndexType.html)
