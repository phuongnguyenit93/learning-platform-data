# Choosing a Spring Batch Scaling Architecture by Restart Requirements

## 1. Define Restart Requirements Before Picking a Scaling Model

In the **SPRING_BATCH_SCALING_OPERATIONS** module, systems scale Spring Batch for high-volume workloads using **multi-threaded steps**, **parallel steps**, **partitioning**, or distributed models. Choosing a model purely for throughput often backfires when production fails: a job runs fast, yet restarts must reprocess huge swaths of data, create duplicate records, drop items, or fail to recover checkpoints accurately.

Therefore, in the **Scaling Decision Matrix** chapter, the question **"Choosing by restart requirements"** must be answered before raising thread or worker counts:

> If a process dies mid-run, **from where** do we need to recover, **within how long**, **how much rework is tolerable**, and **how do we prove the resulting data is still correct**?

A sound architecture balances **restartability, data correctness, thread safety, resource limits, operational cost, and processing speed**. Increasing concurrency without governing recovery state usually pushes bugs into harder-to-fix failure windows.

**Learning objectives:**

- Distinguish Spring Batch restart from retry, relaunch, and replay.
- Evaluate the restartability profile of each scaling model.
- Choose checkpoints, partition boundaries, transactions, and idempotency to match recovery targets.
- Design fault tests and acceptance criteria to pick architectures based on evidence.
- Know when to prefer a simpler solution even when spare parallel capacity exists.

## 2. Restart Fundamentals in Spring Batch

### 2.1. Core Objects to Understand

| Component | Meaning for restart |
|---|---|
| `JobInstance` | Identifies a logical job run by job name and **identifying `JobParameters`**. |
| `JobExecution` | One execution attempt of a `JobInstance`; a valid restart creates a new `JobExecution` under the same `JobInstance`. |
| `StepExecution` | One step execution attempt; holds state and counters such as read/write/skip/commit/rollback. |
| `ExecutionContext` | Checkpoint state needed to resume a `Job` or `Step`, persisted by the framework into `JobRepository` at defined boundaries. |
| `JobRepository` | Durable metadata store managing executions, checkpoints, status, and restart history. |
| `JobExplorer` / `JobOperator` | Query and control APIs; `JobOperator.restart(executionId)` must be access-controlled, precondition-checked, and monitored. |

**Key point to remember:** the same job name with different **identifying parameters** normally creates a new `JobInstance`, not a restart of the failed execution. When operators bump `run.id` or change a date parameter just to "run it again," the system may reprocess the entire dataset under a different instance, rendering deduplication keyed on `JobExecution` ID ineffective.

A `JobInstance` that already completed normally cannot be restarted like a failed execution; `JobExecution`s that are running or `ABANDONED` also follow specific rules. Never mint a fresh run to bypass restart guards when business semantics demand exact recovery.

### 2.2. Retry, Restart, Replay, and Rerun Are Not the Same

| Mechanism | Scope | Proper mental model |
|---|---|---|
| **Retry** | Re-attempting an operation/item/chunk while the job is running | Handles transient errors, typically within the same `JobExecution`; side effects must be repeatable. |
| **Restart** | Starting a new `JobExecution` of the same `JobInstance` after a prior execution did not complete validly | Spring Batch uses saved metadata to determine which steps/chunks to resume or rerun. |
| **Message replay** | Broker/worker redelivering the same unit of work | Requires consumer idempotency and correlation; an ACK does not prove the business transaction committed. |
| **Rerun / new instance** | Creating a new instance with different identifying parameters or via a separate reprocessing workflow | May reprocess the full input; requires business rules and deduplication outside batch metadata. |
| **Manual recovery** | Repairing data, reconciling, skipping, or relaunching per runbook | Requires operator audit logs and zero-loss / zero-duplication invariants. |

### 2.3. Checkpoints Only Have Meaning When Tied to Commits

In a chunk-oriented step, Spring Batch processes items in chunks and normally persists checkpoints at configured transaction boundaries. When a chunk fails **before committing**, items in that chunk typically must be re-read and reprocessed after retry or restart. The **commit interval** bounds how much work may repeat, yet does not by itself guarantee end-to-end exactly-once semantics.

~~~mermaid
sequenceDiagram
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant DB as Transactional Store
    participant JR as JobRepository
    R->>P: Read and process chunk N
    P->>W: Processed items
    W->>DB: Write data inside transaction
    DB-->>W: Transaction commits
    W-->>JR: Framework saves checkpoint at boundary
    Note over DB,JR: Actual atomicity scope depends on transaction manager and resources
    R->>P: Start chunk N+1
    Note over R,P: If process dies, uncheckpointed work may reprocess
~~~

This diagram shows the concept; never assume the **business DB** and **`JobRepository`** always commit atomically together. When using two datasources/transaction managers or calling external APIs, "business write succeeded while checkpoint failed to save" can occur, causing reprocessing on restart. Evaluate your actual transaction topology.

**Rule:** a reader that saves its cursor is not enough to prove safe restarts; the writer, target datastore, and every side effect must also tolerate replay.

## 3. Turning Business Requirements into Measurable Criteria

Before selecting a model, build a **restart requirement profile** for each job:

| Criterion | Question to answer | Example requirement |
|---|---|---|
| **Recovery time / RTO** | From fault detection until the job resumes useful progress, how long is allowed? | A failed worker must recover within 10 minutes. |
| **Data loss tolerance** | Is dropping or missing any accepted item tolerated? | Zero lost transactions permitted. |
| **Replay/reprocessing window** | How many items or minutes of work may be re-read/re-written? | At most 5,000 items reprocessed after an incident. |
| **Duplicate side-effect tolerance** | Would duplicate writes cause wrong balances, duplicate emails, or duplicate invoices? | Each payment must yield one business effect. |
| **Ordering** | Must items or tenants be processed in strict order? | Transactions for the same account must follow timestamp + ID order. |
| **Failure isolation** | When one worker dies, must the whole step rerun or only the failed partition? | Only incomplete partitions should rerun. |
| **Infrastructure failure** | Which JVM, node, broker, database, or network faults must it survive? | Survive single-worker crash and broker redelivery. |
| **Version compatibility** | Must a job started on an older release restart cleanly after deploying a new release? | Must support restarts across rolling deployments. |
| **Manual recovery** | Are manual reconciliation or compensating batches acceptable? | Bank reconciliation mandates an explicit verification step. |
| **SLA throughput** | Under all constraints above, how many items/hour must finish? | 30 million records before 06:00. |

**Do not use RPO as a vague stand-in for rework volume.** In financial batches, the goal is usually **zero loss of accepted data**; a restart may replay some items while still achieving zero logical data loss. Keep *data-loss tolerance*, *reprocessing window*, and *duplicate side-effect tolerance* separate.

Compare two jobs each processing 10 million items:

- **Job A:** aggregates reports from an immutable snapshot, writes staging tables, and swaps versioned reports. Reprocessing 100,000 items—or even rebuilding an entire partition—is acceptable as long as no data is lost. Restarts stay simple with no complex distributed coordination needed.
- **Job B:** debits accounts or calls an API dispatching payment instructions; duplicate instructions are forbidden. Even with chunk size = 1, restarts are dangerous if an external call succeeded before the checkpoint saved. It needs idempotency keys and reconciliation against the target system.

## 4. Decision Matrix by Restart Requirements

The table below reflects **tendencies** when state and transactions are configured properly. No model guarantees accuracy by itself if readers/writers are not restartable or side effects are non-idempotent.

| Model | Checkpoint / recovery scope | Strengths | Restart risks | Verdict under strict restart needs |
|---|---|---|---|---|
| **Single-threaded chunk step** | `ExecutionContext` and commits along one execution thread | Easy to reason about order, cursors, and uncommitted slices | Non-transactional target I/O can still double-write | **Preferred baseline** whenever SLA is met |
| **Multi-threaded step** | Multiple in-flight chunks; complex shared step state/concurrency | Higher single-JVM throughput with minimal topology change | Non-thread-safe reader/processor/writer; completion order diverges from read order; hard-to-prove checkpoints | **Use with caution**; pick only after testing restarts under concurrency |
| **Parallel steps** | Each step has its own `StepExecution` | Isolates independent business flows; `COMPLETED` steps skip on restart | Steps colliding on shared data/output or hidden dependencies | **Strong fit** when steps are independent with crisp boundaries |
| **Local partitioning** | Each partition has its own `StepExecution`/`ExecutionContext` in one process | Clear slicing; tracks and restarts only incomplete partitions | Partition names/ranges shifting; mutating sources; metadata/transaction load | **Usually a good fit** for stably splittable datasets |
| **Remote partitioning** | Partition `StepExecution` on workers; metadata shared via `JobRepository` | Worker fault isolation, multi-node scale, per-partition recovery | Broker redeliveries, orphan workers, version/schema drift, shared metadata | **Good fit** when multi-node is required and reconciliation exists |
| **Remote chunking** | Reader/checkpoints mainly on manager; workers process chunks via messages | Distributes compute/write-heavy chunk work | Lost responses after worker commit, duplicate deliveries, non-atomic manager–broker–DB state | **Conditional choice**; demands idempotency and strict failure-window tests |

Explaining the ratings:

- **Single-threaded is not always slow:** For I/O-bound workloads, adding threads may yield zero gain if the DB or connection pool is already saturated. Whenever throughput suffices, single-threaded is usually the easiest architecture to prove restart-safe.
- **Parallel steps do not replace partitioning:** When work splits into independent business flows (e.g., customer processing and inventory processing), parallel steps fit; slicing one large dataset across workers fits partitioning better.
- **Partitioning requires stable boundaries:** Per-partition recovery only works if partition names, ranges, and filter predicates never shift arbitrarily across restarts.
- **Remote chunking introduces wider failure windows:** A chunk can commit business writes while the manager never gets the response; workers must uphold explicit idempotency contracts.

## 5. Decision Flowchart

~~~mermaid
flowchart TD
    A[Gather restart, data, and SLA requirements] --> B{Single-threaded chunk step meets SLA?}
    B -- Yes --> C[Single-threaded chunk, clear checkpoints]
    B -- No --> D{Tasks are independent steps?}
    D -- Yes --> E[Parallel steps with isolated state]
    D -- No --> F{Data splittable into stable slices?}
    F -- Yes --> G{Single JVM has sufficient resources?}
    G -- Yes --> H[Local partitioning]
    G -- No --> I[Remote partitioning]
    F -- No --> J{Chunks distributable with idempotent side effects?}
    J -- Yes --> K[Evaluate remote chunking via failure tests]
    J -- No --> L[Redesign input/transactions/restart, or keep sequential]
    C --> M[Fault injection + checkpoint verification]
    E --> M
    H --> M
    I --> M
    K --> M
    L --> M
    M --> N{Meets correctness + RTO + throughput?}
    N -- No --> A
    N -- Yes --> O[Approve architecture and document runbook]
~~~

This flowchart is **selection guidance**, not a rigid mandate. Sometimes a multi-threaded step fits better than partitioning—for example, stateless pure calculations over immutable items—provided you verify thread safety, ordering, and checkpoint behavior in practice. Under strict restart requirements, treat multi-threaded step as requiring **extra proof**, not the default first scaling move.

## 6. Choosing Checkpoints and Commit Intervals by Rework Scope

### 6.1. Relationship Between Chunk Size and Rework Volume

Suppose a chunk holds at most `C` items and commits upon completion. If the process crashes mid-chunk, the uncommitted slice typically must be re-executed. In a single-threaded chunk step, **rework bounded roughly by one chunk** is a useful intuition when transactions and reader/writer state behave as designed; reality can vary with prefetch, retries, buffering, transaction topology, and reader state persistence.

When `K` chunks are in-flight concurrently, in-flight rework scales accordingly. Use the expression below strictly as a **rough planning estimate**, never as a guarantee:

~~~text
Estimated in-flight work ≈ concurrent chunks × chunk size

Illustrative example:
K = 8, C = 500
=> roughly 4,000 items in-flight across chunks that may need review
~~~

For external non-transactional side effects, the scope needing reconciliation **can be larger** due to retries, replays, and checkpoint drift. Thus, in-flight item count is never an absolute safety bound.

### 6.2. Chunk Size Trade-Offs

| Chunk size | Pros | Risks and costs |
|---|---|---|
| Small (e.g., 10–100) | Small local replay scope, frequent checkpoints, shorter transactions | More transactions/metadata writes, higher overhead, possibly lower throughput |
| Medium (e.g., 500–2,000) | Often balances throughput and replay window | Needs testing against item size, network, and DB |
| Large (e.g., 5,000+) | Can reduce commit overhead | Long transactions, prolonged locks, expensive retries/restarts, heavy heap draw |

These numbers are examples, **not universal defaults**. Appropriate chunk size must be measured on representative workloads under matching concurrency, reader, writer, and storage behavior.

When using retry/skip, understand transaction rollbacks and `ItemProcessor`/`ItemWriter` retry state; one item can pass through the processor multiple times. Never count `process()` invocations to enforce "execute business write once."

## 7. Case 1: Single-Threaded Chunk Step When Predictable Restarts Come First

This is a strong baseline when:

- The reader persists state and resumes from checkpoints (e.g., stable read position or keyset cursor).
- Items follow a deterministic order from the source; the input snapshot does not shift arbitrarily across restarts.
- The writer shares the transaction manager with state persistence where possible, or enforces idempotency.
- Throughput already meets SLA, or the target system is the bottleneck so adding threads won't help.

Example pipeline:

~~~text
Read invoice snapshot in ascending id order
    -> validate/transform
    -> upsert summary table by business key
    -> commit chunk and checkpoint
~~~

On restart, never delete `ExecutionContext` to "start from an unknown line." If the data schema changed or the cursor is untrustworthy, halt and reconcile rather than forcing Spring Batch to resume from ambiguous state.

Note: readers like `JdbcCursorItemReader`, `JdbcPagingItemReader`, and `FlatFileItemReader` persist and restore state differently. Verify `saveState`, reader names, queries/sort keys, and behavior under concurrency; **never assume every reader is safe when shared across threads**.

## 8. Case 2: Multi-Threaded Step Must Prove Replay Safety

A multi-threaded step processes multiple chunks concurrently via `TaskExecutor`. That introduces extra scenarios:

1. Chunk A is read before chunk B, yet chunk B can commit first.
2. Multiple threads may invoke the reader, especially on a shared instance.
3. The writer receives chunks finishing at different times, risking contention on the same tables or business keys.
4. One failure can disrupt other in-flight chunks; replay must account for ordering and checkpoints.
5. Wrapping a reader for synchronization prevents races, yet **does not automatically solve restart accuracy when commit order diverges from read order**.

**Do not use `SynchronizedItemStreamReader` as a universal restart fix.** It serializes read calls, but if chunks process and commit out of order, restarts can still cause replays or skips depending on the reader and business logic. Test each setup explicitly.

Consider it only when:

- Every item carries an independent business key and order-agnostic logic.
- Reader/writer thread safety and checkpoints are proven, or a controlled read/dispatch design is used.
- Side effects are idempotent; chunk rollbacks leave no irreversible effects.
- Fault-injection tests confirm zero lost items across thread crashes, job restarts, timeouts, and writer retries.

Without proof of those conditions, **data-domain partitioning** usually provides cleaner recovery boundaries because each partition owns a dedicated `StepExecution`.

## 9. Case 3: Parallel Steps Recover by Independent Stage

For independent stages or explicitly modeled dependencies, `split()` runs multiple flows/steps concurrently. Each step keeps separate execution metadata; on restart, `COMPLETED` steps are normally skipped while incomplete steps are evaluated to run again. `allowStartIfComplete` alters default behavior; configure it deliberately.

Example:

~~~mermaid
flowchart LR
    A[Start job] --> B[Flow A: read inventory data]
    A --> C[Flow B: read sales data]
    B --> D[Step A COMPLETED]
    C --> E[Step B FAILED]
    D --> F[Restart: skip Step A under default config]
    E --> G[Restart: re-execute Step B]
    F --> H[Continue flow/join by status]
    G --> H
~~~

**Hidden dependency warning:** If Flow B writes to the same dataset updated by Flow A, restarting only one flow can yield inconsistent state. Separate outputs, transactions, and final "published" flags cleanly. When flows produce intermediate data, write to staging/versioned outputs and publish only after all flows succeed.

Parallel steps fit better than a multi-threaded step when work divides into **independent stages**, each with its own reader, writer, and checkpoint. Never chop an order-dependent step into multiple steps merely to get concurrency.

## 10. Case 4: Local Partitioning for Crisp Restart Boundaries

Partitioning splits a dataset into non-overlapping slices and creates a `StepExecution` per partition. With `TaskExecutorPartitionHandler`, worker steps execute inside the same JVM while the manager aggregates per-partition metadata.

Example key-range slicing:

~~~text
Snapshot source: invoice IDs from 1 to 12,000,000
rangeSize: 300,000

partition-00000: [1, 300,000]
partition-00001: [300,001, 600,000]
...
partition-00039: [11,700,001, 12,000,000]
~~~

If `partition-00007` fails while 37 other partitions have finished, a restart can re-execute only incomplete partitions per step metadata and configuration. This holds only when **partition names, step identities, and state still match the prior run**.

### 10.1. Java Example: Stable ID-Range Partitioner

The snippet below illustrates Spring Batch 5.x with `Partitioner`. `minId`/`maxId` and `rangeSize` must be pinned from `JobInstance` inputs or a saved immutable snapshot; never query the table to recompute arbitrary ranges on every restart.

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class StableRangePartitioner implements Partitioner {
    private final long minId;
    private final long maxId;
    private final long rangeSize;

    public StableRangePartitioner(long minId, long maxId, long rangeSize) {
        if (minId < 0 || maxId < minId || rangeSize <= 0) {
            throw new IllegalArgumentException("Invalid frozen ID range");
        }
        this.minId = minId;
        this.maxId = maxId;
        this.rangeSize = rangeSize;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        // Slice count is determined by fixed rangeSize;
        // gridSize tunes concurrency in the manager configuration.
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long start = minId;
        int index = 0;

        while (start <= maxId) {
            long end = maxId - start < rangeSize
                    ? maxId
                    : start + rangeSize - 1;

            ExecutionContext context = new ExecutionContext();
            context.putLong("minIdInclusive", start);
            context.putLong("maxIdInclusive", end);

            String partitionName =
                    String.format(Locale.ROOT, "range-%06d", index++);
            result.put(partitionName, context);

            if (end == maxId) {
                break;
            }
            start = end + 1;
        }
        return result;
    }
}
~~~

Worker steps query using the frozen bounds:

~~~sql
SELECT invoice_id, customer_id, amount
FROM invoice_snapshot
WHERE snapshot_id = :snapshot_id
  AND invoice_id >= :min_id_inclusive
  AND invoice_id <= :max_id_inclusive
ORDER BY invoice_id;
~~~

`min_id_inclusive`/`max_id_inclusive` come from the partition's `ExecutionContext`; `snapshot_id` ties to the `JobInstance` or fixed input snapshot. `ORDER BY invoice_id` needs a unique deterministic key; if non-unique, add a tie-breaker.

**Important:** this example only shows the partitioner; reader, worker step, `@StepScope` injection, and repository must be wired consistently for your Spring Batch version. Never treat `gridSize` as "automatic active thread count": concurrent workers depend on the executor, pools, queues, network, and infrastructure.

### 10.2. Never Change Partition Identity on Restart

A classic anti-pattern:

~~~text
Initial run: 8 partitions, sliced by index over current ID list
Restart:     16 partitions, recomputing bounds from mutated data
Result:      old partition names no longer match new data ranges
~~~

Per-partition restartability depends on **stable partition names**. When implementing `PartitionNameProvider` to optimize restart name lookup, the returned set must stay consistent with emitted partitions; that interface cannot rescue shifting data boundaries.

Freeze `min`/`max`/`rangeSize`/`snapshot` before the manager creates partitions, and keep them unchanged within the same `JobInstance`. If rows are inserted or deleted mid-run, choose an explicit strategy: immutable snapshot, high-water mark + fixed filter, or CDC/event-offset design; never rely on "ascending IDs" when rows can disappear or change filter predicates.

### 10.3. Partition Failures and Restart Granularity

There are two levels of reprocessing:

- **Per partition:** `FAILED`/`STOPPED` partitions rerun according to saved state; `COMPLETED` partitions normally skip.
- **Per checkpoint inside a partition:** a worker step using chunks plus a stateful reader can resume from its intra-partition checkpoint without re-reading the entire slice.

A 500,000-record partition with no intermediate checkpoints can force heavy rework after a crash. Size partitions **and** chunk commit intervals together; partitioning sets failure boundaries, while chunks/checkpoints control replay volume inside.

## 11. Case 5: Remote Partitioning for Multi-Node Restarts

Remote partitioning extends partitioning across worker processes/nodes. The manager creates partition `StepExecution`s and dispatches step requests over messaging; workers access execution metadata, typically from a **shared `JobRepository`**. A worker may die after receiving a request but before updating status, or commit business data before the manager sees the outcome.

Minimum prerequisites for choosing remote partitioning when restarts matter:

1. **Durable, consistently configured `JobRepository`**, with locking and transaction isolation suitable for concurrent instances.
2. **Stable partition identities** across restarts; immutable or versioned/snapshotted data ranges.
3. **Restartable worker steps:** stateful readers and retry/replay-safe writers.
4. **At-least-once delivery assumed:** the broker can redeliver; never assume a request reaches exactly one worker once.
5. **Clear liveness and timeouts:** know when the manager marks failed/stopped, when old workers are truly gone, and how to prevent two workers writing the same partition.
6. **Version compatibility:** newer managers, older workers, and older `ExecutionContext` metadata must remain compatible during rolling deployments.
7. **Reconciliation runbook:** when the broker acks while `JobRepository` is incomplete, or an orphan worker keeps writing, operators know how to inspect and recover.

Where an old worker can resurrect after a network partition, add **controlled fencing tokens/leases at the business operation level** on top of checking `StepExecution` status. Message IDs alone cannot prevent two workers from writing to the same resource concurrently.

Bottom line: remote partitioning usually offers **easier-to-reason-about recovery boundaries** than remote chunking whenever datasets partition stably. In return, the team must operate the shared repository, worker fleet, broker, monitoring, and network-fault recovery with discipline.

## 12. Case 6: Remote Chunking When Restarts Demand Strong Guarantees

In remote chunking, the manager typically reads/coordinates chunks and sends data or references over a message broker; workers process/write and reply. This helps when processing/writing is CPU- or target-I/O-heavy, yet introduces a critical failure window:

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Business DB
    M->>B: Chunk request (workUnitId=42)
    B->>W: Deliver request
    W->>D: Write data
    D-->>W: COMMIT succeeds
    Note over W,M: Worker dies or response is lost
    B-->>M: Timeout / no response
    M->>B: Retry or replay workUnitId=42
    B->>W: Redeliver
    W->>D: Data may be written again
~~~

If the writer calls a payment or email API lacking idempotency, message replay causes duplicate side effects. **Broker acknowledgment, worker response, and business commit happen at different instants.** Over distributed networks, never claim end-to-end "exactly once" merely because Spring Batch checkpoints or the broker has internal transactions.

### 12.1. Designing Idempotency

One effective combination:

- **Business idempotency key:** derived from a stable business action (e.g., `settlementId + operationType`), not just `jobExecutionId`, since restarts or new instances can replay the same action.
- **Inbox/ledger:** detects reprocessed requests and records execution status and outcomes.
- **Unique constraints or conditional upserts:** prevents writing twice under the same business key.
- **Transactional outbox:** when notifying external systems, write the intent/outbox inside the main DB transaction and publish asynchronously; consumers still need idempotency.
- **External idempotency APIs:** pass stable keys to external systems and verify key retention windows and status lookup APIs.
- **Reconciliation:** cross-check business DB state, messages, batch metadata, and external targets after timeouts.

Simplified data constraint example:

~~~sql
CREATE TABLE settlement_result (
    settlement_id    VARCHAR(100) PRIMARY KEY,
    source_version   BIGINT NOT NULL,
    computed_amount  DECIMAL(19, 4) NOT NULL,
    updated_at       TIMESTAMP NOT NULL
);

-- PostgreSQL pattern: identical settlement + version replays identically;
-- stale source versions cannot overwrite newer version results.
INSERT INTO settlement_result (
    settlement_id, source_version, computed_amount, updated_at
)
VALUES (:settlement_id, :source_version, :computed_amount, CURRENT_TIMESTAMP)
ON CONFLICT (settlement_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    computed_amount = EXCLUDED.computed_amount,
    updated_at = EXCLUDED.updated_at
WHERE settlement_result.source_version <= EXCLUDED.source_version;
~~~

This pattern handles **deterministic** updates per business key, yet does not solve every "exactly-once" edge case: cumulative additions cannot simply be replaced by an upsert; external API side effects need dedicated handling; and non-deterministic `computed_amount` for the same `source_version` remains hazardous. When touching multiple tables, keep the ledger and business rows in one transaction whenever possible.

### 12.2. When to Avoid Remote Chunking Due to Restart Requirements?

Defer or redesign if:

- A chunk dispatches non-repeatable commands without status lookup or idempotency keys.
- The system cannot tell response timeouts apart from business transaction failures.
- The reader/manager lacks reliable checkpoints, in-flight chunk tracking, and correlation.
- There is no DLQ/replay policy or runbook to reconcile chunks with lost replies.
- You cannot test critical failure windows: worker commits then dies; manager crashes before reply; broker duplicates messages; rolling deploy version skew.

Whenever workloads split by tenant, range, or snapshot ID, remote partitioning with independent worker chunk steps is usually easier to reason about for restarts. Final choices still require measuring throughput and verifying source/target transactions.

## 13. Scoring Framework for Selecting a Model

Once candidates clear mandatory constraints (accurate data, zero loss, replay bounds, reconcilability), use a weighted table to structure trade-offs. **Never use a high total score to rationalize a model that failed a mandatory correctness criterion.**

Example `1 = unfavorable` to `5 = favorable` scoring for a workload with stable range splits, a transactional DB, partial recovery needs, and an existing worker cluster; numbers are **illustrative** and must be calibrated via PoC:

| Criterion | Weight | Single-thread | Multi-thread | Parallel steps | Local partition | Remote partition | Remote chunk |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ease of proving restart | 30% | 5 | 2 | 4 | 4 | 4 | 2 |
| Fault isolation | 20% | 2 | 2 | 4 | 4 | 5 | 3 |
| Low operational complexity | 15% | 5 | 3 | 4 | 4 | 2 | 2 |
| Throughput scalability | 20% | 2 | 3 | 3 | 4 | 5 | 5 |
| Multi-node scale-out | 15% | 1 | 1 | 1 | 1 | 5 | 5 |

For unpartitionable data, partitioning scores drop; for single-JVM batches with relaxed SLAs, operational simplicity weighs heavier. For non-idempotent payment side effects, remote chunking is disqualified immediately regardless of throughput scores.

For an auditable decision:

1. List **hard constraints** and evidence per model.
2. Measure baseline throughput, latency, bottlenecks, and failure behavior.
3. Score only candidates that passed correctness thresholds.
4. Record the decision, trade-offs, scaling caps, and triggers to revisit later.

## 14. Case Study: Processing 24 Million Records Under Strict Restart Rules

**Context:** a nightly transaction aggregation job processes 24 million rows from an immutable snapshot. Output lives in a transactional database with unique business keys. SLA completes before 06:00; if a worker dies, at most 15 minutes of disruption is allowed with zero lost or duplicated results.

### 14.1. Confirming Requirements

~~~text
Input:          24,000,000 records; fixed snapshotId per JobInstance
Output:         Aggregate table keyed by business key + source_version
Correctness:    Zero missing items, zero duplicated final results
Recovery time:  Target <= 15 minutes from incident detection
Partitioning:   By ID range, stable boundaries
Durability:     JobRepository on persistent database
Dependencies:   No business ordering across ID ranges
~~~

IDs may be sparse; what matters is that every valid record lands in **exactly one interval**, even if intervals hold unequal item counts. For better balance, measure distribution and pick histogram-based boundaries, while still freezing those boundaries before running and reusing them on restart.

### 14.2. Shortlisted Matrix

| Option | Preliminary verdict |
|---|---|
| Single-threaded | Measure as baseline for throughput and checkpoint cost; keep if it meets SLA |
| Multi-threaded step | Drop from shortlist unless restart under concurrency is proven with the existing reader |
| Parallel steps | Unnatural because the dataset is one sliced pipeline rather than independent flows |
| Local partitioning | Top choice if one node has enough CPU, RAM, and connection pool |
| Remote partitioning | Choice if measurements prove one node is insufficient; needs shared `JobRepository` and failure tests |
| Remote chunking | Not first choice since workload already has stable partition keys; adds needless messaging/dedup complexity |

### 14.3. Design Sketch

- Persist `snapshotId` and ID bounds durably in `JobInstance` inputs/metadata.
- Start with **48 partitions** and chunk size **500** as a PoC starting point; these numbers are PoC assumptions, not fixed production sizing.
- Workers query by `snapshotId + idRange` with deterministic sort order and write idempotently to the aggregate table.
- Raise `gridSize`/concurrency only after checking connection pools, lock contention, I/O, and `JobRepository` throughput.
- On partition failure, restart the same `JobInstance`; `COMPLETED` partitions match by name and incomplete slices resume from checkpoints.
- Build dashboards per `JobExecution`/`StepExecution`, missing partitions, and recovery lag; alert on orphan workers and mismatched output counts.

### 14.4. Proving Restarts via Fault Injection

Suppose `partition-00017` wrote 67,500 of its 100,000 expected items and its worker process died before the next chunk commit. On restart, verify:

1. Metadata distinguishes completed partitions from incomplete ones.
2. `partition-00017` does not start at a random offset or recompute different bounds.
3. Committed items are preserved; uncommitted items re-read and write from checkpoint.
4. Reprocessing neither inflates total business keys nor drops rows.
5. Already `COMPLETED` partitions do not rerun under default config.
6. Worker restart plus remaining completion finishes within the 15-minute target in tests.

Never assert correctness solely from `readCount == writeCount`, since skips, filters, rollbacks, and duplicates skew raw counters. Reconcile **business key sets, counts, and value totals** against the source snapshot, plus separately audit items skipped by business rules.

## 15. Mandatory Fault-Injection Test Suite

Selecting an architecture for restartability cannot stop at diagrams and configs. At minimum, inject deliberate faults in a production-equivalent test environment:

| Fault point | What must be proven |
|---|---|
| JVM killed inside `ItemProcessor` before commit | Uncommitted chunk reprocesses cleanly with zero lost items |
| Writer writes then transaction rolls back | Side effects roll back or idempotency blocks duplicates |
| Business DB commits while checkpoint is ambiguous | Reconciliation resolves ambiguity without dangerous blind replays |
| Restart with same `JobInstance` and identifying parameters | Framework creates a matching new execution without rerunning everything accidentally |
| Restart after changing `chunkSize`/`gridSize` | Item/partition boundaries stay intact; any changes are proven safe |
| Worker crash in local/remote partitioning | Failed partition reruns cleanly; completed partitions never duplicate |
| Two workers accidentally receive the same partition | Fencing/idempotency prevents overlapping side effects |
| Broker redelivers remote chunk after commit | Consumer detects duplicate and returns the right outcome |
| Manager dies after sending chunks | In-flight requests are reconciled; no lost chunks or uncontrolled duplicates |
| Rolling deployment with serializer/schema changes | New workers still read queued messages and older `ExecutionContext`s |
| Input mutates between initial run and restart | Snapshots/high-water marks prevent skipped or out-of-scope records |
| Concurrent operator stop/restart | Never spawns two executions running the same business scope illegally |

**Tests must measure both correctness and recovery time.** A job that "succeeds" a restart in `COMPLETED` status while double-charging money fails acceptance.

Maintain a golden dataset with unique business keys and version-tagged source records. After each fault injection, compare actual outputs against an independent oracle:

~~~text
expectedKeys == actualKeys
expectedAmounts == actualAmounts
unexpectedDuplicates == 0
unprocessedRecords == 0 (or matches approved skip list)
recoveryDuration <= recoverySLA
~~~

## 16. Observability and Restart Runbook

### 16.1. Minimum Metrics and Logs

- `job_execution_status`, `step_execution_status`, and counts of `COMPLETED`/`FAILED`/`STARTED` partitions.
- Read/write/skip/rollback/retry counts per job/step over time; separate attempt counts from committed work.
- Checkpoint duration, chunk duration, connection pool saturation, and `JobRepository` latency.
- Broker redelivery, timeout, and DLQ counts for remote chunking/partitioning.
- Work units needing reconciliation and idempotency/fencing violations.
- Actual recovery time from incident detection until useful work resumes and until job completion.

Avoid putting high-cardinality `jobExecutionId`, `stepExecutionId`, or `partitionId` into Prometheus labels if it causes cardinality explosion. Use structured logs, traces, and `JobExplorer` to inspect specific executions.

### 16.2. Operator Procedure When a Job Fails

1. **Confirm true state:** inspect `JobExplorer`/`JobRepository`, step errors, transactions, and message backlogs; distinguish actively running, failed, stopped, or stale state.
2. **Assess side effects:** check target outputs and external APIs; reconcile indeterminate transactions first.
3. **Check code version and source:** ensure the running release reads old `ExecutionContext`s and snapshot/partition boundaries are unchanged.
4. **Lock out concurrent runs if needed:** prevent two job instances/executions from touching the same business scope; handle orphan workers per runbook.
5. **Audited restart:** use `JobOperator.restart` or standard ops tooling, logging actor, reason, and correlation—never mutate identifying params to dodge guards.
6. **Monitor recovery:** watch partitions rerunning, throughput, retries, duplicate rejections, errors, and real-data ETA.
7. **Reconcile outputs:** verify business keys and invariants before publishing or declaring completion.

If a step was built non-restartable, never force a rerun by hand-editing `JobRepository` tables. Follow a tested recovery or compensation procedure instead.

## 17. Anti-Patterns to Avoid When Prioritizing Restartability

| Anti-pattern | Consequence | Right approach |
|---|---|---|
| Picking the fastest model without testing restarts | Data bugs surface only during outages | Enforce correctness hard constraints first, then optimize speed |
| Incrementing identifying `run.id` to "restart" | Mints a new `JobInstance`, risking full-input reprocessing | Restart the exact instance or define an idempotent rerun |
| Using a non-thread-safe stateful reader in a multi-threaded step | Races, lost order, unreliable checkpoints | Verify concurrency or partition with isolated readers |
| Partitioning by `OFFSET/LIMIT` over mutating tables | Skips or duplicates on inserts/deletes | Snapshots or keyset pagination with immutable bounds |
| Changing partition names/ranges on every restart | Breaks mapping to prior `StepExecution`s | Persist partition identities and boundaries |
| Trusting broker "exactly once" for non-broker side effects | Can double-commit or drop responses | Idempotency, outbox/inbox, reconciliation |
| Treating worker ACK as business commit | Data may be uncommitted or response lost | Track actual transaction outcomes |
| Writing checkpoint after external API call assuming sync | Failure window right before checkpoint | Stable idempotency keys, status lookups, compensation |
| Enabling `allowStartIfComplete` indiscriminately | Completed steps rerun and duplicate output | Enable only when business logic requires and after testing |
| Hand-editing `BATCH_*` tables when a job stalls | Corrupts metadata consistency | Use audited APIs and admin procedures |
| Using log line counts for reconciliation | Logs drop or repeat on retries | Rely on `JobRepository` and data invariants |
| Running old workers with incompatible `ExecutionContext` schemas | Broken restarts or silent misprocessing | Version gates, compatibility tests, migrations/adapters |

## 18. Final Decision Checklist

### Design

- [ ] Documented **data-loss tolerance**, **replay window**, **duplicate tolerance**, **recovery time**, and throughput SLA.
- [ ] Distinguished retry, restart, rerun, and message replay in the runbook.
- [ ] Reader and writer have explicit restart and idempotency contracts.
- [ ] Snapshot, ordering, and partition keys remain immutable across restarts.
- [ ] Defined transaction boundaries across `JobRepository`, business DB, broker, and external APIs.
- [ ] Sized chunks, concurrency, and partitions from measured throughput and acceptable rework scope.
- [ ] Avoided multi-threaded steps unless thread safety and checkpoints are proven under concurrency.
- [ ] For partitioning, partition names and bounds remain invariant per `JobInstance`, with isolated worker state.
- [ ] For remote chunking, idempotency, correlation, timeout/replay policies, and reconciliation are in place.

### Testing, Deployment, and Operations

- [ ] Single-threaded baseline establishes the real need for scaling.
- [ ] Tested crashes before/after commit, duplicate deliveries, stale workers, restarts, and rolling upgrades.
- [ ] Validated business outputs by business key and source snapshot, not just `COMPLETED` status.
- [ ] Measured actual recovery time and rework counts under representative load.
- [ ] Dashboards track `JobRepository`/partitions/workers, retries, timeouts, and reconciliation backlog.
- [ ] Runbooks cover stop/restart/abandon/compensation, operator permissions, and full audit trails.
- [ ] Rollback plan maintains compatibility with persisted state and queued messages.
- [ ] Recorded the architecture decision and triggers to re-evaluate if workload profiles shift.

**Engineering conclusion:** Under strict restart requirements, selection normally starts with a **single-threaded chunk step** as the correctness baseline. When acceleration is needed, favor **parallel steps** for independent flows or **partitioning** for stably splittable datasets; scale out from local partitioning to remote partitioning when one node lacks resources. **Multi-threaded steps** and **remote chunking** still have their place, provided you supply extra proof around ordering, state isolation, idempotency, and failure windows. No single pattern fits every workload: the chosen architecture must pass the test of **zero lost data, zero duplicate side effects, recovery within SLA, and safe operations when real incidents hit**.

### References

- [Spring Batch Reference — Configuring a Job](https://docs.spring.io/spring-batch/reference/job/configuring.html): `JobInstance`, `JobExecution`, parameters, and execution control.
- [Spring Batch Reference — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunks, transactions, and checkpoints.
- [Spring Batch Reference — Restarting a Job](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): state and restart mechanics.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, remote chunking.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata and job execution transactions.
