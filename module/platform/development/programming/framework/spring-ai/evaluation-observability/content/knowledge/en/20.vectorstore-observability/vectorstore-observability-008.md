# Reconciling Application-Side Metrics with Database Statistics

> **Chapter:** VectorStore Observability  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish measurements at the application boundary, Spring AI VectorStore, connection pool, database client, and database server.
2. Understand why VectorStore call counts do not necessarily equal SQL statement counts, transaction counts, or query counts recorded by the database.
3. Reconcile latency, throughput, errors, connection queues, buffer hits/reads, and backend state within the same time window.
4. Use PostgreSQL and pgvector metrics in read-only mode to inspect query workloads, index usage, wait events, and execution plans.
5. Combine Micrometer, Spring Boot Actuator, HikariCP, Spring AI Observations, and database statistics to isolate root causes.
6. Design Java wrappers, PromQL queries, runbooks, and controlled experiments to explain discrepancies between application metrics and database metrics.

## 1. Why Reconcile Both Sides?

A RAG API might report a VectorStore call taking 420 ms, while a PostgreSQL dashboard shows average query execution time of only 70 ms. These two numbers do not necessarily contradict each other: application timers and database metrics measure different scopes.

Application-side duration may include:

- Waiting to acquire a connection from the pool.
- Generating query embeddings if the adapter calls `EmbeddingModel` internally.
- Translating `SearchRequest` into backend statements or requests.
- Network round-trip time to the database/proxy.
- Executing one or more statements.
- Mapping rows into `Document` objects and metadata.
- Closing result sets, returning connections, and adapter post-processing.

Database metrics may record only server-side statement execution time after a request reaches the database. Other stats are cumulative counters, call counts, block cache hits/reads, or wait events—not end-to-end latency.

**The goal of reconciliation is explaining time and counts at each layer**, rather than forcing every counter to match.

### 1.1. Observation Layers

~~~mermaid
flowchart TD
  A["HTTP / RAG request"] --> B["Application service"]
  B --> C["Spring AI VectorStore"]
  C --> D["Embedding / adapter processing"]
  C --> E["JDBC / database client"]
  E --> F["Connection pool"]
  F --> G["Network / proxy"]
  G --> H["Database server"]
  H --> I["SQL execution / index / buffer / I/O"]
  I --> G
  G --> F
  F --> E
  E --> C
  C --> B
  B --> J["Response / evaluation"]
  B -.-> M["Application metrics + traces"]
  C -.-> M
  F -.-> M
  H -.-> N["Database statistics + logs"]
  I -.-> N
  M --> O["Time-aligned comparison"]
  N --> O
~~~

A RAG request may also perform query rewriting, embedding, reranking, or ChatModel calls. Therefore, application request duration cannot be compared directly against SQL execution time alone.

### 1.2. Four Different Numbers Frequently Confused

| Metric | Where Measured | Question Answered |
|---|---|---|
| Application request duration | HTTP/service | How long did the user wait? |
| VectorStore operation duration | Spring AI method/observation boundary | How long did the VectorStore call take in-process? |
| Database client/connection duration | JDBC/client/pool | How long did acquiring a connection, sending the query, and receiving results take? |
| Database statement execution time | Database server statistics | How long did the server spend executing SQL? |

Never subtract two percentiles to derive an exact component duration. For instance, application timer p95 minus SQL p95 is not connection-pool wait p95: the two distributions may come from different request sets, and percentiles are non-linear.

## 2. Define Scope Before Comparing

Before opening dashboards, document what each metric measures, its unit, whether it includes retries, and its denominator.

### 2.1. Metric Map

| Layer | Example Signals | Unit / Semantics |
|---|---|---|
| API | Request count, request duration, HTTP status | One logical request from a user |
| RAG service | Retrieval workflow duration, selected document count | One retrieval turn in the pipeline |
| Spring AI | Observation `db.vector.client.operation` | One instrumented operation at the VectorStore layer |
| Embedding provider | Embedding call count, latency, usage | One provider call or batch |
| JDBC/client | Client span, query duration, rows | One driver/database client call |
| HikariCP | Active, idle, pending, acquire time, timeouts | Pool health and connection wait |
| Database | Statement calls, total/mean execution time | SQL statistics grouped by query |
| Database storage | Buffer hits/reads, temp I/O, index scans | Server storage/optimizer activity |

One VectorStore operation may execute one SQL statement or multiple statements depending on adapter, transactions, metadata lookups, batch writes, or backend mechanics. For queries, one statement can return many rows; row count does not equal call count.

### 2.2. Questions to Answer Before Comparing

1. Do the time windows share the exact same timezone and boundaries?
2. Are database metrics cumulative counters since reset, or windowed rates?
3. Does the application count logical requests or backend attempts?
4. Are retries included in application duration and DB calls?
5. Can a single VectorStore operation trigger multiple SQL statements?
6. Did queries actually reach the database, or were they served from cache?
7. Are database metrics pulled from the right instance/replica/database?
8. Do application metrics include embedding, pool wait, network, and mapping?
9. Were there deployments, index migrations, stats resets, or failovers during the window?
10. Did sampling or filters drop any traces/logs?

If any answer is unknown, mark it as a hypothesis to verify rather than declaring a contradiction between both sides.

## 3. Spring AI and Micrometer on the Application Side

Spring AI provides a Micrometer Observation for VectorStore operations named:

~~~text
db.vector.client.operation
~~~

Operation attributes typically include:

| Attribute | Meaning |
|---|---|
| `db.operation.name` | `add`, `query`, `delete`, or `upsert` per operation |
| `db.system` | Backend family recognized by the adapter |
| `spring.ai.kind` | Spring AI component |
| `db.collection.name` | Collection/index if supplied by implementation |
| `db.namespace` | Namespace if supported by implementation |

Timers may export to Prometheus as corresponding series such as:

~~~text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_max
~~~

Verify actual series and tag names at your application's registry/exporter. Spring AI versions, MeterFilters, and backend adapters can affect emitted fields.

### 3.1. Count, Sum, and Max

| Series | Meaning | Do Not Interpret As |
|---|---|---|
| `seconds_count` | Completed timer measurements | HTTP request count |
| `seconds_sum` | Total recorded duration, in seconds | Single-request latency |
| `seconds_max` | Maximum within the window/registry | p95 or p99 |
| `seconds_bucket` | Histogram buckets if enabled | Always present in every registry |

Query throughput by backend:

~~~promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
~~~

Average latency of `query` operations:

~~~promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_sum{
    db_operation_name="query"
  }[5m])
)
/
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
~~~

This is average latency at the VectorStore observation boundary—not automatically SQL server execution time.

### 3.2. Measuring an Application Wrapper Separately

The application can create a timer at the service boundary to measure the exact time calling code waits for VectorStore. Use a distinct name from Spring AI's meter to avoid confusion or duplicate meter registration.

~~~java
import java.util.List;
import java.util.Objects;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public final class VectorStoreBoundaryMetrics {
    private final VectorStore vectorStore;
    private final Timer serviceTimer;
    private final Counter success;
    private final Counter error;

    public VectorStoreBoundaryMetrics(
            VectorStore vectorStore,
            MeterRegistry registry) {
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.serviceTimer = Timer.builder("app.vectorstore.service.duration")
                .description("Time the service waits for VectorStore calls")
                .tag("store.role", "policy-search")
                .register(registry);
        this.success = Counter.builder("app.vectorstore.service.outcomes")
                .tag("store.role", "policy-search")
                .tag("outcome", "success")
                .register(registry);
        this.error = Counter.builder("app.vectorstore.service.outcomes")
                .tag("store.role", "policy-search")
                .tag("outcome", "error")
                .register(registry);
    }

    public List<Document> query(String question, int topK) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(topK)
                .build();

        return serviceTimer.record(() -> {
            try {
                List<Document> result = Objects.requireNonNull(
                        vectorStore.similaritySearch(request));
                success.increment();
                return result;
            }
            catch (RuntimeException exception) {
                error.increment();
                throw exception;
            }
        });
    }
}
~~~

This is a service-boundary example, not a DB timer. It captures everything the VectorStore implementation executes synchronously inside the method, which may include internal embedding, networking, pool wait, and mapping. If an adapter returns results asynchronously or uses queues, also measure task completion time and ensure proper context propagation.

Never attach query text, tenant IDs, document IDs, or raw filters to tags. Store role and outcome must come from a finite catalog.

### 3.3. Avoiding Double Counting and Understanding Retries

Suppose one logical retrieval request times out on the first attempt and succeeds on the second:

| Unit | Success | Error | Total |
|---|---:|---:|---:|
| Logical request | 1 | 0 | 1 |
| VectorStore attempts | 1 | 1 | 2 |
| Database statements | Potentially 1 or more | Potentially 1 or more | Depends on adapter |

The service timer may capture total duration including retries if retries occur inside the method. The Spring AI timer may record each attempt if every retry calls VectorStore again. The database statement counter increments only for statements actually processed by the server. Differing counts are therefore expected.

## 4. Connection Pool: Wait Time Before the Database

With JDBC and HikariCP, the application may have to wait for an idle connection before sending SQL. The database server never sees this pool wait time because the request has not reached the server yet.

### 4.1. Pool Signals to Observe

HikariCP can expose meters depending on registry/version, such as:

| Common Meter | Meaning |
|---|---|
| `hikaricp.connections.active` | Connections currently in use |
| `hikaricp.connections.idle` | Idle connections |
| `hikaricp.connections.pending` | Threads waiting for a connection |
| `hikaricp.connections.max` | Connection limit |
| `hikaricp.connections.min` | Minimum pool size |
| `hikaricp.connections.acquire` | Time to acquire a connection |
| `hikaricp.connections.usage` | Time a connection is held |
| `hikaricp.connections.timeout` | Connection acquisition timeout count |

Exact meter names depend on HikariCP, Spring Boot, and registry versions. Inspect the Actuator/exporter endpoint rather than assuming every meter exists.

### 4.2. Interpreting Pool State

- Active near max, pending rising, and acquire time rising: pool may be saturated or connections are held too long.
- Low active, zero pending, yet DB queries are slow: look at backend, network, or execution plans.
- High idle does not prove the pool is well sized; the pool may exceed what the database can handle.
- Connection timeouts can happen before the database ever sees a statement.

Do not fix pool saturation by blindly increasing max connections. Enlarging the pool can send higher concurrency to the database and worsen contention. Inspect connection usage, query duration, transaction scope, and database capacity limits first.

### 4.3. Calculating Wait Time Across Proper Boundaries

Suppose instrumentation reports:

~~~text
service boundary duration = 420 ms
JDBC client span          = 300 ms
pool acquire              = 80 ms
database statement       = 170 ms
~~~

This is an illustrative example. Do not compute `420 - 300 - 80 - 170` and call the remainder mapping time unless the spans belong to the exact same request, have no overlap, and measure cleanly partitioned boundaries. Inspect concrete traces to determine how intervals nest.

## 5. Reading PostgreSQL-Side Statistics

This section uses PostgreSQL as an example because pgvector is commonly deployed on PostgreSQL. The queries below only read catalog/statistics views; access permissions depend on roles, configuration, and version. Never run statistics resets or alter indexes mid-investigation just to make numbers look cleaner.

### 5.1. `pg_stat_statements`: Call Counts and Execution Time by SQL Group

The `pg_stat_statements` extension collects statistics on normalized SQL statements. Before using it, a DBA must configure the extension for your PostgreSQL version and grant appropriate permissions. Never install or alter production settings without operational authority.

Reference query:

~~~sql
SELECT
    queryid,
    calls,
    rows,
    total_exec_time,
    mean_exec_time,
    max_exec_time,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_read,
    temp_blks_written
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Column names vary by PostgreSQL/`pg_stat_statements` version. Verify the actual extension schema before putting queries into dashboards. Query text is normalized, yet avoid exporting raw SQL or potentially sensitive literals.

Meaning:

- `calls`: number of recorded statement executions.
- `rows`: rows returned or affected per the view's semantics.
- `total_exec_time`: total recorded execution time.
- `mean_exec_time`: average time per call.
- `max_exec_time`: highest recorded time.
- `shared_blks_hit`: blocks found in shared buffers.
- `shared_blks_read`: blocks read into shared buffers from storage layers.
- `temp_blks_read/written`: temporary block activity, often signaling sort/hash spills.

`shared_blks_read` does not guarantee physical disk I/O; data may be served from the OS page cache or lower storage caches. Cross-check OS/cloud/database I/O metrics.

### 5.2. Windowed Comparison via Deltas

`pg_stat_statements` holds cumulative statistics since the last reset or stat state change. To measure a specific interval, capture snapshots at the start and end and compute deltas:

~~~text
delta_calls = calls_end - calls_start
delta_time  = total_exec_time_end - total_exec_time_start
mean_in_window = delta_time / delta_calls
~~~

Compute the mean only when `delta_calls > 0`. If counters were reset, the database restarted, or entries were deallocated between snapshots, deltas can be negative or unreliable; mark that window invalid and capture a fresh baseline.

Never grab `total_exec_time` from a single snapshot and call it the last 5 minutes' execution time without knowing when stats were last reset.

### 5.3. `pg_stat_activity`: States and Wait Events

Read-only query to inspect current activity:

~~~sql
SELECT
    state,
    wait_event_type,
    wait_event,
    count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

States and wait events help distinguish:

- Active sessions running or waiting on an event.
- Lock waits pointing to contention.
- I/O waits suggesting storage reads.
- `idle in transaction` sessions holding locks/connections too long.
- Many concurrent active sessions indicating high concurrency.

Never conclude queries are slow from a single `pg_stat_activity` snapshot; it is only a point-in-time view. Sample over time and pair with query statistics/traces. Avoid exporting query text or `application_name` containing customer identifiers into telemetry.

### 5.4. `pg_stat_user_indexes`: Is the Index Being Used?

In PostgreSQL:

~~~sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
~~~

Counters are cumulative and resettable. A low `idx_scan` does not automatically prove an index is useless: traffic may be low, the index may be new, the planner may rightly pick a sequential scan, or the measurement window may be too short.

For pgvector, the index type and operator class must match the query's distance operator. HNSW and IVFFlat have different settings and trade-offs; an index existing does not guarantee a given query uses it. Inspect execution plans on representative queries and safe data.

### 5.5. `pg_stat_database`: Buffers and Temporary I/O

~~~sql
SELECT
    datname,
    xact_commit,
    xact_rollback,
    blks_hit,
    blks_read,
    temp_files,
    temp_bytes,
    deadlocks,
    conflicts
FROM pg_stat_database
WHERE datname = current_database();
~~~

These counters reveal database-wide trends:

- Buffer hits/reads reflect database-wide buffer cache activity.
- Rising temporary files/bytes may indicate sort/hash spills or heavy query workloads.
- Rising deadlocks/rollbacks suggest transaction contention.
- Conflicts reflect standby/replication interactions depending on setup.

These are not VectorStore-specific metrics. If multiple applications share one database, attribute queries at the statement/query-group or trace level before blaming RAG.

### 5.6. EXPLAIN and EXPLAIN ANALYZE

To inspect execution plans, run a representative query on test data or an authorized environment:

~~~sql
EXPLAIN (COSTS, VERBOSE)
SELECT id
FROM policy_chunks
ORDER BY embedding <=> '[0.01, 0.02, 0.03]'::vector
LIMIT 5;
~~~

The vector literal above only illustrates syntax and will not match every index's real dimensions. Substitute your test environment's table, column, operator, and vector.

`EXPLAIN ANALYZE` actually executes the statement to measure runtime; run it only on safe queries, appropriate data, and approved environments. Write queries can cause side effects—never run them casually in production. Heavy `SELECT` queries still consume resources and impact active workloads.

When reading plans, inspect:

- Index Scan / Index Only Scan vs. Seq Scan.
- Estimated vs. actual row counts.
- Filtered rows and `Rows Removed by Filter`.
- Sort/Bitmap/Heap Fetches and buffer usage if displayed.
- Whether the index condition/operator matches the vector distance operator.
- Whether `LIMIT` and ordering in the plan match the real query.

Never publish sensitive query text, vector literals, or bind values in public telemetry docs.

## 6. Reconciling Application Metrics with DB Statistics

### 6.1. Example 5-Minute Window Reconciliation

Suppose over 5 minutes:

| Layer | Count | Duration |
|---|---:|---:|
| Logical RAG requests | 1,000 | Request p95: 1,800 ms |
| VectorStore observations | 1,150 | p95: 380 ms |
| JDBC statement calls | 1,300 | Mean: 95 ms |
| `pg_stat_statements` delta calls | 1,280 | Mean: 88 ms |

Numbers are hypothetical. Discrepancies can stem from:

- Some RAG requests skipping retrieval.
- Some requests retrying.
- One VectorStore operation issuing multiple statements.
- Statements coming from another service sharing the database.
- Caches or alternate code paths bypassing VectorStore.
- Counter deltas not aligning cleanly with scrape windows.
- Application timers including pool/network/mapping while DB timers measure only execution.

Never force counts to match using arbitrary multipliers before verifying each counter's semantics.

### 6.2. Reconciling Counts

| Discrepancy | Hypothesis | How to Verify |
|---|---|---|
| App VectorStore count > DB statement calls | Caching, queries cancelled pre-DB, or differing metric scope | Traces/client spans, cache metrics, DB statement groups |
| DB statement calls > VectorStore count | One operation issues multiple SQL statements or another app shares the DB | Query fingerprints, connection/application scope |
| App request count > VectorStore count | Requests do not always retrieve, or cache hits | RAG routing, cache hits/misses |
| VectorStore count > logical request count | Retries, multi-query retrieval, tool loops | Attempt counts, child spans, run manifests |
| DB count fluctuates after reset | Statistics reset/deallocate/restart | Reset timestamps, DB uptime, snapshot history |

### 6.3. Reconciling Latency

| Observation | Investigation Direction |
|---|---|
| High app timer, low DB execution | Pool acquire, internal embedding, network, proxy, row mapping, client retries |
| Both app timer and DB execution rise | Query plans, indexes, buffer/I/O, locks, DB saturation |
| Low app timer, high DB total time | Misaligned windows, async/background queries, shared DB workload |
| High JDBC client span, low DB execution | Pool, network, protocol, result transfer, or client processing |
| High DB execution, low app timer | Different aggregation scopes, sampling, async calls, or misaligned scrape windows |
| High app p95 while DB mean stays flat | Tail latency, lock waits, pool waits, outliers, or mean masking the distribution |

**Never subtract DB mean from app p95** to estimate pool wait. Breaking down latency requires direct spans/client timings or pool acquire metrics.

### 6.4. Compare Same Units and Same Time Windows

A solid investigation table should record:

- UTC start/end of the window.
- Database instance/role and application deployment version.
- Metric names, units, aggregations, and reset semantics.
- Delta calls, delta duration, rows, and error counts.
- Application attempts, logical requests, and retries.
- Pool active/idle/pending/acquire/usage.
- Redacted trace sample IDs or run references.
- Deployments, failovers, index builds, stats resets, and traffic spikes.

Never store raw queries or customer identifiers in shared summary tables.

## 7. Java: Creating Clear Correlation and Scoped Metrics

The earlier wrapper measured how long the service waits on VectorStore. You can add an observation linking application spans to Spring AI/database client spans when context propagation is active.

~~~java
import java.util.List;
import java.util.Objects;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public final class CorrelatedVectorSearch {
    private final VectorStore store;
    private final ObservationRegistry observations;
    private final Timer serviceTimer;

    public CorrelatedVectorSearch(
            VectorStore store,
            ObservationRegistry observations,
            MeterRegistry meters) {
        this.store = Objects.requireNonNull(store);
        this.observations = Objects.requireNonNull(observations);
        this.serviceTimer = Timer.builder("app.vectorstore.service.duration")
                .tag("store.role", "policy-search")
                .register(meters);
    }

    public List<Document> search(String question, String runId) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return Observation.createNotStarted(
                        "app.vectorstore.service.query", observations)
                .lowCardinalityKeyValue("store.role", "policy-search")
                .highCardinalityKeyValue("evaluation.run_id", runId)
                .observe(() -> serviceTimer.record(
                        () -> store.similaritySearch(request)));
    }
}
~~~

This example records only the run reference and store role; it never puts queries or filters on the span. `runId` is high cardinality, so never convert it into a metric tag. If run IDs could link to users, generate opaque random IDs and restrict lookup access.

The service timer wraps the method call; Spring AI's VectorStore Observation can sit as a child span if configured. DB client spans can nest underneath if JDBC instrumentation is enabled. Never assume traces propagate across every executor/proxy automatically; test parent/child context in the live runtime.

### 7.1. HikariCP and Actuator

In Spring Boot applications using HikariCP, pool meters can be auto-bound when datasource metrics are configured and supported by the exporter. Inspect:

- Active/idle/pending connections.
- Max/min pool sizes.
- Acquire time and usage time.
- Connection timeout count.
- JDBC connection metrics if supplied by Spring Boot/registry.

Never create a custom timer with the same name as a Hikari meter. If business metrics are needed, choose distinct names and document their scope clearly.

### 7.2. Do Not Stuff Trace IDs Into SQL Comments Arbitrarily

Some systems pass application names or query tags to identify workloads, yet injecting a unique per-request ID into SQL text/comments indiscriminately is harmful:

- It can break query normalization and create excessive fingerprints.
- It can bloat `pg_stat_statements` or logging cardinality.
- It can leak correlation IDs into differently permissioned systems.
- It can alter statement caching or plan reuse depending on driver/backend.

Prefer supported distributed tracing/JDBC instrumentation, stable service/role-based `application_name`, and correlation references in an evidence store. When query tagging is needed, use a finite value set reviewed by DBAs and security.

## 8. PromQL and Reconciliation Dashboards

### 8.1. Application VectorStore p95

When Spring AI timer histograms are enabled and buckets are exported:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system) (
    rate(db_vector_client_operation_seconds_bucket{
      db_operation_name="query"
    }[5m])
  )
)
~~~

If buckets are not exported, the formula returns no data. Never substitute `_max` and call it p95.

### 8.2. Application Service Wrapper p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, store_role) (
    rate(app_vectorstore_service_duration_seconds_bucket[5m])
  )
)
~~~

Label names may be normalized to `store_role` on export. Verify actual series in Prometheus before using the query.

### 8.3. Hikari Pool Pending

When Hikari meters export under their standard names:

~~~promql
max_over_time(hikaricp_connections_pending[5m])
~~~

Monitor active connections relative to max:

~~~promql
max_over_time(hikaricp_connections_active[5m])
/
max_over_time(hikaricp_connections_max[5m])
~~~

This is a windowed peak snapshot ratio, not average utilization. Exact meter names may differ; verify with your exporter. A single peak where active equals max does not prove pool saturation if pending stays 0 and acquire time stays low.

### 8.4. Database Statement Rate and Mean Execution Time

If your database exporter provides suitable counters, compute rates/deltas at the exporter layer. Never assume PostgreSQL metric names match across `postgres_exporter`, cloud provider exporters, or vendor dashboards. For `pg_stat_statements` snapshots, take deltas between two scrapes or use an exporter aware of counter semantics.

Conceptual example:

~~~promql
rate(postgresql_stat_statements_calls_total[5m])
~~~

This name is illustrative only; replace it with the actual metric emitted by your exporter. If the exporter exposes cumulative `total_exec_time` and `calls`, compute the windowed mean via:

~~~text
delta_total_exec_time / delta_calls
~~~

Do not divide `rate(total_exec_time)` by `rate(calls)` unless the exporter models both as compatible cumulative counters and handles resets properly.

### 8.5. Organizing Dashboards by Rows

| Row | Panels |
|---|---|
| Application | RAG request rate, VectorStore operation rate, service p50/p95/p99, errors |
| Spring AI | `db.vector.client.operation` count/sum/histogram, operation name, store role |
| Connection pool | active, idle, pending, max, acquire, usage, timeouts |
| Database | statement calls/time, active sessions, wait events, buffer hits/reads, temp I/O, index scans |
| Retrieval quality | returned count, zero-results, Recall@K, Precision@K, nDCG |
| Correlation | deploy/index versions, retry rates, trace references, incident markers |

Database metrics may be instance/database-scoped and include multiple applications. Do not label them "VectorStore" without proper attribution.

## 9. Common Discrepancy Scenarios

### 9.1. Slow Application, Fast Database

Hypotheses:

- High pool acquire wait.
- Query embedding executed inside the VectorStore call.
- High network/proxy latency.
- Driver receiving many rows or large payloads.
- Expensive adapter metadata/document mapping.
- Client retries or circuit breakers.

Evidence:

- Traces across app → embedding → VectorStore → JDBC.
- Hikari acquire/usage/pending.
- Client spans and DB execution stats.
- Returned row counts and permitted response sizes.

### 9.2. Slow Application and Slow Database

Hypotheses:

- Query plan regression.
- Index unused or operator class mismatch.
- Lock or I/O waits.
- Dropped cache hit ratio.
- Growing corpus or altered filter selectivity.
- Excessive backend concurrency.

Evidence:

- `pg_stat_statements` deltas.
- `pg_stat_activity` wait events.
- `EXPLAIN` on representative queries in an appropriate environment.
- Buffer/I/O/CPU and index metrics.

### 9.3. Database Shows More Calls Than Application

The database may be shared across services, one VectorStore operation may emit multiple SQL statements, or background indexing/jobs may be running. Inspect query groups, database/user/application scopes, and other workloads before attributing all calls to RAG.

### 9.4. Application Shows More Calls Than Database

Caches may be serving results, requests may cancel before SQL is sent, pool timeouts may occur, embedding may fail pre-query, or app metrics may count attempts that never reached the DB. Inspect trace stages and client errors.

### 9.5. DB Mean Steady While Application p95 Rises

DB means can hide tail latency. A subset of requests may suffer lock waits, pool waits, or network delays. Compare client/pool p95/p99 with DB wait samples rather than comparing app p95 to DB mean as equivalent distributions.

## 10. Step-by-Step Investigation Runbook

1. **Pick a UTC window:** pin start/end, instance, database, service deployment, and traffic cohort.
2. **Check for resets:** database restarts, statistics resets, `pg_stat_statements` deallocations, exporter restarts, and scrape gaps.
3. **Read application metrics:** logical requests, VectorStore operations, attempts, retries, durations, and error rates.
4. **Read Spring AI observations:** `query`/`add`/`delete` operations, store/backend, and timer scopes.
5. **Read pool metrics:** active/idle/pending/max, acquire/usage/timeouts.
6. **Read database statistics:** delta calls/time, rows, buffer hits/reads, temp I/O, and wait events.
7. **Open representative traces:** isolate pool wait, client span, embedding, DB span, and mapping where available.
8. **Check execution plans:** use only safe queries with proper authorization and environments.
9. **Reconcile quality:** returned count, Recall@K, relevance, and context quality to ensure performance tuning did not break retrieval.
10. **Document hypotheses and verification:** back every conclusion with layer-appropriate evidence.
11. **After fixes:** rerun the workload with identical dataset, load, and config; compare before/after.

### 10.1. Incident Record Template

| Field | Example |
|---|---|
| Incident window UTC | 10:00–10:15 |
| Application build | rag-service-2026.11.27.2 |
| Spring AI adapter | version pinned in build |
| Store role/backend | policy-search / PostgreSQL |
| Index version | policy-index-v5 |
| App VectorStore p95 | 420 ms |
| Hikari pending max | 12 |
| DB statement mean | 80 ms |
| DB wait event | lock or I/O if observed |
| Retry rate | 3% |
| Retrieval Recall@5 | 0.92 |
| Evidence references | opaque run/trace references with ACLs |

Example numbers are placeholders illustrating table layout. Never place raw queries, document contents, tenant IDs, or credentials into shared incident records.

## 11. Experiments and Verification

### 11.1. Baseline Before Optimizing

Run a fixed workload and record:

- Dataset/corpus/index/embedding versions.
- `topK`, threshold, and filter profile.
- Logical request and attempt counts.
- Application/VectorStore/JDBC latency distributions.
- Pool metrics and DB statistics deltas.
- Retrieval quality: Recall@K, Precision@K, and zero-results.
- Environment, database size, concurrency, and warm/cold cache state.

Running once against a warm cache does not represent cold workloads. Document cache state or run systematic iterations.

### 11.2. Change One Variable at a Time

For example, when tuning the connection pool:

1. Hold dataset, queries, `topK`, threshold, index, and database workload constant.
2. Record acquire time, active/pending counts, and application duration.
3. Adjust pool size in a test environment within safe capacity limits.
4. Re-measure DB concurrency, wait events, and execution time.
5. Check whether p95 latency and error rates improved.
6. Verify whether enlarging the pool pushed the database into contention.

To test index/query plans, modify indexes or ANN parameters in a test environment and measure separately. Never change pool size, indexes, and `topK` together and credit one cause.

### 11.3. Never Optimize the Database While Ignoring Quality

An index/ANN setting can speed up queries while hurting recall. Release gates require both:

~~~yaml
retrievalReleasePolicy: vectorstore-performance-v2
gates:
  vectorStoreP95MsAtMost: 250
  minimumRecallAt5: 0.90
  minimumPrecisionAt5: 0.70
  maximumQueryErrorRate: 0.01
  crossTenantLeakageAllowed: 0
  evaluationCoverageMinimum: 1.0
~~~

Thresholds are illustrative; products must set them per SLA, data, and risk. If query p95 passes while Recall@5 drops below threshold, the candidate fails release criteria.

## 12. Security When Reconciling Both Sides

Database statistics and traces can contain query text, database/schema/table names, application names, or identifiers. Best practices:

- Use read-only roles for dashboard/statistics queries whenever possible.
- Never grant superuser solely to view metrics.
- Never export query text or raw bind values into shared telemetry.
- Standardize `application_name` by service/role without user or tenant details.
- Restrict `pg_stat_activity`/`pg_stat_statements` access per policy.
- Redact connection strings, host secrets, tokens, and SQL literals.
- Run `EXPLAIN ANALYZE` only on safe queries/environments.
- Keep trace references opaque and evidence ACL-protected.
- Audit dashboard access and data exports.

DB statistics are operational telemetry, not a full RAG evidence archive. Never use query fingerprints to infer specific users.

## 13. Common Mistakes

1. **Comparing application timers to DB execution time as identical scopes.** App timers may include pool, network, embedding, and mapping.
2. **Expecting VectorStore counts to equal SQL calls.** One operation may generate multiple statements or never reach the DB.
3. **Comparing cumulative counters against 5-minute rates.** Compute deltas and check for resets.
4. **Using DB mean to explain app p95.** Means hide tail latency.
5. **Treating shared block reads as physical disk reads.** OS caches and storage tiers also matter.
6. **Treating low `idx_scan` as a useless index.** Workload, planner choices, and short windows can explain it.
7. **Raising Hikari max pool immediately upon seeing pending threads.** Can overload the DB further.
8. **Ignoring query embedding inside the VectorStore timer.** Adapters may invoke `EmbeddingModel` internally.
9. **Summing parent and child span durations.** Intervals overlap.
10. **Running `EXPLAIN ANALYZE` casually in production.** Statements execute and may consume resources or trigger side effects.
11. **Injecting per-request trace IDs into SQL comments.** Breaks query normalization and bloats cardinality.
12. **Blaming all DB load on VectorStore.** Databases are often shared across services.
13. **Optimizing latency without checking Recall@K.** Faster queries can return fewer right sources.
14. **Ignoring resets/restarts/failovers.** Corrupts delta statistics.
15. **Putting raw SQL or bind values into incident dashboards.** Risks leaking sensitive data.

## 14. Self-Guided Practice Lab

**Scenario:** A Spring AI application uses PostgreSQL/pgvector as its VectorStore. After traffic rises, application VectorStore p95 jumps from 120 ms to 430 ms while database statement mean stays around 85 ms. Operations needs to determine whether the extra time sits in the pool, embedding, network, or adapter.

Requirements:

1. Enable Spring AI VectorStore observations and verify actual timers/labels.
2. Add a distinctly named application wrapper timer and document its scope.
3. Enable Hikari metrics and collect active, idle, pending, max, acquire, usage, and timeouts.
4. Capture `pg_stat_statements` snapshots at window start/end to compute delta calls and execution time.
5. Sample `pg_stat_activity` periodically for wait-event snapshots.
6. Query `pg_stat_user_indexes` and confirm indexes match the vector query's operator class.
7. Run `EXPLAIN` on representative queries in an authorized environment; use `EXPLAIN ANALYZE` only when permitted.
8. Capture representative traces isolating embedding, pool/client, DB execution, and result mapping where supported.
9. Explain count mismatches between VectorStore operations and SQL statements.
10. Correlate latency with returned counts and Recall@5 to confirm performance changes do not hurt quality.
11. Build a time-aligned dashboard with alerts on rising pool pending, query p95, or DB waits.
12. Write a runbook detailing each data source's limitations and reset conditions.

**Self-check questions:**

- Why can the VectorStore timer exceed `pg_stat_statements` mean execution time?
- When does a single VectorStore operation produce multiple SQL statements?
- Why does `pg_stat_statements` require delta snapshots to measure a time window?
- Does `shared_blks_read` always mean physical disk I/O?
- What does rising Hikari pending alongside low database active sessions suggest?
- Why can you not subtract DB mean from application p95 to get pool wait?
- When `pg_stat_activity` shows wait events, what additional evidence should you gather?
- Why should you avoid putting unique per-request trace IDs into SQL comments?
- Why is a low index scan count insufficient to conclude an index is unneeded?
- When queries get faster while Recall@5 drops, should the release be approved?

## 15. Implementation Checklist

- [ ] Define scope, unit, aggregation, and denominator for every metric.
- [ ] Distinguish logical requests, VectorStore operations, backend attempts, and SQL statements.
- [ ] Verify Spring AI `db.vector.client.operation` observations and operation labels.
- [ ] Measure application wrappers separately without duplicating framework meter names.
- [ ] Monitor Hikari active/idle/pending/max/acquire/usage/timeouts.
- [ ] Collect DB statement statistics via deltas while handling resets/restarts.
- [ ] Treat `pg_stat_activity` wait events as snapshots rather than drawing conclusions from one sample.
- [ ] Inspect index usage and execution plans using representative queries.
- [ ] Understand buffer hits/reads and limits of inferring physical I/O.
- [ ] Align comparisons by identical UTC windows, database instances, deployments, and workload cohorts.
- [ ] Use traces/client spans to decompose pool, network, embedding, database, and mapping where supported.
- [ ] Never sum parent/child span durations or subtract percentiles to infer component times.
- [ ] Never embed unique per-request IDs into SQL comments or metric tags.
- [ ] Never expose raw SQL, bind values, queries, tenant IDs, or document content in shared dashboards.
- [ ] Track quality metrics such as Recall@K/Precision@K alongside latency.
- [ ] Maintain runbooks for count mismatches, latency mismatches, pool saturation, and DB waits.

## Summary

Application-side metrics and database statistics observe the same workflow at different boundaries. Spring AI VectorStore timers may include embedding, pool waits, networking, and adapter overhead; PostgreSQL statistics reflect statement calls, execution time, buffers, and server state under their own semantics. HikariCP reveals pool health before requests reach the database. Counts and durations do not have to match identically, yet every discrepancy must be explained through scope, retries, batching, caching, multi-statement execution, or shared workloads.

A reliable investigation aligns time windows, checks for counter resets, combines application observations, JDBC/client traces, pool metrics, and DB statistics, and verifies query plans where appropriate. Finally, reconcile performance against returned counts and retrieval quality to ensure database tuning never degrades RAG accuracy.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): VectorStore observations and operation attributes.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore API and SearchRequest.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, datasource, and pool metrics.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timer count, total time, max, and histograms.
- [HikariCP — Metrics](https://github.com/brettwooldridge/HikariCP): connection pool behavior and metric integration.
- [PostgreSQL — Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, `pg_stat_database`, and statistics views.
- [PostgreSQL — pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html): statement call and execution time statistics.
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): reading execution plans and `EXPLAIN ANALYZE`.
- [pgvector](https://github.com/pgvector/pgvector): vector operators, index types, and query behavior.
- [OpenTelemetry — Database Spans](https://opentelemetry.io/docs/specs/semconv/database/): database client span conventions.
