# Relying on Arbitrary Completion Order

## 1. Nature of the Anti-pattern

In a sequential Spring Batch job, developers routinely see records read, processed, and written in the exact same order. When moving to **multi-threaded steps, parallel steps, partitioning, or distributed processing**, observed behavior changes dramatically: work started earlier is not guaranteed to finish earlier. The **"relying on arbitrary completion order" anti-pattern** occurs when business logic infers ordering, completeness, or recovery checkpoints from the moment a task, chunk, partition, or worker finishes.

For example: a job processes orders in ascending `order_id` order. A developer takes the ID of whichever record just finished last as `lastProcessedId`, and uses it to skip prior records on the next restart. With multiple threads, the last-completed ID can be smaller than an ID processed earlier; worse, a record that passed `ItemProcessor` may not even be committed yet. This approach can drop records or create duplicate results.

Within **SPRING_BATCH_SCALING_OPERATIONS**, scaling throughput must go hand in hand with correctness under concurrency, retries, restarts, and operations. You can safely increase parallelism while preserving business correctness by identifying **which ordering actually needs to be guaranteed** and building the matching synchronization and state persistence.

## 2. Distinguishing Types of "Order"

| Type of Order | Meaning | Reliable Under Parallelism? |
| --- | --- | --- |
| Source order | Row order produced by a query or file; SQL only guarantees order with an explicit `ORDER BY`. | Defines *read* order inside the reader; does not automatically become completion order. |
| Start order | Which task/chunk the scheduler allocates resources to first. | Does not guarantee finish order; depends on thread pools, I/O, locks, and retries. |
| Processing completion order | Which `ItemProcessor`/worker invocation returns first. | Does not prove the writer has persisted and committed the data. |
| Commit order | Which transaction commits successfully first. | Can differ from read/process order; depends on step and transaction setup. |
| Event emission order | Which message/API call is sent or received first. | Depends on transport, partitions/keys, retries, and consumer behavior; not global business order by default. |
| Business order | E.g., transactions for the same account must apply by ascending version number. | Must be enforced by design: key-based routing, serialization, version constraints, or a sorting stage. |

**Core rule:** "Started first," "returned first," "committed first," and "comes first in business logic" are four distinct concepts. An `ORDER BY` on input cannot force concurrent chunks to commit in that same sequence.

## 3. Failure Scenario in Spring Batch

Suppose a step reads orders `101`, `102`, `103` with `ORDER BY order_id`. Multiple workers calculate fees, call an external service, and write results.

| Order | Started | Reason for Speed | Finished (Illustrative) |
| --- | --- | --- | --- |
| `101` | First | Slow API call, had to retry | Last |
| `102` | Second | Cached data | First |
| `103` | Third | Simple calculation | Second |

```mermaid
sequenceDiagram
    participant R as Reader
    participant W1 as Worker 1
    participant W2 as Worker 2
    participant W3 as Worker 3
    participant DB as Committed Results
    R->>W1: 101
    R->>W2: 102
    R->>W3: 103
    Note over W1: Slow API / retry
    W2->>DB: Commit 102
    W3->>DB: Commit 103
    W1->>DB: Commit 101
    Note over DB: Completion order: 102, 103, 101
```

This is just **one possible execution schedule**, not a fixed commit order guaranteed by Spring Batch. Taking "last finished ID" as a cursor yields `101`, even though `102` and `103` already finished. Taking "highest ID seen by processor" gives `103`, yet `102` or `103` might still be uncommitted or rolled back. Neither variant safely determines which records still need processing on restart.

This anti-pattern appears in several forms:

- **Multi-threaded step:** multiple chunks run concurrently via `TaskExecutor`; a later chunk can write before an earlier chunk.
- **Parallel flows/steps:** two branches execute in parallel; never assume the branch declared first finishes first. If one step needs another's results, declare an explicit dependency in the job flow.
- **Local/remote partitioning:** each partition has its own `StepExecution`, speed, and retry count. `partition3` finishing before `partition1` implies nothing about higher or lower business order.
- **Remote chunking and message processing:** message arrival or reply timing does not define business ordering; brokers may only guarantee order within narrow scopes.
- **Retry/restart:** a slow task may retry after other tasks finished; data processed in memory is not equivalent to durably committed results.

## 4. Buggy Code: Using the "Last Completed Record" as a Checkpoint

The snippet below shows an `ItemProcessor` callable by multiple threads. It saves the ID of the most recently processed record to use as the starting point next time:

```java
class OrderProcessor implements ItemProcessor<Order, ProcessedOrder> {
    private final AtomicReference<Long> lastProcessedId = new AtomicReference<>();

    @Override
    public ProcessedOrder process(Order order) {
        ProcessedOrder result = calculate(order); // May call API, run slow, or retry
        lastProcessedId.set(order.id());          // Wrong if used as a checkpoint
        return result;
    }

    Long lastProcessedId() {
        return lastProcessedId.get();
    }
}
```

`AtomicReference` only makes the variable update atomic; it does **not** ensure monotonically increasing IDs and does **not** bind the update to `ItemWriter`'s transaction. Switching to `synchronized`, `volatile`, `ConcurrentLinkedQueue`, or `AtomicLong` fixes none of the semantic flaws. Even `max(id)` fails to prove that *all smaller IDs* committed: gaps may remain from failures, filtering, or unfinished sibling partitions.

An equally risky variant accumulates results into a `List` in callback arrival order and writes a report or sends a notification as soon as "the last worker" finishes. The list order then reflects runtime scheduling rather than business keys, and processor callbacks can also fire before chunks commit.

## 5. Designing Properly for Each Ordering Requirement

### 5.1. No Ordering Needed: Process Independently and Key Outputs

If each order can be processed independently, key output rows by a **stable key** (`batch_id`, `order_id`) and make writes safe under retries/restarts:

```sql
-- Schema sketch: store results keyed by business identity
CREATE TABLE order_processing_result (
    batch_id        VARCHAR(80) NOT NULL,
    order_id        BIGINT NOT NULL,
    result_amount   DECIMAL(18, 2) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);
```

Keep `batch_id` constant across restarts of the same processing run. The writer must handle re-writing an existing key per business policy (e.g., conditional upsert, state reconciliation, or detecting already-completed records). **Never** rely on insert order or timestamps to decide which record is "last."

When you need a report sorted by `order_id` after the processing step succeeds, read committed results and sort explicitly:

```sql
SELECT order_id, result_amount, status
FROM order_processing_result
WHERE batch_id = :batchId
ORDER BY order_id ASC;
```

Ordering is established at report-generation time. To verify *completeness*, compare expected input keys against output keys, account for skipped items per policy, and publish only after all required input steps succeed. Simple row counts can mislead when inputs have duplicate keys or filtered rows.

### 5.2. Cross-Step Dependencies: Declare Flow Sequencing in the Job

If `publishSummaryStep` must wait for `processOrdersStep`, chain them sequentially in the job flow:

```java
@Bean
Job orderBatchJob(
        JobRepository jobRepository,
        Step processOrdersStep,
        Step publishSummaryStep) {

    return new JobBuilder("orderBatchJob", jobRepository)
            .start(processOrdersStep)
            .next(publishSummaryStep)
            .build();
}
```

`processOrdersStep` can still use partitioning or a thread-safety-verified multi-threaded config. The key point is that **the summary starts in the job flow only after the processing step finishes with an eligible status**; inside the processing step itself, never infer completion order across items or chunks. With parallel `Flow`s via `.split(...)`, place any aggregation step **after the branch synchronization join** if it needs all branches' outputs. To enforce "B after A," declare A then B inside a sequential flow—declaration order between parallel flows creates no ordering constraint.

### 5.3. Strict Order Per Entity: Serialize by Key

For example, transactions on the same `account_id` must apply by `sequence_no`. Independent accounts can fan out across partitions/workers, yet **within each account** processing must be sequential by `sequence_no`. One strategy routes all transactions for an account to the same partition and enforces single-threaded ordered processing inside that partition, keeping partition mapping stable across restarts or using safe state migration.

```text
partition = floorMod(stableHash(accountId), partitionCount)

Partition 0: account A -> A#1 -> A#2 -> A#3  (sequential)
Partition 1: account B -> B#1 -> B#2        (sequential)
                         ^ both partitions can run in parallel ^
```

This is a design-level routing rule, not an automatic guarantee of `Partitioner`. **Hashing by key alone is insufficient** if the worker step runs multiple chunks of the same account concurrently or the source read has no deterministic order. Enforce invariants at the data layer with version numbers, optimistic locking, uniqueness constraints, and next-sequence checks. When the entire output requires a **single global total order**, add a sequential write/apply stage after partitions finish, or choose a sequential architecture upfront if ordering outweighs throughput.

### 5.4. Restarts and Checkpoints: Persist State per Committed Work Unit

Spring Batch uses `JobRepository`, `StepExecution`, and `ExecutionContext` for execution metadata and restartability. Design readers and writers to match that model:

- For **partitioning**, give each partition disjoint data bounds derived from parameters (`minId`, `maxId`, partition key...) and an isolated reader; track per-partition outcomes via step metadata, never a shared `lastFinishedPartition` variable.
- For **multi-threaded steps**, verify `ItemReader`, `ItemWriter`, `ItemStream`, and shared beans are thread-safe; a stateful reader built for sequential use can corrupt reads under concurrent calls. `SynchronizedItemStreamReader` can serialize reads, but assess restartability separately: serializing read order does not serialize commit order.
- For **chunk transactions**, valid checkpoints must reflect committed data and actual restart mechanics; an ID "seen by the processor" is not a checkpoint. Never use `lastProcessedId = max(id)` in place of metadata or assume all lower IDs finished.
- For **external side effects** (HTTP, queues, email...), rolling back a chunk transaction does not undo external calls. Use idempotency keys, transactional outboxes, or reconciliation so retries do not duplicate side effects.

If source data mutates during execution, pin a snapshot/window, business keys, and stable pagination; relying on `OFFSET` over updating rows can skip or duplicate records. Pin partition boundaries and stable read ordering for your exact workload.

## 6. Architectural Decision Matrix

| Business Need | Suitable Approach | What to Verify |
| --- | --- | --- |
| Only completeness across independent records | Multi-threaded step/partitioning; key-idempotent writer | Zero lost/duplicated results across retries/restarts; thread-safe reader/writer |
| Sorted output file needed | Process in parallel, then read committed data with `ORDER BY` to export | Export only after all required sources finish; reconcile key sets |
| Dependencies across steps | `.start(stepA).next(stepB)` or explicit flow dependencies | `stepB` never starts before `stepA` reaches the required exit state |
| Ordering per `customerId`/`accountId` | Route by key and serialize within key; parallelize across keys | Never allow two workers to apply the next sequence for one key concurrently |
| Strict global order at write time | Sequential write/apply stage or controlled sequencer | Sequencer throughput, latency, and bottleneck limits |
| Distributed work with reassignment | Stable work IDs, deduplication/idempotency, outcome reconciliation | Reassignment neither duplicates business effects nor drops items |

## 7. How to Detect and Verify

**Code review red flags** include variables like `lastProcessedId`, `lastCompleted`, `latestFinishedPartition`, `AtomicReference` used as cursors, shared result `List`s appended by workers and dumped directly, or downstream steps reading state from a parallel branch without an explicit dependency. Also audit callbacks/listeners like `afterProcess`, `afterChunk`, and `afterStep`: each signals **its own boundary**—never treat every hook as "the whole job has committed."

To reproduce bugs, build a dataset with ascending keys, artificially slow down smaller keys, inject a transient failure on one chunk/partition, and run with multiple workers. Verify results by business keys rather than log timestamps:

1. **Parallel execution:** force chunks to finish out of input order. Outputs must remain accurate; if ordering is required, verify deterministic order at the consumption point.
2. **Failure and retry:** inject transient errors right before write/commit, then retry. Zero missing records or unapproved duplicate business effects may appear.
3. **Stop and restart:** stop the job while some partitions committed and others did not. Restart the same run and reconcile expected keys against committed keys.
4. **Varying resources:** vary thread pool sizes, I/O latency, and worker counts. Business outputs must stay identical regardless of log completion order.
5. **Step dependencies:** confirm aggregation steps never launch until all required upstream steps succeed; verify `FAILED`, `STOPPED`, and skip handling per job rules.

Example SQL invariant check (adapt table names and filters to your project):

```sql
-- Find input keys in this batch run that lack a processed result
SELECT o.order_id
FROM orders o
LEFT JOIN order_processing_result r
       ON r.order_id = o.order_id
      AND r.batch_id = :batchId
WHERE o.batch_id = :batchId
  AND r.order_id IS NULL;
```

This query must return **0 rows** when business rules require an outcome for every order. For validly skippable orders, persist an explicit skip status and include it in reconciliation rather than treating all gaps as failures.

Metrics to monitor include per-`StepExecution` read/write/skip counts, `COMPLETED`/`FAILED` partition counts, retry errors, missing/duplicate output keys, per-partition latency, and wait time at aggregation steps. "Which worker finished first/last" is useful for performance diagnosis, never for dictating business order.

## 8. Common Misconceptions

- **"The reader has `ORDER BY`, so the writer definitely writes in order."** `ORDER BY` only governs query row order; a concurrent step can still finish chunks out of order.
- **"Switching `ArrayList` to a thread-safe collection solves it."** Thread-safe collections prevent concurrent access bugs without creating business ordering or transaction boundaries.
- **"Using `MAX(id)` as a checkpoint handles out-of-order completion."** `MAX` misses gaps; a finished high ID does not prove all lower IDs committed.
- **"The last partition finishing means the entire job is done."** Each partition reflects only its own slice; you need the combined status of all required steps/partitions.
- **"Retries only slow jobs down without altering results."** With non-idempotent side effects, retries can create duplicates; with order-dependent logic, retries can scramble sequence.
- **"Raising pool size only affects performance."** Higher concurrency exposes shared-state bugs, broken checkpoints, and hidden dependencies; throughput gains must be paired with invariant checks.

## 9. Pre-Production Checklist

- [ ] Clearly define whether business logic needs *no order*, *per-key order*, or *global order*.
- [ ] Never infer checkpoint position or completeness from task/chunk/partition finish times.
- [ ] Review shared readers, processors, writers, and listeners for thread safety and restartability.
- [ ] Ensure every partition uses a stable, non-overlapping split rule aligned with restart state.
- [ ] Give writers clear idempotency/uniqueness policies; guard external side effects against unwanted replays.
- [ ] Declare dependent steps explicitly in the job flow; run reporting only after completion criteria are satisfied.
- [ ] Test out-of-order completions, retries, crashes/restarts, and multiple thread-pool/partition sizes.
- [ ] Reconcile committed key sets and alert on missing records, duplicates, or failed partitions.

**Key takeaway:** increasing parallelism makes completion schedules non-deterministic. Spring Batch supplies step, flow, transaction, and restart primitives to manage execution; **business order is guaranteed only when explicitly designed and verified at the right boundary**. Let independent work run concurrently while locking down order wherever business logic truly requires it.
