# HNSW principles and balancing memory, index build time, and recall

As the number of embeddings grows, sequentially scanning all vectors to find nearest neighbors can slow down queries. PGvector supports HNSW (Hierarchical Navigable Small World), an ANN (Approximate Nearest Neighbor) index that uses a multi-layer graph to find vectors close to a query without comparing against every vector in the table.

HNSW typically delivers a better speed-recall trade-off than IVFFlat, but requires more memory and longer index build times. Its quality and cost depend on three key parameters: `m`, `ef_construction`, and `ef_search`. In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, you need to understand each parameter's role, how PGvector builds and searches the graph, and how to measure recall to choose settings suited to your actual data and load.

## 1. Why is a vector index needed?

A query is converted into a vector by `EmbeddingModel`. The system needs to find stored vectors close to the query vector according to a metric such as cosine distance, L2 distance, or inner product.

Without an ANN index, PGvector performs exact nearest-neighbor search: computing distances against all matching vectors and sorting to take the top-k. This approach achieves full recall under the chosen metric, but cost grows with the number of vectors and dimensions.

HNSW builds a graph structure so only a subset of vectors is visited during search. It reduces work compared to a full scan, at the cost of potentially skipping some nearest neighbors. Therefore, ANN results can differ from exact search results. This is a trade-off between speed and recall, not a data error.

| Search method | How it works | Characteristics |
|---|---|---|
| Exact search (`index-type: NONE`) | Compares against all matching vectors | Full recall, time grows with dataset size |
| HNSW | Traverses a multi-layer graph and expands a bounded candidate set | Fast queries, typically good recall, index requires more memory and build time |
| IVFFlat | Partitions vectors into lists and searches only a subset of lists near the query | Fast build, less memory than HNSW, requires training on data and tuning `lists`/`probes` |

HNSW is suitable when low-latency queries and high nearest-neighbor quality are needed over large vector sets. For smaller datasets, exact search can be fast enough and serves as a useful baseline to measure HNSW recall.

## 2. HNSW multi-layer graph principle

HNSW organizes vectors into a hierarchical graph:

- The lowest layer contains all data points and has denser connections.
- Upper layers are sparser, containing a randomly selected subset of points.
- Connections in upper layers allow rapid traversal across broad regions of vector space.
- Connections in lower layers refine the path toward neighbors close to the query.

During search, the algorithm starts from an entry point at the highest layer. It repeatedly moves to a neighbor with a better distance to the query; when no improvement is found, it descends to the next layer and continues searching. At the lowest layer, it expands a candidate list to select the closest results.

```mermaid
flowchart TD
    Q[Query vector] --> L2[Upper layer: fewer nodes, long hops]
    L2 --> L1[Middle layer: narrows search region]
    L1 --> L0[Layer 0: many nodes, refines neighbors]
    L0 --> R[Top-k nearest vectors]
```

This is a conceptual model for understanding the search process. Internal structural details and neighbor selection logic are implemented inside pgvector; applications control quality and cost primarily through HNSW parameters.

## 3. Three key parameters

HNSW in pgvector has three parameters that commonly need tuning:

| Parameter | When applied | pgvector default | Primary role |
|---|---|---:|---|
| `m` | During graph creation | 16 | Maximum number of connections per node per layer |
| `ef_construction` | During graph construction | 64 | Candidate list width used to select links at build time |
| `ef_search` | During queries | 40 | Candidate list width examined during search |

Default values are a reasonable starting point. Raising parameters does not always improve the system: the index may become larger, builds slower, queries heavier, or memory usage higher. Tune one parameter at a time and measure on real data.

## 4. m: graph connectivity density

`m` caps the number of connections each node can retain per layer. You can think of `m` as the number of links a data point can use to reach neighboring points.

When increasing `m`:

- The graph gains more edges, creating more paths across vector regions.
- The index generally grows larger and requires more memory.
- Index creation and vector insertion can take longer.
- Recall and query speed can improve because the algorithm has more paths to explore the space.

When decreasing `m`, the index is smaller and may build faster, but a sparser graph can reduce the ability to locate true neighbors at a given `ef_search`.

Example creating a cosine index with `m = 16`:

```sql
CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

If benchmarks show recall still falls short even after increasing `ef_search`, you can try raising `m` to 24 or 32, recreating the index, and re-measuring. These are experimental values, not mandatory settings for every corpus.

## 5. ef_construction: graph quality at build time

`ef_construction` is the size of the dynamic candidate list considered when adding a node and choosing links for the graph. A larger value gives the algorithm more options to form useful connections.

Increasing `ef_construction` generally:

- Improves graph quality and achievable recall at query time.
- Increases index creation time.
- Makes inserts into the index more expensive.
- Can increase resource requirements during the build phase.

The default is 64. If recall remains low after tuning `ef_search`, try `ef_construction` of 96, 128, or 200 and compare. Setting it too high can substantially prolong builds with diminishing recall returns.

```sql
CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 128);
```

`ef_construction` only affects graph construction and structure updates; it does not set the candidate count per query. The query-time parameter is `ef_search`.

## 6. ef_search: recall and latency at query time

`ef_search` is the size of the dynamic candidate list used when searching for nearest neighbors. The pgvector default is 40.

Increasing `ef_search` causes the algorithm to explore more candidates:

- Recall typically rises because more neighborhoods are inspected.
- Latency and per-query work increase.
- Working memory per query may increase.
- Post-filter eligible result count may increase, though not guaranteed if scan limits or data do not match.

The direct SQL example below uses an illustrative `items` table with an `embedding vector(3)` column for short, readable vectors. For your application's `vector_store` table, the query vector must have the exact dimensionality required by the column and `EmbeddingModel` (for example, 1536):

```sql
CREATE TABLE items (
    id bigserial PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(3)
);
```

Example setting `ef_search` to 100 for the session:

```sql
SET hnsw.ef_search = 100;

SELECT id, content
FROM items
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;
```

For an individual query, use `SET LOCAL` inside a transaction to avoid altering settings for other requests sharing the connection:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM items
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;

COMMIT;
```

Avoid setting a very high `ef_search` globally if only certain flows demand high recall. You can use a lower value for interactive searches needing low latency and a higher value for offline tasks or queries requiring high coverage.

## 7. Balancing memory

HNSW requires memory for both vectors and graph edges. Vector size is only part of the total index; link counts and graph structures add overhead.

With pgvector's `vector` type, each vector occupies approximately `4 × dimensions + 8` bytes for vector data. For instance, a 1536-dimensional vector takes about 6,152 bytes before accounting for tuples, metadata, and the HNSW graph. With 100,000 vectors, the vector portion alone is roughly 615 MB (decimal); the HNSW index requires additional memory for links and internal structures.

Ways to control memory:

- Keep `m` moderate; increase only when benchmarks show recall needs improvement.
- Consider `halfvec` if reduced numerical precision is acceptable and fits your model/application; half-precision types can shrink vector and index size.
- Monitor index size using `pg_relation_size`.
- Ensure sufficient RAM remains for PostgreSQL, caches, connections, and other workloads.
- Avoid raising `maintenance_work_mem` to levels that exhaust machine memory during index creation.

Checking index size:

```sql
SELECT pg_size_pretty(
    pg_relation_size('vector_store_embedding_hnsw')
) AS hnsw_index_size;
```

Actual size depends on vector count, dimensions, `m`, vector type, and pgvector version. Do not rely on a single fixed multiplier to estimate HNSW size across all corpora.

## 8. Optimizing index build time

HNSW does not have a training step like IVFFlat, so the index can be created even when the table is empty. However, for a large initial corpus load, loading data first and then creating the index is usually faster than creating an empty index and maintaining it on every insert.

Factors affecting build time:

1. Vector count and dimensionality.
2. Values of `m` and `ef_construction`.
3. `maintenance_work_mem` and available physical RAM.
4. Number of parallel maintenance workers allowed by PostgreSQL and actually launched.
5. Ordering of data loading and index creation.

PGvector can emit notices when the graph no longer fits in `maintenance_work_mem`; when that happens, builds slow down noticeably. You can increase maintenance memory for the index-creation session if the server has spare RAM:

```sql
SET maintenance_work_mem = '4GB';
SET max_parallel_maintenance_workers = 4;

CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

This is only an example. Choose `maintenance_work_mem` according to your server's RAM and concurrent workloads; do not copy `4GB` onto a low-memory server. Raising the worker limit also does not guarantee PostgreSQL will use every requested worker; observe actual behavior.

Tracking index creation progress:

```sql
SELECT
    phase,
    round(100.0 * blocks_done / NULLIF(blocks_total, 0), 1) AS percent_done
FROM pg_stat_progress_create_index;
```

For HNSW, typical phases are `initializing` and `loading tuples`. If creating an index on a production table receiving writes, consider `CREATE INDEX CONCURRENTLY` to minimize write blocking; concurrent builds have their own limitations and cannot run inside a transaction block. Check how your migration tool handles transactions before using it.

## 9. Configuring HNSW in Spring AI PgVectorStore

Spring AI provides properties to choose index type, distance type, and dimensions. Example:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
        max-document-batch-size: 10000
```

`index-type: HNSW` chooses HNSW instead of `IVFFlat` or `NONE`. `distance-type` must match the index's operator class; `dimensions` must match the output of `EmbeddingModel`. Schema initialization is disabled by default in current Spring AI versions.

Spring AI configures the index type via `index-type`; pgvector-specific options like `m`, `ef_construction`, and `ef_search` are native extension options. If you need to fine-tune `m` and `ef_construction`, manage DDL through migrations or separate SQL and set `initialize-schema: false`, ensuring tables and indexes are properly created before the application starts. For `ef_search`, set the GUC at session or transaction level based on workload.

Example migration DDL creating an HNSW index with custom parameters:

```sql
CREATE INDEX vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops)
WITH (m = 24, ef_construction = 128);
```

Do not enable schema initialization if the integration would attempt to create a default index conflicting with your migration-managed index. Before deploying, verify the exact table, column, dimensions, and operator class.

## 10. Setting per-request ef_search in Spring

If `ef_search` needs to vary per query, you can issue `SET LOCAL` inside a transaction. The example below assumes `JdbcTemplate` and `PgVectorStore` share the same `DataSource` and transaction manager so that `SET LOCAL` and the vector query execute on the same transaction/connection:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class KnowledgeSearchService {

    private final JdbcTemplate jdbcTemplate;
    private final VectorStore vectorStore;

    public KnowledgeSearchService(
            JdbcTemplate jdbcTemplate,
            VectorStore vectorStore) {
        this.jdbcTemplate = jdbcTemplate;
        this.vectorStore = vectorStore;
    }

    @Transactional(readOnly = true)
    public List<Document> searchHighRecall(String query) {
        jdbcTemplate.execute("SET LOCAL hnsw.ef_search = 100");

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`SET LOCAL` only applies to the current transaction. If `JdbcTemplate` and `PgVectorStore` use separate datasources, or the query executes outside that transaction, the setting will not apply. Never concatenate arbitrary user input into SQL statements; use server-allowed preset levels.

## 11. Combining HNSW with metadata filters

In pgvector, filters on an ANN query may be applied after HNSW has scanned part of the graph. For instance, if `tenant_id = 10` matches only 10% of rows, `ef_search = 40` may return around four matching rows on average even when `topK` requests ten results.

Since pgvector 0.8.0, iterative index scans can continue scanning further when filters leave too few results:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;
SET LOCAL hnsw.iterative_scan = strict_order;

SELECT id, content
FROM items
WHERE metadata ->> 'tenantId' = 'acme'
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;

COMMIT;
```

`strict_order` keeps results strictly ordered by distance. `relaxed_order` can improve recall while allowing results slightly out of distance order; if used, you can re-sort final results by distance.

You can cap extra scanning via `hnsw.max_scan_tuples` and scan memory via `hnsw.scan_mem_multiplier`. If filters are highly selective or there are many tenants, consider B-tree indexes on metadata, partial HNSW indexes, or partitioning by tenant. Sharing a single HNSW index across many tenants can cause other tenants' vectors to affect recall and speed for the active tenant.

## 12. Choosing a configuration by objective

There is no single optimal set of HNSW parameters for every dataset. Choose according to operational constraints and retrieval requirements:

| Objective | Tuning direction | Trade-off to watch |
|---|---|---|
| Reduce index memory | Keep `m` lower, consider `halfvec` | Recall may drop or numerical precision may change |
| Increase recall without rebuilding | Increase `ef_search` | Query latency and memory increase |
| Improve graph quality | Increase `ef_construction` | Slower builds and inserts |
| Increase graph connectivity | Increase `m` | Larger index, costlier builds and inserts |
| Shorten initial build | Bulk-load first, sufficient `maintenance_work_mem`, appropriate parallel workers | Requires RAM and maintenance window during creation |
| Reduce missing results after filtering | Increase `ef_search`, enable iterative scans, design filter indexes/partitions | May increase scanning and latency |

A practical tuning sequence:

1. Run exact search on a sample set to generate reference results.
2. Create HNSW with defaults `m=16`, `ef_construction=64`.
3. Test different `ef_search` levels and measure recall/latency.
4. If recall remains low or the recall-latency curve falls short, try increasing `ef_construction` or `m`, rebuild the index, and re-measure.
5. Measure index size, build time, insert rate, and RAM usage.
6. Repeat benchmarks with metadata filters and production-like workloads.

Changing one parameter group at a time makes it clear where improvements come from. Save configurations alongside benchmark outputs for comparison and rollback.

## 13. Measuring recall against exact search

ANN recall should be measured by comparing HNSW results with exact nearest-neighbor search over the same data, query vector, metric, and filter.

Example generating exact results by disabling index scans inside a transaction:

```sql
BEGIN;
SET LOCAL enable_indexscan = off;

SELECT id
FROM items
ORDER BY embedding <=> '[0.12, -0.08, 0.31]'::vector
LIMIT 10;

COMMIT;
```

Then run the same query with HNSW normally and compare the ID sets:

\[
Recall@k = \frac{|ANN_k \cap Exact_k|}{k}
\]

For example, if exact search returns 10 IDs and HNSW finds 9 of them, `Recall@10 = 0.9`. This measures overlap with exact results, not a complete evaluation of semantic document relevance. Combine it with qrels and retrieval metrics such as Precision@k, MRR, or nDCG.

Measure across many representative queries, including short/long queries, diverse topics, different tenants, and varied filters. Report average recall alongside p50/p95 latencies rather than relying on a single favorable query.

## 14. Monitoring and maintaining HNSW

After deployment, monitor:

- **Index size:** HNSW index footprint and growth rate relative to chunk count.
- **Build time:** create/rebuild duration and progress in `pg_stat_progress_create_index`.
- **Query latency:** p50, p95, p99 broken down by `topK`, `ef_search`, and filters.
- **Recall:** comparison against exact search on a benchmark query set.
- **Insert/update/delete:** ingestion latency, WAL volume, and index maintenance time.
- **Memory:** PostgreSQL RAM, cache hit rates, and memory pressure under concurrent queries.

Vacuuming HNSW can be time-consuming. pgvector documentation recommends considering `REINDEX INDEX CONCURRENTLY` before `VACUUM` when index maintenance needs to be sped up. For major changes in model, dimensions, or graph settings, build a new index, benchmark it, and shift traffic on a planned schedule rather than tweaking production blindly.

## 15. Common errors

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Very large index | High `m`, many vectors, or high vector dimensions | Measure index size; try lowering `m` or using half precision if appropriate |
| Index build takes too long | Graph exceeds `maintenance_work_mem`, high `ef_construction`, or row-by-row inserts | Bulk-load first, check memory and parallel workers |
| Low recall | Low `ef_search` or under-connected graph | Increase `ef_search`; if still low, try higher `m`/`ef_construction` and rebuild |
| Latency spikes | `ef_search` too high or oversized graph | Measure p95; classify requests and set `ef_search` levels per workload |
| Filters return too few results | Filter applied after ANN scan | Increase `ef_search`, enable iterative scans, or partition/index filters |
| Query does not use HNSW | Missing ascending `ORDER BY` distance operator or `LIMIT`, metric/opclass mismatch | Inspect SQL and `EXPLAIN (ANALYZE, BUFFERS)` |
| HNSW build causes RAM pressure | `maintenance_work_mem` set beyond machine capacity | Lower memory setting, schedule builds, and monitor server |

## 16. Conclusion

HNSW is an ANN index based on a multi-layer graph. `m` controls connectivity and much of the graph size trade-off; `ef_construction` controls candidate search breadth during build; `ef_search` controls search breadth at query time. Raising these values can improve recall while increasing memory, build time, or latency. Start with defaults, measure recall against exact search, and then tune one parameter at a time toward your goal. With PGvector and Spring AI, select `index-type: HNSW`, manage custom DDL when needed, set `ef_search` per transaction, and test metadata filter effects separately to balance recall with operational cost.

## Official references

- [Spring AI PGvector VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [pgvector — HNSW Index Options, Query Options and Build Time](https://github.com/pgvector/pgvector#hnsw)
- [pgvector — Filtering and Iterative Index Scans](https://github.com/pgvector/pgvector#iterative-index-scans)
- [pgvector — Monitoring and Recall](https://github.com/pgvector/pgvector#monitoring)
