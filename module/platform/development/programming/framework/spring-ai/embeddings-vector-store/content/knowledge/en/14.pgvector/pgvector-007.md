# Choosing Distance Metrics and Index Types: Exact Search, HNSW, or IVFFlat

When using PGvector with Spring AI, two decisions directly affect retrieval quality and performance: the **distance metric** and the **nearest-neighbor index type**. The metric defines what makes two embeddings close to each other; the index determines whether PostgreSQL finds the nearest vectors by scanning all data exactly or by using an approximate structure to reduce search time.

PGvector supports both exact nearest-neighbor search and approximate nearest-neighbor search. Exact search returns true results according to the chosen metric but may compare against a very large number of vectors. HNSW and IVFFlat reduce work by exploring only a portion of the vector space, at the cost of potentially missing some true nearest neighbors.

In Spring AI 2.1.0, `PgVectorStore` defaults to `COSINE_DISTANCE` and `HNSW`. That is the Spring AI integration default. At the raw pgvector layer, if no ANN index is created, nearest-neighbor queries run exact search. Keep these two defaults distinct when configuring or self-managing schemas.

## 1. Two independent decisions: distance metric and index type

A vector query needs two things defined:

1. **Metric:** whether to use cosine distance, Euclidean distance, or inner product to compare the query embedding with document embeddings.
2. **Index type:** whether to scan exactly, use HNSW, or use IVFFlat to locate candidates.

The metric defines mathematical proximity ordering. The index type defines how candidates are found under that metric. HNSW is not a metric; cosine is not an index type.

```mermaid
flowchart TD
    A[Query embedding] --> B[Choose distance metric]
    C[Document embeddings] --> B
    B --> D{Search strategy}
    D --> E[Exact search: exact scan]
    D --> F[HNSW: multi-layer graph]
    D --> G[IVFFlat: partition into lists]
    E --> H[Top K by metric]
    F --> H
    G --> H
```

Do not pick an index first and then force the metric to make that index work. Determine the metric matching the embedding model's contract first, then create an index with the corresponding operator class.

## 2. Common distance metrics for embeddings

PGvector provides operators to compute distances or inner products between two vectors. For standard dense embeddings, the three main options in `PgVectorStore` are cosine distance, Euclidean distance, and negative inner product.

| Metric | pgvector operator | Operator class | Meaning |
|---|---|---|---|
| Euclidean / L2 | `<->` | `vector_l2_ops` | Geometric distance between two vector points |
| Inner product | `<#>` | `vector_ip_ops` | Dot product; pgvector returns the negative value to support ascending sorting |
| Cosine distance | `<=>` | `vector_cosine_ops` | Measures directional difference between two vectors |

These operators return values with specific conventions. For L2 and cosine distance, smaller values mean the two vectors are closer. `<#>` returns the *negative inner product*, so smaller values generally correspond to larger inner products.

### 2.1. Cosine distance

Cosine similarity compares the angle between two vectors and is insensitive to vector magnitude. Cosine distance is commonly expressed as:

\[
d_{cos}(a,b)=1-\frac{a\cdot b}{\|a\|\,\|b\|}
\]

When two vectors point in the same direction, cosine similarity approaches 1 and cosine distance approaches 0. When directions diverge, cosine distance increases. For common embedding models, cosine is a standard starting choice when model documentation or evaluation pipelines use cosine similarity.

In pgvector:

```sql
SELECT id,
       embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

To create a cosine index, use the `vector_cosine_ops` operator class:

```sql
CREATE INDEX items_embedding_cosine_hnsw_idx
ON items USING hnsw (embedding vector_cosine_ops);
```

### 2.2. Euclidean distance (L2)

Euclidean distance measures straight-line distance between coordinates:

\[
d_{L2}(a,b)=\sqrt{\sum_{i=1}^{n}(a_i-b_i)^2}
\]

This metric considers both direction and vector magnitude. Use L2 only when the embedding model's training or documentation indicates it is appropriate, or when benchmarks on your application data prove it outperforms alternatives.

```sql
SELECT id,
       embedding <-> '[0.12, 0.34, 0.56]'::vector AS distance
FROM items
ORDER BY embedding <-> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

CREATE INDEX items_embedding_l2_hnsw_idx
ON items USING hnsw (embedding vector_l2_ops);
```

### 2.3. Inner product

Inner product (dot product) is:

\[
a\cdot b=\sum_{i=1}^{n}a_i b_i
\]

For vectors normalized to unit length, inner product relates directly to cosine similarity. In that case, maximizing inner product yields the same ordering as maximizing cosine similarity. pgvector provides the `<#>` operator returning the negative inner product so PostgreSQL can use an ascending index scan.

```sql
SELECT id,
       (embedding <#> '[0.12, 0.34, 0.56]'::vector) * -1 AS inner_product
FROM items
ORDER BY embedding <#> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;

CREATE INDEX items_embedding_ip_hnsw_idx
ON items USING hnsw (embedding vector_ip_ops);
```

Do not choose inner product merely because it can be fast. If vectors are unnormalized, vector magnitude affects the dot product and rankings may differ from cosine. Document vectors and query vectors must be processed consistently according to the model's configuration.

### 2.4. Choosing a metric per the embedding model contract

| Scenario | Initial choice |
|---|---|
| Model or benchmark specifies cosine similarity | `COSINE_DISTANCE` |
| Model was designed and evaluated with L2 | `EUCLIDEAN_DISTANCE` |
| Vectors are normalized and model/workload suits dot product | `NEGATIVE_INNER_PRODUCT` |
| No evidence yet on which metric performs best | Start with cosine, then benchmark on a representative query set |

No single metric is best for every embedding model. Use the same metric during offline evaluation and live queries. If you change metrics, create the matching index/operator class and recalibrate thresholds because distance scales differ.

## 3. Exact nearest-neighbor search

Without an ANN index on the vector column, pgvector can perform exact nearest-neighbor search. PostgreSQL computes distances under the selected metric and ranks rows satisfying the query predicates.

Advantages:

- Returns the exact top K for the metric and query conditions.
- Serves as ground truth to measure recall of HNSW or IVFFlat.
- Requires no building or maintaining a separate ANN structure.
- Fits small datasets, strict recall requirements, or workloads with highly selective filters.

The limitation is that distance calculation cost scales with the number of candidate vectors examined. At millions of vectors, exact search can consume substantial CPU and incur high latency without sufficiently selective filters or adequate hardware.

### Configuring exact search in Spring AI

To prevent `PgVectorStore` from creating an ANN index, set `index-type: NONE`:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: NONE
        distance-type: COSINE_DISTANCE
        dimensions: 1536
```

`NONE` means no HNSW/IVFFlat nearest-neighbor index is created for vectors. PostgreSQL can still use regular indexes on metadata columns or other filter predicates. Exact search can also leverage parallel query execution depending on the execution plan and PostgreSQL configuration.

### Exact search SQL for verification

```sql
SELECT id,
       embedding <=> '[0.12, 0.34, 0.56]'::vector AS distance
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 5;
```

These results serve as the reference top K when comparing against ANN search. When benchmarking, keep the query, filter, metric, and dataset identical across runs.

## 4. HNSW: multi-layer graph search

HNSW (Hierarchical Navigable Small World) organizes vectors into a multi-layer graph. Upper layers have sparser nodes for fast traversal across the space; lower layers contain denser connections to pinpoint neighbors close to the query.

Key characteristics:

- Requires no prior training step on existing data; the index can be created even when the table has no vectors yet.
- Typically delivers strong recall and query latency on common ANN workloads.
- Uses more memory than IVFFlat and index build times are generally longer.
- Incurs graph maintenance overhead as new data is inserted.

Creating an HNSW index for cosine:

```sql
CREATE INDEX items_embedding_hnsw_cosine_idx
ON items USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

### 4.1. HNSW build parameters

| Parameter | pgvector default | Effect when increased |
|---|---:|---|
| `m` | 16 | Increases max connections per layer; can improve recall but enlarges index size and build/update cost |
| `ef_construction` | 64 | Increases candidate count considered during graph construction; usually improves recall but slows builds and inserts |

Start with defaults. Increase `m` or `ef_construction` only when benchmarks show recall falling short of targets and resources permit. Raising both parameters arbitrarily can bloat index size and slow builds without meaningfully improving retrieval quality.

### 4.2. HNSW query parameter

`hnsw.ef_search` controls the dynamic candidate list size during search. pgvector's default is 40. Increasing this value generally improves recall because the query evaluates more candidates, at the expense of higher latency and CPU usage.

You can set it for a single transaction:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

`SET LOCAL` applies only within the current transaction. When calling via Spring JDBC, ensure the configuration statement and the query execute on the same transaction/connection. Do not set a very high value globally for all queries if only specific query classes require high recall.

## 5. IVFFlat: cluster-based vector search

IVFFlat (Inverted File with Flat quantization) partitions vectors into clusters (lists). At query time, the algorithm identifies clusters closest to the query vector and scans only a selected subset of lists rather than the full dataset.

Key characteristics:

- Index build times are faster and memory usage is lower than HNSW in many workloads.
- Requires representative data before building so clustering can learn cluster centroids.
- Quality depends on the number of `lists`, the number of clusters probed (`probes`), and data distribution.
- If data grows or distribution shifts substantially, re-evaluate and potentially rebuild the index.

Unlike HNSW, do not create an IVFFlat index on an empty table or with too little data. Load enough representative data first before creating the index.

### 5.1. IVFFlat build parameters

`lists` is the number of clusters created in the index. The pgvector guide suggests starting points:

| Vectors in table | Initial `lists` value to test |
|---:|---:|
| Up to ~1 million | `rows / 1000` |
| Over ~1 million | `sqrt(rows)` |

These are only starting heuristics. Vector distribution, data size, metric, filters, and real workloads may shift the optimal value. Benchmark on your application's data.

Example creating an IVFFlat cosine index with 100 lists:

```sql
CREATE INDEX items_embedding_ivfflat_cosine_idx
ON items USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

### 5.2. IVFFlat query parameter

`ivfflat.probes` specifies how many lists are scanned during search. Default is 1. Increasing `probes` inspects more candidates and typically improves recall, while increasing query latency.

A starting point suggested by pgvector is `sqrt(lists)`. For example, with 100 lists, test 10 probes and measure.

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

If `probes` equals `lists`, the query checks every cluster and produces exact results; in that case the PostgreSQL planner will not use the IVFFlat index. Raising probes is therefore not a free way to achieve exact recall while retaining ANN index benefits.

## 6. Comparing NONE, HNSW, and IVFFlat

| Criterion | NONE / exact | HNSW | IVFFlat |
|---|---|---|---|
| Search mechanism | Computes exact distance across matching rows | Traverses multi-layer graph | Selects nearby lists and scans vectors inside them |
| Recall | Exact for the metric | Approximate; tunable via `ef_search` | Approximate; tunable via `probes` |
| Query speed | Can be slow on large datasets | Generally strong at high target recall | Can be fast, though recall tradeoff depends on lists/probes |
| Index memory | No ANN index | Typically higher | Typically lower than HNSW |
| Build time | No ANN index to build | Typically slower than IVFFlat | Typically faster than HNSW |
| Create on empty table | No index needed | Supported | Not recommended; needs data for clustering |
| Adding data | No ANN index maintenance | Updates graph | Assigns vectors to existing learned clusters |
| Best suited for | Small datasets, ground-truth benchmarks, strict recall | Query-heavy workloads needing strong recall/latency | Large, relatively stable datasets needing lower index/build cost |

There is no fixed row-count threshold for switching from exact search to ANN. A table with a few hundred thousand vectors may still run exact search well given selective filters and sufficient hardware; another workload may need ANN earlier to meet tight latency targets. Decide based on measurement.

## 7. Configuring metrics and indexes in Spring AI 2.1.0

Spring AI lets you configure `PgVectorStore` through application properties. Example using cosine and HNSW:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: app_user
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
```

Key settings:

| Property | Example values | Meaning |
|---|---|---|
| `spring.ai.vectorstore.pgvector.index-type` | `HNSW`, `IVFFLAT`, `NONE` | Selects nearest-neighbor strategy |
| `spring.ai.vectorstore.pgvector.distance-type` | `COSINE_DISTANCE`, `EUCLIDEAN_DISTANCE`, `NEGATIVE_INNER_PRODUCT` | Selects distance metric |
| `spring.ai.vectorstore.pgvector.dimensions` | `1536` | Dimensionality matching embedding model and vector column |
| `spring.ai.vectorstore.pgvector.initialize-schema` | `false` | Whether the adapter auto-creates schema/index on startup |

In Spring AI 2.1.0, `initialize-schema` defaults to `false`. If managing schemas via migrations, keep it false and create indexes via SQL migrations. If enabling schema initialization, verify the environment and database permissions since the adapter may create extensions, tables, and indexes.

With the standard `vector` type, pgvector supports up to 2,000 dimensions for HNSW and IVFFlat. The extension also provides `halfvec` supporting up to 4,000 dimensions, which uses half-precision storage and requires verifying both schema and adapter compatibility. Do not just change `dimensions` in YAML if the model outputs vectors exceeding the current column/index limits.

To test exact search, simply switch:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: NONE
        distance-type: COSINE_DISTANCE
```

To test IVFFlat, change `index-type` to `IVFFLAT`. When switching index types or metrics on an existing table, check existing indexes and actual schema state. `index-type: NONE` prevents Spring AI from requesting ANN index creation during schema initialization; it does not automatically drop an existing index created manually by migrations or a DBA. Manage dropping/creating indexes through controlled migrations.

## 8. Creating indexes manually by metric

PGvector requires an operator class matching the query metric. Example for cosine:

```sql
CREATE INDEX items_embedding_hnsw_cosine_idx
ON items USING hnsw (embedding vector_cosine_ops);

-- Or use IVFFlat after the table has representative data
CREATE INDEX items_embedding_ivfflat_cosine_idx
ON items USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

Examples for L2 and inner product:

```sql
CREATE INDEX items_embedding_hnsw_l2_idx
ON items USING hnsw (embedding vector_l2_ops);

CREATE INDEX items_embedding_hnsw_ip_idx
ON items USING hnsw (embedding vector_ip_ops);
```

PGvector requires an index for each distance operator class the workload uses. If you only create a cosine index while queries use the L2 operator, the planner cannot use the cosine index for L2 ordering. Creating multiple indexes on the same vector column increases storage footprint and write/update overhead; create indexes only for metrics actually used.

In production, consider `CREATE INDEX CONCURRENTLY` to reduce write blocking during index builds. This statement follows PostgreSQL's specific transaction rules; migration tools may need to execute that migration outside a transaction block. After creating the index, confirm the planner actually uses it via `EXPLAIN`.

## 9. Impact of metadata filters on ANN search

In queries with a `WHERE` clause, pgvector may apply the filter after scanning the ANN index. This is critical for multi-tenant applications or multi-category document stores.

Example query:

```sql
SELECT id, content
FROM items
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

Suppose the filter matches only 10% of records. With HNSW's default `hnsw.ef_search = 40`, only around 4 rows on average may remain after filtering. Consequently, the query may return fewer than `LIMIT 10` results even though the table contains plenty of rows for tenant A.

Mitigations:

- Create B-tree indexes on filter columns like `tenant_id`, `category_id`, or status to give PostgreSQL more execution plan options.
- Tune `hnsw.ef_search` or `ivfflat.probes` to scan more candidates.
- On pgvector 0.8.0+, consider iterative index scans to continue scanning until enough results are found or a scan limit is reached.
- Use partial indexes if filters consistently target a small set of fixed values.
- Use partitioning or separate tables when isolating tenants with high cardinality.

Example enabling iterative scan for HNSW:

```sql
BEGIN;
SET LOCAL hnsw.iterative_scan = strict_order;
SET LOCAL hnsw.ef_search = 100;

SELECT id
FROM items
WHERE tenant_id = 'tenant-a'
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

`strict_order` preserves exact distance ordering among returned candidates. `relaxed_order` can improve recall while permitting slightly out-of-order results; if strict final ordering is required, re-sort in an outer query per pgvector documentation.

For multi-tenant workloads, pgvector notes that other tenants' vectors in a shared approximate index can affect both recall and latency for the current tenant. If strict isolation and per-tenant retrieval quality are crucial, evaluate list partitioning or separate tables. Metadata filters must still be enforced as data and authorization boundaries at the application layer.

## 10. Benchmarking instead of guessing to choose an index

Build a representative query set where each query has a list of relevant documents or an exact top-K baseline. Keep the embedding model, dataset, metric, filters, and `topK` identical when comparing NONE, HNSW, and IVFFlat.

### 10.1. Capturing exact results as ground truth

You can run exact search by configuring `index-type: NONE` on a benchmark copy of the data. For a table that already has an ANN index, the pgvector README notes you can disable index scans within a transaction to measure exact results:

```sql
BEGIN;
SET LOCAL enable_indexscan = off;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;

COMMIT;
```

This generates reference results during benchmarking; verify the actual query plan is an exact scan. Do not use this in normal production queries when your goal is to leverage an ANN index.

### 10.2. Measuring recall and latency

Given the exact result set `E_K` and the ANN result set `A_K`, compute:

\[
Recall@K=\frac{|A_K\cap E_K|}{|E_K|}
\]

For example, if exact search returns 10 IDs and HNSW returns 9 IDs matching the exact top 10, Recall@10 is 0.9. This measures how well ANN preserves exact neighbors in the top K.

Beyond recall, measure:

- P50 and P95 query latency.
- Throughput under representative concurrency.
- Index size and RAM working set.
- Index build time and CPU/RAM usage during builds.
- Insert/upsert throughput and impact on write workloads.
- Empty-result rate or under-filled result counts when metadata filters apply.
- End-to-end RAG quality, such as citation correctness and answer groundedness.

### 10.3. Inspecting query plans

Use:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM items
ORDER BY embedding <=> '[0.12, 0.34, 0.56]'::vector
LIMIT 10;
```

Verify whether PostgreSQL uses the expected index, how many rows are scanned, buffer hits/reads, and execution time. If the planner selects a sequential scan, that is not necessarily an error: on small tables or highly selective filters, an exact scan can be cheaper than an ANN index.

## 11. Choosing in real-world scenarios

| Scenario | Option to try first | Rationale and what to measure |
|---|---|---|
| Prototype, small dataset, need exact results | `NONE` | Simple, exact recall; measure whether latency meets targets |
| Need ground truth to evaluate ANN | `NONE` or exact query | Serves as reference set for Recall@K |
| Query-heavy app needing low latency and high recall | HNSW | Often offers strong speed/recall tradeoff; measure memory and build time |
| Large, mostly static dataset wanting lighter index builds | IVFFlat | Uses less memory and builds faster in many cases; requires training data and tuning lists/probes |
| Highly selective metadata filters or multi-tenant | Exact + B-tree, partitioning, or ANN iterative scan | Prevents ANN from scanning too few candidates before filtering |
| Continuous write workload | Benchmark both HNSW and IVFFlat with insert/update rates | HNSW incurs graph update overhead; IVFFlat requires monitoring cluster distribution |
| Recall is a strict requirement | Exact search or ANN with benchmark-proven recall | Do not rely on ANN blindly without quantifying acceptable miss rates |

These are starting guidelines, not rigid row-count rules for picking indexes. Optimal configuration depends on vector size, embedding distribution, hardware, concurrency, filters, and application quality targets.

## 12. Common configuration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Choosing a metric different from the evaluation metric | Top K and thresholds no longer align with benchmarks | Align metrics between offline evaluation and production |
| Creating an index with the wrong operator class | PostgreSQL cannot use the index for the query operator | Use `vector_cosine_ops`, `vector_l2_ops`, or `vector_ip_ops` accordingly |
| Using inner product on unnormalized vectors assuming it equals cosine | Rankings shift due to vector magnitude | Verify normalization and model contract |
| Creating IVFFlat before data is loaded | Clusters fail to represent the true vector distribution | Load representative data first, then create the index |
| Picking `lists` or `probes` by formula without benchmarking | Recall or latency fails requirements | Use heuristics as starting points and measure |
| Setting `ef_search`/`probes` too high | Slow queries and high CPU usage | Tune to target recall and latency percentiles |
| Overlooking how filters reduce ANN result counts | Queries return fewer than `topK` results | Tune iterative scans, filter indexes, or partitioning |
| Assuming Spring AI defaults to exact search | In practice `PgVectorStore` defaults to HNSW | Verify `index-type` and actual schema indexes |
| Changing dimensions while keeping old columns/indexes | Errors when writing or searching vectors | Recreate schema/index and re-embed for new dimensions |
| Creating unnecessary extra indexes | Wastes storage and increases write cost | Create indexes only for metrics and workloads actually used |

## 13. Checklist before deploying PGvector indexes

- [ ] Confirmed the embedding model and appropriate metric.
- [ ] Query embeddings and document embeddings share the same model, dimensions, and normalization.
- [ ] Selected exact, HNSW, or IVFFlat based on recall/latency needs.
- [ ] Index operator class matches the distance operator.
- [ ] If using IVFFlat, the table has enough representative data before index creation.
- [ ] Tuned `m`, `ef_construction`, `ef_search` or `lists`, `probes` via benchmarks.
- [ ] Verified the impact of metadata filters and tenant distribution on recall.
- [ ] Evaluated iterative scans, partial indexes, or partitioning for selective filters.
- [ ] Compared ANN top K against exact top K on a reference query set.
- [ ] Measured P50/P95 latency, throughput, index size, build time, and write overhead.
- [ ] Verified query plans using `EXPLAIN (ANALYZE, BUFFERS)`.
- [ ] Defined index rebuild procedures for metric, dimension, or embedding model changes.
- [ ] Controlled migrations and index creation timing in production.

Choosing the right distance metric ensures vectors are ranked according to the embedding model's semantics. Choosing the right index balances recall, latency, memory, and write overhead. With PGvector, keep exact search as a measurement baseline, start with HNSW for query workloads needing high recall, consider IVFFlat when build time or memory is constrained, and refine using benchmark data and actual query plans.

## 14. References

- [Spring AI 2.1.0 — PGvector Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): `index-type`, `distance-type`, dimensions, auto-configuration, and `PgVectorStore` builder.
- [pgvector — Official README](https://github.com/pgvector/pgvector): exact/approximate search, distance operators, HNSW, IVFFlat, filtering, iterative scans, and recall benchmarking.
- [pgvector — HNSW index options](https://github.com/pgvector/pgvector#hnsw): `m`, `ef_construction`, `ef_search`, and tuning tradeoffs.
- [pgvector — IVFFlat index options](https://github.com/pgvector/pgvector#ivfflat): `lists`, `probes`, pre-index data requirements, and improving recall.
- [pgvector — Filtering and multitenancy](https://github.com/pgvector/pgvector#filtering): post-ANN filter impact, iterative scans, partial indexes, and partitioning.
