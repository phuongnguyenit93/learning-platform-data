# Multi-process multi-machine characteristics when scaling Spring Batch

## Learning objectives

After this lesson, you will be able to:

- Explain the **multi-process, multi-machine** model: workers running in independent JVMs/processes, potentially across different machines or containers.
- Distinguish **per-process** resources (heap, threads, local connection pools) from **system-wide shared** resources (DB, storage, broker, API quotas, shared JobRepository).
- Compare **remote partitioning** and **remote chunking** regarding reader ownership, where chunks are formed, where `StepExecution` is managed, and messaging protocols.
- Design partitions and concurrency so workers neither skip nor overlap data and can restart safely after process crashes or network drops.
- Understand why deliveries, replies, and ACKs can duplicate or get lost, and why **idempotent writers, correlation, timeouts, backpressure, and reconciliation** are essential.
- Estimate scale-out efficiency, serialization/network cost, worker counts, DB connections, CPU/memory, partition skew, and SLA feasibility.
- Build deployment, monitoring, and failure-testing checklists for Spring Batch jobs spanning multiple machines.

## 1. What is multi-process multi-machine execution?

In a **single-process multi-threaded** Spring Batch application, worker threads live inside one JVM and share one heap. In a **multi-process multi-machine** model, the manager and workers can live in **separate JVMs**, deployed across distinct containers/pods or hosts. They communicate over the network, typically through messaging middleware or a suitable work-distribution mechanism.

~~~mermaid
flowchart LR
    S["Scheduler / API"] --> M["Manager JVM<br/>Job orchestration"]
    M --> Q["Middleware<br/>requests / replies"]
    Q --> W1["Worker JVM A<br/>dedicated CPU / heap / pool"]
    Q --> W2["Worker JVM B<br/>dedicated CPU / heap / pool"]
    Q --> W3["Worker JVM C<br/>dedicated CPU / heap / pool"]
    W1 --> DB["Shared Business DB / Storage"]
    W2 --> DB
    W3 --> DB
    M --> JR["JobRepository / metadata"]
    W1 -. "when architecture requires" .-> JR
    W2 -. "when architecture requires" .-> JR
    W3 -. "when architecture requires" .-> JR
~~~

**Another process is not simply "another thread."** In Java, objects normally cannot be referenced directly across two JVMs: delegating work requires data contracts, serialization/deserialization, work identifiers, and an exchange protocol. Network timeouts, broker redeliveries, and workers vanishing after committing make correctness harder than in a local model.

On the other hand, multiple JVMs let you tap CPU/RAM across multiple hosts and shrink the blast radius of **a failing worker JVM**. Still, if every JVM writes to an already-saturated DB, adding nodes will not increase throughput and will instead raise contention.

### "Multiple processes" and "multiple machines" are two separate axes

| Deployment style | Characteristics | When is it useful? |
| --- | --- | --- |
| One JVM, multiple threads | Shared heap and beans; no inter-thread networking | Moderate scale-up; workload fits one node |
| Multiple JVMs on **one machine** | Separate heaps/GCs; still compete for same host CPU/RAM/disk | Process fault isolation, without adding physical capacity |
| Multiple JVMs across **multiple machines** | Each JVM gets dedicated CPU/RAM/quotas; network communication | CPU scale-out, smaller blast radius, flexible workers |
| Multiple pods on Kubernetes | Container-isolated processes managed by scheduler | Replica scaling, resource limits, rolling deploys, health checks |
| Worker JVMs sharing DB/middleware | Scales compute while sharing external bottlenecks | Requires cluster-wide DB, broker, and API budgets |

Note that containers scheduled onto the same physical node still contend for physical hardware. Replica count is the **number of deployment units**, not guaranteed dedicated physical hosts.

## 2. Sharing boundaries: what is isolated vs. still shared?

| Component | Inside each worker JVM | System-wide | Implication |
| --- | --- | --- | --- |
| Java heap, static variables, singleton beans | Isolated per JVM | Not synced across JVMs | `synchronized` and `AtomicLong` do not lock or count cluster-wide |
| Thread pool, `ThreadLocal`, transaction context | Isolated per process/thread | Does not travel in request messages | Each worker must open transactions in its own context |
| JDBC connection pool | Dedicated `DataSource`/pool per replica | DB server caps total sessions | `poolSize=10` across 5 pods can open up to 50 sessions |
| `StepExecution`/checkpoints | Logical Spring Batch metadata | Stored in shared `JobRepository` per architecture | Requires consistent ownership, status updates, and restarts |
| Business tables / indexes / locks | Accessed via local connections | Same DB/indexes/rows | Two workers on two hosts can still contend on locks |
| Object storage / network / broker | Local client in each process | Shared endpoints and quotas | Aggregate RPS/bandwidth can hit caps |
| Temp files and local disk | Usually per node/container | Not visible on other nodes by default | Never store mandatory checkpoints on ephemeral worker disk |
| Scheduler and job launches | May run across multiple processes | Needs coordination to prevent unintended duplicate runs | Identifying `JobParameters` + shared repository and job locks if needed |

For example: each pod uses `HikariDataSource.maximumPoolSize=12`, with four worker pods and one manager pod. Workers alone can open up to `4 × 12 = 48` DB sessions, excluding the manager and real-time services. **Scaling pods must go hand in hand with shared resource budgeting**; never assume the DB can handle the load just because pods still have idle CPU.

### Transactions do not travel with messages

Spring Framework imperative transactions normally bind `PlatformTransactionManager` and resources to **the current thread**. A JDBC transaction opened in the manager **cannot be "packaged" and shipped over the network** for a worker to continue. Workers processing data must have their own transaction managers and connections.

Even when manager and workers point to the same DB, belonging to the same `JobExecution` **does not** merge operations into a distributed transaction. Chunks committed by worker A do not automatically roll back because worker B fails.

## 3. Two key distribution models in Spring Batch

Spring Batch commonly uses two approaches when scaling large workloads across multiple JVMs:

- **Remote partitioning**: the manager **splits data/work domains**, and remote workers run the corresponding **worker step**, typically reading and writing their slice themselves.
- **Remote chunking**: the manager **reads data and builds chunks**, sending **chunk contents** over middleware for workers to process/write and reply.

They differ not just in message shape, but in where readers, checkpoints, network traffic, and bottlenecks live.

| Criterion | Remote partitioning | Remote chunking |
| --- | --- | --- |
| Unit of work dispatch | Partition parameters, `StepExecution`/data domain | Chunk containing already-read items |
| Primary reader | Inside each partition's worker step | On the manager |
| Processor/writer | On workers | On workers |
| Metadata/checkpoints | Per-partition `StepExecution`; workers access metadata via chosen protocol/config | Manager step owns reader and chunk progress; workers use request/reply protocol |
| Network data volume | Typically small messages with IDs/ranges/file paths | Item payloads can be very large, repeated per chunk |
| Typical bottlenecks | Is source DB splittable? Partition skew? | Single-threaded manager reader? Broker backlog/payloads? |
| Load-balancing flexibility | Split by file, tenant, ID range; can tune partition count | Balanced per chunk dispatched to workers; depends on broker and consumers |
| Recovery | Recover partitions/steps from metadata using stable keys | Recover manager reader/progress; reconcile chunks when replies/ACKs are lost |
| Best suited when | Input splits into independent domains and workers can access sources directly | Manager reads fast enough while processing/writing is CPU/I/O-heavy |

### Comparison diagram

~~~mermaid
flowchart TD
    subgraph RP["Remote partitioning"]
      PM["Manager: Partitioner"] --> PQ["Message: partition id + range"]
      PQ --> PW1["Worker A: Reader → Processor → Writer"]
      PQ --> PW2["Worker B: Reader → Processor → Writer"]
    end
    subgraph RC["Remote chunking"]
      CM["Manager: Reader → Chunk"] --> CQ["Message: item list"]
      CQ --> CW1["Worker A: Processor → Writer"]
      CQ --> CW2["Worker B: Processor → Writer"]
      CW1 --> CR["Reply / result"]
      CW2 --> CR
      CR --> CM
    end
~~~

Exact request/reply structures and metadata components depend on Spring Batch Integration, transport, framework version, and configuration. Never assume **one configuration class applies verbatim across every release**.

## 4. Remote partitioning: splitting data and worker state

Suppose a job imports orders from a closed snapshot containing 12 million records keyed by `(snapshot_id, order_id)`. The manager splits them into 12 non-overlapping ID ranges; six worker slots across three pods process the ranges. Which worker gets which range does not affect correctness **provided** every worker obeys the same partitioning, checkpoint, and idempotency rules.

~~~text
Snapshot: orders-2026-11-25

Manager:
    partition000 -> [1, 1_000_001)
    partition001 -> [1_000_001, 2_000_001)
    ...
    partition011 -> [11_000_001, 12_000_001)

Worker pods:
    pod-A: 2 worker slots
    pod-B: 2 worker slots
    pod-C: 2 worker slots

12 partitions, up to 6 running concurrently per configured capacity.
~~~

The intervals `[startInclusive, endExclusive)` are contiguous and disjoint in **key values**. With sparse IDs, actual record counts per interval can still vary widely; equal key widths do not guarantee balanced runtimes.

### Three minimum partition invariants

1. **Complete coverage:** every record in the snapshot falls into exactly one assigned range.
2. **Disjointness:** no two partitions own the same business key within a valid assignment.
3. **Restart reproducibility:** the same `JobInstance` must reproduce matching partition names, boundaries, snapshot, and checkpoints.

Add a business invariant: **workers must operate independently or merge results safely**. Two partitions reading distinct IDs that both read–modify–write the same `daily_total` row can lose updates or contend on locks.

### A pure data-driven `Partitioner` (Spring Batch 5.x)

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class FixedRangePartitioner implements Partitioner {

    private final long firstInclusive;
    private final long endExclusive;

    public FixedRangePartitioner(long firstInclusive, long endExclusive) {
        if (firstInclusive < 0 || endExclusive < firstInclusive) {
            throw new IllegalArgumentException("Invalid range");
        }
        this.firstInclusive = firstInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = endExclusive - firstInclusive;
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        if (total == 0) {
            return result;
        }

        int count = (int) Math.min(total, (long) gridSize);
        long base = total / count;
        long remain = total % count;
        long start = firstInclusive;

        for (int i = 0; i < count; i++) {
            long width = base + (i < remain ? 1L : 0L);
            long end = start + width;

            ExecutionContext context = new ExecutionContext();
            context.putLong("startId", start);
            context.putLong("endExclusive", end);
            result.put(String.format("partition%03d", i), context);
            start = end;
        }

        if (start != endExclusive) {
            throw new IllegalStateException("Partition coverage mismatch");
        }
        return result;
    }
}
~~~

This example assumes non-negative IDs fitting in `long` and a fixed snapshot. `gridSize` is the requested partition count, **not the JVM count**. Actual threads, consumers, or worker slots may be fewer or more than process count depending on runtime configuration.

### Dedicated worker reader via `@StepScope`

Workers receive `StepExecutionContext`, populated into the worker step context by remote partitioning configuration. A reader binds the transmitted bounds:

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderRow(String snapshotId, long orderId, String payload) {}

@Configuration
class WorkerReaderConfiguration {

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> partitionReader(
            DataSource dataSource,
            @Value("#{jobParameters['snapshotId']}") String snapshotId,
            @Value("#{stepExecutionContext['startId']}") Long startId,
            @Value("#{stepExecutionContext['endExclusive']}") Long endExclusive) {

        if (snapshotId == null || startId == null || endExclusive == null
                || startId >= endExclusive) {
            throw new IllegalArgumentException("Invalid partition context");
        }

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("partitionReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT order_id, payload
                    FROM order_snapshot
                    WHERE snapshot_id = ?
                      AND order_id >= ?
                      AND order_id < ?
                    ORDER BY order_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, startId);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, ignored) ->
                        new OrderRow(
                                snapshotId,
                                rs.getLong("order_id"),
                                rs.getString("payload")))
                .saveState(true)
                .build();
    }
}
~~~

`@StepScope` isolates the reader per `StepExecution`, not per host or arbitrary thread. In local or remote partitioning, every partition gets its own `StepExecution`. However, if application code spawns extra threads sharing one reader inside the **same** `StepExecution`, `@StepScope` does not make the cursor thread-safe on its own.

The snapshot must exist and be consistently reachable by workers. Never store a local path like `C:\\temp\\batch.csv` or `/tmp/batch.csv` and expect workers on other hosts to see it; use object storage or shared volumes with clear contracts.

## 5. Worker step, writer, and manager–worker linkage

In remote partitioning, the worker step is usually chunk-oriented, taking a data slice and the worker's own transaction manager. With Spring Batch **5.x** APIs:

~~~java
@Bean
Step remoteWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<OrderRow> partitionReader,
        ItemWriter<OrderRow> outputWriter) {

    return new StepBuilder("remoteWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(partitionReader)
            .writer(outputWriter)
            .build();
}
~~~

Remaining imports: `org.springframework.batch.core.Step`, `org.springframework.batch.core.repository.JobRepository`, `org.springframework.batch.core.step.builder.StepBuilder`, `org.springframework.batch.item.ItemWriter`, and `org.springframework.transaction.PlatformTransactionManager`. The bean method belongs in the worker configuration.

A simple writer **holding no mutable state** using PostgreSQL:

~~~java
@Bean
ItemWriter<OrderRow> outputWriter(JdbcTemplate jdbc) {
    return chunk -> {
        for (OrderRow row : chunk) {
            jdbc.update("""
                INSERT INTO imported_order(
                    snapshot_id, order_id, payload
                )
                VALUES (?, ?, ?)
                ON CONFLICT (snapshot_id, order_id)
                DO UPDATE SET payload = EXCLUDED.payload
                """,
                row.snapshotId(), row.orderId(), row.payload());
        }
    };
}
~~~

This example assumes `imported_order` has primary key `(snapshot_id, order_id)` and an immutable snapshot. When data has newer versions or side effects via triggers, audits, or APIs, a plain `UPSERT` is insufficient; you need version guards, an outbox, or business idempotency keys.

**Architecture note:** this snippet illustrates **worker step logic**, not a complete runnable remote partitioning system. A production system also requires:

- Manager `Partitioner`/`PartitionHandler` and request-sending endpoint.
- Worker message listeners or Spring Batch Integration adapters receiving messages, looking up `StepExecution`, and invoking the matching worker step.
- Request/reply channels, serializers, transport, correlation, retries, timeouts, and routing.
- `JobRepository` configuration, worker step registration/locator, and metadata permissions **matching the chosen remote partitioning mechanism**.
- Startup coordination, security, metrics, graceful shutdown, and restart procedures.

In Spring Batch Integration, one setup has the manager use a message-channel handler while workers receive `StepExecutionRequest` via listeners/adapters. Specific components vary by version and transport, so **never wire remote partitioning classes into a remote chunking pipeline by mistake**.

### Is a shared JobRepository mandatory?

Answer this based on the **specific remote partitioning protocol**. In mechanisms where workers receive a `StepExecution` identifier and read/update state via `JobRepository`, manager and workers must access a compatible, unified metadata repository. In alternative designs, protocols may manage metadata differently; you cannot assume each worker keeps a private metadata DB and magically reconciles state.

Regardless of mechanism, there must be **one reliable source of truth** for a partition's lifecycle and a reconciliation procedure when manager and worker disagree on outcomes. A "received" message never means a partition is `COMPLETED`.

## 6. Remote chunking: payloads and backlogs live on the network

Remote chunking keeps the reader on the manager. The manager assembles chunks and sends items over middleware to workers to process/write and reply. It fits when **a centralized reader is fast enough** while processors/writers are CPU-heavy or need resources across multiple hosts.

~~~mermaid
sequenceDiagram
    participant M as Manager JVM
    participant Q as Request Broker
    participant W as Worker JVM
    participant D as Business DB
    participant R as Reply Channel
    M->>M: Reader reads 200 items
    M->>Q: Publish chunk K (payload + correlation)
    Q->>W: Deliver K
    W->>D: Process/write chunk, commit per config
    W->>R: Reply chunk K
    R-->>M: Logical result/ack
    M->>M: Confirm chunk progress
~~~

**Typical constraints:**

- The manager reader can become a **single bottleneck** no matter how many workers are added.
- The broker must handle item serialization, payload sizes, request and reply throughput, storage, retention, retries, and DLQs.
- The manager must track outstanding chunks and **never treat a successful publish as a worker commit**.
- When a worker commits yet its reply gets lost, you need duplicate message/reply handling, reconciliation, and idempotent writers.
- Raising `chunkSize` cuts message count but increases payload size, memory footprint, transaction duration, and rework on failure.

Conversely, remote partitioning usually ships only range/domain metadata and lets workers read directly, reducing network payloads **between manager and workers** while increasing direct readers hitting the source.

You cannot declare remote partitioning always superior to remote chunking: if the source only supports one sequential cursor that cannot be safely split, remote chunking can be the more practical architecture.

## 7. Failure model: the network never tells you exactly what a worker did

Inside one JVM, synchronous errors propagate up the call stack. Across machines, a call can time out even after the receiver finished processing. Consider two scenarios.

### Case A: worker dies before commit

~~~text
Manager dispatches partition/chunk K
      ↓
Worker starts transaction
      ↓
Worker JVM dies before commit
      ↓
DB rolls back uncommitted transaction (assuming DB behaves properly)
      ↓
Coordinator detects failure and recovers K per supported mechanism
~~~

Remember the worker may have made HTTP calls outside the DB transaction. Those calls **do not roll back automatically**, so business effects may still have occurred.

### Case B: worker commits, reply is lost

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker A
    participant W2 as Worker B
    participant D as DB
    M->>Q: Work K
    Q->>W: Deliver K
    W->>D: COMMIT business effect K
    Note over W,M: Worker/network fails before ACK/reply
    M->>Q: Retry/re-dispatch K (if protocol allows)
    Q->>W2: Deliver K
    W2->>D: Replay K
    D-->>W2: Dedup/UPSERT, no duplicate effect created
    W2-->>M: K completed
~~~

On timeout, the manager only knows **no reliable reply arrived**—not whether the worker wrote anything. If the system retries too early while the old worker is still alive, **two workers may process the same K simultaneously**. You need ownership/leases, sensible timeouts, and **fencing** at the write target when strict exclusivity is required.

Practical guarantees are usually **at-least-once processing/delivery + idempotent business effects**, not every line of code executing only once.

### Failure matrix to address upfront in design

| Failure point | Symptom | What must be verified |
| --- | --- | --- |
| Manager before dispatch | Request never created | Metadata still accurately points to remaining work |
| Message published, then manager crashes | Requests may sit in broker | Request/reply correlation and recovery when manager returns |
| Worker received but hasn't committed | Task in-flight; worker dies | Rollback, timeout/requeue, and proper checkpoints |
| Worker commits, then ACK/reply lost | Manager thinks incomplete; output exists | Idempotent writer, deduplication, reconciliation |
| Worker alive past lease expiration | Two workers may both process K | Fencing/claiming to prevent concurrent side effects |
| Broker outage or rising DLQ | Messages undelivered or unprocessable | Backpressure, bounded retries, zero lost work |
| New worker schema mismatch | Deserialization fails; poison messages | Versioned contracts, compatible rolling upgrades |
| Temporary JobRepository outage | Cannot update statuses | Never mark `COMPLETED`; recover metadata before retrying |

## 8. Restarts, checkpoints, and the JobInstance boundary

Spring Batch distinguishes `Job`, `JobInstance` (job name + identifying `JobParameters`), `JobExecution` (an attempt), and `StepExecution` (one step execution). With remote partitioning, partitions carry separate execution metadata; restarting the same `JobInstance` can skip completed steps/partitions and re-execute failed ones per contract.

Conditions for meaningful restarts:

1. **Immutable input set:** use a snapshot ID, manifest file, or fixed watermark.
2. **Reproducible partition names/boundaries:** never reuse the same partition name with a different range on retry.
3. **Deterministic reader checkpoints:** e.g., `ORDER BY order_id` on a unique key, with `ItemStream` properly managed.
4. **Idempotent writer:** repeated runs of the same business key converge to the right final effect.
5. **Reconciled side effects:** HTTP, messaging, files, or aggregates cannot be protected by JDBC transactions alone.
6. **Durable metadata:** never keep sole state in one worker's RAM or unshared local disk.
7. **Clear worker ownership:** old workers must stop or lose write capability before re-dispatching conflicting work.

When a manager or worker JVM dies abruptly, metadata may remain in `STARTED`. **Never manually alter statuses or delete `BATCH_*` tables to "unlock" a job before confirming old workers have stopped**. Maintain a runbook compatible with your Spring Batch version, stop/restart capability, and messaging stack.

### Restart vs. launching a new instance

If the `2026-11-25` import job fails, preserve identifying `businessDate`/`snapshotId` when the intent is **restarting the same logical job**. Adding a fresh identifying `run.id` or timestamp creates a new `JobInstance` and discards prior checkpoints. That is a new **reprocessing run** needing its own policy—never conflate it with a restart.

## 9. Idempotency across JVMs and external systems

A `synchronized` block or `AtomicLong` only protects state **inside one JVM**, not across two pods. Duplicate protection must be enforced at **shared, durable** state stores: DB unique constraints, ledgers, API idempotency keys, or inbox/outbox tables.

### 9.1. Writing tables by business key

~~~sql
CREATE TABLE imported_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

~~~sql
-- PostgreSQL: write newer version, prevent stale replay from overwriting.
INSERT INTO imported_order(snapshot_id, order_id, source_version, payload)
VALUES (:snapshotId, :orderId, :version, :payload)
ON CONFLICT (snapshot_id, order_id) DO UPDATE
SET source_version = EXCLUDED.source_version,
    payload = EXCLUDED.payload
WHERE imported_order.source_version < EXCLUDED.source_version;
~~~

With the same key and version, the write leaves the stored row unchanged. Still, if DB triggers emit audit rows unconditionally or external effects occur, check whether the **entire effect** is idempotent. When the source snapshot never mutates, you can use `DO NOTHING` paired with payload validation; when sources carry versions, apply proper ordering/versioning rules.

### 9.2. Transactional outbox

If a worker writes an order and publishes an event via a broker, failing between **DB commit** and **message publish** drops the message; publishing before commit emits events for rolled-back data. A transactional outbox persists business changes and an outbox row **inside the same DB transaction**. A separate publisher dispatches events with a stable `event_key`; consumers use an inbox/dedup table upon redelivery.

~~~text
Worker chunk TX:
    INSERT/UPSERT imported_order
    INSERT outbox(event_key, payload) ON CONFLICT DO NOTHING
COMMIT
    ↓
Publisher reads outbox and publishes
    ↓
Consumer receives event (may receive duplicates) → dedup by event_key
~~~

An outbox closes the DB–publish inconsistency gap, yet **does not make the broker deliver only once**. Always use a deterministic `event_key` for the same effect; generating a fresh random UUID on every retry defeats deduplication.

### 9.3. External APIs

When workers call payment or fulfillment APIs, use a stable idempotency key genuinely enforced by the target API. On timeout, query status or replay with **the exact same key** per contract. An internal DB unique constraint **does not** protect an external API.

## 10. Scale-out and real-world capacity limits

Suppose a job must process **8 million orders within one hour of effective processing time**:

~~~text
R_target = 8,000,000 / 3,600 ≈ 2,222 business items/s
~~~

One worker slot handles **320 raw work attempts/second** in an isolated benchmark. On average, each useful item takes `1.10` raw attempts due to retries/rework:

~~~text
R_raw_required ≈ 2,222 × 1.10 = 2,444 attempts/s

Ideal workers (zero contention):
ceil(2,444 / 320) = 8 worker slots
~~~

Now suppose the business DB can durably write at most **1,600 equivalent operations/s** under shared load:

~~~text
R_raw_cap = min(8 × 320, 1600) = 1600/s
R_effective_cap ≈ 1600 / 1.10 ≈ 1455 items/s

T_estimate ≈ 8,000,000 / 1455 ≈ 5,498 seconds ≈ 92 minutes
~~~

**It misses the one-hour SLA** even if more nodes are added. You must reduce writes per item, optimize SQL/batch writers/indexes, scale DB capacity, reorganize data, or adjust the window. Spinning up 16 workers just pushes more requests and connections onto an already-saturated DB.

### Different `gridSize` and worker counts

Suppose the manager creates 12 partitions across 3 worker pods, each pod running up to 2 partitions concurrently:

~~~text
Number of partitions = 12
Worker slots          = 3 pods × 2 = 6
Concurrency           ≤ 6 concurrent partitions
Each wave             ≈ 6 partitions if evenly distributed
~~~

In practice, partition durations diverge due to sparse IDs, huge tenants, or heavy payloads. Total job time is governed by the slowest partition (**straggler**). Creating many smaller partitions helps balance load dynamically yet increases metadata, dispatch overhead, connection churn, and restart cost. Measure the sweet spot.

### Ceilings to measure

| Bottleneck | Symptoms | Approach |
| --- | --- | --- |
| Worker CPU | CPU quota pinned, slow processors | Add hosts/pods if DB/API have headroom; optimize CPU/item |
| Worker memory/GC | High heap, GC pauses/OOM | Shrink buffers/chunks, cap in-flight work, scale memory |
| Business DB writer | Lock waits, WAL/IO saturation, slow commits | Batch writes, cut contention, change write pattern |
| Source DB reader | Full scans, pending connection pools | Split ranges by index, snapshots, tune queries |
| Broker/network | Publish/consume lag, huge requests/replies, DLQs | Backpressure, shrink payloads, scale broker appropriately |
| JobRepository | Metadata locks, slow step updates | Balance partition/chunk counts, tune metadata DB |
| API rate limits | HTTP 429s/timeouts, rising retries | Global rate limiters, backoff, caching/batch APIs |
| Partition skew | A few workers run long while others idle | Split by cost/quantiles while preserving business ordering |

## 11. Network issues: serialization, latency, and schemas

Unlike threads inside one JVM, multiple processes must turn work into messages:

- **Serialization:** data must be encoded/decoded; you cannot assume identical class loaders across models.
- **Payload size:** large chunks stress networks, heaps, broker disks, and timeouts.
- **Schema evolution:** manager and workers may run **two different application versions** during rolling deployments; messages need compatibility rules.
- **Correlation:** replies must route back to the exact job/step/chunk; duplicate or lost replies must be handled.
- **Security:** authentication, authorization, transport encryption, and protecting sensitive payloads.
- **Retry/redelivery:** network errors never reveal commit status with certainty; idempotency and reconciliation are mandatory.
- **Ordering:** brokers may preserve order **within a partition/queue under specific rules**, but never globally across multiple workers by default.

With remote partitioning, messages usually carry IDs/ranges/file keys and stay lightweight while workers read directly from sources. With remote chunking, the manager ships full items, making serialization and network costs substantial.

### Choosing an appropriate message shape

A partition-dispatch payload can carry logical fields:

~~~json
{
  "jobExecutionId": 1234,
  "stepExecutionId": 5678,
  "partitionName": "partition003",
  "snapshotId": "orders-2026-11-25",
  "schemaVersion": 1
}
~~~

**This is a conceptual representation**, not the default JSON wire format of `StepExecutionRequest` in Spring Batch Integration. Range bounds and metadata can be read from `JobRepository` or carried per protocol. Do not alter framework protocols without verifying adapter requirements and manager–worker compatibility.

When a worker fails to deserialize a message, classify schema/data errors, apply bounded retries, and route to a DLQ; never infinitely requeue a poison message and wedge the backlog.

## 12. Backpressure and shared quotas across JVMs

A coordinator spanning multiple hosts must bound total **in-flight work**, not just per-worker queues. If each worker holds 100 outstanding requests across 20 replicas, total active/queued work reaches 2,000, overwhelming the DB or broker.

~~~text
Effective in-flight ≈ Σ(worker replica active tasks + prefetched pending tasks)

R_end_to_end ≤ min(
    R_manager,
    R_broker,
    R_worker_total,
    R_business_DB,
    R_external_API
)
~~~

Distinguish **ready**, **unacked/in-flight**, retry/DLQ, and reply backlogs. RabbitMQ `messages_ready` excludes delivered-but-unacked messages; Kafka consumer lag does not equal uncommitted business items. Dashboards should track **oldest waiting item age** and **useful item throughput**, not just queue depth.

### Common throttling mechanisms

| Mechanism | What it bounds | Limitation |
| --- | --- | --- |
| Bounded worker thread pool | Concurrent tasks inside one JVM | Does not bound cluster-wide load as pods scale |
| Broker prefetch/in-flight controls | Unacked messages pushed to a consumer | Does not add DB capacity |
| Coordinator admission control | Partitions/chunks permitted to run | Must reclaim permits on crash and manage ownership |
| Global API rate limiter | Total calls sharing an API key/tenant | Needs shared state across replicas |
| Per-pod DB pool max + total connection budget | Prevents opening too many DB sessions | Session caps do not replace lock/IO throughput |
| Exponential backoff + jitter on retry | Prevents retry storms after transient faults | Cannot fix schema errors or poison messages |
| Bounded queues / workload scheduling | Prevents unbounded backlog growth | Must ensure uncommitted work is never dropped |

An expired distributed lock lease **does not mean the old worker stopped writing**. When exclusivity is critical, implement owner tokens/fencing or version checks at the DB/API. Apply concurrency quotas per job, tenant, and resource across every launch path: schedulers, APIs, manual runs, backfills, and restarts.

## 13. Multi-machine deployment: prioritize configuration consistency

For manager and workers to operate reliably together, control at least:

1. **App versions and message schemas**: rolling upgrades stay backward/forward compatible.
2. **Job/step names**: manager and workers agree on step names per protocol; never rename arbitrarily if old metadata restarts are needed.
3. **JobParameters, snapshots, and partitions**: identifying parameters and boundaries stay fixed for a `JobInstance`.
4. **JobRepository/metadata**: persistence and access permissions configured accurately for the chosen remote partitioning architecture.
5. **Worker transaction manager**: writers use datasources participating in transactions as expected.
6. **Message routing**: request/reply destinations, correlation, serializers, authentication, and retry/DLQ policies.
7. **Resource limits**: CPU/memory requests/limits, worker slots, DB pools, API quotas, and broker capacity.
8. **Graceful stop**: let workers finish or roll back active tasks per supported semantics, update metadata, and block stale owners from writing.
9. **Security**: grant workers only necessary DB/topic/bucket permissions; never hardcode secrets; encrypt transport channels.
10. **Observability**: logs/traces include `jobExecutionId`, `stepExecutionId`, partition/business keys, and host/pod identifiers.

Kubernetes `replicas: 5` only ensures the controller runs five pods—it **does not** guarantee five pods receive work or have matching data access. Verify health/readiness probes, consumer subscriptions/step registrations, and load tests after scaling.

### Both metadata and business data must be durable

Never keep the sole checkpoint in a local file inside a worker pod that may be replaced. Use a durable `JobRepository`, snapshots/manifests retained long enough for restarts, and business-keyed outputs.

Do not spin up so many workers that metadata updates or the business DB collapse; a shared persistent repository is a shared service requiring capacity planning and backups.

## 14. Observing a distributed job

The metric table below uses **illustrative logical names**; it does not imply Spring Batch or brokers automatically emit every metric with those exact labels.

| Layer | Metrics to watch | Question |
| --- | --- | --- |
| Job | Start/end, elapsed, status, business window, SLA | Will the whole job finish on time? |
| Step/partition | `StepExecution` status, duration, read/write/commit/rollback | Which partition is a straggler or failed? |
| Worker process | CPU, heap, GC, active threads, queues, restarts | Is CPU/RAM headroom left, or are pods crash-looping? |
| Database | Active/pending connections, lock waits, deadlocks, commit latency | Is the DB the cluster-wide bottleneck? |
| Middleware | Ready/unacked requests, reply lag, retries/DLQ, oldest message age | Which stage is backlogged? |
| Network | Bytes/s, p95 latency, timeouts, serialization errors | Is distribution overhead eclipsing processing? |
| Business | Valid key count, missing/duplicate counts, source version | Is final output accurate after retries? |
| Recovery | Failure detection time, retry counts, restart duration | Does recovery meet RTO? |

**Separate raw throughput from useful throughput.** A worker may process 100 requests/s where 20% are redeliveries; counting every attempt as new work makes dashboards show high throughput while business backlog barely shrinks.

### Minimal tracing log

~~~java
System.out.printf(
    "jobExecutionId=%d stepExecutionId=%d partition=%s worker=%s thread=%s%n",
    jobExecutionId,
    stepExecutionId,
    partitionName,
    System.getenv().getOrDefault("HOSTNAME", "unknown"),
    Thread.currentThread().getName());
~~~

Variables in this snippet come from application execution context. Never attach ultra-high-cardinality business keys to time-series metrics; use logs and traces for fine-grained investigation while controlling sensitive data.

For distributed tracing, propagate correlation/trace context across supported transports. Manager `ThreadLocal` state never jumps to worker processes automatically; only explicitly transmitted metadata crosses JVM boundaries.

## 15. Failure and restart testing before production

A trustworthy test suite should cover:

1. **Single worker slot** on a fixed snapshot: verify output, timing, and chunk/partition counts.
2. **Scale 2 → 4 → 8 worker slots**: measure overall runtime, CPU/DB/middleware; never assume linear scaling.
3. **Partition boundaries**: edge records, sparse IDs, empty partitions, duplicate keys, large tenants; verify zero gaps or duplicates.
4. **Worker crash before commit**: kill a worker in staging; verify rollback and reprocessing of incomplete work.
5. **Worker commit with lost reply/ACK**: simulate dropped reply and redelivery of K; verify zero duplicate business effects.
6. **Manager crash**: kill manager with work in-flight, then restart per runbook; verify metadata and broker lose no work.
7. **Old worker alive past lease expiry**: verify fencing prevents dual writes or safely performs takeover.
8. **Temporary JobRepository outage**: errors surface and valid state is preserved; never falsely mark `COMPLETED`.
9. **Broker backlog/DLQ**: slow workers, large payloads, schema mismatches, retry storms; measure oldest age and drain time.
10. **Data source drift**: mutate snapshot between attempts to confirm unsafe restarts are rejected.
11. **Rolling deployment**: old manager with new workers and vice versa during transition; verify schema compatibility.
12. **Shared DB/API load**: run alongside real-time services; measure connection waits, 429s, deadlocks, and useful throughput.
13. **Graceful shutdown**: stop a pod; confirm workers finish/roll back in-flight work and update metadata cleanly.
14. **End-of-job reconciliation**: compare source vs. target by business key/version; verify outbox/HTTP side effects completed.

Simply seeing all workers "alive" or queues at 0 **does not** prove data completeness. Require both Spring Batch statuses **and business reconciliation checks**.

## 16. When to choose the multi-process multi-machine model?

| Workload evidence | Keep one JVM / local concurrency | Consider multi-process / multi-machine |
| --- | --- | --- |
| Single node still has spare CPU/RAM | Simpler, fewer brokers and ops | Scale-out not needed yet |
| CPU-bound processor exhausting host cores | More threads add no CPU | Distribute compute across worker nodes |
| Input splits cleanly by range/file/tenant | Local partitioning may suffice | Remote partitioning if one node is outgrown |
| Fast central reader, slow processor/writer | Local processing suffices at small scale | Remote chunking if message overhead is acceptable |
| DB writer or API already saturated | Optimize SQL/batch writes/rate limits first | Adding nodes won't fix downstream bottlenecks |
| Single-JVM crash stops all workers; strict RTO | Needs strong checkpoints and recovery | Multiple JVMs shrink blast radius; still needs recovery protocol |
| Data lives across network zones | Pulling everything to one host adds heavy transfer | Place workers near data and weigh network/consistency |
| Elastic worker scaling needed | Threads are capped by host size | Scale pods/processes with shared quotas and backpressure |

No single pattern fits every job. **Remote partitioning** shines when work splits into stable domains; **remote chunking** fits when a central reader feeds horizontally scaled processing/writing; **parallel steps** fit multiple independent flows with a join. Base decisions on the critical path, data independence, metadata/restart semantics, and real bottlenecks.

## 17. Case study exercise

A job must import **6 million orders in 60 minutes**. The source stores an immutable snapshot keyed by `snapshotId`. There are three worker pods with 2 worker slots each; each slot independently handles **350 raw attempts/s**, and real workload averages `1.10` attempts per useful order. The writer DB handles at most **1,400 raw attempts/s** total under shared load.

**Questions:**

1. What useful throughput is required to finish in 60 minutes?
2. What is the ideal raw capacity of the six worker slots? Does the DB become the bottleneck?
3. What is the maximum useful throughput under the upper-bound model, and the minimum estimated time to process 6 million orders?
4. If the manager creates 12 partitions, does `gridSize=12` mean 12 workers run simultaneously?
5. If worker A commits a partition and its reply is lost, is resending the partition safe when the writer executes `UPDATE total = total + amount`?
6. If each pod has a JDBC pool capped at 10 connections, do all pods share a single ten-connection pool?

**Solution hints:**

~~~text
R_target = 6,000,000 / 3,600 ≈ 1,667 items/s

Worker raw capacity = 3 pods × 2 slots × 350 = 2,100 attempts/s
DB raw cap = 1,400 attempts/s → DB is the bottleneck

R_effective ≤ 1,400 / 1.10 ≈ 1,273 items/s
T_process ≥ 6,000,000 / 1,273 ≈ 4,714 seconds ≈ 78.6 minutes
~~~

Thus the **60-minute target is missed** under these assumptions even though total ideal worker capacity looks strong enough. Twelve partitions will queue across six slots. `total = total + amount` is not idempotent on replay without an operation ledger or transactional safeguard. Three independent JDBC pools can open up to **30 connections** to the DB, excluding the manager and other services.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): scaling models, parallel steps, remote chunking, and partitioning.
- [Spring Batch 5.2 – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): API and concurrency model reference for Spring Batch 5.x.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): connecting Spring Batch with messaging middleware.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): `ItemStream`, readers/writers, and state.
- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata, transactions, and persistence.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, endpoints, request/reply.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK and confirm semantics.
- [Kubernetes Documentation – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): replicas, rollouts, and pod lifecycle management.

## Key takeaways

**Multi-process multi-machine scaling uses independent JVMs rather than a single transaction spanning multiple hosts.** Each worker has its own heap, threads, pools, and transactions, while the DB, JobRepository, broker, network, and API quotas often remain shared bottlenecks. Remote partitioning distributes data slices for workers to read independently; remote chunking distributes chunks already read by the manager. When networks drop or processes crash, work may have committed without confirmation—requiring stable partitions, durable metadata, idempotency, bounded retries/backpressure, and reconciliation. Add machines only after measuring real bottlenecks, useful throughput, and restartability.
