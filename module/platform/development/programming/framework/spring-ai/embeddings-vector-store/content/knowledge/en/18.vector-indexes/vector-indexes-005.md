# Separating index build parameters from query-time tuning parameters

In pgvector, a vector index helps PostgreSQL find nearest neighbors faster by trading off some accuracy for speed. When using HNSW or IVFFlat, two parameter groups must be managed separately: parameters that determine the index structure at build time and parameters that control search effort per query.

Distinguishing these two groups prevents a common configuration mistake: changing `ef_search` or `probes` and expecting the index structure to change, or rebuilding an index just to boost recall for a specific subset of requests requiring high precision. In Spring AI, `PgVectorStore` provides a common search abstraction, while pgvector-specific parameters are controlled at the PostgreSQL layer.

## 1. Exact search and approximate search

Without an ANN index, pgvector performs exact nearest-neighbor search: PostgreSQL computes distances over the entire matching vector set and returns the closest results. This delivers full recall with respect to the chosen metric and queried data, though cost increases with vector count.

Once HNSW or IVFFlat is created, queries switch to approximate nearest-neighbor (ANN) search. The index finds a candidate subset near the query vector instead of running an exact comparison against every vector. ANN typically reduces latency on large datasets, at the risk of missing some true nearest neighbors.

| Search method | Mechanism | Advantages | Trade-offs |
|---|---|---|---|
| Exact (`NONE`, no ANN index) | Compares all eligible vectors | Exact recall; useful as ground truth | Slow when vector count is large |
| HNSW | Traverses a multi-layer graph | Typically good recall/latency; no index training step required | Higher RAM usage and build time |
| IVFFlat | Partitions vectors into lists/clusters, scans only a few lists near the query | Fast build, less memory than HNSW | Needs data to train clustering; recall depends on `probes` |

pgvector currently supports HNSW and IVFFlat for ANN. Spring AI's `PgVectorStore` lets you choose `NONE`, `HNSW`, or `IVFFlat` via `index-type`. <https://github.com/pgvector/pgvector> <https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html>

## 2. Build-time parameter group vs. query-time parameter group

Key parameters for both index types:

| Index | Build-time parameter | Meaning | Query-time parameter | Meaning |
|---|---|---|---|---|
| HNSW | `m` | Maximum connections per node per graph layer | `hnsw.ef_search` | Dynamic candidate list size during search |
| HNSW | `ef_construction` | Candidate list size during graph construction | `hnsw.iterative_scan`, `hnsw.max_scan_tuples`, `hnsw.scan_mem_multiplier` | Controls iterative scanning and resource limits during queries on supported pgvector versions |
| IVFFlat | `lists` | Number of clusters/lists used to partition vectors | `ivfflat.probes` | Number of lists scanned for a query |
| IVFFlat | `lists` | Clustering structure persisted in the index | `ivfflat.iterative_scan`, `ivfflat.max_probes` | Controls iterative scanning and maximum lists at query time on supported versions |

Build-time parameters are baked into the index structure. Changing `m`, `ef_construction`, or `lists` requires recreating the index with the new options. Query-time parameters are PostgreSQL runtime settings (GUCs); they can vary per session or transaction without rebuilding the index.

## 3. HNSW: m and ef_construction at index build time

HNSW builds a multi-layer graph. Each vector is a node, and edges link nodes to neighbors chosen during construction.

### `m`

`m` defines the maximum number of connections per node per layer. The pgvector default is 16.

- Increasing `m` produces a denser graph, supporting better search and recall for certain workloads.
- In return, the index becomes larger, uses more RAM, and can take longer to build and update.
- Decreasing `m` saves memory, but may reduce the ability to locate suitable neighbors.

### `ef_construction`

`ef_construction` is the dynamic candidate list size during graph construction. The default is 64.

- Raising this value lets the build evaluate more candidates, usually improving graph quality and recall.
- Index builds and point insertions may become slower.
- Lowering this value speeds up index creation, potentially lowering graph quality.

Example creating an HNSW index for cosine distance:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_hnsw_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 24, ef_construction = 128);
```

`vector_cosine_ops` must match the cosine distance operator used by queries. Use `vector_l2_ops` for L2 distance and `vector_ip_ops` for inner product. Changing `m` or `ef_construction` requires creating a new index or dropping and recreating the existing one. The two example values above are starting points for benchmarking, not universal optimal defaults.

HNSW can be created on an empty table because it does not require cluster training. However, on large tables, build time and required RAM can be substantial. Track progress with `pg_stat_progress_create_index` and avoid raising `maintenance_work_mem` high enough to exhaust server memory.

## 4. HNSW: ef_search at query time

`hnsw.ef_search` controls the size of the dynamic candidate list inspected during search. The pgvector default is 40.

- Increasing `ef_search` generally improves recall because the algorithm considers more candidates.
- In return, queries process more candidates, increasing latency and CPU usage.
- Decreasing `ef_search` typically speeds up queries at a higher risk of missing nearest neighbors.

Example setting it for a session:

```sql
SET hnsw.ef_search = 100;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;
```

`ef_search` does not alter the HNSW graph and does not require rebuilding the index. It only changes how many candidates a query examines. If one request needs high recall while another prioritizes latency, different values can be applied per transaction.

## 5. IVFFlat: lists at index build time

IVFFlat partitions vector space into multiple lists (clusters). At query time, the system identifies lists near the query vector and scans only a subset of them.

`lists` is the number of clusters created in the index. It is a build-time parameter, not the number of lists scanned per query.

- Increasing `lists` creates more, smaller clusters. This can reduce the number of vectors scanned if queries pick only a few lists, while making clustering more complex.
- Decreasing `lists` creates fewer, larger clusters. Each list holds more vectors, and queries may need to scan more vectors.
- Choosing too many lists relative to data size can yield poor clustering quality or leave many lists empty.

pgvector gives a starting heuristic: up to roughly 1 million rows, start around `rows / 1000`; for larger datasets, try `sqrt(rows)`. This is a starting point for benchmarking, not an optimal formula for all vector distributions.

Example:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_ivfflat_idx
    ON ai.vector_store
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 200);
```

Unlike HNSW, IVFFlat requires data to train clusters. Load a representative dataset before creating the index. Changing `lists` requires recreating the index to re-cluster vectors into the new list count.

## 6. IVFFlat: probes at query time

`ivfflat.probes` controls how many lists are scanned during a query. The default is 1.

- Increasing `probes` allows queries to examine more clusters, typically improving recall.
- In return, more vectors must be evaluated, increasing latency and CPU usage.
- When `probes` equals `lists`, all clusters may be scanned for exact nearest-neighbor behavior; in that case, the planner skips the IVFFlat index.

Example:

```sql
SET ivfflat.probes = 10;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;
```

`probes` does not change the cluster assignments stored in the index. It can be raised or lowered per query without rebuilding the IVFFlat index.

## 7. Comparison table: build-time vs. query-time

| Parameter | Category | pgvector default | When increased | Requires index rebuild? |
|---|---|---:|---|---|
| HNSW `m` | Build-time | 16 | Denser graph, potential recall gain; higher RAM and build time | Yes |
| HNSW `ef_construction` | Build-time | 64 | Build evaluates more candidates; slower build/insert | Yes |
| HNSW `ef_search` | Query-time | 40 | Usually increases recall; increases latency | No |
| IVFFlat `lists` | Build-time | No single universal default; chosen at creation | Increases cluster count; affects clustering quality and list size | Yes |
| IVFFlat `probes` | Query-time | 1 | Scans more clusters, usually raising recall and latency | No |

Do not compare `ef_search = 100` directly against `probes = 100`: the two parameters count completely different candidate units. They can only be compared through measured recall, latency, and resource usage on the same query set.

## 8. Setting query-time parameters per transaction

In systems using a connection pool, avoid setting `SET hnsw.ef_search = ...` or `SET ivfflat.probes = ...` at the session level before returning the connection to the pool. Session state can linger when the connection is handed to the next request.

Prefer `SET LOCAL` inside a transaction. PostgreSQL automatically restores the previous value when the transaction ends:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;

COMMIT;
```

For IVFFlat, substitute:

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;

SELECT id, content
FROM ai.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;

COMMIT;
```

`SET LOCAL` is valid only within the current transaction. If executed outside an explicit transaction, the value will not persist for a subsequent standalone query. This is especially important when using Spring `JdbcTemplate` and a connection pool.

## 9. Applying query-time settings in Spring AI

Spring AI's `SearchRequest` provides query text, `topK`, similarity threshold, and metadata filters. It has no portable attribute to set `hnsw.ef_search` or `ivfflat.probes`. These are PostgreSQL GUCs and must be configured at the JDBC/transaction layer.

Example using `TransactionTemplate` and `JdbcTemplate` to raise `hnsw.ef_search` for a single query:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class TunedVectorSearchService {

    private final JdbcTemplate jdbcTemplate;
    private final TransactionTemplate transactionTemplate;
    private final VectorStore vectorStore;

    public TunedVectorSearchService(
            JdbcTemplate jdbcTemplate,
            PlatformTransactionManager transactionManager,
            VectorStore vectorStore) {
        this.jdbcTemplate = jdbcTemplate;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.vectorStore = vectorStore;
    }

    public List<Document> searchWithHighRecall(String query, int efSearch) {
        if (efSearch < 1 || efSearch > 500) {
            throw new IllegalArgumentException("efSearch must be between 1 and 500");
        }

        return transactionTemplate.execute(status -> {
            jdbcTemplate.queryForObject(
                "select set_config('hnsw.ef_search', ?, true)",
                String.class,
                Integer.toString(efSearch)
            );

            return vectorStore.similaritySearch(
                SearchRequest.builder()
                    .query(query)
                    .topK(10)
                    .build()
            );
        });
    }
}
```

The third argument of `set_config` is `true`, making the setting local to the transaction. `TransactionTemplate` must share the same transaction manager and `DataSource` as the `JdbcTemplate` used by `PgVectorStore` so JDBC operations inside the transaction participate on the same Spring-managed connection. If the store uses a different `DataSource` or the query runs on another thread/connection, the setting will not apply to the search SQL.

For IVFFlat, change the setting name to `ivfflat.probes`:

```java
jdbcTemplate.queryForObject(
    "select set_config('ivfflat.probes', ?, true)",
    String.class,
    Integer.toString(probes)
);
```

Allow only values within a validated application configuration range. Never accept arbitrary GUC names from clients. If using `@Transactional`, `set_config(..., true)` and `vectorStore.similaritySearch(...)` must run in the same transaction and under the same transaction manager.

## 10. Configuring index type in Spring AI

Spring Boot auto-configuration for PGvector includes these properties:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        initialize-schema: false
```

`index-type` selects `NONE`, `IVFFlat`, or `HNSW` for vector store configuration. `distance-type` defines the distance metric, such as cosine distance. These properties do not correspond to detailed parameters like `m`, `ef_construction`, `ef_search`, `lists`, or `probes`.

In the standard Spring AI PGvector property set, there are no portable Spring Boot properties such as `spring.ai.vectorstore.pgvector.hnsw.ef-search` or `...ivfflat.probes`. Do not invent those keys and expect auto-configuration to apply them.

When you need control over build-time parameters, manage DDL via SQL migrations with `initialize-schema: false` to prevent auto-initialization from creating a default index before your migration creates the tuned index. When tuning query-time parameters, use transaction-local PostgreSQL settings as shown in the JDBC example above.

Example migration creating a custom HNSW index:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_hnsw_idx
    ON public.vector_store
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 24, ef_construction = 128);
```

`CREATE INDEX CONCURRENTLY` cannot run inside a regular transaction block. If using Flyway, configure this migration to run outside a transaction as supported by your Flyway version; otherwise, schedule a maintenance window and run an appropriate `CREATE INDEX` statement.

## 11. Iterative scans when metadata filters yield too few results

An ANN query may find fewer than `topK` documents after a metadata filter discards non-matching candidates. On pgvector 0.8.0 and later, iterative index scans can continue scanning additional candidates until enough results are gathered or a limit is reached.

Example with HNSW:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;
SET LOCAL hnsw.iterative_scan = strict_order;
SET LOCAL hnsw.max_scan_tuples = 20000;
SET LOCAL hnsw.scan_mem_multiplier = 2;
-- Run the vector query with metadata filter here.
COMMIT;
```

With IVFFlat:

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;
SET LOCAL ivfflat.iterative_scan = relaxed_order;
SET LOCAL ivfflat.max_probes = 100;
-- Run the vector query with metadata filter here.
COMMIT;
```

`strict_order` preserves strict distance ordering. `relaxed_order` can improve recall while allowing results slightly out of order; if strict final ordering is required, re-sort by distance in an outer step. Iterative scan settings and associated limits exist only on supported pgvector versions; verify your extension version before using them.

## 12. Evaluating parameters with recall and latency

Do not select parameters from a single test query. Build a representative query set matching your production workload, hold the embedding model, data, filters, distance metric, and `topK` constant, and vary one parameter group at a time.

Evaluation workflow:

1. Generate ground truth via exact search on test data or a table without an ANN index.
2. Build an HNSW/IVFFlat index with a specific build-time configuration.
3. Run the same query set across several `ef_search` or `probes` values.
4. Measure Recall@k against ground truth, p50/p95 latency, CPU, buffer reads, and actual returned counts.
5. Change build-time parameters in a new index and repeat the benchmark.
6. Compare index build time, index size, ingestion speed, and query quality.

Metrics to track:

| Metric | Meaning |
|---|---|
| Recall@k | Fraction of exact top-k neighbors appearing in ANN top-k |
| Latency p50/p95 | Typical query time and tail latency for slower requests |
| Index build time | Time to create/rebuild the index |
| Index size | Index disk footprint and RAM/cache impact |
| Insert throughput | Ingestion rate while the index exists |
| CPU/buffers | PostgreSQL resources consumed during queries |

Example experiment matrix for HNSW:

| Run | m | ef_construction | ef_search |
|---|---:|---:|---:|
| A | 16 | 64 | 40 |
| B | 16 | 128 | 80 |
| C | 24 | 128 | 80 |
| D | 24 | 200 | 120 |

With IVFFlat, you can hold `lists` constant across a benchmark group while varying `probes`, then create a new index with a different `lists` value to measure clustering impact. Avoid changing multiple variables at once if you want to know which parameter caused the difference.

To verify PostgreSQL actually uses the ANN index, inspect the execution plan:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM public.vector_store
ORDER BY embedding <=> '[...]'::vector
LIMIT 10;
```

The planner may choose a sequential scan for small tables, stale statistics, or queries that do not match the operator class. Check the index, operator, filters, and `ANALYZE` before concluding that ANN parameters have no effect.

## 13. Common configuration mistakes

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Raising `ef_search` does not change recall | Planner is not using HNSW or setting is not in the same transaction as the query | Check `EXPLAIN`, connection, and transaction boundaries |
| Changing `m` leaves index behaving identically | `m` is build-time; existing index was not rebuilt | Create a new index with new parameters and verify it is used |
| IVFFlat recall stays low despite higher `probes` | Index built with unsuitable `lists` or non-representative training data | Re-evaluate `lists`, rebuild index after loading representative data |
| Subsequent requests inherit high `ef_search` | Session-level `SET` used on a pooled connection | Use `SET LOCAL` inside a transaction |
| Spring AI ignores `hnsw.ef_search` property | `SearchRequest` does not expose pgvector GUCs | Use `JdbcTemplate`/transaction to call `set_config` |
| Index is ignored by the planner | Operator class mismatches distance operator or planner prefers seq scan | Check DDL, operator, and `EXPLAIN (ANALYZE, BUFFERS)` |
| Filtered query returns fewer than topK | ANN scans a limited candidate set before filter discards rows | Adjust search effort or use iterative scan on supported pgvector |

## 14. Parameter selection and operations workflow

1. Choose a consistent distance metric and operator class across the embedding model, DDL, and queries.
2. Start with exact search to establish a recall baseline on your test dataset.
3. Choose HNSW when prioritizing query quality/latency and accepting higher memory/build cost; choose IVFFlat when needing faster builds, a smaller footprint, and manageable clustering.
4. Pick `m`, `ef_construction`, or `lists` at build time based on data scale; record them in versioned migrations.
5. Tune `ef_search` or `probes` per workload, preferring `SET LOCAL` for requests needing custom settings.
6. Measure Recall@k, p50/p95 latency, build time, index size, and insert throughput on a fixed query set.
7. Use `EXPLAIN (ANALYZE, BUFFERS)` to confirm query plans and keep monitoring as data grows.
8. When changing build-time parameters, create a new index and switch traffic safely; never assume changing a query-time GUC modifies the index structure.

Separating build-time parameters from query-time parameters enables operations teams to tune recall and latency without rebuilding indexes for every minor adjustment. In Spring AI, let migrations manage the HNSW/IVFFlat structure and use transaction-local PostgreSQL settings to adjust search effort per request when truly needed.

## References

- [pgvector – HNSW index options and query options](https://github.com/pgvector/pgvector#hnsw)
- [pgvector – IVFFlat index options and query options](https://github.com/pgvector/pgvector#ivfflat)
- [pgvector – Iterative index scans](https://github.com/pgvector/pgvector#iterative-index-scans)
- [Spring AI 2.1.0 – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [PostgreSQL – SET](https://www.postgresql.org/docs/current/sql-set.html)
- [PostgreSQL – set_config](https://www.postgresql.org/docs/current/functions-admin.html)
