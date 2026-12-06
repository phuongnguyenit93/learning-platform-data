# Tracking Failed Batches and Tasks Requiring Reconciliation

A batch job can call a mapper successfully thousands of times and only report an error upon flush or commit. When a connection drops, the application may not even know whether the database committed the transaction. Simply logging "batch failed" and re-running everything risks skipping records or duplicating side effects.

This lesson belongs to the **Operations** chapter of the **MYBATIS** module. The goal is to track batches by their exact execution and transaction groups, distinguish confirmed failures from undetermined outcomes, and design reconciliation to make evidence-based retry decisions.

## 1. Three Distinct Levels of Progress

With `ExecutorType.BATCH`, separate:

| Level | What Is Known | What Is Not Guaranteed |
| --- | --- | --- |
| Mapper called | Parameters processed/queued into batch along execution path | SQL executed successfully |
| Flushed | Driver was instructed to execute the batch and returned corresponding results | Transaction committed |
| Commit confirmed | Application received a successful commit result | Side effects outside the transaction completed |

Flushing is not committing. One transaction can contain multiple flushes; if it subsequently rolls back cleanly, changes within that transaction are undone per the database mechanism.

Conversely, a job may split multiple chunks into multiple transactions. If an earlier chunk commits and a later chunk fails, rolling back the later chunk does not undo the earlier chunk.

Every progress report must state which level it counts. "Processed 10,000 records" is too ambiguous if it only counts calls to `mapper.update()`.

## 2. Do Not Deduce the Final Outcome from One Exception

An error can occur at several points:

```text
read input
  -> bind/enqueue
  -> flush batch
  -> commit
  -> record success in orchestrator
  -> send notifications or update external systems
```

For example:

- A binding error before flush can leave part of the work unsent.
- A JDBC error during flush may show some elements executed, but not yet committed.
- Dropping the connection during commit can leave the client unaware of the true outcome.
- A successful commit followed by failure to record task state can make the scheduler re-run work that already took effect.

Operational messages must distinguish **execution error**, **transaction outcome**, and **task orchestration state**. These three pieces of information are not always identical.

## 3. Units of Tracking: Job, Chunk, Attempt, and Item

A useful identification model:

| Identifier | Meaning |
| --- | --- |
| Job/batch id | Logical work to perform |
| Chunk id/index | Piece of work with stable boundaries |
| Attempt id | One specific trial of a chunk |
| Item/source id | Business element or source event |
| Statement id | Mapped statement executing one kind of operation |

Do not use `attempt id` as an idempotency key. Each retry gets a new attempt, yet must still represent the same logical work so prior application can be detected.

Keep chunk splitting stable when using a `(jobId, chunkIndex)` key to prevent duplicates. If a retry splits the same data into different chunks, old chunk keys may no longer guard against side effects. For sources that can be re-split, idempotency per source item or business key may be more appropriate.

Stored chunk info should include source range, item count, payload version or normalized hash, start time, attempt count, and status. Hashes help detect when the same logical key is reused for different content; they do not replace keeping enough source data to reconstruct work when needed.

## 4. Statuses Must Reflect Level of Certainty

An illustrative state set:

```text
PENDING
  -> RUNNING
     -> COMMITTED
     -> ROLLED_BACK
     -> UNKNOWN
```

Meaning:

- `PENDING`: work has not been executed according to the orchestrator.
- `RUNNING`: an attempt currently owns or is processing it.
- `COMMITTED`: appropriate evidence confirms changes committed.
- `ROLLED_BACK`: known that the transaction no longer applies that attempt's changes.
- `UNKNOWN`: outcome undetermined; reconciliation required.

A worker dying and leaving `RUNNING` does not automatically mean rollback. It may have crashed after commit but before updating orchestration state.

An expired lease detects that the owner is no longer active per the coordination mechanism, but does not prove the old database transaction ended or side effects did not occur. Reclaiming work must be paired with idempotency and reconciliation.

Exact status names depend on the system; the key is not lumping `UNKNOWN` into "failed and safe to retry immediately."

## 5. Reading MyBatis and JDBC Batch Failure Details

Commonly involved objects:

- `org.apache.ibatis.executor.BatchExecutorException`.
- `java.sql.BatchUpdateException`.
- `org.apache.ibatis.executor.BatchResult`.
- `SQLException` instances in causes and `getNextException()`.

`BatchExecutorException` can provide the failed statement group, related SQL, and previously succeeded groups. "Previously succeeded" in this context does not mean those groups committed.

With `BatchUpdateException`, inspect:

```java
int[] counts = batchException.getUpdateCounts();
String sqlState = batchException.getSQLState();
int vendorCode = batchException.getErrorCode();
SQLException next = batchException.getNextException();
```

Counts may be:

| Value | Meaning |
| --- | --- |
| Non-negative | Row count as returned by the driver |
| `Statement.SUCCESS_NO_INFO` | Succeeded, exact row count unknown |
| `Statement.EXECUTE_FAILED` | Element failed as reported by the driver |

The driver may stop at the failing element or continue processing some remaining elements; array length and returned details depend on the driver/execution mechanism. Do not assume there is always one count for every input item.

If large counts exceeding the `int` range are needed and the JDBC path supports them, large update-count APIs exist; however, check both MyBatis/driver and application usage, and do not mix the two count types without understanding the data source.

## 6. Failure Indexes Must Map to the Right Parameter Group

MyBatis may group consecutive operations into batch groups by matching SQL and mapped statements. A single business chunk can produce multiple groups due to:

- Interleaving different mappers.
- Dynamic SQL producing different shapes.
- Interleaved queries triggering flushes along paths that must read the database.
- The application explicitly flushing multiple times within a chunk.

Therefore, index 7 in a group's update counts is not necessarily item 7 of the entire job, nor even item 7 of the chunk.

Maintain a controlled relationship across:

```text
chunk -> flush -> statement group -> parameter order -> source item
```

There is no need to log full parameter objects. You can maintain a stable manifest/input range and record permitted reference keys. During investigation, retrieve data through an access-controlled mechanism.

If there is insufficient information to pinpoint the exact failing item, report that limitation and reconcile at the chunk level. Do not produce a list of "confirmed failed items" from an unverified index assumption.

## 7. Events and Metrics to Collect

An illustrative error event:

```json
{
  "event": "batch.attempt.failed",
  "jobId": "job-example",
  "chunkIndex": 12,
  "attemptId": "attempt-example",
  "statementId": "com.example.inventory.InventoryMapper.applyDelta",
  "phase": "flush",
  "transactionOutcome": "unknown",
  "inputCount": 500,
  "sqlState": "example-state",
  "reconciliationRequired": true,
  "traceId": "trace-example"
}
```

Values are illustrative only. Do not fill `transactionOutcome=rolled_back` just because `rollback()` was called; confirm appropriate behavior/outcomes of the transaction scope. When connections drop, keep the outcome undetermined until evidence is obtained.

Starting metrics:

- Chunk/attempt counts by status and failure phase.
- Enqueue, flush, commit, and total chunk durations.
- Batch group sizes, group counts, and input item counts.
- Retry counts and chunks requiring reconciliation.
- Age of overdue `UNKNOWN`/`RUNNING` chunks.
- Count of quarantined data-error items and idempotency conflicts.

Job ID, attempt ID, and source ID should not become unbounded metric labels. Use them in logs/traces or job-tracking stores; metrics should use stable dimensions like job type, datasource, phase, and error category.

Do not sum every `int` returned by batch mappers to report successful rows. Those can be executor marker values rather than update counts.

## 8. Transaction Receipts Help Reconcile Undetermined Outcomes

A useful pattern when business data and receipts reside in the same transactional database is writing a receipt in the **same transaction** as the business changes.

Illustrative PostgreSQL table:

```sql
CREATE TABLE batch_receipt (
    job_id       varchar(80) NOT NULL,
    chunk_index  bigint NOT NULL,
    payload_hash varchar(64) NOT NULL,
    item_count   integer NOT NULL,
    recorded_at  timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (job_id, chunk_index)
);
```

`recorded_at` is the time recorded by the database per the time expression's semantics, not proof of the exact commit timestamp.

Transaction flow:

```text
begin transaction
  -> register receipt with unique logical key
  -> apply all chunk changes
  -> flush and verify required conditions
  -> commit
```

A receipt serves as proof only when the application guarantees it and all changes being verified commit or roll back together. Do not write the receipt in a separate transaction and use it to conclude that business data committed.

If the commit response is lost, the reconciler can read the receipt from a source with appropriate consistency—typically the primary—and compare the payload hash and item count against the contract.

- Valid receipt present: evidence that the chunk committed under that transaction design.
- Same key but different payload: data conflict; do not treat as properly processed.
- Receipt not yet seen: not enough to conclude rollback if the old transaction might still be running or the read source is lagging.

Only after confirming the old attempt can no longer commit and reads are sufficiently reliable can absence support concluding the chunk was not applied under this pattern. The procedure must reflect actual failover/replication architecture.

## 9. Idempotency Protects Against Reprocessing

An operation like:

```sql
UPDATE inventory
SET available = available + ?
WHERE tenant_id = ? AND product_id = ?;
```

is not inherently idempotent. Re-running the same delta twice will apply it twice unless guarded.

With a unique receipt in the same transaction, a retry can detect that the chunk was already applied. If two attempts race, the unique constraint and processing flow must ensure both cannot commit effects for the same logical work.

Points requiring clear design:

- Logical keys remain stable across retries.
- Payloads corresponding to a key do not change silently.
- Receipt and business effect share the same transaction.
- On receipt conflict, verify content and outcome before reporting success.
- Do not swallow a unique error from another constraint and treat it as a duplicate job.

Not every use case needs chunk-level receipts. An event source with unique IDs may need per-event deduplication; a versioned state update may use optimistic locking conditions. Choose the idempotency unit by business effect, not merely by batch-loop convenience.

If the job also calls external systems, a database receipt does not prove external systems finished. Patterns like outbox and idempotent consumers or suitable coordination workflows are needed. Do not label an entire flow "exactly once" merely because one table has a unique key.

## 10. Workflow to Reconcile an UNKNOWN Chunk

1. Identify job/chunk/attempt, payload, and expected transaction boundaries.
2. Prevent two reconciliation/reprocessing tasks from owning the work concurrently via proper coordination.
3. Verify whether the old attempt is still active or the old transaction can still complete.
4. Read receipts and needed data from a source with appropriate consistency.
5. Cross-check logical key, payload, counts, and business conditions.
6. Classify: already applied, not applied, conflicted, or still insufficient evidence.
7. Only retry/repair when the decision rests on the idempotency contract and evidence.
8. Record the decision, actor/mechanism, and links to evidence.

Do not merely COUNT rows and conclude correctness. A job updating 500 rows can still have 500 rows before and after; verify versions, application markers, expected values, or appropriate invariants.

Reconciliation itself must also be observable: backlog count, task age, inconclusive count, and completion time. An unmonitored `UNKNOWN` table merely moves the incident somewhere less visible.

## 11. Choosing Retries by Error Category

| Situation | How to Consider |
| --- | --- |
| Binding/mapping error or invalid SQL | Fix code/configuration; retrying the same input usually will not help |
| Data violating business constraints | Classify items, inspect rules and source data |
| Properly identified deadlock/serialization error | Can retry the entire transaction scope with bounds/backoff |
| Timeout or connection drop during commit | Reconcile outcome/idempotency before reapplying |
| Pool/database overload | Throttle/limit concurrency; aggressive retries can worsen load |
| External system succeeded but state recording failed | Reconcile via external system's idempotency key and coordination flow |

Do not retry a single statement inside a transaction already marked failed by the database and assume the transaction continues normally. Reprocess at a boundary aligned with the database and transaction manager.

Attempt counts, backoff, and deadlines must be bounded. Unbounded retries can consume resources and mask a persistent data error.

## 12. Isolating Failing Items While Preserving the Contract

When a batch contains data-error items, you may want to split it smaller to locate the offending item. Doing so is safe only when you understand:

- How the just-failed transaction ended.
- Which earlier chunks already committed.
- Whether re-splitting still preserves idempotency.
- Whether items have ordering dependencies or the whole set requires atomicity.
- Whether applying valid items and skipping failing ones is permitted.

If the contract requires "all or nothing," skipping individual failing items alters business semantics. If the contract permits partial success, clearly report which items were applied, quarantined, and require follow-up.

Do not log full payloads of quarantined items into operational logs. Store them in a location compliant with data policies, with a reference in the error event.

## 13. Testing Failure Scenarios at Boundaries

A test/drill suite should cover:

| Fault Injection Point | What Must Be Verified |
| --- | --- |
| Before flush | Progress is not reported as committed |
| Mid-batch | Cause, error group, and item mapping are preserved accurately |
| After several flushes, before commit | Rollback undoes that entire transaction per contract |
| Later chunk fails after earlier chunk committed | Does not report the entire job rolled back |
| Lost commit response | `UNKNOWN` status and reconciliation workflow operate |
| Committed, worker crashes before reporting success | Retry does not duplicate side effects |
| Two attempts for the same chunk | Idempotency key and coordination prevent double application |
| Payload changed while reusing key | Conflict detected; no false success reported |
| Reading from lagging replica | Does not conclude unapplied merely because receipt is not yet visible |

Tests must verify data/invariants, job states, and observability events. Asserting only "an exception occurred" does not prove the recovery flow is correct.

With Spring, keep transaction manager configuration and proxy boundaries identical to the intended execution path. A test that always rolls back due to an outer framework transaction can hide differences across separately committed chunks.

## 14. Operational Checklist

1. Stable identifiers for job, chunk, attempt, and source item.
2. Explicitly log flush boundaries and commit boundaries.
3. Capture MyBatis/JDBC errors with phase, not just the outermost message.
4. Do not equate update counts with commit outcomes.
5. Maintain a separate status for undetermined outcomes.
6. Design receipts/idempotency around actual business effects and transactions.
7. Monitor the age of tasks needing reconciliation and reprocessing decisions.
8. Test crashes, timeouts, lost commit responses, and concurrent retries.

Good batch tracking means knowing which work is applied, which work is definitely unapplied, and which work lacks sufficient evidence. When those states are kept distinct, MyBatis batches can be operated and recovered without gambling on blindly re-running all data.