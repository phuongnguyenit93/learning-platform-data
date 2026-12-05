# Controlled Partition Rerun in Spring Batch

## 1. Context: Rerunning a Partition Without Corrupting Data

In large-scale data processing systems, **partitioning** splits a step into independent units of work that execute concurrently across different threads or workers. If 1 of 16 partitions fails after the other 15 have finished, rerunning the entire dataset wastes resources and risks creating duplicate records. Conversely, manually picking a worker and telling it to rerun the failed partition without checking `JobRepository` can put two active owners onto the same data slice simultaneously.

This lesson, **"Controlled Partition Rerun,"** belongs to the **Operations** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed models; measuring bottlenecks, preserving thread safety, ensuring retry/restartability, and selecting architectures aligned with real resources.

Suppose a reconciliation job covers 1,000,000 transactions split into eight partitions, each handling a disjoint `transaction_id` range:

| Partition | ID Range `[from, to)` | Status | Outcome |
| --- | --- | --- | --- |
| `p-00` | `[1, 125001)` | `COMPLETED` | Reconciled |
| `p-01` | `[125001, 250001)` | `COMPLETED` | Reconciled |
| `p-02` | `[250001, 375001)` | `COMPLETED` | Reconciled |
| `p-03` | `[375001, 500001)` | `FAILED` | Partially committed; worker lost connection |
| `p-04` through `p-07` | Subsequent ranges up to `1000001` | `COMPLETED` | Reconciled |

The **goal** is to complete the logical job—ideally resuming the uncommitted remainder of `p-03`—without needlessly re-executing the seven `COMPLETED` partitions and without duplicating already-committed data. Depending on actual state, this may require execution recovery or a dedicated data-repair job.

A safe rerun must prove five things:

1. **Right identity**: select the exact `JobInstance`, execution, and partition using the same identifying parameters.
2. **Right scope**: preserve source filters, snapshot, partition name, and data boundaries; never drift onto a newly computed partition layout.
3. **Single owner**: old workers cannot continue writing once a new worker is authorized.
4. **Restart-safe outcome**: checkpoints, transactions, and idempotency protect already-committed data.
5. **Verifiable completion**: Spring Batch metadata matches business reconciliation, and every intervention is audited.

> "Partition rerun" can mean three different things: restarting failed partitions of the **same JobInstance**, selectively re-running to **fix already-completed data**, or replaying the full logical job for a new business requirement. Classify before acting.

## 2. How Does Spring Batch Track Partitions?

In a standard partitioning model, the **manager step** uses a `Partitioner` to create named partitions with an `ExecutionContext`; `PartitionHandler` dispatches those slices to worker steps either in the same JVM or remotely. Each partition has its own `StepExecution` recording status and processing counts inside `JobRepository`.

```mermaid
flowchart TD
    A["JobInstance<br/>jobName + identifying JobParameters"] --> B["JobExecution #101"]
    B --> C["Manager step"]
    C --> D["Partitioner<br/>immutable manifest"]
    D --> P0["p-00<br/>COMPLETED"]
    D --> P1["p-01<br/>COMPLETED"]
    D --> P3["p-03<br/>FAILED"]
    D --> P7["p-07<br/>COMPLETED"]
    P0 --> R["JobRepository<br/>StepExecution + ExecutionContext"]
    P1 --> R
    P3 --> R
    P7 --> R
    R --> S["Recover JobInstance<br/>only remaining work"]
```

Key objects:

| Object | Role during rerun |
| --- | --- |
| `JobInstance` | Represents one logical run; identified by job name and **identifying `JobParameters`**. |
| `JobExecution` | One execution attempt of a `JobInstance`; a restart typically creates a new execution under the same instance. |
| `StepExecution` | Tracks manager/worker step status, commit/rollback counts, read/write counts, exit status, and progress. |
| `ExecutionContext` | Persists state required for restarts, such as read offsets/keys or partition data ranges. |
| `Partitioner` | Produces the partition map and input contexts; partition names must remain stable across restarts. |
| `PartitionHandler` | Dispatches worker steps; differs between local and remote execution. |
| `JobRepository` | Durable metadata store letting the framework decide which executions may resume. |

With standard partitioning configuration and a restartable job, Spring Batch uses prior `StepExecution` metadata to determine which steps/partitions completed and which must resume. **Do not assume** calling `partitioner.partition()` directly reproduces Spring Batch's restart behavior: that orchestration is coordinated jointly by the framework and `JobRepository`.

Statuses to distinguish:

- `COMPLETED`: normally skipped when restarting the same `JobInstance`; do not expect it to rerun automatically simply because an operator relaunches the job.
- `FAILED` or `STOPPED`: eligible for restart if the job/step is restartable and checkpoints/parameters remain compatible.
- `STARTED` or `STARTING` for too long: **insufficient proof the worker is dead**; cross-check process state, heartbeats, leases, ownership, and metadata.
- `STOPPING`: stop requested but not finalized; do not launch another overlapping worker.
- `UNKNOWN` or `ABANDONED`: investigate per operational policy; never force a restart via naive status edits.

`BatchStatus` and `ExitStatus` are not synonymous: execution lifecycle status and custom exit codes can differ. When diagnosing, inspect `STATUS`, `EXIT_CODE`, `EXIT_MESSAGE`, timestamps, and chunk counts while verifying target data.

## 3. Choosing the Right Rerun Strategy

| Scenario | Preferred option | What to avoid |
| --- | --- | --- |
| Manager/worker step failed; sibling partitions completed | **Restart the same `JobInstance`** after verifying old execution is terminal and reader/writer are restart-safe | Minting a new `run.id` to bypass the failure and rewrite everything |
| Partition reads `STARTED`, but Pod is gone | **Reconcile stale execution** first, confirming zero active owners and checking unrecorded side effects | Blindly forcing `STARTED → FAILED` via SQL and running concurrently |
| Partition is `COMPLETED`, yet output data is wrong | Run a **scoped repair job** with its own request/audit and fixed input data/version | Enabling `allowStartIfComplete` hoping only one partition reruns |
| Source data changed and business wants the new set processed | Create a **new logical run** with new identifying parameters and snapshot/source version | Reusing old checkpoints against data with shifted ordering/ranges |
| Worker hit a transient error mid-execution and can retry immediately | Bounded retry with backoff and proper exception classification at chunk/item level | Retrying unrecoverable data errors infinitely |
| Remote manager and worker lost connectivity; commit state unknown | Reconcile owner, messages, transactions, and output before replaying | Assuming "no reply" means the worker never wrote data |

**Restart** and **reprocess** are two different business contracts. Restart completes *prior work* while keeping identity and snapshot intact; reprocess creates a new scoped, versioned, and audited data-fix/recompute request. Good design supports both without mixing their metadata.

## 4. Prerequisite: An Immutable Partition Manifest

In restartable jobs, never recompute partition ranges from live row counts at rerun time. If source data grew from 1 million to 1.2 million rows, splitting `gridSize=8` against the new `MAX(id)` shifts boundaries and introduces overlaps or gaps relative to the initial run.

For each logical run, maintain an **immutable partition manifest**, such as:

```sql
-- Illustrative schema; adapt column types to your database.
CREATE TABLE batch_partition_manifest (
    request_id       VARCHAR(100) NOT NULL,
    partition_key    VARCHAR(100) NOT NULL,
    source_snapshot  VARCHAR(100) NOT NULL,
    from_id          BIGINT NOT NULL,
    to_id_exclusive  BIGINT NOT NULL,
    partition_hash   VARCHAR(128) NOT NULL,
    PRIMARY KEY (request_id, partition_key),
    CHECK (from_id < to_id_exclusive)
);
```

Each row defines `partition_key`, the `[from_id, to_id_exclusive)` interval, the source data snapshot version, and a definition checksum. This schema illustrates a **custom partition governance table**, not a built-in Spring Batch metadata table.

Design rules:

1. Generate the manifest once at job intake; verify zero overlaps and full coverage of business scope.
2. Bind the manifest to an identifying `requestId` parameter; pin or validate `source_snapshot`.
3. On restart, read the **exact same manifest** and emit identical partition names, boundaries, and data types into `ExecutionContext`.
4. Never let `gridSize` or a new worker count mutate existing partitions; `gridSize` is a parallelism hint, while the `Partitioner` defines actual partitions.
5. Keep `partition_key` short, stable, and free of sensitive data; never generate UUIDs or timestamps as partition names on each restart.

A `Partitioner` can load the frozen manifest:

```java
public final class ManifestPartitioner implements Partitioner {
    private final PartitionManifestStore store;
    private final String requestId;

    public ManifestPartitioner(PartitionManifestStore store, String requestId) {
        this.store = store;
        this.requestId = requestId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (PartitionRange range : store.getApprovedRanges(requestId)) {
            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", range.fromId());
            context.putLong("toIdExclusive", range.toIdExclusive());
            context.putString("snapshotId", range.snapshotId());
            result.put(range.partitionKey(), context);
        }
        return result;
    }
}
```

`PartitionManifestStore` and `PartitionRange` are application abstractions; this snippet illustrates the pattern and omits bean scoping, dependency injection, caching, validation, and full orchestration. `getApprovedRanges()` must return the exact frozen manifest—never query live DB counts to re-slice.

If implementing `PartitionNameProvider` to optimize restarts, the name set it returns must **match identically** the keys originally emitted by `partition()` on the first run; never derive a different list from current worker state.

### Range coverage and snapshot invariants

For `N` sorted ascending intervals:

\[
\text{from}_0 = \text{sourceMin},\quad
\text{to}_i = \text{from}_{i+1},\quad
\text{to}_{N-1} = \text{sourceMaxExclusive}
\]

And every interval satisfies `from < to`. This proves there are zero gaps or overlaps along the ID axis. However, it **does not guarantee** every business row is covered if the source mutates while the job runs. You still need snapshot isolation, a stable watermark, or explicit handling for late-arriving records.

## 5. Checkpoints Are Required for Safe Reruns

Spring Batch can resume from checkpoints when `ItemReader`/`ItemWriter` persist and restore state properly via `ExecutionContext`. In chunk-oriented steps, checkpoints typically flush at chunk/transaction boundaries. Custom readers/writers must honor the `ItemStream` contract whenever state must be preserved.

Example worker consuming ID bounds from `ExecutionContext`:

```java
@Bean
@StepScope
public ItemReader<TransactionRow> transactionReader(
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toIdExclusive']}") Long toIdExclusive,
        @Value("#{stepExecutionContext['snapshotId']}") String snapshotId) {
    // Build a reader that only scans [fromId, toIdExclusive) for the source snapshot.
    // If stateful: configure saveState/name and ensure deterministic restart behavior.
    return createPartitionReader(fromId, toIdExclusive, snapshotId);
}
```

`createPartitionReader(...)` is an illustrative application helper. `@StepScope` gives each worker step its own isolated context; verify bean scoping and SpEL injection against your Spring Batch version.

Suppose partition `p-03` commits 60,000 transactions and then crashes. If transactions and checkpoints behave as designed, committed chunks are recorded while the in-flight chunk rolls back and can be retried. Yet you cannot claim **those exact 60,000 records will never be re-read** in every model: re-reading depends on the reader, buffering, commit boundaries, and external sources. What is mandatory is that **output after recovery is correct**.

Especially when `JobRepository` and target data use separate transaction managers, or when writers call HTTP APIs, brokers, or object storage:

```text
Worker external write succeeds
    ↓
Worker crashes before checkpoint/ACK is durably persisted
    ↓
Rerun receives already-processed item/chunk again
    ↓
Writer must handle replays via idempotency keys or reconciliation/compensation
```

For databases, use unique constraints and UPSERTs keyed on business identity such as `(request_id, transaction_id, output_version)`; if prior results must be amended, establish explicit versioning/tombstone/correction policies. For APIs, send deterministic idempotency keys; for brokers, use deduplication, outbox/inbox patterns, or durable confirmation protocols.

**Never store passwords or tokens** inside `ExecutionContext` or `JobParameters`. Persist only source reference IDs and required checkpoint state; fetch live credentials via a secrets manager on rerun.

## 6. Spring Batch Partitioning and Restart Configuration

Java example configuring a manager step executing workers within the same application:

```java
@Bean
Step reconciliationManagerStep(
        JobRepository jobRepository,
        Step reconciliationWorkerStep,
        Partitioner manifestPartitioner,
        TaskExecutor partitionTaskExecutor) {
    return new StepBuilder("reconciliationManagerStep", jobRepository)
            .partitioner(reconciliationWorkerStep.getName(), manifestPartitioner)
            .step(reconciliationWorkerStep)
            .gridSize(8)
            .taskExecutor(partitionTaskExecutor)
            .build();
}
```

This snippet matches Spring Batch builder APIs accepting `JobRepository` in the constructor; supporting beans, worker step, transaction manager, and `TaskExecutor` must be fully wired in your project. `gridSize(8)` does not force the framework to create eight partitions if `Partitioner` returns a different count. What matters for restarts is that partition names and contexts **remain unchanged**.

For standard Spring Batch restarts after a prior `JobInstance` failed, use `JobOperator` or a supported launcher to create the next execution with the **same identifying parameters**:

```java
// failedExecutionId comes from JobExplorer after checking status,
// source data, live owners, idempotency, and restart policy.
Long restartedExecutionId = jobOperator.restart(failedExecutionId);
```

`JobOperator.restart(...)` is not a "run strictly partition p-03" API. It requests a job execution restart; the framework and metadata determine which steps/partitions must run next. Invoke it only when the old execution is in a restartable state and no duplicate run is active. Handle return values and exceptions according to your Spring Batch version.

Conditions often overlooked:

- **Preserve identifying `JobParameters`**: changing `run.id` creates a different `JobInstance`, forfeiting the skip of already-`COMPLETED` partitions from the old execution.
- **Preserve step and partition names**: changing `workerStepName`, partition keys, or naming formatting breaks metadata matching.
- **Preserve checkpoint semantics**: changing the reader, sort order, paging query, serializer, or `ExecutionContext` keys can resume at the wrong offset.
- **`allowStartIfComplete(true)` is not a "rerun one partition" switch**: depending on step wiring, it can allow completed steps to rerun; use cautiously and test thoroughly.
- **Never edit `BATCH_STEP_EXECUTION.STATUS` directly to force execution**: this invites concurrency bugs and metadata corruption.

If the application version changes between failure and restart, verify compatibility or rerun with a pinned binary/image. Exercise extreme care when changing partitioning strategies or `ExecutionContext` schemas.

## 7. Runbook: Rerunning a Failed Partition

The runbook below covers a partition failing mid-way through a large data-processing job. Each stage specifies actions and exit gates:

| Stage | Actions | Exit criteria to proceed |
| --- | --- | --- |
| **1. Intake** | Open ticket with `requestId`, `jobName`, `JobInstance`, `JobExecution`, partition, failure reason | Single logical run uniquely identified |
| **2. Scope** | Inspect metadata, logs, and partition manifest; check `BatchStatus`, `ExitStatus`, checkpoints, commits/rollbacks | Clear set of completed, failed, and unknown partitions |
| **3. Block overlap** | Pause duplicate auto-retries/dispatches, acquire recovery lock; verify old worker/lease/heartbeat | Zero active owners able to write to the same partition |
| **4. Reconcile** | Compare target data, idempotency keys, counts, and checksums against checkpoints/snapshot | Clear view of applied side effects vs. remaining work |
| **5. Select plan** | Restart same `JobInstance` if restartable, or create a scoped repair job/version if reprocessing | Scope, binary, and rollback plan approved per policy |
| **6. Execute** | Issue a single restart/repair request with concurrency caps, retry budget, and audit record | Execution/attempt ID durably persisted |
| **7. Monitor** | Watch read/write counts, rollbacks, queue lag, owners, heartbeats, throughput, data errors | No overlap, stalled execution, or abnormal error spikes |
| **8. Close** | Reconcile all partitions, verify final outputs, document root cause | Job/repair reaches terminal state; ticket holds proof |

The orchestration workflow can be visualized as:

```mermaid
flowchart TD
    A["Partition rerun requested"] --> B["Locate JobInstance + manifest + metadata"]
    B --> C{"Old worker alive / valid lease?"}
    C -->|Yes or unclear| D["Hold; wait, drain, or fence"]
    D --> B
    C -->|No| E["Reconcile committed data"]
    E --> F{"Restartable error and job not COMPLETED?"}
    F -->|Yes| G["Acquire recovery lock and restart same JobInstance"]
    F -->|No; data fix needed| H["Create scoped/versioned repair JobInstance"]
    G --> I["Monitor + verify invariants"]
    H --> I
    I --> J{"Output and metadata pass?"}
    J -->|Not yet| K["Stop/escalate; do not retry infinitely"]
    J -->|Pass| L["Close ticket, audit, and update runbook"]
```

**The gate at Step 3 is mandatory.** A remote worker can lose connection to the manager while continuing to write to the database. If an operator sees the manager pod died and spins up a new worker, the same partition can execute in two places simultaneously and break invariants.

### Applying the runbook to `p-03`

1. Job uses identifying parameter `requestId=reconcile-2026-11-26`; manifest still records `p-03 = [375001, 500001)`, `snapshot=v17`.
2. `JobExplorer` shows execution #101 `FAILED`, with manager and `p-03` failed; sibling partitions are `COMPLETED`. Kubernetes/broker checks confirm the old `p-03` worker stopped and holds no writable lease.
3. Result table reconciliation confirms committed transactions in `p-03` carry unique keys; uncommitted chunks are absent. Reader/writer are verified restart-safe.
4. Keep compatible binary/schema and invoke restart on execution #101 once. A new `JobExecution` is created, and the framework uses metadata to run only remaining work.
5. Monitor `p-03` and confirm 1,000,000 valid transactions are processed per rules, with zero duplicate business keys and no unintended re-execution of `COMPLETED` partitions.

Do not deduce that `p-03` has "65,000 transactions left" merely by subtracting `readCount`: Spring Batch counters are not the sole source of truth for committed side effects. Rely on checkpoints and target data verification.

## 8. Fencing and Preventing Duplicate Execution in Distributed Systems

In local partitioning, worker steps run across threads. In remote partitioning, the manager dispatches executions to remote processes and may lose connectivity while workers continue writing. **Lease timeouts alone are insufficient** to guarantee an old owner stops immediately, especially during network partitions.

A safer mechanism uses a **monotonically increasing fencing token** per partition:

```text
Attempt A holds fence=41 and is writing data
    ↓
Manager misses heartbeats from A; lease expires
    ↓
Reconciler verifies/blocks owner A and issues fence=42 to Attempt B
    ↓
Writer/target accepts writes only with token 42
    ↓
Attempt A returns with token 41: rejected, cannot write new data
```

Example transactional token check against a database **supporting synchronous constraints**:

```sql
-- Illustrates part of a claim/fencing protocol, not built-in SQL
-- from Spring Batch's BATCH_* schema.
UPDATE partition_claim
SET heartbeat_at = CURRENT_TIMESTAMP
WHERE request_id = :request_id
  AND partition_key = :partition_key
  AND owner_id = :worker_id
  AND fence_token = :fence_token;

-- Writes are permitted only when exactly 1 row is updated and
-- target state/transaction guards hold through commit.
```

Checking a heartbeat independently before writing **does not provide true fencing**: the token can change right after the check. When targeting the same DB, bind the guard to the write lock/transaction; for external targets, the target must support version/fence/idempotency tokens or an equivalent blocker against stale owners.

Mandatory rules:

- Each partition has at most one valid writable owner at any moment; claims must be durable with CAS/unique constraints and renewal rules.
- Each attempt carries `attemptId` and token, logged per request/partition without secrets.
- The reconciler **never** grants new execution rights while old `STARTED` metadata remains unresolved or an owner remains unfenced.
- On manager restart, late replies from attempt A must not overwrite newer state from attempt B.
- With brokers, expect at-least-once delivery; workers must process idempotently and ACK only after durable commit/handoff.

Where strict fencing cannot be built yet, take the conservative path: **stop dispatching new tasks, verify old workers have truly terminated, and only then rerun**. Waiting safely for recovery beats corrupting data that is painful to reconcile.

## 9. When Is a Repair Job Needed for a Completed Partition?

A `COMPLETED` partition does not guarantee business data is correct: the writer may have used an outdated fee formula, faulty mapping, or stale source. However, fixing completed output is fundamentally different from restarting a failed execution.

Suppose `p-03` is `COMPLETED`, and later an incorrect fee formula is discovered for 2,000 transactions inside that partition. Design a **repair request** separate from the original job:

```yaml
# Illustrative business request payload; not default Spring Batch config.
repairId: repair-fee-20261126-01
originalRequestId: reconcile-2026-11-26
targetPartitions:
  - p-03
sourceSnapshot: v17
repairReason: fee-calculation-v2
outputVersion: 2
mode: upsert-with-audit
```

The repair job is a new `JobInstance` identified by `repairId`, reading the **same data range/snapshot** and restricting edits to approved records. The writer applies a versioned update or business compensation policy. A diff preview step and verification sign-off can be added. This preserves the `COMPLETED` history of the original job intact instead of falsifying historical metadata.

For irreversible external side effects (emails, bank transfers, third-party APIs), a repair job must never blindly re-fire side effects; apply a **compensation** strategy or deduplicate using business keys and confirmation protocols.

Do not use `allowStartIfComplete(true)` as a blanket shortcut to force `p-03` to rerun. Depending on step structure, it can re-execute completed components out of scope without solving target filtering, idempotency, or auditing.

## 10. Retry, Restart, Skip, and Error Policies

Do not lump every error under "rerun partition":

| Error type | Examples | Appropriate response |
| --- | --- | --- |
| Transient | DB connection timeout, brief broker failover | Bounded retry with backoff/jitter and accurate exception classification |
| Resource exhaustion | Connection pool drained, worker overload | Lower concurrency, chunk size, or apply backpressure; then controlled restart |
| Invalid input data | Missing transaction code, malformed fields | Skip/quarantine per policy, fix source data, or run dedicated repair |
| Snapshot/context mismatch | Partition range shifted, reader sort changed | Block restart; restore correct manifest/version |
| Process crash | OOM, node evicted, `SIGKILL` | Fencing and stale-execution recovery; never assume `STARTED` is terminal |
| Business logic bug | Wrong calculation yet step `COMPLETED` | Versioned repair job with reconciliation |
| Uncertain side-effect state | Timeout after sending payment API call | Verify idempotency/outcome; never blindly re-invoke |

Chunk/item retries can raise `rollbackCount` or re-invoke writers; idempotency must hold **even before a restart happens**. Cap attempts per partition and error class so one perpetually failing partition cannot starve the entire cluster. Once retry budgets exhaust, transition to `FAILED` and raise an alert/ticket instead of retrying forever.

## 11. Resource Governance During Reruns

A rerun may look small yet trigger load spikes while new jobs are running. For example, eight normal partitions using up to 10 connections per worker suddenly face an operator launching four additional repair partitions concurrently, sharply inflating connection demand. If multiple jobs share a database, enforce system-wide concurrency limits.

Factors to measure:

- **DB connection budget**: sum of pools across manager, old/new workers, repair workers, admin tools, and other traffic, with headroom for failover.
- **Thread safety**: verify shared `ItemReader`/`ItemWriter` thread safety and that `@StepScope` truly isolates partition contexts.
- **Chunk size**: oversized chunks lengthen transactions and rollback windows; tiny chunks inflate metadata and commit overhead.
- **Data skew**: partitions packed with expensive records lag behind siblings; track `records/s`, p95/p99 transaction latency, errors, and per-partition backlog.
- **External rate limits**: APIs, object storage, and brokers can saturate when normal jobs and reruns overlap.
- **Schedule conflicts**: if a rerun overlaps end-of-day close or target table locks, enforce priorities/quotas or dedicated windows.

Choose concurrency from real CPU, I/O, DB pool, throughput, and SLA metrics. Never impulsively increase `gridSize` on the **same logical run** if it alters partition mapping. To raise parallelism for future runs, generate a new manifest under updated policies and test its restart behavior.

## 12. Observability and Auditing Sufficient to Prove Correctness

A minimum audit record for a rerun should include:

```json
{
  "requestId": "reconcile-2026-11-26",
  "jobInstanceId": 240,
  "previousJobExecutionId": 101,
  "partitionKey": "p-03",
  "reason": "worker-lost-connection",
  "action": "restart",
  "sourceSnapshot": "v17",
  "manifestHash": "sha256:example-only",
  "attemptId": "rerun-0002",
  "operatorOrController": "batch-reconciler",
  "approvedAt": "2026-11-26T03:45:00Z",
  "result": "PENDING"
}
```

IDs above are illustrative and do not imply values from a live system. In practice, read official Spring Batch state via `JobExplorer`/dashboards alongside manifests, schedulers, brokers, and business result tables. Audit logs must not contain passwords, access tokens, or unnecessary personal data.

Metrics to track:

| Group | Signals | Purpose |
| --- | --- | --- |
| Execution | Job/step counts by `BatchStatus`, time spent in `STARTED`/`STOPPING` | Spot stale executions or stalled stops |
| Partition | `COMPLETED`, `FAILED`, and in-flight counts; attempt count | Track progress and prevent automated rerun loops |
| Throughput | `readCount`, `writeCount`, commits/rollbacks, record rate | Tell advancing reruns apart from stuck ones |
| Ownership | Heartbeats, lease age, fencing conflicts | Detect duplicate workers and returning stale owners |
| Data correctness | Unique-key conflicts, checksums, output counts, source coverage | Verify final outcomes, not just job status |
| Infrastructure | DB connections, thread pools, CPU, memory, queue lag | Throttle recovery concurrency safely |

Avoid unbounded metric labels containing `partitionKey`/`requestId` across every value; use structured logs and traces for ID-level lookups while keeping dashboard metrics bounded in cardinality.

**Read-only** query template to inspect an execution (schema may vary by Spring Batch version and DB setup):

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :job_execution_id
ORDER BY STEP_EXECUTION_ID;
```

This metadata answers "what did Spring Batch record?"; business results and external systems still require separate reconciliation. Never use `UPDATE` statements on `BATCH_*` tables as a routine rerun procedure.

## 13. Fault-Injection Testing Before Production Operations

Reruns should be validated in staging using synthetic datasets with deterministic expected aggregates. Test cases:

| Scenario | Test action | Pass criterion |
| --- | --- | --- |
| Worker dies before commit | Kill pod mid-chunk in `p-03` | Chunk rolls back, restart finishes, zero missing/duplicate business records |
| Worker dies after commit, before reply | Drop ACK/reply then kill worker | Replay deduplicates cleanly; final result stays accurate |
| 7 partitions `COMPLETED`, 1 `FAILED` | Restart same `JobInstance` | `COMPLETED` partitions are not unintentionally re-executed |
| Worker loses heartbeat yet can still write DB | Network-partition manager from worker | Fencing/ownership blocks old and new workers from concurrent writes |
| Manager crashes during dispatch | Kill manager after worker took task | Zero uncontrolled duplicate dispatch; metadata/replies reconcile |
| Source data grows after first run | Insert rows then restart | Partition manifest/snapshot stays immutable; new rows do not leak into rerun |
| Corrupt reader checkpoint | Change sort order or reset state in staging | Test catches gaps/duplicates and blocks release |
| Rerun resource overload | Run repair alongside new job | Stays within connection/CPU/rate-limit budgets |
| Duplicate rerun requests | Two operators/controllers trigger restart together | At most one valid recovery claim; zero overlapping executions |
| Repair `COMPLETED` partition | Launch repair job targeting `p-03` only | Only in-scope records update, with proper audit/versioning |

**Invariants to verify automatically**:

1. Every valid ID in the snapshot belongs to exactly one partition; zero gaps or overlaps.
2. Never two attempts holding write authority for the same `requestId + partitionKey` concurrently.
3. Every output record has a unique business key; post-rerun output totals match business expectations.
4. Zero "orphaned" rerun requests lacking a `JobExecution`/repair run or terminal/alert state.
5. Jobs/repairs close as `COMPLETED` only after both metadata **and** target data pass verification.

## 14. Common Operational Mistakes

| Anti-pattern | Potential consequence | Better alternative |
| --- | --- | --- |
| Generating new partition names on restart | Framework fails to match prior partition metadata | Immutable names and manifest per logical run |
| Launching with a new `run.id` on every worker failure | Changes `JobInstance`, potentially reprocessing everything | Restart with the same identifying parameters for restartable failures |
| Assuming `STARTED` proves the pod is alive or vice versa | Misses stale executions or causes concurrent overlap | Cross-check metadata, pods, heartbeats, leases, and fencing |
| Relying on `writeCount` to claim external writes committed | Missing or duplicate writes on reply/checkpoint failure | Idempotency + target data reconciliation |
| Clicking retry solely at the broker level | Message delivery does not reflect DB commit state | Timely ACKs, deduplication, and `StepExecution` tracking |
| Enabling `allowStartIfComplete` to fix one partition | May rerun out-of-scope completed partitions | Scoped, separately audited repair job |
| Recomputing partition ranges from current live row count | Gaps/overlaps or drifting input snapshot | Manifest/snapshot locked from the start |
| Changing binary/reader between executions untested | Incompatible checkpoints or serializers | Pin versions or test state migrations |
| Manually updating `BATCH_STEP_EXECUTION.STATUS` | Inconsistent metadata and risk of split-brain owners | Verified recovery via supported APIs/procedures with auditing |
| Infinite retries on data-corrupt partitions | Burns resources and masks root cause | Retry budgets, quarantine, and explicit repair |

## 15. Checklist Before Approving a Rerun

- [ ] Exactly identified `JobInstance`, identifying `JobParameters`, `JobExecution`, and target partition.
- [ ] Classified as **restart failed partition** vs. **reprocess/repair completed partition**.
- [ ] Inspected `BatchStatus`, `ExitStatus`, checkpoints, and failure cause; did not confuse `STARTED` metadata with a live worker.
- [ ] Partition manifest, partition names, data bounds, and source snapshot remain intact.
- [ ] Verified zero old owners retain write access; recovery claim/lease/fencing or confirmed worker termination is in place.
- [ ] Reader/writer are restart-safe, transaction boundaries are clear, and external side effects have idempotency/compensation.
- [ ] Retry budget, backoff, concurrency caps, and resource controls are active alongside other running jobs.
- [ ] No direct edits to Spring Batch metadata to force state; recovery uses supported paths and is audited.
- [ ] If fixing a `COMPLETED` partition, a separate versioned/scoped repair request is used without altering original job history.
- [ ] Tested pre/post-commit crashes, lost ACKs, manager crashes, source drift, and repeated restarts.
- [ ] Dashboards and runbooks can verify metadata, output counts, unique keys, checksums, and every final partition.
- [ ] Escalation/halt triggers exist for overlaps, data mismatches, or indeterminate states.

## 16. Conclusion

A **controlled partition rerun** is far more than restarting a worker. You must preserve logical run identity, rely on an immutable partition manifest, leverage `JobRepository` and `ExecutionContext` to restart only failed work, prevent split-brain concurrent writers, and prove correctness against business data. Partitions that are already `COMPLETED` yet need correction must be handled as an **intentional repair run** with separate scope, versioning, and auditing.

When designed properly, a single failing partition never forces an entire high-volume workload to rerun from scratch. At the same time, that recoverability must be proven under crashes, retries, duplicate side effects, and disconnects in multi-threaded or distributed environments—not merely assumed from a `COMPLETED` badge on a dashboard.
