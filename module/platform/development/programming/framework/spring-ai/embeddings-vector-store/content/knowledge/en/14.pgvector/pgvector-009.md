# Tuning Write Batches, JDBC Connections, and PostgreSQL Resources

In a Spring AI application using PGvector, data ingestion coordinates multiple resource layers: the application builds Documents and embeddings, JDBC sends write statements, the connection pool supplies connections, and PostgreSQL handles tables, vector indexes, WAL, memory, and disk I/O. Merely increasing the number of Documents per call or opening more connections may fail to increase throughput and instead overload the database.

Effective tuning separates batch sizes across layers, bounds concurrent writers, keeps transactions short, and measures load on both the application and PostgreSQL. Spring AI provides PGvector settings like max-document-batch-size; Spring Boot manages DataSource and connection pooling; PostgreSQL provides statistics to pinpoint bottlenecks.

This article focuses on tuning batch writes, managing JDBC connection pools, and sizing PostgreSQL resources when storing embeddings with Spring AI PGvector. The goal is steady throughput, controlled memory and latency, and sustained retrieval responsiveness during ingestion.

## 1. Data write flow from Spring AI to PostgreSQL

When the application calls VectorStore.add(List<Document>), the overall flow is:

~~~text
Document source
     |
     v
Document / Chunk
     |
     v
EmbeddingModel
Generate vectors by token batch
     |
     v
PgVectorStore
Prepare write statements
     |
     v
JdbcTemplate
     |
     v
DataSource / HikariCP
Borrow JDBC Connection
     |
     v
PostgreSQL + pgvector
     |
     +--> vector_store table
     +--> Metadata
     +--> Vector index
     +--> WAL / Checkpoint
~~~

Each layer has its own limits:

- EmbeddingModel is constrained by provider token limits, input counts, request rates, and concurrency.
- PgVectorStore limits how many Documents are processed in a single batch.
- The application determines how many Documents are buffered and how many batches run concurrently.
- HikariCP caps the number of JDBC connections opened to the database.
- PostgreSQL is constrained by CPU, memory, disk capacity, IOPS, WAL, and index update throughput.

A large batch reduces function-call and round-trip overhead, but increases transient memory, processing duration, and burst load on the database. A larger pool grants more connections, yet forces PostgreSQL to serve more concurrent sessions. Tune the entire pipeline rather than tweaking a single number.

## 2. Distinguishing batch types

A common design mistake is treating every batch parameter as equivalent. A PGvector pipeline has at least four distinct limits:

| Layer | Parameter | Unit | Purpose |
|---|---|---|---|
| Data source | Source page size | Files or records | Limits how much source data is fetched per turn |
| Embedding | BatchingStrategy | Tokens/inputs | Prevents exceeding the embedding model's input limit |
| PGvector | max-document-batch-size | Documents | Limits Documents processed in one store batch |
| Application | Write batch size | Documents or estimated tokens | Caps buffer size and each add call payload |

For example, the application reads 40 files per turn. Each file is split into 400-token chunks. EmbeddingModel groups inputs by token limit. The application buffers up to 128 Documents per VectorStore call, while PGvector is configured to process at most 256 Documents per internal batch.

These limits complement one another:

- Source page size controls pending input data.
- BatchingStrategy controls requests to the embedding provider.
- max-document-batch-size controls Document count in PGvector batches.
- Write batch size controls data volume pushed from the application to VectorStore.

**max-document-batch-size is neither the embedding model's token limit nor the JDBC connection count.**

## 3. Configuring PGvector's max-document-batch-size

Spring AI PGvector exposes the property:

~~~yaml
spring:
  ai:
    vectorstore:
      pgvector:
        max-document-batch-size: 256
~~~

This property sets the maximum number of Documents processed in a single batch. Current Spring AI documentation lists a default of 10,000 Documents. That is the implementation's default cap, not a recommendation that every application should write 10,000 Documents at once.

Start with a lower value such as 64, 128, or 256 Documents, then measure throughput, memory, and latency in a realistic environment. The right value depends on:

- Average Document length.
- Embedding dimensionality.
- Metadata size.
- Embedding provider speed.
- PGvector index configuration.
- PostgreSQL CPU, RAM, and I/O.
- Concurrent writer count.
- Time budget per batch.

When configuring via the builder, the PGvector API provides the matching option:

~~~java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .dimensions(1536)
        .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
        .indexType(PgVectorStore.PgIndexType.HNSW)
        .maxDocumentBatchSize(256)
        .initializeSchema(false)
        .build();
}
~~~

Verify enum names and builder options against your project's Spring AI release. Dimensions in the example are illustrative; they must match the actual vectors produced by EmbeddingModel and the table schema.

When using Spring Boot auto-configuration, configure properties rather than defining a redundant PgVectorStore bean. Pick one clear configuration style to avoid competing VectorStore beans or schema configurations.

## 4. Choosing an appropriate batch size

### 4.1. Batches too small

Small batches offer some benefits:

- Less data per write, making memory easy to bound.
- Shorter transactions.
- A batch failure affects fewer Documents.
- Write pace can be throttled to database capacity.

However, overly small batches increase VectorStore invocations, connection checkouts, network round-trips, and per-call overhead. Writing only a handful of Documents at a time can spend more database time on fixed overhead than on useful data writes.

### 4.2. Batches too large

Large batches reduce per-Document overhead and amortize each write call. However, they can also:

- Hold many Documents, metadata objects, and vectors on the heap.
- Trigger oversized embedding requests or exceed token limits if batching is misconfigured.
- Prolong write duration and transaction lifetimes.
- Generate bursts of WAL volume in short intervals.
- Increase pressure on indexes and caches.
- Complicate identifying what succeeded when an error occurs mid-batch.

Larger batches do not guarantee higher throughput. If PostgreSQL is already CPU- or I/O-saturated, larger batches merely lengthen queues and latency.

### 4.3. Sizing batches by both Document count and tokens

Document count alone does not reflect total batch size. A batch of 100 short Documents is much lighter than 100 Documents carrying long text passages.

The application can flush whenever either threshold is reached:

- Document count hits the limit.
- Estimated total tokens hit the budget.

Example:

~~~yaml
app:
  ingestion:
    write-batch-max-documents: 128
    write-batch-max-tokens: 48000
    max-concurrent-writers: 2
~~~

This is an illustrative configuration. Token counters should match the model's tokenizer or use a conservative estimate. Any single document exceeding the model's input limit must be chunked before entering a batch.

### 4.4. Estimating batch memory

You can estimate the heap footprint of a batch:

\[
M_{\text{batch}} \approx
B \times (M_{\text{text}} + M_{\text{metadata}} + M_{\text{vector}} + M_{\text{object}})
\]

Where:

- \(B\) is the number of Documents in the batch.
- \(M_{\text{text}}\) is text content memory.
- \(M_{\text{metadata}}\) is metadata memory.
- \(M_{\text{vector}}\) is vector memory if the application retains vectors on the heap.
- \(M_{\text{object}}\) is object, collection, and serialization buffer overhead.

This is only an approximation. Java strings, list copies, serialization buffers, and VectorStore internals can push actual memory higher.

Never size batches based solely on file size or Document count. Observe heap usage, GC pauses, and write duration across different batch sizes.

## 5. EmbeddingModel's BatchingStrategy is a separate layer

Spring AI includes BatchingStrategy to split Document lists into groups fitting the embedding model's token limits. This mechanism addresses model input constraints, whereas PGvector's max-document-batch-size caps Documents processed in a storage batch.

These two layers do not replace each other:

~~~text
List<Document>
      |
      v
Embedding BatchingStrategy
Split by token limit
      |
      v
EmbeddingModel
Generate vectors
      |
      v
PgVectorStore batch
Limit by Document count
      |
      v
JDBC / PostgreSQL
~~~

If an individual Document exceeds the model's token limit, splitting the list into smaller batches will not solve it. Chunk that content before embedding. Do not rely on auto-truncation when the tail of a document may carry essential information.

When tuning batches, record both Document counts and actual total tokens. If the embedding provider is the bottleneck, changing PGvector's batch size will not improve end-to-end speed.

## 6. Bounded batch writing in the application

Do not load an entire corpus into a single List before calling VectorStore. Use a paginated reader or streaming iterator, accumulate a bounded batch, and flush as soon as thresholds are met.

The example below uses an Iterable yielding Documents incrementally. That Iterable must genuinely stream or fetch by cursor; if backed by an in-memory list of the entire corpus, memory remains unbounded.

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class PgvectorBatchWriter {

    private static final int BATCH_SIZE = 128;

    private final VectorStore vectorStore;

    public PgvectorBatchWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void write(Iterable<Document> source) {
        List<Document> batch = new ArrayList<>(BATCH_SIZE);

        for (Document document : source) {
            batch.add(document);

            if (batch.size() >= BATCH_SIZE) {
                flush(batch);
            }
        }

        if (!batch.isEmpty()) {
            flush(batch);
        }
    }

    private void flush(List<Document> batch) {
        vectorStore.add(List.copyOf(batch));
        batch.clear();
    }
}
~~~

This example only illustrates a Document count limit. In production, add total token limits, checkpoints, retries, and deterministic IDs. If a batch fails, record the batch ID and state for safe replay.

Note that DocumentReader.read() often returns a List<Document>. If the reader already loads an entire file or source into memory, flushing in batches afterward only bounds the write buffer, not the read phase. For large files, use paginated readers, streaming parsers, or per-source size caps.

## 7. Managing the JDBC Connection Pool

### 7.1. JDBC connections are finite resources

PgVectorStore uses JdbcTemplate to interact with PostgreSQL. JdbcTemplate acquires connections from the DataSource and returns them to the pool when operations finish.

Spring Boot typically auto-configures HikariCP when the JDBC starter is present. HikariCP reuses open connections to avoid the cost of establishing a new connection per operation.

Key concepts:

| Property | Meaning |
|---|---|
| maximumPoolSize | Maximum connections in the pool, including idle and active |
| minimumIdle | Minimum idle connections the pool tries to maintain |
| connectionTimeout | Maximum time to wait for a connection before timing out |
| maxLifetime | Maximum lifetime of a connection in the pool |
| idleTimeout | Time an idle connection may sit before eviction, when pool settings permit |
| leakDetectionThreshold | Threshold for flagging connections held too long to aid investigation |

A larger pool does not mean the database processes faster. Every active connection consumes backend resources and can amplify CPU, memory, lock, and I/O contention.

### 7.2. Configuring HikariCP in Spring Boot

Configuration example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: app_user
    hikari:
      pool-name: pgvectorPool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 30000
      max-lifetime: 1800000
  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        max-document-batch-size: 256
        initialize-schema: false
~~~

The pool numbers above are starting points for testing environments. Do not treat them as universal production defaults. Supply database passwords via a secret manager or secure environment configuration.

connection-timeout is the wait time to borrow a connection from the pool; it is not a query timeout. If SQL statements run too long, configure query timeouts separately.

max-lifetime should be set below the connection lifetime limits of any database proxy or network infrastructure so the pool retires old connections before infrastructure closes them abruptly.

### 7.3. Estimating total connection count

Count total connections across all instances, not just one JVM:

\[
C_{\text{total}} =
R \times P +
C_{\text{jobs}} +
C_{\text{other}} +
C_{\text{admin}}
\]

Where:

- \(R\) is the number of application replicas.
- \(P\) is maximumPoolSize per replica.
- \(C_{\text{jobs}}\) is connections reserved for workers or batch jobs.
- \(C_{\text{other}}\) is connections from other services.
- \(C_{\text{admin}}\) is headroom reserved for administration, migrations, and monitoring.

For example, 3 replicas with a max pool of 8 can open 24 connections, before counting job workers or other services. The sum must stay within PostgreSQL's connection budget and leave headroom for administration or failover.

### 7.4. Never equate pool size to thread count

Having 40 ingestion threads does not mean you need 40 JDBC connections. Many threads may be reading files, calling embedding APIs, or waiting on queues without holding a database connection.

Determine:

- How many writers may write concurrently?
- How long does a writer hold a connection?
- How many concurrent write transactions can PostgreSQL handle?
- How many connections does retrieval need to maintain latency?
- Do other jobs share the same DataSource?

If threads pile up waiting for connections while PostgreSQL is already CPU- or I/O-bound, raising maximumPoolSize will worsen contention. Lower concurrency or throttle batches before enlarging the pool.

### 7.5. Separating ingestion and retrieval load when needed

Ingestion is bursty write traffic; retrieval typically demands steady latency for user requests. If both workloads share one pool, a heavy ingestion run can exhaust connections and stall search queries.

Options to consider:

- Cap concurrent ingestion writers.
- Use bounded queues to pace batches.
- Reserve sufficient capacity for retrieval.
- Use separate pools or DataSources when operationally justified.
- Use a separate database or read replica if architecture and consistency requirements allow.

Do not spin up multiple large pools without accounting for total connections. Two pools in the same application still draw from the same PostgreSQL connection budget.

## 8. Transactions and connection hold time

A large ingestion job must never run in a single transaction lasting minutes or hours. Long transactions:

- Hold connections open too long.
- Retain locks longer than necessary.
- Increase rollback cost on failure.
- Pin database snapshots for extended periods.
- Make batch-level checkpointing and recovery difficult.

Split work into batches with explicit completion boundaries. Track batch status, Document count, start/end timestamps, and retry handling.

### 8.1. Do not hold transactions while waiting on the embedding provider

Embedding API calls are network operations with variable latency and retries. If a JDBC transaction opens before calling the provider and stays open while waiting, the connection sits occupied while PostgreSQL does no work.

In self-orchestrated pipelines, separate embedding generation from database writes where APIs and architecture allow. Once vectors are ready, perform the write inside a short, focused transaction.

When calling VectorStore.add(), the implementation may manage EmbeddingModel calls and JDBC internally. Never wrap an entire job or multi-minute workflow in @Transactional without knowing the implementation's transaction boundaries and when connections are acquired.

### 8.2. Choosing commit boundaries

Overly large batches create long transactions; overly small batches create excessive commits. Test multiple sizes and measure:

- Write duration per batch.
- Connection wait time.
- Rows committed.
- WAL generated.
- Lock waits and deadlocks.
- Error recovery behavior.

If a single call writes multiple sub-batches internally, verify whether the implementation can persist partial writes prior to failure. Do not assume every VectorStore adapter shares identical transaction semantics.

### 8.3. Idempotency on retry

PostgreSQL may commit a vector write right before the application loses network connectivity and misses the acknowledgment. Unsure whether the batch committed, the application may retry.

To prevent duplicate rows, assign stable IDs to Documents/chunks. PgVectorStore versions supporting upsert can replace existing rows sharing the same ID via the upsert operation. That API accepts Documents with pre-computed embeddings, so the application must generate vectors beforehand and verify the exact API for its release.

Never assume calling add() repeatedly with identical content automatically overwrites old rows. Behavior depends on IDs and the adapter implementation.

## 9. PostgreSQL resources to monitor

### 9.1. CPU

CPU is consumed by:

- Processing INSERT/UPDATE statements.
- Converting and storing vectors.
- Checking constraints and indexes.
- Updating HNSW or IVFFlat indexes.
- Running similarity queries and metadata filters.
- Vacuum, analyze, and background tasks.

If PostgreSQL CPU is already pegged during ingestion, raising writer concurrency will not raise throughput. Check whether the embedding provider, application, or database is the true bottleneck.

### 9.2. Memory

Critical memory areas include:

- shared_buffers: PostgreSQL's shared data cache.
- work_mem: budget per sort/hash operation in a query.
- maintenance_work_mem: budget for maintenance operations such as index builds and vacuum.
- Per-backend and extension memory.
- Operating system page cache.

work_mem is not a per-session total memory limit. A single query may allocate multiple sort/hash operators, and many sessions run concurrently. Setting work_mem too high risks exhausting RAM under concurrent queries.

maintenance_work_mem affects index build and vacuum speed, but must account for concurrent maintenance tasks and remaining server memory.

For HNSW, building and updating the graph index can require substantial memory. Track memory, CPU, and index build duration as the corpus grows.

### 9.3. Disk space and I/O

A vector store holds more than raw vectors. PostgreSQL also stores:

- Document text content.
- Metadata.
- Primary keys and secondary indexes.
- Vector indexes.
- WAL.
- Temporary files.
- Backups and replication data.

Higher vector dimensions increase raw vector storage. Updates and deletes generate dead row versions under MVCC, requiring vacuum to reclaim or reuse space.

Monitor disk usage, IOPS, read/write latency, WAL growth, and free space. A fast write burst can sustain heavy I/O pressure well after the application finishes sending batches.

## 10. WAL, checkpoints, and bulk write impact

PostgreSQL uses Write-Ahead Logging (WAL) to record changes before flushing to data files. Adding many Documents and updating indexes generates substantial WAL.

As ingestion accelerates:

- WAL volume climbs.
- Checkpoints occur more frequently as WAL thresholds are hit.
- Checkpoints flush dirty pages, driving I/O spikes.
- Replication lag can grow if standbys fall behind WAL generation.
- WAL archives or disk space can fill rapidly.

Never disable WAL or weaken durability guarantees just to speed up production ingestion. Measure WAL rate, checkpoint frequency, replication lag, and storage consumption.

PostgreSQL exposes parameters like max_wal_size, checkpoint_timeout, and checkpoint_completion_target to smooth checkpoints. These database-level settings must be tuned by a DBA for your workload, storage hardware, and durability requirements. Never alter them blindly just because one batch seems slow without diagnosing the root cause.

## 11. Vector indexes and update overhead

PGvector supports different index types. Common choices:

| Index | Characteristics | Ingestion impact |
|---|---|---|
| HNSW | Generally strong query quality/performance; slower builds and higher memory than IVFFlat | Every write maintains the graph index; initial index creation can be resource-intensive |
| IVFFlat | Often builds faster and uses less memory than HNSW, with different speed/recall tradeoffs | Requires evaluating cluster training and retrieval quality on actual data |
| NONE | No ANN index; exact scan searches | Simpler writes, though search can become expensive on large datasets |

For a large initial corpus load, benchmark both options: creating the index before ingestion versus creating it after bulk loading. PostgreSQL often builds an index over pre-loaded data more efficiently than updating it row by row in some workloads. However, Spring AI schema initialization may create indexes on startup; to control the index lifecycle explicitly, manage schemas via migrations and clear DBA workflows.

Never drop indexes on an active production table merely to speed up ingestion. While the index is missing, retrieval latency or quality may degrade severely. Test on staging or a new collection, measure index build time, and plan cutovers cleanly.

## 12. VACUUM, ANALYZE, and vector table maintenance

PostgreSQL uses MVCC. UPDATE and DELETE leave behind obsolete row versions; unreferenced versions are reclaimed or marked reusable by vacuum.

In a vector store:

- New ingestion mainly grows rows and indexes.
- Document updates create old row versions.
- Deleting many chunks creates dead tuples.
- Metadata and indexes also need maintenance.
- The planner needs fresh statistics to choose optimal query plans.

Keep autovacuum enabled and monitor its effectiveness. After large loads or significant data churn, consider running ANALYZE on the vector table to refresh statistics per DBA procedures.

Avoid using VACUUM FULL as routine maintenance. It acquires strong locks and rewrites the table, blocking normal access while running.

Example query to inspect table health:

~~~sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE relname = 'vector_store';
~~~

Substitute your configured schema/table name. Available statistic columns and permissions vary by PostgreSQL version.

## 13. Backpressure and concurrent writer count

If ingestion produces batches faster than PostgreSQL can write them, queues grow and application heap usage rises. Bound both pending batches and concurrent writers.

A flow with backpressure:

~~~text
Source Reader
     |
     v
Bounded Queue
     |
     v
Embedding Workers
     |
     v
Bounded Write Queue
     |
     v
PGvector Writers
     |
     v
PostgreSQL
~~~

Key principles:

- Queues have bounded capacity.
- Writer count stays within the ingestion connection budget.
- Never open a fresh connection per Document.
- Never hold a connection while reading files or waiting on embedding APIs.
- Apply backpressure when pending pool threads or PostgreSQL latency rise.
- Separate embedding concurrency limits from JDBC concurrency limits.
- Pause reading new sources when queues reach thresholds.

A single-threaded writer can deliver plenty of throughput when the database is small or the embedding provider is the bottleneck. Increase concurrency only after measuring and verifying PostgreSQL still has CPU, memory, and I/O headroom.

## 14. Observing the connection pool and PostgreSQL

### 14.1. Application-side metrics

Track HikariCP metrics:

| Metric | What to watch |
|---|---|
| Active connections | Connections currently in use |
| Idle connections | Connections available in pool |
| Pending threads | Threads waiting for a connection |
| Connection acquisition time | Time taken to borrow a connection |
| Connection timeout count | Waits exceeding connectionTimeout |
| Connection usage time | Duration connections remain checked out |
| Leak detection | Connections appearing held longer than expected |

If active connections frequently hit maximumPoolSize and pending threads climb, the pool is under pressure. Yet before expanding the pool, inspect PostgreSQL CPU, I/O, query latency, and lock waits. If the database is already saturated, enlarging the pool makes matters worse.

### 14.2. PostgreSQL-side metrics

Useful observability views:

- pg_stat_activity: active sessions, states, running queries, and wait events.
- pg_stat_database: transactions, block reads/hits, and database-level counters.
- pg_stat_user_tables: estimated live/dead tuples, vacuum, and analyze timestamps.
- pg_stat_user_indexes: index scan counts.
- pg_stat_wal and version-appropriate checkpoint statistics: WAL volume and write activity.
- pg_stat_statements when enabled: query execution counts and timings.

Example counting sessions by state:

~~~sql
SELECT
    state,
    count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY sessions DESC;
~~~

To evaluate similarity queries, run EXPLAIN (ANALYZE, BUFFERS) on the corresponding SQL in a test environment or when you understand the runtime impact of executing the query. Inspect the query plan, buffer hits/reads, and execution time.

### 14.3. Logging ingestion metrics

Every job should record:

- Documents and chunks read.
- Documents per batch.
- Estimated total tokens.
- Embedding duration.
- Connection acquisition wait time.
- Database write duration.
- Retry counts and errors.
- Throughput in Documents/sec and tokens/sec.
- Heap usage, GC pauses, and queue depth.
- WAL growth and replication lag if applicable.

Include jobId, batchId, and sourceId in structured logs to correlate failures without logging full document text.

## 15. Benchmarking and tuning workflow

Never change batch size, pool size, writer concurrency, and index settings all at once. Establish a baseline and adjust one variable at a time.

### Step 1: Capture a baseline

Use a fixed, representative corpus:

- EmbeddingModel, model version, and dimensions.
- Chunking, metadata, and Document count.
- PGvector index configuration.
- PostgreSQL and HikariCP configuration.
- Concurrent retrieval load if production mixes reads and writes.

Record throughput, p50/p95 batch latency, heap usage, connection metrics, CPU, I/O, and WAL.

### Step 2: Test write batch sizes

Sweep a moderate range such as 32, 64, 128, and 256 Documents. These are test points, not universal recommendations.

Keep writer concurrency and pool size constant. Compare write time, memory, errors, and throughput.

### Step 3: Test writer concurrency

Pick a solid batch size, then test one, two, or a few writers. Watch active/pending connections, database CPU, lock waits, and I/O.

If throughput stalls while latency and queue depth climb, reduce concurrency.

### Step 4: Tune the connection pool

Determine how many writers genuinely require concurrent database connections, then size maximumPoolSize around that figure plus retrieval and other service needs within the total connection budget.

Never enlarge the pool just to clear pending threads if the database is already saturated.

### Step 5: Evaluate index and maintenance impact

Compare write overhead with HNSW, IVFFlat, or no index in a test environment. Measure index build time, disk footprint, query latency, and retrieval Recall/quality.

Check WAL, checkpoints, autovacuum, and statistics after bulk loads.

### Step 6: Pick a configuration aligned with goals

A good configuration balances:

- Ingestion throughput.
- Batch latency.
- Retrieval latency during ingestion.
- JVM and PostgreSQL memory.
- Connection counts.
- WAL and disk space.
- Retrieval quality.
- Retry and recovery capability.

Do not optimize solely for Documents/sec if it degrades user search latency or starves other workloads on the database.

## 16. Reference configuration example

The following example illustrates a bounded ingestion workload for a Spring Boot application:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/knowledge
    username: knowledge_app
    hikari:
      pool-name: pgvectorPool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 30000
      max-lifetime: 1800000

  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        max-document-batch-size: 256
        initialize-schema: false

app:
  ingestion:
    source-page-size: 40
    write-batch-max-documents: 128
    max-concurrent-writers: 2
~~~

How to read this configuration:

- The application fetches at most 40 sources per pass.
- Writers accumulate at most 128 Documents per store call.
- PGvector enforces a configured cap of 256 Documents per internal batch.
- Ingestion runs at most two concurrent writers.
- HikariCP allows up to eight connections for the DataSource, leaving capacity for other application operations.
- Schema is managed separately rather than auto-initialized on every production startup.

These numbers are examples only. Factor in replica count, retrieval traffic, migrations, and other systems' connections before finalizing pool sizes. Dimensions must match your model and vector table.

## 17. Common tuning mistakes

### 17.1. Setting max-document-batch-size too high

The default 10,000-Document limit does not mean your database can efficiently process writes that large. Size batches according to memory, chunk size, and real write capacity.

### 17.2. Confusing document batches with token batches

A small Document batch can still exceed token limits if individual Documents are huge. Chunk content and configure an appropriate BatchingStrategy.

### 17.3. Raising Hikari maximumPoolSize for speed

More concurrent connections can push PostgreSQL CPU and memory higher. Measure database saturation before expanding the pool.

### 17.4. Wrapping all ingestion in one transaction

Long transactions prolong connection hold times and make rollbacks expensive. Break work into checkpointed, retryable batches.

### 17.5. Spawning too many writers

Excessive writer concurrency increases lock contention, WAL, I/O, and pool waits. Ramp up gradually and measure.

### 17.6. Ignoring WAL and disk capacity

Heavy write bursts rapidly expand WAL, triggering frequent checkpoints and replication lag. Monitor disk space, WAL archives, and standbys.

### 17.7. Ignoring autovacuum and statistics

Frequent updates and deletes leave dead tuples in tables and indexes. Keep autovacuum running and monitor analyze/vacuum activity.

### 17.8. Benchmarking ingestion without retrieval

Batch optimizations can speed up writes while slowing live user queries during ingestion. Run mixed read/write benchmarks if production serves both simultaneously.

## 18. Production checklist

- [ ] Distinguished source page size, embedding token batch, PGvector document batch, and application write batch.
- [ ] Tuned max-document-batch-size via benchmarks rather than targeting the default cap.
- [ ] Bounded buffers by both Document count and estimated tokens.
- [ ] Large sources are read via pagination or streaming.
- [ ] Verified EmbeddingModel and dimensions match the schema.
- [ ] HikariCP maximumPoolSize fits within the total connection budget across all replicas and jobs.
- [ ] Writer concurrency is bounded and tuned to PostgreSQL capacity.
- [ ] JDBC connections are never held while waiting on source reads or embedding APIs.
- [ ] Transactions are scoped per batch rather than spanning entire long-running jobs.
- [ ] Stable IDs and upsert/retry strategies align with the PGvector version.
- [ ] Checkpoints and batch reconciliation handle timeouts or connection drops.
- [ ] Monitored active/idle/pending connections and connection timeouts.
- [ ] Monitored CPU, memory, I/O, WAL, checkpoints, and replication lag.
- [ ] Autovacuum and table statistics are actively monitored.
- [ ] Index type is selected balancing write throughput and query quality.
- [ ] Benchmarked ingestion concurrently with retrieval traffic.
- [ ] Alerts configured for disk usage, pool exhaustion, batch failures, and queue growth.
- [ ] Schema/index migrations follow a dedicated production workflow.

## 19. Key Takeaways

- PGvector provides max-document-batch-size to cap Documents per store batch; the current default is 10,000, though optimal batch sizes require benchmarking.
- EmbeddingModel's BatchingStrategy handles token limits; it is distinct from PGvector's Document count batch limit.
- Application write batch size, writer concurrency, and Hikari maximumPoolSize are three separate levers.
- HikariCP reuses JDBC connections; enlarging the pool does not guarantee higher PostgreSQL throughput.
- Total connection budgets must cover all replicas, workers, other services, and administrative headroom.
- Keep transactions short, avoid holding connections while awaiting the embedding provider, and never wrap an entire ingestion run in one transaction.
- Use stable IDs and upsert where supported so retries do not create duplicate records.
- Monitor CPU, memory, I/O, WAL, checkpoints, indexes, and autovacuum during heavy loads.
- HNSW typically carries higher build/update and memory overhead than IVFFlat; index selection must balance write speed with retrieval quality.
- Benchmark both ingestion and retrieval under realistic combined load before locking production settings.

## References

- [Spring AI Reference – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI Reference – Vector Databases and Batching Strategy](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Boot Reference – SQL Databases and DataSource](https://docs.spring.io/spring-boot/reference/data/sql.html)
- [HikariCP – About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)
- [PostgreSQL – Resource Consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html)
- [PostgreSQL – WAL Configuration](https://www.postgresql.org/docs/current/wal-configuration.html)
- [PostgreSQL – Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
- [PostgreSQL – Populating a Database](https://www.postgresql.org/docs/current/populate.html)

Property names, builder options, and artifacts may change across Spring AI releases. Consult the documentation for your exact BOM version before deploying.
