# Restarting Remote Workers in Spring Batch: Recovering Safely When Distributed Processes Fail

In a distributed batch job, **a worker can die at any moment**: before receiving a request, mid-transaction, after committing data without sending a reply, or after finishing a step before the manager updates the result. When bringing a worker back up, the system may resume processing, redeliver messages, or require restarting a `JobExecution`. These actions **are not synonymous**.

This lesson belongs to the **Restartability** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module: scaling Spring Batch with parallel steps, partitioning, and distributed models while maintaining thread safety, retry/restart, data correctness, and resource-aware operations. The focus is on **restarting remote workers**, distinguishing **remote partitioning** from **remote chunking**, combining `JobRepository` with middleware, handling delayed or duplicate requests/replies, and building a verifiable recovery runbook. The Java examples target **Spring Batch 5.x**; they illustrate key configuration pieces rather than a complete production deployment application.

## 1. Two Meanings of the Word "Restart"

When an operator says "restart the worker," clarify which operation they intend to perform:

| Operation | What Is Restarted? | Impact on Spring Batch |
| --- | --- | --- |
| **Restart process/container** | JVM, pod, consumer service | The worker re-subscribes to receive messages; **does not automatically create a new `JobExecution`** |
| **Broker redelivery** | The same request/message is redelivered | Can cause reprocessing; does not necessarily mean "restart step" |
| **Spring Batch job restart** | Creates a new `JobExecution` for the **same `JobInstance`** | The framework uses metadata to decide which steps/partitions need to rerun |
| **Application retry** | Retries a processor, writer, API call, or message handling | Happens within an execution; does not replace a job restart |
| **Rerun new job** | New `JobInstance` with different identifying parameters | Usually processes from scratch for the new run's dataset unless the app defines custom resume logic |

**First rule:** restarting a container does not mean a `StepExecution` in `STARTED` status automatically transitions to `FAILED` or restarts safely on its own. If a process dies mid-flight, metadata may still remain in a running state. You must know whether the old worker has truly stopped and who is responsible for coordinating state.

## 2. Architecture Directly Determines How Restarts Work

Spring Batch has at least two distributed processing patterns involving remote workers, with different **units of work distribution**.

| Characteristic | Remote Partitioning | Remote Chunking |
| --- | --- | --- |
| Manager dispatches | **`StepExecutionRequest`** for a partition | **`ChunkRequest`** for a chunk |
| Does worker read source data? | Yes, via the worker step's `ItemReader` | Typically **no**; the manager reads and sends items |
| Primary progress metadata | `StepExecution`/`ExecutionContext` of **each partition** | `StepExecution`/reader checkpoint of the **manager step** |
| Worker output | `StepExecution` or repository updates for manager to poll | `ChunkResponse` with chunk result info |
| After worker crash | Recover partition, decide whether to rerun incomplete `StepExecution` | Broker may redeliver chunk; manager may still wait for reply or require job/step restart |
| Common hazards | Duplicate partition runs, stuck `STARTED` status, changing ranges on restart | Chunk committed but reply lost; stale or duplicate requests/replies |

**Do not use a remote partitioning recovery procedure assuming every remote chunking worker has its own `StepExecution` in `JobRepository`.** In a typical remote chunking setup, workers handle `ChunkRequest` via a message listener, while the manager owns the reading step.

```mermaid
flowchart TD
    F["Worker unresponsive"] --> Q{"Distributed model?"}
    Q -- "Remote partitioning" --> P["Inspect each partition's StepExecution in JobRepository"]
    P --> PR["Confirm old worker stopped, check checkpoint, reassign via proper restart"]
    Q -- "Remote chunking" --> C["Inspect pending ChunkRequest/ChunkResponse"]
    C --> CR["Inspect broker ACK, reply, and side effects; decide redelivery vs. manager step restart"]
    PR --> V["Reconcile data and job status"]
    CR --> V
```

## 3. JobInstance, JobExecution, and StepExecution: Three Levels to Distinguish

In Spring Batch:

- **`JobInstance`** represents a single logical run, identified by job name and **identifying `JobParameters`**.
- **`JobExecution`** represents a single attempt to execute a `JobInstance`. A framework-managed restart creates a **new JobExecution for the same JobInstance**.
- **`StepExecution`** holds the status and counters for one step execution; in partitioning, there are `StepExecution` instances for each partition.

Example:

```text
JobInstance: billingJob(date=2026-11-26, runKey=region-vn)
  JobExecution #501 -> FAILED
    managerStep                       FAILED
      invoiceWorker:partition00       COMPLETED
      invoiceWorker:partition01       FAILED
      invoiceWorker:partition02       COMPLETED

  JobExecution #502 -> COMPLETED (restart same JobInstance)
    managerStep                       COMPLETED
      partition01 is reprocessed per metadata
      already completed partition00/02 typically do not rerun
```

This is an **illustrative model**, not a literal dump of a tree returned ready-made by `JobRepository`. Actual run counts and step execution names depend on configuration and restart state.

### 3.1. Critical Metadata

Standard tables typically include `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_JOB_EXECUTION_PARAMS`, `BATCH_STEP_EXECUTION`, and `BATCH_STEP_EXECUTION_CONTEXT`. They tell you:

- Which instance/execution a job/step belongs to.
- `BatchStatus` and `ExitStatus` of each execution.
- Read/write/skip/commit/rollback counters.
- `ExecutionContext` used for checkpoints and partition slicing data.
- Start/end times, failures, and restart-related information.

**JobRepository is not a message broker queue.** It does not keep a complete copy of every request/reply for replay, nor does it prove that external side effects were rolled back.

## 4. Remote Partitioning: Worker Crashes Mid-StepExecution

Consider a manager splitting one million invoices into 10 partitions by primary key range. Worker A receives the `StepExecutionRequest` for `invoiceWorker:partition04` with context:

```text
stepName             = invoiceWorker
stepExecutionId      = 8404
jobExecutionId       = 8300
stepExecutionContext:
  minId              = 400000
  maxIdExclusive     = 500000
  snapshotId         = billing-2026-11-26
```

The worker reads chunks of 200 items; after 20 committed chunks, the JVM is killed. Typically:

1. Transactions **already committed** in the DB remain persisted.
2. Any open transaction at crash time is normally rolled back by the DB, but effects on systems outside the DB are not guaranteed to roll back.
3. `StepExecution` may remain in `STARTED`, `FAILED`, or another intermediate status depending on when metadata was persisted.
4. If the broker has not received an ACK, it may redeliver the same `StepExecutionRequest`.
5. Rerunning the partition **must go through the proper execution/restart policy**, not simply treating the message as an "unconditional rerun" command.

```mermaid
sequenceDiagram
    participant M as Partition Manager
    participant JR as JobRepository
    participant Q as Broker
    participant W as Worker A
    participant DB as Business DB
    M->>JR: Save StepExecution + ExecutionContext
    M->>Q: StepExecutionRequest(stepId=8404)
    Q->>W: Deliver request
    W->>JR: Load partition metadata
    W->>DB: Commit chunks 1..20
    W->>JR: Save committed checkpoint
    Note over W: Worker crash
    Q-->>Q: Request may wait/redeliver
    Note over M,JR: Operator verifies worker death and execution status
    M->>JR: Restart JobInstance via Spring Batch mechanism when valid
    JR-->>M: Incomplete partitions needing recovery
```

**Why not just "force status = FAILED" in the DB?** Manually editing `BATCH_STEP_EXECUTION` rows can fabricate bogus state, bypass checkpoint info, allow two processes to run concurrently, or break restart logic. Use administrative tools/`JobOperator` and a controlled runbook; treat manual metadata edits strictly as an emergency procedure reviewed separately by experts.

## 5. Remote Chunking: A Crash Does Not Create a New Partition StepExecution

In remote chunking:

1. The manager reader reads items.
2. The manager builds a `ChunkRequest` carrying `jobId`, `sequence`, and `StepContribution`.
3. The worker receives the request, runs processor/writer, and returns a `ChunkResponse`.
4. The manager matches the reply, tallies the chunk's contribution, and completes the step.

When a worker crashes, the manager may still be waiting for that chunk's reply while other workers continue running.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant DB as Business DB
    M->>Q: ChunkRequest(jobId=91, sequence=17)
    Q->>W: Deliver chunk 17
    W->>DB: Write business data
    DB-->>W: Commit OK
    Note over W: Crash before reply/ACK
    Q-->>Q: Redelivery may occur
    Q->>W: Redeliver chunk 17 to worker after restart
    W->>DB: Writer must handle duplicates safely
    W->>Q: ChunkResponse(jobId=91, sequence=17)
    Q-->>M: Reply may arrive late or duplicated
```

Unlike partitioning, **restarting a worker process** here usually only lets the consumer resume receiving messages. If the manager step was already marked `FAILED` or `STOPPED` due to timeout or middleware error, you still need to **restart the JobInstance on the manager side** when eligible. Broker redelivery does not automatically create a new `JobExecution`.

**Key takeaway:** even when a reply matches `jobId/sequence`, that **does not guarantee** business data was written only once. The worker must deduplicate at the side-effect layer, especially if it committed and crashed before ACKing.

## 6. Failure Points and Consequences Matrix

You cannot design restarts around a generic "worker died" scenario. Ask: **between which two milestones did the worker die?**

| Failure Point | Risk | What to Check During Recovery |
| --- | --- | --- |
| Before worker receives request | Request still in queue or failed to publish | Publisher confirm, queue depth, destination, broker retry |
| After receive, before starting DB write | Message may be unacked/redelivered | Broker ACK/NACK, `StepExecution` lookup |
| Inside an open transaction | DB may roll back that transaction; external output may already be sent | Checkpoint, transaction boundary, external idempotency |
| After DB commit, before metadata checkpoint | Batch status may not reflect side effects yet | Dedupe business key, reconcile source/target |
| After metadata checkpoint, before reply | Manager may wait even though worker succeeded | Repository status, reply path, timeout settings |
| After publishing reply, before broker ACK of request | Request may redeliver even though reply exists | Duplicate requests/replies, correlation, idempotency |
| Worker `COMPLETED` but manager died | Reply may reach a new or old manager | Distinguish execution attempts, restart mechanism, cleanup |
| Temporary broker outage | Manager or worker cannot send/receive messages | Queue durability, retry/backoff, DLQ, reconnect |

**Do not infer from `status=STARTED` that a worker is still running**, nor from an "empty queue" that every chunk/partition was accepted by the manager. Cross-check multiple sources: processes, broker, `JobRepository`, and business data.

## 7. Checkpoints Determine Where Workers Resume Reading

In a chunk-oriented step, Spring Batch can store reader/writer state in `ExecutionContext` via `ItemStream.open/update/close`. With remote partitioning, each partition has its own checkpoint. To restart correctly:

- The reader must declare a stable name and implement `ItemStream`-compatible state management.
- `ExecutionContext` holds input/snapshot identifiers, partition boundaries, and required checkpoints.
- Partition boundaries must be **non-overlapping** and stay stable across retries/restarts.
- Read queries must enforce deterministic ordering, especially with paging readers.
- Source data must use a snapshot/cutoff strategy or guarantee immutability so offsets/pages do not shift.
- Writers and processors may be invoked again for uncheckpointed work; all side effects must be idempotent.

### 7.1. `@StepScope` Reader with Independent ID Ranges

Spring Batch 5.x example using a paging reader over a half-open ID range `[minId, maxIdExclusive)`:

```java
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceReaderConfiguration {

    @Bean
    @StepScope
    JdbcPagingItemReader<Invoice> invoiceReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxIdExclusive) {
        if (minId == null || maxIdExclusive == null
                || minId >= maxIdExclusive) {
            throw new IllegalArgumentException("Invalid partition ID range");
        }

        return new JdbcPagingItemReaderBuilder<Invoice>()
                .name("invoiceReader")
                .dataSource(dataSource)
                .selectClause("SELECT id, amount")
                .fromClause("FROM invoices")
                .whereClause("WHERE id >= :minId AND id < :maxId")
                .parameterValues(Map.of(
                        "minId", minId,
                        "maxId", maxIdExclusive))
                .sortKeys(Map.of("id", Order.ASCENDING))
                .rowMapper((rs, rowNum) -> new Invoice(
                        rs.getLong("id"),
                        rs.getBigDecimal("amount")))
                .pageSize(200)
                .saveState(true)
                .build();
    }
}
```

`Invoice` is an assumed business DTO, e.g., `record Invoice(long id, BigDecimal amount) {}` in a separate Java file. The snippet omits datasource, processor, writer, job, and middleware declarations, so it is **not a complete application**.

**Role of `@StepScope`:** the reader is instantiated per **`StepExecution`** and reads the exact `stepExecutionContext`. It does **not** create separate instances per thread inside a multi-threaded step. Never share the same non-thread-safe stateful cursor/paging reader across parallel threads within the **same `StepExecution`**.

### 7.2. When Is `saveState(false)` Dangerous?

Setting `saveState(false)` stops the reader from storing its position in context, which may fit certain special cases where input is reprocessed as a whole idempotently. However, for restarting checkpointed chunk-oriented steps, it can cause the reader to start from the beginning or fail to restore the expected position.

Never toggle `saveState` just to silence an "ExecutionContext is not thread-safe" error. Distinguish between a **multi-threaded step** and **one StepExecution per partition**, and design checkpoints/transactions around the actual model.

## 8. Partition Keys and Identifying Parameters Must Be Stable

When restarting **the same `JobInstance`**, identifying `JobParameters` must match. Adding an identifying parameter like a fresh timestamp on every run causes Spring Batch to create a **different JobInstance** instead of restarting the failed instance.

With partitioning, the `Partitioner` should produce stable keys:

```text
partition00 -> [0, 100000)
partition01 -> [100000, 200000)
partition02 -> [200000, 300000)
...
```

If the first run had `partition00..partition09`, but on restart it changes to `partition_0..partition_19` with new boundaries, old metadata no longer matches as expected. This risks reprocessing already-finished ranges or skipping unfinished ranges.

**Good operational strategy:**

1. Lock in the snapshot/cutoff and partitioning rules per `JobInstance`.
2. Persist partition boundaries or splitting criteria durably enough to reproduce on restart.
3. Keep worker step names and context keys consistent across versions.
4. If you need to overhaul the partitioning strategy, treat it as a migration or a newly reconciled job run rather than a default "equivalent restart."
5. Check `allowStartIfComplete(true)`: when enabled, a `COMPLETED` step can rerun; use only with clear justification and idempotent side effects.

## 9. Idempotent Writers: The Most Important Protection Against Redelivery

You cannot guarantee "exactly once" merely by enabling durable queues, ACKs, or `JobRepository`. In a distributed system, **at-least-once delivery** and multiple failure windows exist between database transactions and the broker.

Cumulative writer example:

```sql
UPDATE account_summary
   SET total_amount = total_amount + :invoiceAmount
 WHERE account_id = :accountId;
```

If the same invoice is processed again, the total amount increases twice. Instead, design updates around **business keys and deterministic computed results**, or use a deduplication table.

### 9.1. Idempotent Upsert by Business Key Example

PostgreSQL illustration:

```sql
INSERT INTO invoice_normalized(invoice_id, normalized_amount, snapshot_id)
VALUES (:invoiceId, :amount, :snapshotId)
ON CONFLICT (invoice_id)
DO UPDATE
  SET normalized_amount = EXCLUDED.normalized_amount,
      snapshot_id = EXCLUDED.snapshot_id;
```

This requires a unique constraint on `invoice_id`. When the same invoice is sent again with the **same input and same calculation rules**, the final result does not multiply into two rows. However, if an invoice can exist across multiple snapshots that must be stored separately, the unique key may need to be `(snapshot_id, invoice_id)`. Choose keys based on **business semantics**, not example convenience.

### 9.2. Deduplication Inside a Business Transaction

If an operation cannot be turned into a deterministic upsert (e.g., "add to balance"), store the idempotency key and perform the business update in the **same DB transaction**:

```text
BEGIN TRANSACTION
    INSERT processed_operation(operation_key)
    VALUES (:operationKey)
    -- If unique conflict: already processed, perform no further side effect.

    UPDATE account_summary
       SET total_amount = total_amount + :amount
     WHERE account_id = :accountId
COMMIT
```

This is **pseudocode**: the application must handle unique conflicts according to the DB's transaction semantics, not simply swallow the error and continue a transaction already marked for rollback. For external payments/emails/events, you need an idempotency key at the target system, an outbox, or an equivalent mechanism; an internal DB transaction cannot roll back an API call already completed externally.

**Deduplicating by broker `messageId` is usually insufficient:** a business chunk/partition may be republished with a new message ID after restart. Deduplication keys must be stable per operation/item/run scope.

## 10. Tuning Broker ACK, Retry, and Dead-Letter Policies

In remote processing, the three milestones below are not synonymous:

- **Broker received message**: publisher confirm succeeded per broker protocol.
- **Worker finished business write**: business transaction committed.
- **Manager recorded result**: `StepExecution` completed in repository or `ChunkResponse` accepted.

If a worker ACKs a request **before** committing and then crashes, the broker may not redeliver even though business work is incomplete. If the worker ACKs **after** committing but crashes before ACKing, the broker may redeliver even though business work is done. Therefore, design for both cases.

| Middleware Setting | What Must Be Decided |
| --- | --- |
| Durable queue/message | Messages survive broker restarts at the broker's guarantee level |
| Publisher confirm / return | Manager knows whether publish was confirmed by broker or unroutable |
| Consumer ACK/NACK | When a request is considered consumed vs. redelivered |
| Prefetch | How many in-flight requests each consumer holds; for long partitions, avoid hoarding many requests |
| Retry/backoff | Bound transient errors without triggering retry storms |
| DLQ/quarantine | Store poison messages when errors cannot self-recover |
| Message TTL | Limit stale backlog without accidentally deleting unprocessed requests |
| Reply routing/correlation | Route replies back to the right manager and waiting execution |

**For long-running partitions:** a consumer may hold an unACKed request for minutes or hours. Check whether broker/listener/container delivery acknowledgment timeouts match partition duration; never blindly apply settings tuned for short messages to long partitions.

## 11. Late or Duplicate Replies After Worker Restart

Even after a worker finishes a step, the reply can still hit issues: slow broker, serializer errors, manager crash, or multiple managers listening on the same reply queue.

### 11.1. Distinguishing Requests and Replies

| Remote Partitioning | Remote Chunking |
| --- | --- |
| Request: `StepExecutionRequest` | Request: `ChunkRequest` |
| Reply: `StepExecution` status or manager repository polling | Reply: `ChunkResponse` |
| Correlation based on `JobExecution` / `StepExecution` and routing | Correlation based on `jobId`/`sequence` and framework protocol |

A reply may arrive **after the manager has already failed or restarted**. Never accept a reply solely because a sequence matches, nor treat an out-of-order reply as an error if all other metadata is valid.

### 11.2. A Shared Reply Queue Can Misroute Between Managers

If Manager A and Manager B are **two consumers** on the same reply queue, the broker may deliver A's reply to B. B sees an unrecognized ID and **ACKs/discards it**, causing A to lose the reply. This is a routing bug, not merely a string-correlation issue.

Common approaches: per-manager-instance or per-job-execution reply queues; a gateway/router tracking pending state with safe ACKs; or repository polling for remote partitioning when appropriate. You must resolve **ownership and stale messages** when a manager restarts.

### 11.3. Never Double-Count Results

If a reply is redelivered or a worker republishes, managers/audits must not increment completion counters twice. When maintaining custom audits, correlate by **pending request key** and permit only a single state transition (`PENDING → ACKNOWLEDGED`). Standard framework counters must be verified via integration tests; do not inject an application counter competing with manager logic.

## 12. Restarting Remote Partitioning via Spring Batch Mechanisms

A controlled operational procedure:

1. **Verify the real failure:** confirm the worker process died or is hung; check whether the broker redelivered or the manager timed out.
2. **Isolate contention:** ensure old and new workers cannot process the same partition concurrently. Check leader/owner, listeners, and container lifecycle.
3. **Inspect metadata:** which `JobExecution`/`StepExecution` records are `COMPLETED`, `FAILED`, `STOPPED`, `STARTED`, or `UNKNOWN`; never "pretty up statuses."
4. **Inspect DB/side effects:** check committed chunks and unreconciled outputs.
5. **Fix the root cause:** DB connections, missing queues, missing `Step` bean, serializers, schemas, permissions, memory, CPU.
6. **Only when the execution is in a restartable state**, use `JobOperator.restart(...)` or relaunch the same `JobInstance` per the application's capabilities/configuration.
7. **Keep partition keys/context/reader names** stable and verify that only partitions needing rerun are processed.
8. **Reconcile data**, rather than just checking that the job turned `COMPLETED`.

### 12.1. Example Calling `JobOperator.restart`

Example of an operator action **after verifying the job is no longer running and is eligible for restart**:

```java
import org.springframework.batch.core.launch.JobOperator;

public final class BatchRecoveryService {
    private final JobOperator jobOperator;

    public BatchRecoveryService(JobOperator jobOperator) {
        this.jobOperator = jobOperator;
    }

    public Long restartFailedExecution(long failedExecutionId)
            throws Exception {
        // Caller must verify status, ownership, and operational policy.
        return jobOperator.restart(failedExecutionId);
    }
}
```

`JobOperator.restart(long executionId)` returns the new execution ID and may throw an exception if the execution is not restartable (e.g., still running, already completed, or job is non-restartable). **Do not treat restart as an infinite retry button**, and do not call it directly from each worker upon receiving a failed message. Authority to restart the whole job belongs to the coordinator/operator.

If a job finishes with `COMPLETED`, "restarting the same instance" is normally disallowed. To rerun new data, use identifying parameters creating an appropriate `JobInstance`; never corrupt old status just to force Spring Batch to rerun.

## 13. Restarting Remote Chunking While the Manager Is Still Alive

Some worker restart scenarios **do not require restarting the whole job**:

- The request remains in a durable queue and a new worker registered as a consumer.
- The unACKed request is redelivered by the broker.
- The worker processes it safely again and sends the matching `ChunkResponse`.
- The manager is still alive and waiting for replies, within timeout limits.

In this case, restarting the consumer process may suffice **if** broker retry and idempotency are properly designed. Still, the operator must check:

1. Which requests are pending by `jobId/sequence`.
2. Whether messages hit the DLQ or expired via timeout/TTL.
3. Whether the old worker already committed side effects.
4. Whether replies are stuck in the manager's inbound adapter/`PollableChannel`.
5. Whether the manager step is already `FAILED`/`STOPPED` or still running.

If the manager has already transitioned to failed, **redelivering an old chunk will not automatically complete the old JobExecution**. Choose a manager job restart procedure matching checkpoints and stale-reply handling rules.

**Known limitation:** a standard `QueueChannel` holds messages in memory. If a reply was ACKed from the broker by the inbound adapter before the manager read it and the manager JVM crashes, the reply can vanish from the channel. Using durable request/reply queues is good, but you must verify the **ACK boundary into the channel** rather than assuming broker durability covers every message-loss window.

## 14. Monitoring "Running" and "Orphaned" Executions in Production

`BatchStatus.STARTED` is a metadata status, **not a reliable process heartbeat**. When a container dies ungracefully, `END_TIME` may remain null and status `STARTED`. Never automatically treat an execution as "orphaned" just because it has run for a long time: a genuinely heavy partition may still be processing.

Combine multiple signals:

- Job/step metadata (`START_TIME`, `END_TIME`, `STATUS`, `EXIT_CODE`, counters).
- Worker process liveness/readiness, instance/pod ID, container restart count.
- Broker ready/unacked counts, consumer count, redeliveries, DLQ, message age.
- Logs/traces tagged with `StepExecutionId` or `ChunkRequest.sequence`.
- DB lock/transaction activity and actual commit rate.
- An **application heartbeat** if needed, designed independently of batch checkpoints.

### Querying Spring Batch Metadata

```sql
SELECT JOB_EXECUTION_ID,
       STATUS,
       EXIT_CODE,
       START_TIME,
       END_TIME
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;
```

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

If remote partitioning has many partitions, match the `STEP_NAME` list (e.g., `invoiceWorker:partition07`) against data ranges in `ExecutionContext`. With remote chunking, manager step metadata **does not automatically list every worker** as a separate `StepExecution`; use queue metrics and chunk correlation logs.

Never use `WRITE_COUNT` as a substitute for **non-duplicate business side-effect counts**. Readers/writers can rerun, external APIs may have executed prior to rollback, and retries can issue extra calls without raising the final count.

## 15. Status-Based Incident Recovery Runbook

| Observed Status | Risk | Priority Decision |
| --- | --- | --- |
| Worker died, manager still `STARTED`, queue still has requests | Unconsumed or delivered but unACKed | Start worker consumer, observe redelivery and pending replies |
| Worker died, partition `STARTED` for a long time, no running process | Execution may be orphaned | Confirm all old workers stopped; handle via job stop/recovery procedure |
| Worker partition `FAILED`, manager job `FAILED` | Failed partition needs restart | Fix root cause; restart same JobInstance, inspect checkpoint |
| Worker `COMPLETED`, manager still waiting for reply | Reply lost/delayed/misrouted | Check reply queue/headers or repository polling before restarting |
| Worker committed to DB but request redelivered | Duplicate side effects | Prevent uncontrolled publish/ACK; verify idempotency |
| Manager died while worker still running | Race between old execution and new restart | Establish ownership, wait for or stop old worker in controlled fashion |
| Job `COMPLETED` but output is wrong | Metadata does not prove business correctness | Reconcile, create an audited data-fix or reprocessing workflow |
| Queue contains messages from an old job | Stale/unknown requests or replies | Isolate by run; never blindly purge an entire queue shared with live jobs |

### Concrete Runbook for a Failed Partition

Suppose `invoiceWorker:partition07` fails due to a DB timeout:

1. Retrieve `jobExecutionId`, `stepExecutionId`, worker instance name, and failure timestamp from the dashboard.
2. Check logs to confirm the error is a genuine timeout, not a schema or correlation error.
3. Query `StepExecution` and `ExecutionContext` for partition07; verify ID range and checkpoint.
4. Verify the old worker has stopped and the DB holds no remaining locks for partition07.
5. Fix the connection pool/SQL or reduce concurrency if the DB is saturated.
6. Verify business tables have no duplicates or unreconciled side effects.
7. Restart the job via `JobOperator` if `JobExecution` is valid for restart.
8. Observe partition07 being reprocessed while previously completed partitions are not unintentionally rerun.
9. Reconcile business ID sets, metrics, and statuses before closing the incident.

## 16. Sizing Workers So Restarts Happen Less Often

Many crashes stem from **load exceeding resources**: too many partitions running concurrently, exhausted DB pools, excessively high queue prefetch, or huge payloads inflating heap usage.

| Parameter | Impact When Increased | What to Measure |
| --- | --- | --- |
| Number of worker processes | Increases distributed processing capacity | Total CPU/heap, DB connections, broker consumers |
| Consumer concurrency per worker | More partitions/chunks run simultaneously | Thread safety, DB pool, locks |
| Number of partitions | Splits workload smaller, reduces skew | `StepExecution` creation overhead, queues, metadata |
| Chunk size inside partition | Fewer transactions/checkpoints | Long transactions, memory, retry cost |
| Request prefetch | Consumers hold more in-flight requests | Redistribution delay after crash, RAM |
| Timeout/retry | Tolerates transient latency | Dead-worker detection, retry storms, SLA |

For example: 32 partitions, 4 worker processes, each handling 2 concurrent requests ⇒ up to about **8 active partitions** if no other limit applies. Raising `gridSize` to 128 does not mean 128 processes exist. If the DB only allows 20 connections for the entire job and each worker thread needs one connection, adding more concurrency can make the job **slower**, increasing timeouts and restarts.

**Goal:** not maximizing worker count, but maximizing **accurately committed throughput** while limiting failure blast radius and recovery time.

## 17. Failure-Injection Testing Before Production

Happy-path tests are insufficient for remote workers. Use a production-like broker/DB and deterministic data, such as 10,000 invoices with unique IDs. During testing, record `JobExecutionId`, snapshots, and the partition/chunk list.

| Test | Controlled Failure Injection | Result to Prove |
| --- | --- | --- |
| Worker crash before processing | Kill consumer immediately after receive | Request can redeliver without losing business items |
| Worker crash mid-transaction | Kill process while writer is in transaction | Proper rollback/checkpoint; restart produces no duplicates |
| Worker crash after commit before ACK | Pause reply/ACK path then kill worker | Idempotency creates no extra side effects |
| Worker crash after step `COMPLETED` before reply | Block outbound reply | Manager has a way to detect/recover properly |
| Manager crash while worker still runs | Kill manager process, keep worker | Recovery does not run two concurrent executions for same partition |
| Broker restart | Restart broker per test environment policy | Queue durability and reconnect work as designed |
| Poison message | Send malformed schema request to test queue | Reject/quarantine without infinite retries |
| Duplicate/late reply | Republish existing response or delay reply | State is not incremented multiple times or applied to a new attempt |
| Varying worker count | 1, 2, 4, 8 consumers | Measure bottlenecks while preserving data invariants |
| Job restart | Restart a failed `JobInstance` after fixing cause | Only eligible portion reruns; final status `COMPLETED` |

### Invariants to Check

```text
Input distinct invoice IDs                = 10.000
Output distinct invoice IDs               = 10.000
Missing business IDs                      = 0
Duplicate committed business operations   = 0
Unexpected partition overlaps             = 0
Unreconciled requests/replies after close = 0 (per policy)
Final JobExecution status                 = COMPLETED after valid recovery
```

For aggregate calculations, also check **total monetary amounts/hash values** over the fixed ID set, not just row count. With remote chunking, duplicate requests may push message counts higher than logical chunk counts; this must never alter the final business outcome.

## 18. Common Mistakes

| Mistake | Why It Is Wrong | Replace With |
| --- | --- | --- |
| Pod restart = JobInstance restart | A pod restart does not create new execution metadata | Check `JobRepository` and use intentional job orchestration |
| Resending all unACKed requests is always safe | Some requests already committed side effects | Idempotent writer + reconciliation |
| Treating long `STARTED` as `FAILED` and manually editing SQL | Worker may still be running or metadata may be inconsistent | Verify process/ownership and run controlled recovery |
| Treating job `COMPLETED` as proof of no duplicates | External side effects may sit outside transactions | Check unique business IDs and downstream systems |
| Changing partition keys on restart to "rebalance load" | Fails to match old checkpoints/metadata | Keep committed partition keys/boundaries |
| Using `saveState(false)` to fix concurrency bugs | Dropping checkpoints makes accurate restart harder | Thread-safe design, one execution per partition |
| Durable request queue only, ignoring reply durability | Manager can lose replies already ACKed into memory | Define ACK boundaries, reply routing, and recovery |
| Relying only on broker message ID for deduplication | Re-publishing the same business work may generate a new ID | Durable business operation keys |
| Letting multiple managers consume a shared unrouted reply queue | Replies can land on the wrong manager | Reply ownership/destination and correlation |
| Increasing timeouts indefinitely | Hides dead brokers/workers and prolongs recovery | Latency-calibrated timeouts + alerting |
| Restarting as a new job with an identifying timestamp every time | Creates a different `JobInstance`, reruns everything | Keep identifying parameters when restart is needed |

## 19. Self-Check Questions

**Q1.** A worker process dies and an operator restarts the container. Does that create a new `JobExecution` to restart the partition?

**Answer:** No. A container restart only restarts the consumer. Restarting a `JobInstance` is a Spring Batch/orchestration operation depending on execution status and metadata.

**Q2.** Remote partitioning has 16 partitions: 15 `COMPLETED`, 1 `FAILED`. When restarting the exact same `JobInstance`, do all 16 normally need to rerun?

**Answer:** No. The framework uses `StepExecution`/partition keys to skip completed ones and reprocess incomplete ones, depending on restart configuration.

**Q3.** A remote chunking worker commits to the DB and dies before replying. The broker redelivers the chunk. Does `correlationId` prevent duplicate writes?

**Answer:** No. Correlation matches requests and replies; you need an idempotent writer or business-key deduplication to prevent repeated side effects.

**Q4.** Why not immediately run SQL `BATCH_STEP_EXECUTION.STATUS='FAILED'` whenever you see a long-running `STARTED` status?

**Answer:** The worker may still be running, checkpoint metadata may be inconsistent, and restarting the job risks running two executions over the same data. You must verify actual state and follow proper recovery procedures.

**Q5.** A job restarts with a different identifying `run.id`, though with the same data date. Is this guaranteed to restart the same instance?

**Answer:** No. Different identifying parameters create a new `JobInstance`, leading to unintended processing from scratch.

**Q6.** Why is a manager's `QueueChannel` reply channel not automatically durable just because the RabbitMQ queue is declared durable?

**Answer:** The adapter can ACK the reply off the broker before the manager reads the message from the in-memory `QueueChannel`. If the JVM crashes in that window, the in-memory message can be lost. Check inbound ACKs and persistence/recovery.

**Q7.** There are 50 partitions and 5 worker processes × 2 consumers/process. What is the nominal maximum number of partitions processed concurrently?

**Answer:** Around 10, assuming the broker and resources impose no tighter limits. A `gridSize` of 50 does not equate to 50 threads or processes.

## 20. References

- [Spring Batch 5.2 — Configuring a Job / Restartability](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html): job restart configuration and behavior.
- [Spring Batch 5.2 — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/5.2/step/controlling-flow.html): impact of `end`, `fail`, `stopAndRestart` on restarts.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): remote chunking, partitioning, and scaling workloads.
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): manager/worker remote partitioning, reply aggregation, and repository polling.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): `restart`, `stop`, and orchestration operations.
- [Spring Batch 5.2 API — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): running partition executions from messages.
- [Spring Batch 5.2 API — ChunkMessageChannelItemWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkMessageChannelItemWriter.html): remote chunking manager for sending/collecting chunks.
- [Spring Batch 5.2 API — JdbcPagingItemReaderBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/builder/JdbcPagingItemReaderBuilder.html): paging reader, `saveState`, and sort keys.

**Remember:** **Restarting remote workers** is a problem of coordinating **processes, middleware, Spring Batch metadata, and business transactions**. In remote partitioning, you must properly restore the partition's `StepExecution`/`ExecutionContext`; in remote chunking, you must properly handle pending `ChunkRequest/ChunkResponse` messages and manager checkpoints. **Never hand-edit metadata to force reruns, never mistake ACK/reply for a business commit, never alter partition identities on restart, and always design idempotent writers**. Recovery is only truly complete when both job status is accurate **and** final data has zero missing or duplicate records.
