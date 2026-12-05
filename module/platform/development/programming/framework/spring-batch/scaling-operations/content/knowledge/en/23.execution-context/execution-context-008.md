# Avoiding Oversized Objects in Spring Batch ExecutionContext

When writing a Spring Batch job that processes several million records, developers are sometimes tempted to store “everything needed to resume” in `ExecutionContext`: the list of remaining IDs, an already-read page of data, an entire JPA entity, or API response payloads. That might seem convenient for restarts. Yet in Spring Batch, **`ExecutionContext` is a small, persistable metadata/checkpoint store**, **not a place for entire work payloads, large caches, or application object graphs**.

Every time a context is saved to `JobRepository`, the framework must serialize its state. A large object inflates metadata size, CPU/heap usage, and commit-time I/O; on restart, the worker must deserialize that object under the current application version. If classes change, an object is non-serializable, a snapshot becomes stale, or many workers write large payloads concurrently, the system slows down, fails, and can even lose the ability to recover accurately.

This lesson belongs to the **ExecutionContext** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module's goal is scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and selecting architectures aligned with real resources.

**Learning objectives:**

- Explain why `ExecutionContext` must stay **small, schema-stable, and sufficient to reconstruct state**.
- Understand serialize/deserialize costs and their impact on `JobRepository` and chunk transactions.
- Identify objects that must not be stored: large collections, JPA entities, connections, streams, buffers, secrets.
- Redesign toward **checkpoints + snapshot/manifest URIs + business keys/ranges** instead of stuffing payloads into context.
- Apply these patterns properly in multi-threaded steps, local/remote partitioning, and remote chunking.
- Measure context size, test restart/fault injection, and reconcile output data.

## 1. What Is ExecutionContext Used For?

`ExecutionContext` is a key–value structure managed by Spring Batch at the `StepExecution` or `JobExecution` level. Contexts can be persisted to `JobRepository` so a job can recover after a stop or failure.

Examples of useful metadata:

```text
orders.reader.schemaVersion = 1
orders.reader.resumeAfterId = 25000
input.snapshotId = B2026-11
input.manifestId = import-orders-B2026-11-v3
partition.startId = 20001
partition.endId = 30001
partition.bucketId = 2
```

The keys above are **application-defined contracts**, not default keys for every Spring Batch reader. State saved by built-in readers may use different keys; keep names and semantics consistent across restarts.

**Context answers the question:** *“What does the next attempt need to know to resume this piece of work from a valid checkpoint?”* It should never try to answer: *“What are all the objects the worker currently holds in RAM?”*

### Three Data Layers to Separate

| Layer | Role | Example | Appropriate Location |
| --- | --- | --- | --- |
| **Business input/output** | Actual data being processed, potentially huge | Millions of orders, CSV files, event payloads | Databases, object storage, data lakes, contract-backed queues |
| **Metadata/checkpoint** | Minimal references and progress | `snapshotId`, `nextId`, `fileUri`, `offset` | `ExecutionContext` |
| **Runtime working set/cache** | Temporary buffers for throughput | Current JDBC page, prefetch buffers, lookup caches | Bounded heap, dedicated datasource/cache; never persist buffers into context |

The strength of this separation: the job can reconstruct its runtime working set from **durable data sources** and a tiny checkpoint. Context never becomes a duplicate of the entire dataset.

## 2. ExecutionContext Is Persistable Metadata, Not Shared Memory

Distinguish three state sources:

| Component | Scope | Purpose | Pitfall |
| --- | --- | --- | --- |
| `JobParameters` | Job inputs; identifying parameters define `JobInstance` | Lock `batchId`, snapshot version, config flags | Never update like a per-chunk checkpoint |
| `JobExecutionContext` | `JobExecution` | Shared metadata across Steps | Never store millions of items or per-partition progress under one key |
| **`StepExecutionContext`** | **`StepExecution`** | Reader checkpoints, partition ranges, stream state | Must serialize, persist, and restore consistently |

`ExecutionContext.put(...)` only updates the in-memory map. The framework persists the context to the repository through the Step/Job lifecycle, typically via `ItemStream.update(...)` at managed chunk boundaries. **Having called `put` does not mean data is durable.**

In particular, putting a large mutable object into the map and mutating its internals later is not a reliable checkpoint: the context's dirty-tracking mechanism may miss internal field mutations made without `put(...)`. Store only simple, immutable values or explicitly re-write checkpoint values through the proper API.

## 3. What Stages Does a Large Context Go Through?

```mermaid
flowchart TB
    R["ItemStream.update(context)"] --> C["ExecutionContext in RAM"]
    C --> S["ExecutionContextSerializer"]
    S --> JR["JobRepository update"]
    JR --> DB[("Metadata DB\nBATCH_*_EXECUTION_CONTEXT")]
    DB --> DS["Deserialize on restart"]
    DS --> OP["ItemStream.open(context)"]
    OP --> NEXT["Resume processing"]
```

Every stage has limits:

1. **RAM:** the object graph occupies JVM memory until references are cleared.
2. **Serialization:** the serializer must traverse and encode data; more complex objects are far costlier.
3. **Metadata SQL:** writes serialized values to `JobRepository` tables; large contexts create heavy byte I/O and transaction overhead.
4. **Restart:** must fetch and deserialize all required state; class/schema errors can block workers from opening readers.
5. **Distributed execution:** when manager and workers share `JobRepository`, incompatible serializer/class versions cause cross-JVM failures.

`ExecutionContextSerializer` may emit Java-serialized Base64 strings, JSON, or another format depending on configuration and version. **Do not judge size or compatibility from visual appearance.** Base64 is also not security encryption.

### Where Does JDBC Metadata Usually Live?

The `JdbcJobRepository` schema typically includes:

- `BATCH_STEP_EXECUTION_CONTEXT`: context keyed by `STEP_EXECUTION_ID`.
- `BATCH_JOB_EXECUTION_CONTEXT`: context keyed by `JOB_EXECUTION_ID`.
- Columns such as `SHORT_CONTEXT` and `SERIALIZED_CONTEXT` (exact structure/column types depend on version, database, and table prefix).

Oversized objects can exceed column/configuration limits or incur heavy LOB storage costs. **Never assume a LOB column lets contexts grow without bound or impact on the job.**

## 4. Six Consequences of Storing Oversized Objects

| Consequence | Symptom | Why Does It Happen? |
| --- | --- | --- |
| **Higher Heap/GC** | Allocation spikes, full GCs, OOM, killed workers | Holding collections plus serialized byte/JSON buffers |
| **Slower chunk commits** | Higher commit latency, lower throughput | Metadata must serialize and write within the checkpoint cycle |
| **`JobRepository` bottleneck** | Connection pool waits, lock waits, transaction timeouts | Many workers updating large metadata frequently |
| **Slow or broken restarts** | Deserialization failures or missing classes | New runtime must decode every legacy serialized object |
| **Payload/PII exposure** | Metadata and backups retain unnecessary data | Object graphs drag along sensitive fields |
| **Broken checkpoint logic** | Missing/duplicate data after replay | Uncommitted payloads saved as “done”, or source mutates |

Important: **Even a small object can still be inappropriate** if it holds a `Connection`, `InputStream`, or credentials. Large objects amplify these risks, yet size is not the sole design criterion.

### Comparing Cost with a Rough Calculation

Suppose one worker persists `200 KiB` of serialized context and performs `1,000` checkpoints:

\[
D_{\text{serialized}} \approx 200 \text{ KiB} \times 1000
                    \approx 195 \text{ MiB}
\]

With 16 workers carrying a similar load, the total **context payload generated across serializations** approaches **3.05 GiB**. This is purely an illustrative calculation: it is **not** final DB table size, does not account for WAL, indexes, backups, or replication bytes, and depends on whether the framework rewrites the context every time.

If each worker instead stores `2 KiB` of metadata, serialized bytes for this part drop by roughly 100x under the same assumptions.

**There is no universal “maximum X KB ExecutionContext” threshold for every system.** Set an **internal budget** grounded in your database, serializer, worker count, chunk frequency, and commit/restart SLOs. For example, a team might alert when serialized context exceeds a few KiB and block unexpected growth, but that is an **application policy**, not a built-in Spring Batch limit.

## 5. Anti-Pattern: Storing Remaining Items in Context

An error-prone approach:

```java
import java.util.List;
import org.springframework.batch.item.ExecutionContext;

public void saveRemainingOrders(
        ExecutionContext context,
        List<Order> pendingOrders) {

    // Never do this for thousands or millions of items.
    context.put("pendingOrders", pendingOrders);
}
```

Problems:

- `pendingOrders` can consume hundreds of MB, even when a few keys suffice to re-read.
- `Order` or nested fields may not be serializable.
- Objects can drag in JPA entities, lazy proxies, collections, PII, and circular references.
- On restart, a newer `Order` class may fail to read legacy bytes.
- If the reader already read items whose chunk hasn't committed, the “remaining” list may not reflect real transaction boundaries.

**Alternative:** keep **durable data sources**, and store positions and references:

```java
context.putString("input.snapshotId", "B2026-11");
context.putLong("orders.reader.resumeAfterId", 25000L);
context.putString("input.manifestId", "orders-B2026-11-v3");
```

This remains illustrative. `resumeAfterId` must be recorded at a **valid checkpoint**, never from the “highest ID ever seen”.

## 6. Anti-Pattern: Storing JPA Entities or Object Graphs

```java
// Examples to avoid:
context.put("lastOrder", orderJpaEntity);
context.put("customerWithOrders", customerJpaEntity);
```

A JPA entity should never serve as a durable checkpoint because:

- Hibernate lazy fields/proxies may fail serialization.
- After restart, a detached entity is no longer attached to the old `EntityManager`.
- Business class/schema changes can break Java serialization.
- Object graphs can pull in sensitive fields or deep relation trees.
- “Holding the current entity” does not prove the writer committed that item.

Replace with IDs and versions:

```java
context.putLong("orders.reader.lastCommittedId", 25000L);
context.putString("input.snapshotId", "orders-import-v3");
context.putInt("orders.checkpoint.schemaVersion", 1);
```

Upon restart, the reader uses the ID/snapshot to query the locked source again. If the input contains multiple versions per ID, the checkpoint must carry enough version/sort keys to reconstruct the exact order.

## 7. Anti-Pattern: Storing JDBC Connections, Streams, or Runtime Resources

Values that must never enter `ExecutionContext`:

```java
context.put("connection", jdbcConnection);  // Wrong
context.put("resultSet", jdbcResultSet);      // Wrong
context.put("inputStream", openedStream);    // Wrong
context.put("thread", Thread.currentThread()); // Wrong
context.put("executor", taskExecutor);       // Wrong
```

These objects have lifecycles tied to processes, threads, or external handles. Even if a type happens to implement `Serializable`, it **cannot represent a valid connection or file descriptor after restart**.

Right approach:

- Store **URIs/paths/object versions**; open a fresh `InputStream` inside reader `open(...)`.
- Store **query predicates, ranges, snapshot IDs**; obtain fresh JDBC connections/cursors from `DataSource`.
- Store **partition keys**; dispatch worker threads/JVMs via executors/handlers.
- Never serialize Spring beans; inject dependencies via the container on the new worker.

## 8. End-to-End Problem: Processing Two Million Orders

Suppose each `batchId=B2026-11` contains **2,000,000 orders**. We want to run 16 partitions concurrently, with each worker committing chunks of `200` items.

### Wrong Design

The manager loads all two million items into a `List<Order>`, splits it into 16 sublists, and assigns:

```java
ExecutionContext partitionContext = new ExecutionContext();
partitionContext.put("orders", oneLargePartitionList);
```

Each worker context must now serialize and restore a huge collection. When workers only need to query by ID/range, this is both redundant and a `JobRepository` bottleneck.

### Better Design

1. **Data source** is locked by `batchId`/snapshot version, e.g., a `staging_orders` table.
2. **`Partitioner`** creates 16 logical work units with stable names.
3. Each partition's `ExecutionContext` holds only `startId`, `endId`, `snapshotId`, and essential config keys.
4. `@StepScope` workers open readers scoped to their own `StepExecution`, filtering by batch/range.
5. Readers maintain proper `ItemStream`/checkpoints; writers enforce business keys and idempotency.
6. On restart, workers recreate readers from **persisted lightweight metadata**, never deserializing lists of orders.

```mermaid
flowchart TB
    SOURCE[("Input snapshot / staging_orders\n2,000,000 orders")] --> M["Manager PartitionStep"]
    M --> P["Partitioner: 16 ranges"]
    P --> C0["Context #0\nstart/end/snapshot"]
    P --> C1["Context #1\nstart/end/snapshot"]
    P --> CN["Context #15\nstart/end/snapshot"]
    C0 --> W0["Worker 0\nStepScoped Reader"]
    C1 --> W1["Worker 1\nStepScoped Reader"]
    CN --> WN["Worker 15\nStepScoped Reader"]
    W0 --> D[("Output DB")]
    W1 --> D
    WN --> D
    C0 --> JR[("JobRepository\nlightweight metadata")]
    C1 --> JR
    CN --> JR
```

**Core point:** shrinking context size **does not** mean storing no state. We still persist everything required to recover the *exact same logical work* and committed position.

## 9. Example Partitioner Storing Only ID Ranges and Snapshot

Below is Java 17+ with Spring Batch 5.x. It assumes a **locked** ID partitioning plan; in production, bind it to a durable `JobInstance`/snapshot.

```java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class CompactRangePartitioner implements Partitioner {
    private final long startInclusive;
    private final long endExclusive;
    private final int partitions;
    private final String snapshotId;

    public CompactRangePartitioner(
            long startInclusive,
            long endExclusive,
            int partitions,
            String snapshotId) {

        long size = Math.subtractExact(endExclusive, startInclusive);
        if (size <= 0 || partitions <= 0 || size < partitions
                || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid partition plan");
        }

        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
        this.partitions = partitions;
        this.snapshotId = snapshotId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        // Logical partition count remains fixed for the same JobInstance.
        long total = endExclusive - startInclusive;
        long base = total / partitions;
        long remainder = total % partitions;
        long cursor = startInclusive;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (int i = 0; i < partitions; i++) {
            long width = base + (i < remainder ? 1 : 0);
            long upper = Math.addExact(cursor, width);

            ExecutionContext context = new ExecutionContext();
            context.putLong("range.startId", cursor);
            context.putLong("range.endId", upper);
            context.putString("input.snapshotId", snapshotId);
            context.putInt("input.schemaVersion", 1);

            result.put(
                    String.format(Locale.ROOT, "range-%03d", i),
                    context);
            cursor = upper;
        }
        return result;
    }
}
```

Each partition stores **four simple values** with zero item payloads. The half-open interval `[startId, endId)` avoids boundary overlap.

**Notes:**

- `gridSize` is a framework-supplied hint; this implementation intentionally uses the locked `partitions` count so ranges don't shift on restart.
- Keep names like `range-000` and data mappings immutable within the same `JobInstance`.
- Ensure the source snapshot never mutates; ID ranges prove **disjoint key domains**, not automatically that every input row is covered.
- If IDs are skewed, measure item counts and durations per range and optimize the plan for **the next `JobInstance`**, never by editing mappings on a `JobInstance` that already has checkpoints.

## 10. Late-Binding Workers Without Loading Huge Lists

The `@StepScope` reader receives metadata from the worker `StepExecution` and queries the source by range predicate.

```java
import javax.sql.DataSource;
import java.util.Map;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.batch.item.database.support.PostgresPagingQueryProvider;
import org.springframework.batch.item.database.Order;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcPagingItemReader<RawOrder> rangeReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['range.startId']}") Long startId,
        @Value("#{stepExecutionContext['range.endId']}") Long endId,
        @Value("#{stepExecutionContext['input.snapshotId']}") String snapshotId) {

    if (batchId == null || batchId.isBlank()
            || startId == null || endId == null
            || startId >= endId
            || snapshotId == null || snapshotId.isBlank()) {
        throw new IllegalArgumentException("Invalid worker context");
    }

    // Example assumes source data is locked per batchId/snapshotId.
    var query = new PostgresPagingQueryProvider();
    query.setSelectClause("SELECT id, amount");
    query.setFromClause("FROM staging_orders");
    query.setWhereClause(
            "WHERE batch_id = :batchId AND id >= :startId AND id < :endId");
    query.setSortKeys(Map.of("id", Order.ASCENDING));

    return new JdbcPagingItemReaderBuilder<RawOrder>()
            .name("ordersRangeReader")
            .dataSource(dataSource)
            .queryProvider(query)
            .parameterValues(Map.of(
                    "batchId", batchId,
                    "startId", startId,
                    "endId", endId))
            .pageSize(200)
            .rowMapper((rs, index) -> new RawOrder(
                    rs.getLong("id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

In a real project, `RawOrder` is an application-defined record/class, e.g.:

```java
import java.math.BigDecimal;

public record RawOrder(long id, BigDecimal amount) {}
```

**Limitation of this example:** `snapshotId` is checked for metadata validation, yet the SQL filters only on `batchId`. Thus, the example **assumes `batchId` already locks the snapshot data**; if the source stores multiple versions within the same batch, filter on the real snapshot/version column (or query a version-specific immutable table) so restarts cannot read altered inputs.

Additional conditions:

- `id` must be a **unique sort key within the query scope**. Otherwise, use a composite sort key.
- The reader uses `saveState(true)` and a stable name for checkpointing, yet **the source must stay immutable** and follow the `ItemStream` lifecycle.
- Across restarts, partition ranges and reader names must never change arbitrarily.
- `@StepScope` isolates beans per **`StepExecution`**, not per thread. Avoid letting multiple chunk threads share one worker's stateful reader unless safety is proven.
- For partitioned queries, evaluate indexes on `(batch_id, id)`; inspect real query plans before increasing worker counts.

Data never needs to load completely into the manager's memory; each worker pages directly from the database within its assigned range.

## 11. Worker Step and Idempotent Writer

Chunk size is the unit of processing and transaction commit—not the size of objects stored in context.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step compactWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcPagingItemReader<RawOrder> rangeReader,
        ItemProcessor<RawOrder, ProcessedOrder> processor,
        ItemWriter<ProcessedOrder> writer) {

    return new StepBuilder("compactWorkerStep", jobRepository)
            .<RawOrder, ProcessedOrder>chunk(200, transactionManager)
            .reader(rangeReader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

`ProcessedOrder`, `processor`, and `writer` are application-supplied components; the snippet illustrates Step configuration. There is zero reason to store an entire `Chunk<RawOrder>` inside `ExecutionContext` just because the Step uses chunk size 200.

When target tables have an appropriate unique business key, writers can perform idempotent writes:

```sql
CREATE TABLE processed_orders (
    batch_id varchar(80) NOT NULL,
    order_id bigint NOT NULL,
    amount numeric(18,2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

-- PostgreSQL: idempotently update current state
-- assuming identical input/version always yields identical amount.
INSERT INTO processed_orders (batch_id, order_id, amount)
VALUES (:batchId, :orderId, :amount)
ON CONFLICT (batch_id, order_id)
DO UPDATE SET amount = EXCLUDED.amount;
```

Upserts do not automatically suit append-only ledgers, cumulative balances, or external API side effects. You need business keys/versions and deduplication aligned with domain semantics.

## 12. Using Manifests/URIs Instead of Stuffing Lists into Context

If inputs are hundreds of files or millions of objects that cannot be expressed as a simple numeric range, create an external **durable manifest**, then store only the **manifest ID/URI and checksum**.

```mermaid
flowchart LR
    CREATE["Prepare snapshot"] --> M[("Immutable manifest\nObject Storage / DB")]
    M --> ID["manifestId + checksum"]
    ID --> EC["Small ExecutionContext"]
    EC --> W["Worker StepExecution"]
    W --> M
    W --> DATA["Stream assigned input slice"]
    DATA --> OUT[("Output DB")]
```

Example:

```java
import org.springframework.batch.item.ExecutionContext;

public final class ManifestCheckpoint {
    public static final String URI = "input.manifestUri";
    public static final String SHA = "input.manifestSha256";
    public static final String SNAPSHOT = "input.snapshotId";

    public static void set(
            ExecutionContext context,
            String manifestUri,
            String sha256,
            String snapshotId) {

        if (manifestUri == null || manifestUri.isBlank()
                || sha256 == null || sha256.isBlank()
                || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Missing manifest metadata");
        }

        context.putString(URI, manifestUri);
        context.putString(SHA, sha256);
        context.putString(SNAPSHOT, snapshotId);
    }
}
```

An example context:

```text
input.manifestUri = s3://etl-input/orders/B2026-11/manifest-v3.json
input.manifestSha256 = 6d5f... (actual computed hash)
input.snapshotId = B2026-11
reader.fileIndex = 17
reader.positionInFile = 20000
```

**Requirements for the manifest:** contents must be **immutable/versioned** with a real checksum or object version; workers must have access permissions on restart; and manifest schemas must stay compatible across deployments.

**Never assume saving a URI is enough** if the URI points to a mutable `latest.json` that can be overwritten. In that case, the context is tiny yet still unreliable. Saving a **durable reference** must go hand in hand with a snapshot strategy.

### What If the Manifest Itself Is Too Large to Load Whole?

Do not put the entire manifest into `ExecutionContext`. Instead, you can:

- Split the manifest by shard/file with fixed IDs.
- Stream the manifest in pages and seek by cursor/filename.
- Use an index table keyed by `(batchId, shardId)`.
- Store `shardId` and the **committed** position within the current shard.
- Keep only a bounded working set in heap, reconstructible from the manifest on restart.

## 13. Durable Work-Table Pattern for Very Large Datasets

When a single pointer cannot represent checkpoints—for instance, multiple consumers claiming items independently or out-of-order commits—consider a **work table** instead of a giant list in context.

```sql
CREATE TABLE batch_work_items (
    batch_id varchar(80) NOT NULL,
    item_id bigint NOT NULL,
    payload_ref text NOT NULL,
    status varchar(24) NOT NULL,
    worker_lease_until timestamp NULL,
    PRIMARY KEY (batch_id, item_id)
);

CREATE INDEX idx_batch_work_status
    ON batch_work_items (batch_id, status, item_id);
```

Here, `ExecutionContext` might hold only `batchId`, `snapshotId`, or a partition/shard ID. The work table tracks **per-item status**, queried and claimed via transactions and unique keys.

A real claim/lease design must address:

- Multiple workers claiming an item concurrently require proper locks, CAS, or atomic SQL.
- Expired leases cause items to be reassigned → writers must be idempotent.
- `status=DONE` must commit atomically with business outputs (when in the same DB transaction), or be reconciled across separate resources.
- Never rely on unlocked `SELECT status='NEW'` followed by `UPDATE` across concurrent workers.
- Work tables require cleanup/retention policies and appropriate indexes.

**A work table is not “free”:** it adds DB overhead and operational complexity; use it when per-item distribution or state is genuinely required. For stable input snapshots and clean partition ranges, small checkpoints are usually simpler.

### Never Use ExecutionContext as an Outbound Event Queue

A similar anti-pattern is `context.put("pendingNotifications", eventList)`: after every chunk, the list of unsent messages grows and gets serialized into checkpoints. If a worker crashes between sending events and persisting the context, that list offers no reliable ack or deduplication protocol. Worse, on job restart or broker redelivery, events can fire twice.

When business events must tie to a DB transaction, consider the **transactional outbox** pattern: the writer persists business outputs and an outbox row with a unique `eventId` in **the same DB transaction**; an independent publisher dispatches committed events; consumers deduplicate by `eventId`. `ExecutionContext` only stores batch checkpoints, **never the backlog of unsent events**. Even an outbox can publish duplicates if the publisher crashes after broker ack, so idempotency and reconciliation remain essential.

## 14. Separating Persistent State from Runtime Caches

Some applications cache lookup maps (e.g., 500,000 product codes) to avoid querying per item. Caching can legitimately boost throughput, yet **you must never persist the cache inside `ExecutionContext`**.

### Better Design

- A dedicated cache component/service bounded by capacity and TTL.
- The cache can be rebuilt from the database/object storage when a worker restarts.
- If the cache depends on a snapshot, store `cacheVersion`/`snapshotId` in context to load the right dataset.
- Never put an un-synchronized mutable cache inside a singleton shared across workers.
- If large memory is required, benchmark heap/GC, warm-up cost, and evaluate an external cache.

```java
// Store only the identity of the cache version:
context.putString("lookup.snapshotId", "catalog-v42");

// CacheManager/Repository loads data by snapshot when the worker runs.
// Never call context.put("catalogCache", 500_000_ProductObjects).
```

If a cache does not affect correctness and only helps performance, you may not need any cache key in context at all; it simply initializes at runtime.

## 15. Transactions and Checkpoints: Small Contexts Must Still Be Accurate

`ExecutionContext` must be **small without missing recovery information**. A checkpoint holding only `lastSeenId` is wrong if the reader runs ahead of writes/commits.

```mermaid
sequenceDiagram
    participant R as ItemReader
    participant P as Processor
    participant W as Writer
    participant EC as ExecutionContext
    participant DB as Output DB
    R->>R: Read IDs 1..100
    R->>P: Process items
    P->>W: Pass outputs
    W->>DB: DML inside chunk transaction
    W-->>EC: ItemStream.update at checkpoint
    EC-->>DB: Persist metadata via JobRepository
    Note over DB: Commit/rollback depends on real resources
```

This conceptual diagram reminds us that **`ItemStream.update` places state into context before commit** in a normal chunk lifecycle. When a transaction rolls back, **the progress persisted on the prior commit** is the only reliable recovery point; never use in-RAM state read further ahead to mark completion.

### Two Distinct Topologies

| Topology | What Can Happen | Safeguard |
| --- | --- | --- |
| Output DB and `JobRepository` share a real transaction | Outputs and metadata can commit/rollback together | Verify datasource/transaction manager and failure paths |
| Output DB is DB-B, `JobRepository` is DB-A | DB-B commits and DB-A metadata updates are not atomic | Idempotent writer, stable inputs, reconciliation |

**Larger objects make metadata updates heavier**, yet shrinking size alone never fixes a broken transaction topology. Test crashes right before/after commit and compare actual outputs against checkpoints.

## 16. Multi-Threaded Step: Never Keep an Item Backlog in One Context

In a multi-threaded Step, multiple chunks run concurrently while sharing **one `StepExecution` and `StepExecutionContext`**. If every thread appends items to a “processed” list in context, you hit:

- Thread races when mutating the list/map.
- Mutable objects modified without triggering the context dirty flag.
- Serialized objects growing larger after every chunk.
- Commit order diverging from read order, corrupting “done” state.
- OOM as backlogs or item counts climb.
- Extended transaction durations while serializing contexts.

**Do not drop a `ConcurrentHashMap` into context and consider the problem solved.** A concurrent map avoids certain races, yet still creates a bloated payload, breaks checkpointing, and may fail serialization.

Risk of a single pointer:

```text
Chunk A reads IDs 1..100, not yet committed.
Chunk B reads IDs 101..200, commits first.
Context records currentPosition=200.
Chunk A rolls back, then JVM crashes.
Restart from 201 -> IDs 1..100 may be skipped.
```

When tracking progress across concurrent tasks, **partitioning with isolated `StepExecutionContext`s**, durable work tables, or idempotent rereads are far easier to prove correct than storing item lists in context.

## 17. Partitioning: Metadata Cost Multiplies by Worker Count

Suppose each partition has its own `ExecutionContext` and every worker updates state per chunk. As partitions scale from 8 to 128, all of these costs multiply:

- Number of `StepExecution` rows read/written in the repository.
- Number of contexts serialized/deserialized.
- Frequency of metadata updates and transactions.
- DB connection pool pressure, locks, WAL/redo, and index/LOB overhead depending on setup.

With compact contexts, that overhead is acceptable for parallelism gains. With a 5 MB object in each context, **128 workers** turn metadata persistence into a massive bottleneck even if item processing is fast.

### Do Not Share a Giant Blob Across Partitions

Avoid designs where each worker writes a large result list into **the same `JobExecutionContext` key**. There is no guarantee concurrent workers can overwrite and promote state safely that way. Each worker should persist only **its own minimal metadata**; large results belong in storage or keyed output tables.

### @StepScope Does Not Mean Thread Scope

`@StepScope` instantiates beans per `StepExecution`, not per thread/chunk. In local partitioning, each worker `StepExecution` typically gets its own reader. Yet if a worker Step itself spawns multiple chunk threads, those threads can still share stateful beans. Keeping contexts small lowers overhead, **but does not replace thread-safety audits**.

## 18. Remote Partitioning and Remote Chunking

Both are distributed patterns, yet reader and checkpoint ownership differ:

| Pattern | Where the Reader Lives | Critical Context | Why Must It Stay Small? |
| --- | --- | --- | --- |
| Local partitioning | Worker Step in manager JVM | Separate context per worker | Many workers update the metadata DB concurrently |
| **Remote partitioning** | Worker Step in worker JVM | Worker `StepExecutionContext` loaded/saved via `JobRepository` per design | Cross-JVM deserialization, version/schema, and network overhead |
| **Remote chunking** | **Manager** reads; workers process/write requests | Manager `StepExecutionContext` holds reader state | Large contexts bottleneck manager; never turn broker into checkpoint store |
| Parallel Steps | Each Step tracks its own state | Context per Step | Avoid writing overlapping payloads to Job context |

In **remote partitioning**, workers may deserialize contexts produced by the manager. If the manager puts a custom DTO only present on the manager's classpath, workers fail before starting the Step. Use `String`/`Long`/`Integer` metadata and keep serializers compatible across JVM releases.

In **remote chunking**, the manager typically owns the reader checkpoint; workers receive `ChunkRequest`s containing items over middleware and **do not inherently own a reader `StepExecutionContext`**. Chunk payloads may be larger, yet that is a **message transport concern**, distinct from `ExecutionContext` size. Bound message sizes, manage acks/redeliveries, and make workers idempotent.

## 19. Serialization, Application Versions, and Object Graphs

In Spring Batch 5.x, the default `DefaultExecutionContextSerializer` typically relies on Java object serialization encoded appropriately for the metadata repository. If an application uses JSON or a custom serializer, behavior depends on the active configuration.

A custom object can hit:

- `NotSerializableException` on commit/checkpoint.
- `ClassNotFoundException` or `InvalidClassException` after an upgrade.
- `Integer`/`Long`/`String` mismatches on deserialization.
- Package/field refactors or shifted checkpoint semantics.
- Unexpected exploits if deserializing untrusted bytes.

**Never assume `Serializable` means an object belongs in context.** It is merely a technical property of one serialization format—it never proves an object is small, secure, stable, or semantically valid as a checkpoint.

### A More Upgrade-Friendly State Schema

```java
context.putInt("orders.state.schemaVersion", 1);
context.putLong("orders.reader.resumeAfterId", 25000L);
context.putString("orders.reader.snapshotId", "B2026-11");
```

Any schema change in v2 requires a legacy-read or migration policy. Within the same `JobInstance`, reader names, Step names, key types, and semantics must remain stable or convert provably. Never delete old checkpoints and silently restart from scratch unless writers are idempotent.

## 20. Restricting Sensitive Data and Security Risks

An `ExecutionContext` can live in the metadata DB, backups, logs, or be read by other workers. Never store:

- Access tokens, API keys, passwords, private keys.
- Customer lists, addresses, PII, or unnecessary financial details.
- HTTP headers containing `Authorization`.
- Serialized entities pulling in relations with sensitive fields.
- Raw stack traces containing secret payloads.

`Base64` is not encryption. If `JobRepository` suffers unauthorized access, these values are exposed. Rather than storing secrets, use a secret manager or workload identity to fetch credentials when workers boot. Contexts may carry a **non-secret reference** or valid config ID, but must never act as a secrets store.

Beyond storage security, deserializing complex objects from untrusted bytes carries well-known risks. Restrict metadata write privileges and configure serializers/allowed types to match your threat model.

## 21. How Do You Set a Context Size Threshold?

Instead of picking one magic number for every environment, establish a **context budget** from measurements.

1. Pick representative Jobs/Steps and measure serialized bytes at every commit.
2. Measure p50/p95/p99 serialization latency and `JobRepository` update latency.
3. Scale partitions/workers up to expected concurrency while monitoring metadata DB pool/locks/I/O.
4. Choose warning and fail-fast thresholds before production; document which keys could ever grow.
5. Measure restart/deserialization latency and fault tolerance.
6. Document clearly that this is an **application SLO**, not a hard Spring Batch limit.

### Measurement Example Using Serializer (Test/Diagnostic)

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Map;

import org.springframework.batch.core.repository.ExecutionContextSerializer;

public final class ContextSizeBudget {
    private final ExecutionContextSerializer serializer;
    private final int maxBytes;

    public ContextSizeBudget(
            ExecutionContextSerializer serializer, int maxBytes) {
        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes <= 0");
        }
        this.serializer = serializer;
        this.maxBytes = maxBytes;
    }

    public int assertFits(Map<String, Object> values)
            throws IOException {
        var buffer = new ByteArrayOutputStream();
        serializer.serialize(values, buffer);
        int bytes = buffer.size();

        if (bytes > maxBytes) {
            throw new IllegalStateException(
                    "ExecutionContext too large: "
                    + bytes + " bytes, budget=" + maxBytes);
        }
        return bytes;
    }
}
```

This pattern **measures the representation emitted by the serializer**, not JVM object memory footprint, DB/WAL storage, or every DAO operation. Use the exact serializer configured in your running infrastructure, and avoid serializing repeatedly **inside hot transactions** unnecessarily.

Usage in a test:

```java
import java.util.Map;
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;

var guard = new ContextSizeBudget(
        new DefaultExecutionContextSerializer(),
        8 * 1024); // 8 KiB is an application-defined demo budget.

int measuredBytes = guard.assertFits(Map.of(
        "snapshotId", "B2026-11",
        "resumeAfterId", 25000L,
        "schemaVersion", 1));
```

This is an explanatory snippet, not a standalone Java class; place it inside a test method with proper JUnit assertions. Do not assume `8 KiB` is a Spring Batch limit, and remember different `ExecutionContextSerializer` implementations add varying encoding overhead.

## 22. Unit Test: Oversized Objects Must Be Caught

Unit test demonstrating a small-context size policy in the application:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;

class ContextSizeBudgetTest {

    @Test
    void smallCheckpointFits() throws Exception {
        var guard = new ContextSizeBudget(
                new DefaultExecutionContextSerializer(), 8192);

        int bytes = guard.assertFits(Map.of(
                "input.snapshotId", "B2026-11",
                "orders.reader.resumeAfterId", 1000L,
                "orders.state.schemaVersion", 1));

        assertTrue(bytes > 0 && bytes <= 8192);
    }

    @Test
    void largePayloadIsRejected() {
        var guard = new ContextSizeBudget(
                new DefaultExecutionContextSerializer(), 8192);

        var large = IntStream.range(0, 10_000)
                .mapToObj(i -> "order-" + i)
                .toList();

        assertThrows(IllegalStateException.class,
                () -> guard.assertFits(
                        Map.of("pendingOrders", large)));
    }
}
```

This tests the technical **size policy**, not full Spring Batch integration. Specifically, a tiny non-serializable object or a pointer with broken semantics still needs separate tests.

### Testing Missing-Class Scenarios

If a job persisted a custom object in v1, save a serialized fixture from the v1 binary, then deserialize it with the v2 binary. Desired outcomes are either “deserializes and interprets accurately” or “fails clearly and migrates”—**never treat a read error as completed data**.

## 23. Integration Testing: Correctness After Restart

A sound test suite needs a **persistent `JobRepository`** and representative data sources, not merely `context.put` calls in unit tests.

### Scenario 1: Failure Mid-Chunk

1. Prepare a snapshot of 10,000 inputs with deterministic IDs.
2. Configure a Step with chunk size 200 and a reader with `saveState(true)`.
3. Let the first two chunks commit cleanly.
4. Inject a writer failure in the third chunk after reading items but before commit.
5. Verify the persisted `StepExecutionContext` did not advance past committed chunks.
6. Restart the same `JobInstance` against the unchanged snapshot.
7. Reconcile outputs: all keys present, accurate values, zero duplicated side effects.

### Scenario 2: Large Context Across Many Partitions

1. Run a baseline with a compact context: `startId/endId/snapshotId`.
2. In a test environment, compare against a variant storing a large item list in context.
3. Scale concurrency 4 → 8 → 16 → 32 workers (within test machine limits).
4. Measure serialized context bytes, commit latency, `JobRepository` update latency, and heap/GC.
5. Test worker crashes/restarts and deserialization time.
6. Keep a design only if it satisfies both throughput and correctness; compact contexts consistently win on metadata overhead.

### Scenario 3: Mutated Input Snapshot

1. Store `manifestUri` and checksum from snapshot A.
2. Make the job fail after a few chunks.
3. Before restarting, intentionally alter content at the same path (or create object version B).
4. The reader must catch the checksum/version mismatch and **fail fast**, never silently applying A's checkpoint to B.
5. Restore snapshot A or follow a controlled migration/replay workflow.

### Failure Matrix to Test

| Failure | Symptom | Expected Outcome |
| --- | --- | --- |
| Context holds 100,000-item list | Slow serialization / bloated metadata | Guard/test catches it; blocked from deploy |
| Storing `Connection` in context | Serialization failure | Job never marked successful |
| Storing JPA entity | Class/proxy/schema failure on restart | Replaced with business ID/pointer |
| Serialized size exceeds DB/config limit | SQL/LOB exception | Fails with clear log; never reports fake success |
| Worker crashes mid-commit | Uncertain DB state | Restart + idempotent writer |
| Reader renamed | Missing checkpoint key | Migration/compatibility test |
| Source file modified | Offset points to wrong rows | Snapshot checksum validation |
| Partition worker changes `bucketCount` | Data mapping shifts | Blocks unstable restart plan |
| Multi-threaded Step commits out of order | Pointer skips uncommitted items | Pick a sound progress strategy |
| Older remote worker version | Cannot deserialize new custom class | Keep primitive/schema contract |
| Broker redelivery | Chunk reprocessed | Business idempotency and correlation |
| Context holds secrets | Backups/logs leak secrets | Secret manager and strict permissions |

## 24. Reconciling Outputs, Not Just Checking COMPLETED

`JobExecution`/`StepExecution` reaching `COMPLETED` is insufficient proof of data correctness. While optimizing contexts, verify **zero missing or duplicate data**.

PostgreSQL example:

```sql
-- Use when each input must produce exactly one output.
SELECT s.id
FROM staging_orders s
LEFT JOIN processed_orders p
  ON p.batch_id = s.batch_id
 AND p.order_id = s.id
WHERE s.batch_id = :batchId
  AND p.order_id IS NULL;

-- Outputs absent from the input snapshot.
SELECT p.order_id
FROM processed_orders p
LEFT JOIN staging_orders s
  ON s.batch_id = p.batch_id
 AND s.id = p.order_id
WHERE p.batch_id = :batchId
  AND s.id IS NULL;

-- Total row count and monetary sum (when business logic aligns).
SELECT COUNT(*) AS output_count,
       SUM(amount) AS total_amount
FROM processed_orders
WHERE batch_id = :batchId;
```

If the processor filters, skips, or aggregates, adjust expectations to match the business contract. Unique constraints do not prove amounts are correct; the same key can be overwritten erroneously by a wrong input or version.

## 25. Monitoring Signals When Contexts Bloat

| Metric | Diagnostic Signal | Remediation |
| --- | --- | --- |
| Serialized context size | Bytes per Step and version | Find bloated keys; move payloads to external storage |
| Serialize latency | p95/p99, CPU/GC | Simplify object graphs and state types |
| `JobRepository` update duration | Metadata write time | Inspect DB pool/locks/I/O |
| Step commit latency | Commit slow relative to processing | Separate writer SQL from metadata writes |
| DB metadata storage growth | LOB bytes, backups, WAL/redo | Enforce retention/archival and payload caps |
| JVM heap/GC | Allocation spikes / Full GCs | Shrink caches and large contexts |
| Restart open time | Slow deserialization/reader setup | Migrate state; optimize references |
| Active partition count | Many workers writing metadata | Tune concurrency and grid size |
| Output reconciliation failures | Missing/extra/incorrect keys | Investigate checkpoints and input snapshots |

Avoid tagging **every time-series metric** with high-cardinality labels like `JobExecutionId`/`StepExecutionId`/`itemId`. High-cardinality details belong in structured logs and traces; keep low-cardinality labels like Step name, job group, and result class on metrics.

### Formula to Estimate Metadata Load

Let:

- `P` = number of active partitions.
- `C` = checkpoints per partition.
- `S` = average serialized context size.

When most checkpoints write the context, total serialized payload volume is approximately:

\[
V \approx P \times C \times S
\]

**This is not an exact DB I/O formula.** Metadata writes depend on dirty tracking and repository mechanics, while transaction logs, backups, indexes, compression, and concurrent writes introduce other multipliers. Use the formula to spot scaling trends and justify **benchmarking**, not to predict exact production disk usage.

## 26. Runbook When JobRepository Slows Down or Restarts Fail Due to Oversized Context

1. **Identify the target:** `JobInstance`/`JobExecution`/`StepExecution`, Step name, partition name, and application version.
2. **Measure serialized context size** on the failing Step against baseline and application budget; never log sensitive payloads raw.
3. **Spot keys growing with item counts**: `pendingItems`, `cache`, `lastPage`, `allOrders`, or object graphs.
4. **Audit the serializer**: classes/types, encoding, CPU cost, and post-upgrade deserializability.
5. **Determine transaction topology:** do `JobRepository` and output DB share a resource or differ? Were any commits uncertain?
6. **Reconcile committed outputs** before changing state to ensure no missing/duplicate items.
7. **Redesign compact state:** move payloads to input snapshots, work tables, or manifests; keep only pointers/checkpoints in context.
8. **Check legacy context compatibility**: can currently `FAILED`/`STOPPED` jobs still be read? Is a migration or legacy runtime needed?
9. **Test on a full copy** of `JobRepository` and outputs with real fault injection and restarts.
10. **Roll out carefully**, monitoring commit latency, metadata bytes, restart duration, and output correctness.

**Never manually clear `SERIALIZED_CONTEXT` or edit `BATCH_STEP_EXECUTION_CONTEXT` to “free space”** without backups and a verified migration. Doing so breaks checkpoints and can trigger full replays or skipped data.

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Context is a HashMap, so it can hold anything” | Repository must serialize and persist state |
| “Having a LOB column means there's no limit” | CPU, heap, DB I/O, and transactions still degrade |
| “Storing large item lists makes restarts safer” | Doesn't necessarily reflect committed chunks |
| “`Serializable` means it's safe to store” | Proves neither small size, upgrade safety, nor security |
| “`put` means the DB saved it” | Updates only the in-RAM context object |
| “Serialization succeeded, so the checkpoint is valid” | Commit/source semantics can still be broken |
| “Just `synchronized` around the reader is enough” | Chunks can still commit out of order |
| “`@StepScope` creates one bean per thread” | Scoped per `StepExecution` |
| “Using `ConcurrentHashMap` fixes large contexts” | Reduces a few races; solves neither overhead nor restarts |
| “A URI alone is enough for restarts” | URI must point to an immutable/versioned snapshot |
| “Disabling `saveState` is always fine” | Loses positional checkpoints unless another strategy exists |
| “Small contexts don't need idempotency” | Retries and cross-resource commits can still replay |
| “Remote chunk workers have reader `StepExecutionContext`” | In typical remote chunking, reader lives on the manager |
| “Adding partitions doesn't affect metadata” | Context counts and commit updates scale up proportionally |
| “`COMPLETED` means data is complete” | Must reconcile business outputs |

## 28. Production Checklist: Avoiding Oversized Objects

- [ ] `ExecutionContext` stores only necessary metadata/checkpoints, never full input/output lists.
- [ ] Every key has a clear name, type, meaning, and stable namespace.
- [ ] Zero JPA entities, lazy proxies, connections, streams, executors, or Spring beans in context.
- [ ] Zero credentials, tokens, PII, or unnecessary sensitive payloads stored.
- [ ] Explicit `schemaVersion` defined whenever custom state needs long-term compatibility.
- [ ] Durable input snapshot/manifest ID/URI plus checksum/version recorded.
- [ ] Pointers/offsets represent **validly committed** positions, not the last item read.
- [ ] Stateful readers implement/register `ItemStream` and follow `open/update/close` properly.
- [ ] `saveState(true)` enabled when positional checkpoints are needed; if `false`, a dedicated replay/idempotency strategy exists.
- [ ] `JobRepository` and output transaction topology verified.
- [ ] Writers are idempotent when retries/restarts reprocess written items.
- [ ] Context size budget established from real measurements, not an arbitrary imaginary cap.
- [ ] Measured serialized bytes, serialization latency, and `JobRepository` p95/p99 update times.
- [ ] Benchmarked with target partition counts and chunk sizes.
- [ ] Isolated contexts per worker partition; no payloads written into shared Job context.
- [ ] Never confuse Step scope with thread scope in multi-threaded Steps.
- [ ] Remote partition workers understand the exact context schema and serializer.
- [ ] Remote chunking isolates manager reader checkpoints from broker chunk payloads.
- [ ] Manifests/work tables enforce access control, retention, snapshots/versions, and replay paths.
- [ ] Tested size guards, serialization failures, and recovery from real metadata.
- [ ] Tested mid-commit failures, process kills, restarts, snapshot changes, and upgrades.
- [ ] Verified missing/extra keys, business totals, and external side effects after restart.
- [ ] Maintained a runbook for shrinking legacy contexts without blindly editing production metadata.

## 29. Self-Check Questions and Exercises

1. Why is `ExecutionContext` unsuitable for storing a `List<Order>` with 100,000 elements?
2. Describe three sources of overhead when serialized context grows 100x: JVM, database, and restart.
3. Why does having a LOB `SERIALIZED_CONTEXT` column not mean the system tolerates unbounded objects?
4. Does calling `context.put("orders", list)` mean the list has been persisted to `JobRepository`?
5. If a context holds a JPA entity with lazy collections, what errors can occur at commit or restart?
6. When a job must process 10,000 files from an object store, should you store file contents or manifest URI/checksum and progress?
7. A manifest URI points to `latest.json` and gets overwritten between runs. Why is even a tiny checkpoint unsafe?
8. `PartitionCount` increases from 8 to 64. Which `JobRepository` metrics will you measure?
9. Why doesn't `@StepScope` automatically make a reader thread-safe in a multi-threaded Step?
10. A chunk read 200 items, then the writer rolled back. What state should `resumeAfterId` represent?
11. Output DB is DB-B and `JobRepository` is DB-A: why must even a small context still pair with an idempotent writer?
12. How does remote chunking differ from remote partitioning regarding where reader checkpoints live?
13. Design a size-budget test for a clean context containing `startId/endId/snapshotId` versus a bad context holding an item list.
14. If switching from a custom `Serializable` object to primitive keys, what must you do for `FAILED` `JobInstance`s awaiting restart?
15. Design an integration test comparing throughput across 16 partitions with 2 KiB vs. 200 KiB contexts, while reconciling outputs after a crash.

## Conclusion

**`ExecutionContext` should hold the smallest amount of data sufficient to recover committed work accurately.** A versioned pointer, `snapshotId`, range/bucket, manifest URI, and a few checkpoint keys let workers reconstruct inputs without serializing thousands of objects into `JobRepository` on every chunk. Conversely, oversized objects inflate heap/GC, metadata DB load, commit latency, post-upgrade deserialization risk, and restart complexity.

To scale Spring Batch safely, **keep business data in durable storage**, keep contexts small with stable schemas, measure overhead as concurrency grows, verify transactions and idempotency, and always prove correctness via **restart/fault-injection tests and business output reconciliation**.
