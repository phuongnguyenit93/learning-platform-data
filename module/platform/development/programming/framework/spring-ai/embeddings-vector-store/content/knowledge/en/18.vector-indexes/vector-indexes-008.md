# Verifying index readiness and handling configuration changes

A Spring AI application may successfully connect to PostgreSQL or a vector database, create the `VectorStore` bean, and write documents, yet still not have a vector index ready to serve queries. The table might not exist yet, the index may still be building, an index may be invalid after a failed migration, dimensionality may not match the embedding model, or the query planner may not be using the index as expected.

Therefore, index readiness must be verified before routing search traffic to users, and a clear procedure must exist for configuration changes. In Spring AI, `VectorStore` provides the abstraction for writing and searching documents; index readiness usually has to be verified at the database and application orchestration layers. This lesson uses PGvector as a concrete example while presenting principles applicable to other vector stores.

## 1. Distinguishing application startup from index readiness

There are at least three distinct states:

1. **Application ready:** the Spring context has initialized, and configuration plus dependency injection succeeded.
2. **Vector store ready:** the application can reach the backend, required schemas exist, and basic operations work.
3. **Vector index ready:** an index matching the target table, dimension, metric, and configuration has been successfully built and can serve the intended workload.

These three states are not synonymous. For instance, the `PgVectorStore` bean may be constructed successfully while an HNSW index is still building or an index-creation migration failed. Similarly, the vector table may exist, but a `vector(1536)` column is incompatible with a current model returning 768 dimensions.

Spring AI does not define a universal readiness status across all `VectorStore` implementations. Applications should therefore define readiness criteria based on their specific backend and business requirements. With PGvector, you can inspect extensions, tables, vector columns, index catalogs, data, and query plans.

## 2. Defining readiness criteria

Before writing a health check, define the exact conditions under which an index is considered ready. A practical checklist may include:

| Area | Condition to verify | Significance |
|---|---|---|
| Connectivity | Database is reachable using application credentials | Application can execute required operations |
| Extension | PGvector is installed at a supported version | Database understands vector types and operators |
| Schema | Schema, table, and vector column exist | VectorStore has a place to persist data |
| Dimension | Column dimensionality matches embedding model | Prevents vector write and query errors |
| Metric | Distance operator class matches query metric | Index can serve the intended distance measure |
| Index catalog | Index exists, is ready, and is valid | PostgreSQL can use the index |
| Data | Ingested data meets business minimum threshold | Queries have content to search |
| Statistics | Planner statistics updated when needed | Planner has info to pick appropriate plans |
| Smoke search | Test query succeeds within expected scope | Validates the full application-to-backend path |
| Query plan | Representative workload produces suitable query plans | Index does not merely exist, it can actually be used |

Not every environment requires every condition before transitioning readiness. For instance, a freshly provisioned environment might allow the application to start before data ingestion, while semantic search remains gated until the index and data satisfy business criteria.

## 3. Managing index state at the application layer

You can define operational states per index in the application:

| Application state | Meaning | Recommended action |
|---|---|---|
| `ABSENT` | Schema or index does not exist yet | Run migration/initialization |
| `BUILDING` | Index creation or rebuild in progress | Monitor progress; do not route traffic yet |
| `READY` | Required checks have passed | Allow ingest/search per policy |
| `DEGRADED` | Index is usable but has performance or recall warnings | Keep serving if policy permits while alerting |
| `FAILED` | Migration or readiness check failed | Halt traffic shift, investigate, and recover |

This is a state machine managed by the application or deployment pipeline, not a standard Spring AI or PostgreSQL status enum. You can store state alongside fields such as `indexName`, `schemaVersion`, `configFingerprint`, `buildStartedAt`, `readyAt`, and `lastError`.

A good practice is separating liveness from readiness:

- **Liveness:** the process is alive and not deadlocked.
- **Readiness:** the application can serve the specific role assigned to the instance. For search instances, confirm the active index is ready.

Do not mark the entire application unhealthy just because a secondary index is rebuilding if traffic can safely continue using the old index. Under a blue/green model, the old index can stay `READY` while the new index is `BUILDING`.

## 4. Checking PostgreSQL and the PGvector extension

First, verify the extension is installed in the target database:

```sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'vector';
```

If no row returns, the extension is not installed in the current database or the account lacks visibility into the catalog as queried. Install it via migration or appropriate administrative privileges:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Do not let every application instance automatically install extensions in production if operational policy requires DBA schema management. Verify the extension version supports the features required by your migrations and index configuration.

Verify the vector table exists in the expected schema:

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name = 'knowledge_vectors';
```

Inspect column types and dimensions:

```sql
SELECT
    column_name,
    data_type,
    udt_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'knowledge_vectors';
```

`information_schema` may report the underlying type as `USER-DEFINED`; to view the full column definition, run `\d+ public.knowledge_vectors` in `psql` or query PostgreSQL system catalogs. For a `vector(n)` column, `n` must match the embedding model dimensionality configured for the index.

## 5. Checking index existence, readiness, and validity

PostgreSQL stores index metadata across the `pg_class`, `pg_index`, `pg_namespace`, and `pg_am` catalogs. For a vector table, check indexes as follows:

```sql
SELECT
    ns.nspname AS table_schema,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    am.amname AS access_method,
    pi.indisready,
    pi.indisvalid,
    pi.indislive,
    pg_get_indexdef(idx.oid) AS index_definition
FROM pg_index pi
JOIN pg_class tbl ON tbl.oid = pi.indrelid
JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
JOIN pg_class idx ON idx.oid = pi.indexrelid
JOIN pg_am am ON am.oid = idx.relam
WHERE ns.nspname = 'public'
  AND tbl.relname = 'knowledge_vectors';
```

Key flags:

- `indisready`: index is ready to receive updates from write operations.
- `indisvalid`: the planner can use the index for queries.
- `indislive`: index has not been marked for deletion during a drop.

For an index intended to serve queries, verify both `indisready` and `indisvalid` are `true`. Merely seeing an index name in `pg_indexes` is not sufficient proof that the index is valid.

Quickly inspect index definitions via:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'knowledge_vectors';
```

The definition must match your intended setup: `hnsw` or `ivfflat` access method, correct vector column, metric-matching operator class, and expected build parameters. If multiple indexes exist on the same table, readiness checks must pinpoint the specific index serving the workload rather than merely checking that at least one arbitrary index exists.

## 6. Monitoring index creation progress

Building an index on a large table takes time. PostgreSQL provides `pg_stat_progress_create_index` to monitor progress for several index creation operations:

```sql
SELECT
    pid,
    datname,
    relid::regclass AS table_name,
    index_relid::regclass AS index_name,
    command,
    phase,
    lockers_total,
    lockers_done,
    blocks_total,
    blocks_done,
    tuples_total,
    tuples_done
FROM pg_stat_progress_create_index;
```

Progress columns behave differently across build phases and PostgreSQL versions. Do not treat a self-computed percentage from these columns as a precise completion ETA.

While an index is building, the application should keep the new index in `BUILDING` state. Once the command finishes, still check `indisready`, `indisvalid`, index definition, and a smoke search before transitioning to `READY`.

If using `CREATE INDEX CONCURRENTLY`, note that it cannot execute inside a transaction block. With Flyway or another migration tool, configure the migration not to wrap the statement in a transaction if supported by your tool and version. If a concurrent build fails, PostgreSQL may leave an invalid index behind; inspect the catalog and clean up the broken index before retrying.

## 7. Verifying dimensionality and model consistency

A vector index is meaningful only when document vectors and query vectors belong to the same representation space. Readiness checks should therefore look beyond database column dimensions alone.

Attributes to reconcile:

| Component | Value to match |
|---|---|
| Embedding provider | Expected provider and endpoint |
| Embedding model | Model ID and revision/tag |
| Vector output | Dimensionality and data type |
| Preprocessing | Normalization, prefixes, language, and chunking rules affecting embeddings |
| Database column | `vector(n)` type and `n` |
| Index operator class | Metric corresponding to queries |
| Query path | Same model/configuration used when generating query embeddings |

Check dimensions of stored data:

```sql
SELECT
    vector_dims(embedding) AS dimensions,
    count(*) AS rows_count
FROM public.knowledge_vectors
GROUP BY vector_dims(embedding);
```

This query assumes a column named `embedding` and data compatible with `vector_dims`. With a `vector(n)` column, PostgreSQL/pgvector already enforces dimensionality at the schema level. Inspecting data remains useful when schemas use unconstrained vector types or to catch anomalous records.

Create a configuration fingerprint—for example, a hash of model ID, revision, dimension, metric, preprocessing version, table name, and index definition. At application startup, compare the expected fingerprint against the fingerprint used to build the index. If compatibility-critical attributes differ, do not silently keep writing into the old index.

## 8. Verifying metric and operator class

In PGvector, the operator class must match the distance measure:

| Metric | Operator | Operator class |
|---|---|---|
| L2 / Euclidean | `<->` | `vector_l2_ops` |
| Cosine distance | `<=>` | `vector_cosine_ops` |
| Negative inner product | `<#>` | `vector_ip_ops` |

Example creating an HNSW index for cosine distance:

```sql
CREATE INDEX knowledge_vectors_hnsw_cosine_idx
ON public.knowledge_vectors
USING hnsw (embedding vector_cosine_ops);
```

If an application switches from cosine to L2 while keeping an index built with `vector_cosine_ops`, the planner will not use that index for L2 queries. Changing the metric changes the index structure and requires an index creation plan, not just changing a property in `application.yml`.

## 9. Verifying the query planner uses the index

An existing, valid index does not guarantee PostgreSQL chooses it for every query. The query planner weighs table size, statistics, filter conditions, operator class, result limits, and estimated costs.

Use `EXPLAIN` to inspect the plan:

```sql
EXPLAIN
SELECT id
FROM public.knowledge_vectors
ORDER BY embedding <=> '[0.01, 0.02, 0.03]'::vector
LIMIT 5;
```

The three-dimensional vector in the example illustrates syntax; real queries must match the exact dimensionality of the model and table. To measure execution time and buffers:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM public.knowledge_vectors
ORDER BY embedding <=> '[...]'::vector
LIMIT 5;
```

`EXPLAIN ANALYZE` actually executes the query, so run it on appropriate data and environments. On small tables, a sequential scan can be faster and is the planner's proper choice. Do not conclude an index is broken merely because the planner skips it on a small test table.

After loading large datasets or shifting data distributions, update statistics:

```sql
ANALYZE public.knowledge_vectors;
```

Test with queries representative of your real workload, including metadata filters. An index used efficiently for unfiltered queries may not behave well for queries filtered by tenant or category.

## 10. Which changes can be applied without rebuilding the index?

Some parameters affect search at query time without modifying stored vectors or index structure.

| Change | Re-embed vectors? | Rebuild index? | Notes |
|---|---|---|---|
| `topK` | No | No | Changes number of returned results |
| Similarity threshold | No | No | Filters results by similarity score |
| Metadata filter | No | Usually no | May need separate metadata index if filtering is slow |
| HNSW `ef_search` | No | No | Adjusts candidate count examined at query time |
| IVFFlat `probes` | No | No | Adjusts number of lists examined at query time |
| Connection pool/timeout | No | No | Connection operational change |
| Query timeout or retry policy | No | No | Application behavior change |

Example tuning HNSW search effort inside a PostgreSQL transaction:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id
FROM public.knowledge_vectors
ORDER BY embedding <=> '[...]'::vector
LIMIT 5;

COMMIT;
```

For IVFFlat, `ivfflat.probes` adjusts how many lists are visited at query time. These parameters can raise recall while typically increasing latency. Measure on an evaluation query set before rolling them out.

## 11. Which changes require rebuilding or reindexing?

Changes affecting the embedding space or index structure require a dedicated migration process.

| Change | Regenerate embeddings? | Rebuild index? | Why |
|---|---|---|---|
| Changing embedding model or revision | Yes | Yes, usually create new index | New vectors may lie in a different space |
| Changing dimensionality | Yes | Yes | `vector(n)` column and index must match new dimension |
| Changing preprocessing/prefixes affecting embeddings | Yes | Yes | Old and new vectors may be incompatible |
| Changing distance metric/operator class | Not necessarily | Yes | Index structure must match new measure |
| Changing HNSW `m` or `ef_construction` | No | Yes | These are graph build parameters |
| Changing IVFFlat `lists` | No | Yes | Alters index clustering structure |
| Switching index type HNSW ↔ IVFFlat | No | Yes | Must build index under new access method |
| Changing metadata schema or filter pattern | Depends | May need new metadata index | Depends on data types and filter workload |

Changing models generally requires regenerating embeddings for all affected documents/chunks. Changing index type or build parameters generally does not require re-calling the embedding model if stored vectors remain valid; simply build a new index on the existing vector column. Separate these two tasks clearly to avoid unnecessary embedding costs.

## 12. Safe index updates via blue/green

In systems serving live traffic, avoid dropping an active index before creating the new one if doing so disrupts search. A blue/green workflow can include:

1. Record the current configuration and identify changed attributes.
2. Create a new table/collection or index generation with a distinct name.
3. If the model or preprocessing changed, re-ingest documents and generate new embeddings into the new generation.
4. If only index type/build parameters changed, build the new index from existing vectors or create an alternate table/index per your migration plan.
5. Create the index and monitor build status.
6. Verify schema, dimensionality, operator class, catalog flags, and query plans.
7. Run smoke searches and retrieval evaluations against the new generation.
8. Switch application routing/configuration to the new generation in a controlled change.
9. Monitor latency, errors, recall, and result counts after cutting over traffic.
10. Retain the old generation for a defined rollback window; delete only after stability is confirmed.

```mermaid
flowchart TD
    A["Index A is READY"] --> B["Create Index B"]
    B --> C["BUILDING: ingest/rebuild"]
    C --> D["Check catalog, dimension, metric"]
    D --> E["Smoke search + evaluation"]
    E --> F{"Meets criteria?"}
    F -- "No" --> G["Keep A, fix or drop B"]
    F -- "Yes" --> H["Switch routing to B"]
    H --> I["Monitor and keep A for rollback"]
    I --> J["Safety window elapsed: clean up A"]
```

If data continues mutating during the build, implement a delta sync mechanism: controlled dual-writes, change data capture, or a catch-up pass before cutover. Otherwise, the new index may miss documents added or updated after the snapshot point.

## 13. Managing migrations for PGvector

Schemas and indexes should be managed using versioned migrations such as Flyway or Liquibase, especially in production. Migrations should explicitly capture:

- Creating extensions and tables.
- Creating or altering vector columns with explicit dimensionality.
- Creating indexes with metric/operator class and build parameters.
- Creating metadata indexes for filters when justified by the workload.
- Rollback or forward-fix plans.

Example migration creating an HNSW index:

```sql
CREATE INDEX knowledge_vectors_hnsw_cosine_idx
ON public.knowledge_vectors
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

Example index change requiring recreation:

```sql
DROP INDEX IF EXISTS public.knowledge_vectors_hnsw_cosine_idx;

CREATE INDEX knowledge_vectors_hnsw_cosine_idx
ON public.knowledge_vectors
USING hnsw (embedding vector_cosine_ops)
WITH (m = 24, ef_construction = 96);
```

Direct drop/create can leave queries without index acceleration during the build. For production tables serving live traffic, consider creating a new index under a different name, verifying it, switching over, and dropping the old index. `CREATE INDEX CONCURRENTLY` reduces write blocking in several scenarios, though it has operational restrictions and cannot run inside a transaction block; design migrations accordingly.

Never use automatic table-dropping options on application startup to apply configuration changes in environments holding persistent data. Breaking changes must include backup, rebuild, validation, and rollback plans.

## 14. Synchronizing configuration between Spring AI and the database

A common source of errors is updating Spring configuration while leaving the database schema/index outdated. Maintain a configuration manifest for each vector store.

Example YAML manifest managed in your configuration/deployment system:

```yaml
vectorStore:
  name: knowledge
  provider: pgvector
  schema: public
  table: knowledge_vectors
  embedding:
    provider: ollama
    model: nomic-embed-text
    revision: pinned-model-tag
    dimensions: 768
    preprocessingVersion: text-v3
  index:
    type: HNSW
    metric: COSINE_DISTANCE
    operatorClass: vector_cosine_ops
    m: 16
    efConstruction: 64
    efSearch: 100
```

This is an illustrative manifest managed by the application/organization, not a standard Spring AI property structure. Actual runtime properties must map to the starter or builder for your Spring AI version.

At deployment, compare the manifest against observed database state. If `dimensions`, `metric`, `operatorClass`, model revision, or table name mismatches, the application can refuse to enable search or restrict instances to serving the older index generation. Avoid automatically executing major schema changes during startup without approved migrations.

## 15. Checking readiness from a Spring application

You can implement a dedicated health check for vector indexes. Health checks should run fast, enforce timeouts, and never embed large document sets.

A practical readiness check may include:

1. Check database connectivity.
2. Check extension version and schema/table existence.
3. Check that dimensionality and index definition match the manifest.
4. Check `indisready` and `indisvalid` on the expected index.
5. Run a lightweight query or periodic smoke search.
6. Verify the generation configured for active instances.

You can use a Spring Boot Actuator `HealthIndicator` or your deployment platform's readiness probe to expose status. Specific Actuator APIs vary by Spring Boot version; the health check should invoke a dedicated verification service rather than embedding SQL and migration logic inside a controller.

Avoid running `EXPLAIN ANALYZE` or full-scan queries on every health probe tick. Expensive checks belong in deployment validation or scheduled monitoring tasks. Readiness endpoints must be fast, stable, and avoid adding load to the database.

## 16. Handling common error states

| Symptom | Possible cause | Resolution |
|---|---|---|
| Table exists but index is missing | Migration has not run or index creation was skipped | Check migration history and create index per manifest |
| `indisvalid = false` | `CREATE INDEX CONCURRENTLY` failed or build was interrupted | Inspect error, drop invalid index cleanly, and recreate |
| `indisready = false` | Index has not completed readiness transition | Check build progress and database logs |
| Dimension error on insert/search | Model and vector column mismatch | Verify model output, schema, and build a compatible generation |
| Query planner ignores index | Small table, stale stats, wrong operator class, or query mismatch | Run `ANALYZE`, check `EXPLAIN`, operator, and metric |
| Search slow after adding filters | Filter selects a small subset or metadata index is unsuitable | Inspect filtered query plan; optimize metadata index or ANN strategy |
| Recall drops after rebuild | Index or search effort parameters changed | Re-run evaluation set and tune build/query parameters |
| App reports READY yet search fails | Health check only verified connectivity | Add schema/index validation and smoke search |
| New index missing records | Delta not synced during rebuild | Run catch-up before cutover or keep dual-writes |

When an index build fails, do not blindly re-run the migration. First check the catalog to see whether an invalid index remains, review PostgreSQL logs, and determine whether the broken index must be dropped. Cleanup must target the exact schema and index name so active serving indexes are never touched.

## 17. Testing configuration changes before cutover

Every change to dimensions, models, metrics, or index parameters requires a matching test suite:

- **Schema test:** verify table, column, vector type, and dimensions.
- **Catalog test:** verify access method, operator class, and index flags.
- **Ingestion test:** write sample documents and confirm vectors are persisted.
- **Search smoke test:** query known content and verify expected results return.
- **Filter test:** confirm metadata scoping and tenant boundaries remain intact.
- **Performance test:** measure latency, throughput, and resources on production-like data.
- **Retrieval evaluation:** compare Precision@k, Recall@k, MRR, or nDCG against baseline.
- **Rollback test:** verify traffic can route back to the prior index generation.

Never compare query latency alone. An ANN index can be faster while delivering lower recall. Define acceptance criteria for both performance and retrieval quality.

## 18. Operational checklist

- [ ] Model ID/revision, dimensionality, and preprocessing version are documented.
- [ ] PGvector extension and version are appropriate.
- [ ] Schema, table, and vector column exist in the expected locations.
- [ ] Database dimension matches embedding model output.
- [ ] Metric and operator class align.
- [ ] Index has the expected name, access method, and build parameters.
- [ ] Both `indisready` and `indisvalid` meet requirements.
- [ ] Data is ingested and database statistics are updated as needed.
- [ ] Smoke search succeeds with representative queries and filters.
- [ ] Query plans are verified under realistic workloads.
- [ ] Config changes are classified as runtime-only or rebuild-required.
- [ ] Migrations have clear checkpoints, logs, rollback/forward-fix plans, and owners.
- [ ] New index is evaluated before shifting traffic.
- [ ] Old index is retained long enough to support rollback.
- [ ] Readiness probe avoids heavy queries or unnecessary embedding calls.

## References

- [Spring AI – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [PostgreSQL – System Catalog `pg_index`](https://www.postgresql.org/docs/current/catalog-pg-index.html)
- [PostgreSQL – Progress Reporting](https://www.postgresql.org/docs/current/progress-reporting.html)
- [PostgreSQL – `CREATE INDEX`](https://www.postgresql.org/docs/current/sql-createindex.html)
- [pgvector – HNSW, IVFFlat, and query options](https://github.com/pgvector/pgvector)
