# Ordering Across Partitions in Spring Batch

## Lesson Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models, while also measuring bottlenecks, preserving thread safety, ensuring safe retries/restarts, and choosing an architecture grounded in actual resources. This lesson belongs to the **Ordering** chapter and focuses on the question:

> When a step is divided into multiple partitions running in parallel, can you rely on partition order to guarantee processing order or result order?

The answer is **there is no default execution ordering guarantee across partitions**. Spring Batch tracks each `StepExecution` and completion status, but partition names, the order in which partitions are created, or the choice of `PartitionHandler` do not constitute a business ordering contract. To guarantee ordering, you must **precisely define the ordering level to preserve** and then design the partitioning scheme, merge step, or synchronization mechanism accordingly.

After this lesson, you will be able to:

- Distinguish read order, processing order, commit order, partition completion order, and final output order.
- Explain why `partition-0`, `partition-1`, ... can finish out of order.
- Select the appropriate solution for per-business-key ordering, global ordering, and order-dependent workloads.
- Write a partitioner that creates non-overlapping ranges, a reader with a deterministic sort key, and a **partition → staging → merge** pipeline.
- Design concurrency, idempotency, and restart tests to catch ordering bugs in production.

> **Scope:** Java examples target Spring Batch **5.2.x**; the ordering concepts apply to both local partitioning and remote partitioning. API syntax may differ in other versions. Abbreviated illustrative snippets explicitly note where additional infrastructure integration is required.

## 1. “Ordering” Actually Has Multiple Levels

Suppose a job needs to process 900,000 transactions in ascending `transaction_id` order. A `Partitioner` creates three partitions:

| Partition | ID Range | Hypothetical Start Time | Hypothetical Completion Time |
| --- | --- | --- | --- |
| `partition-0` | 1–300,000 | 09:00:00 | 09:00:42 |
| `partition-1` | 300,001–600,000 | 09:00:00 | 09:01:18 |
| `partition-2` | 600,001–900,000 | 09:00:01 | 09:00:30 |

`partition-2` finishes before `partition-0` and `partition-1`, even though its name and ID range come later. The order can differ on the next run due to CPU speed, cache, I/O, DB locks, data skew, thread scheduling, network latency, and retries.

You must specify at which level ordering is required:

| Level | What You Want to Guarantee | Does Partitioning Guarantee It Automatically? |
| --- | --- | --- |
| **Partition creation order** | Manager creates `partition-0` before `partition-1` | Can be actively constructed at creation time; does **not** imply execution order |
| **Start order** | Worker for `partition-0` starts before `partition-1` | No |
| **Read order within a partition** | Reader reads IDs 1, 2, 3,... | Can be guaranteed with proper query/sort key and a sequential worker |
| **Processing order within a partition** | Processor processes in the same order as reader | Only if you do not add async processing or concurrency that reorders items |
| **Commit order across partitions** | Partition A commits everything before B | No |
| **Partition completion order** | A finishes before B | No |
| **Final result order** | File/table/report contains records in a deterministic order | Can be designed via a **merge step after all partitions succeed** |
| **Event order per business key** | For one account, event `seq=2` must not be applied before `seq=1` | Must group the same key together and control order in the worker or via a coordinator |

**The first design question** is: does the system need *display* order, *data-write* order, or *business-effect* order? If only the final report needs to be sorted chronologically, sorting after parallel processing is usually enough. If you must debit an account before refunding it, the business operations must execute in **that account's own order**; sorting a final report cannot fix an already-corrupted side effect.

## 2. Why Doesn't Spring Batch Preserve Order Across Partitions?

A `PartitionStep` coordinates the following components:

1. `Partitioner` produces a `Map<String, ExecutionContext>`, each entry bound to a data slice.
2. `StepExecutionSplitter` creates or recovers child `StepExecution` instances and returns the set of work to execute. `gridSize` is only a hint to the splitter; on restart, the number of parts to re-run may differ.
3. `PartitionHandler` dispatches work to workers. `TaskExecutorPartitionHandler` uses an in-JVM thread pool; `MessageChannelPartitionHandler` can send requests over middleware to workers on other machines.
4. Workers read/process/write and update `JobRepository` independently. The manager aggregates outcomes to determine whether the step succeeded or failed.

```mermaid
flowchart TB
    M["Manager: PartitionStep"] --> P["Partitioner + StepExecutionSplitter"]
    P --> H["PartitionHandler"]
    H --> A["partition-0: ID 1..300000"]
    H --> B["partition-1: ID 300001..600000"]
    H --> C["partition-2: ID 600001..900000"]
    A -->|42 seconds| R["Aggregate status"]
    B -->|78 seconds| R
    C -->|29 seconds| R
    R --> N["Next step when manager succeeds"]
```

The edges from manager to each worker represent **work assignment**, not chronological sequence. The following do **not** create a completion ordering commitment:

- Naming partitions with incrementing numbers (`partition-0`, `partition-1`).
- Using a `LinkedHashMap` or `TreeMap` in the `Partitioner`: the collection of `StepExecution`s may be handled via different structures/handlers; even deterministic submission order does not control completion time.
- Configuring `gridSize=4` or a 4-thread pool: these are work-splitting hints/concurrency limits, not an ordering coordinator.
- Adding `ORDER BY` inside each partition: this applies only **within its own data slice**, not to commit order across multiple workers.
- Relying on reply order from a broker, `Future`, or log timestamps: delivery and execution times depend on infrastructure.

Even if concurrency is temporarily throttled to 1, if partition pickup order is not explicitly defined and restarts skip already-completed partitions, you **cannot** treat partition names as an ordering contract. You need an intentional coordination step whenever global order is mandatory.

## 3. Three Types of Ordering Requirements and How to Solve Them

### 3.1. No Global Ordering Required

**Example:** ETL of millions of products, where each record is independent and written to a table by primary key; subsequent reports run `SELECT ... ORDER BY product_id`.

Approach: split into independent data slices, have workers process in parallel, and write idempotently. Relational tables have **no default row order**; every query needing ordering must specify its own `ORDER BY`.

This is usually the easiest case to scale. Do not pay synchronization overhead just to make logs “look neat”.

### 3.2. Ordering by Business Key

**Example:** Transactions for the same `account_id` must be applied in ascending `event_seq`, while two different accounts can run concurrently.

Solution: ensure **every event belonging to the same account goes to the same partition**, and the worker processes events sequentially for that key:

```text
partition-0: account 10 -> seq 1,2,3 ; account 13 -> seq 1,2
partition-1: account 11 -> seq 1,2,3
partition-2: account 12 -> seq 1,2,3,4

Partitions run in parallel.
Within each account, seq must increase; across accounts no ordering is required.
```

You can partition by a hash of `account_id` or by `account_id` ranges, provided all records with the same key always land in **the same partition** within a run and across restarts. Illustrative SQL for PostgreSQL with non-negative account IDs:

```sql
SELECT account_id, event_seq, event_id, amount
FROM account_event
WHERE mod(account_id, :partitionCount) = :partitionIndex
  AND event_id <= :snapshotMaxEventId
ORDER BY account_id ASC, event_seq ASC, event_id ASC;
```

- `event_id` acts as a unique tie-breaker if two records share the same `event_seq`.
- `partitionCount` must remain fixed within the context of **the same JobInstance**; changing the partition count during a restart can change an account's owner and break checkpoints.
- Also store a stable snapshot/watermark so the input record set does not change mid-processing.
- Each partition's reader must run sequentially, and the writer must not produce asynchronous side effects that reorder `event_seq`.
- If events can miss sequence numbers, you need a gap-detection rule (e.g., `seq=4` arrives when `seq=3` does not exist yet) and a halt/wait/error-handling policy.

**Note:** Query sorting does not replace transaction control or atomic account-state updates. The database still needs appropriate constraints, optimistic/pessimistic locking, or an `expectedSequence` check.

### 3.3. Global Ordering of Output Data

**Example:** Exporting a single settlement file that must be sorted by `transaction_id` from lowest to highest.

A pattern well-suited for large batch data is: **partition → parallel processing → write separate staging → sorted merge after a barrier**.

```mermaid
flowchart TD
    S["Data source with fixed snapshot"] --> M["Manager: create partitions"]
    M --> W0["Worker 0: write staging"]
    M --> W1["Worker 1: write staging"]
    M --> W2["Worker 2: write staging"]
    W0 --> G["Barrier: all succeed"]
    W1 --> G
    W2 --> G
    G --> F["Merge Step: ORDER BY (sort_key, id)"]
    F --> O["Final file / output with deterministic order"]
```

In Spring Batch, you can define `job.start(managerStep).next(mergeStep)`. `mergeStep` only starts after `managerStep` completes successfully according to the configured flow. This is a barrier **between two steps**, not an ordering guarantee across partitions during execution.

If workers write non-overlapping ID ranges where **each file is already sorted within its range**, files can be concatenated in range order to produce ascending output. If partitions are distributed by hash or key ranges overlap on the sort key, you must **merge multiple sorted streams** or use a global `ORDER BY` in the final step.

## 4. Java Example: Splitting ID Ranges and Creating Manager/Worker

Assume the `orders` table has a positive `id` key, and data for a run is frozen up to `snapshotMaxId`. We use local partitioning to make the principles clear; remote partitioning applies the same data design.

### 4.1. Partitioner Creating Non-Overlapping Ranges

```java
@Bean
Partitioner orderRangePartitioner() {
    return gridSize -> {
        long firstId = 1;
        long lastId = 900_000;  // Illustrative: in practice derive from snapshot/job parameters.
        int count = Math.max(1, gridSize);
        long width = (lastId - firstId + 1 + count - 1) / count;

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        for (int index = 0; index < count; index++) {
            long fromId = firstId + index * width;
            if (fromId > lastId) {
                break;
            }

            long toId = Math.min(lastId, fromId + width - 1);
            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", fromId);
            context.putLong("toId", toId);
            partitions.put("range-" + index, context);
        }
        return partitions;
    };
}
```

The `[fromId, toId]` intervals do not overlap and fully cover `[1, 900000]`. With 3 partitions, you get `[1,300000]`, `[300001,600000]`, `[600001,900000]`.

`LinkedHashMap` keeps the sample readable; **never use map iteration order as a start/commit ordering guarantee**.

In production, if IDs have gaps or data is skewed, ID range width does not necessarily match record count. Measure actual row counts/workloads per partition to balance completion times.

### 4.2. Configuring the Manager

```java
@Bean
Step managerStep(
        JobRepository jobRepository,
        Step orderWorkerStep,
        Partitioner orderRangePartitioner,
        TaskExecutor partitionTaskExecutor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner("orderWorkerStep", orderRangePartitioner)
            .step(orderWorkerStep)
            .gridSize(3)
            .taskExecutor(partitionTaskExecutor)
            .build();
}

@Bean
TaskExecutor partitionTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(3);
    executor.setMaxPoolSize(3);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("partition-");
    executor.initialize();
    return executor;
}
```

The manager can dispatch all three partitions simultaneously. `ThreadPoolTaskExecutor` controls concurrency; `gridSize` is a **hint** for the number of slices, not an ordering rule. If workers run at different speeds, completion order still varies.

### 4.3. Reader with Stable Sorting Within Each Partition

Spring Batch 5.2.x example: configuring `JdbcPagingItemReader` under `@StepScope`, receiving bounds from the running `StepExecution`'s `ExecutionContext`.

```java
@Bean
@StepScope
JdbcPagingItemReader<Long> orderIdReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcPagingItemReaderBuilder<Long>()
            .name("orderIdReader")
            .dataSource(dataSource)
            .selectClause("SELECT id")
            .fromClause("FROM orders")
            .whereClause("WHERE id BETWEEN :fromId AND :toId")
            .sortKeys(Map.of("id", Order.ASCENDING))
            .parameterValues(Map.of("fromId", fromId, "toId", toId))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .build();
}
```

This example assumes the reader reads only IDs for the writer to update a staging table. The remaining parts (transaction manager, worker step, `ItemWriter`, `DataSource`, metadata schema) are configured by the application. If paging by non-unique columns, **you must add a unique tie-breaker** to the sort key (such as `(created_at, id)`) to avoid duplicates or omissions caused by non-deterministic ordering. Proper indexes are required.

**Distinction:** `ORDER BY id` or `sortKeys(id ASC)` determines order **only within this worker**. Another worker can still commit a record with a larger ID before the worker processing smaller IDs.

## 5. Staging + Merge Design for Ordered Output

Suppose you must export all `orders` into a single CSV file sorted by `id ASC`. Workers must not append concurrently to **one shared file** because threads/transactions/network can interleave records and file appends do not roll back atomically with a DB transaction.

Design with a staging table keyed to enable duplicate-free retries:

```sql
-- Illustrative DDL for PostgreSQL.
CREATE TABLE export_stage (
    run_key       varchar(100) NOT NULL,
    order_id      bigint       NOT NULL,
    csv_payload   text         NOT NULL,
    PRIMARY KEY (run_key, order_id)
);
```

Each worker writes (or upserts) under the same `run_key` identifying **one logical processing run**. `run_key` should remain unchanged across restarts of the same `JobInstance`, rather than using the ID of each new `JobExecution`. In PostgreSQL:

```sql
INSERT INTO export_stage (run_key, order_id, csv_payload)
VALUES (:runKey, :orderId, :payload)
ON CONFLICT (run_key, order_id)
DO UPDATE SET csv_payload = EXCLUDED.csv_payload;
```

After the manager step succeeds, the merge step runs **sequentially**, reading:

```sql
SELECT order_id, csv_payload
FROM export_stage
WHERE run_key = :runKey
ORDER BY order_id ASC;
```

Then write a temporary file, flush/close, verify checksum/count, and **publish** using a mechanism appropriate for your filesystem/object store. Publish only when the file is complete; retrying the merge step must never append onto an already-published file.

```java
@Bean
Job orderedExportJob(
        JobRepository jobRepository,
        Step managerStep,
        Step mergeStep) {

    return new JobBuilder("orderedExportJob", jobRepository)
            .start(managerStep)
            .next(mergeStep)
            .build();
}
```

**Correctness conditions for this pattern:**

1. Partitioning creates **complete and non-overlapping** slices over a fixed snapshot; data within a partition is not missed due to mutations during execution.
2. Staging neither drops records nor creates duplicate output; every row is scoped by `run_key`.
3. `mergeStep` uses a unique sort key matching the required output sort direction.
4. If any partition fails, the job must not publish a partial file as a successful output.
5. Staging cleanup happens only after publish and verification; do not delete early if rollback/restart still depends on staging data.

### Optimizing for Very Large Datasets

When handling hundreds of millions of records, a global post-write sort can become a new bottleneck. There are three options:

- **Range partition on the same sort key:** each worker produces its own sorted file for its range; the merge step concatenates sequentially in `fromId ASC` order. You must verify all ranges are non-overlapping.
- **K-way merge:** when each worker produces a sorted stream whose key ranges overlap, read the head element from each stream using a min-heap, emit the smallest, and pull the next element from that stream. Memory is approximately `O(P)` elements for `P` streams; computational complexity is approximately `O(N log P)`.
- **Push sorting to the DB:** a staging table indexed by `(run_key, order_id)` supports ordered reads. Measure the actual query plan, I/O, spill-to-disk, connection pool, and throughput; this is simpler but can concentrate load.

Never attempt to produce ordered output by letting multiple workers race to write to the same stream and “hoping” workers finish in partition-name order.

## 6. When Must Ordering Be Enforced During Processing Itself?

Staging + merge only solves **final output order**. It does not fit cases where each action creates irreversible side effects, such as:

- Posting ledger entries that depend on the balance after the preceding entry.
- Emitting events to an external system where `event_seq` must increase per customer.
- Adjusting inventory where an “inbound” event must precede the corresponding “outbound” event.
- Sending version-conditioned state update commands for the same entity.

For these cases, there are three strategies:

| Strategy | Guarantee | Trade-off |
| --- | --- | --- |
| **Serialize by business key** | Events with the same key go to the same partition/consumer, process sequentially, and check sequence | “Hot” keys can bottleneck; partition count must remain stable |
| **Separate compute and ordered commit** | Compute independent parts in parallel; commit/publish in a defined sequence | Needs coordinator, buffers, and backpressure |
| **Run entirely sequentially** | Simplest way to enforce strict global ordering | Lower throughput; fits when logic has genuine global dependencies |

**Per-account serialization example:** For `account_id = 42`, a worker may apply `seq = 101` only after `seq = 100` has committed successfully. If two transactions with the same `account_id` reach two different workers, you need a lock/sequence gate at the write site or a redesigned partitioning scheme. `ORDER BY` inside each worker is insufficient if the same key is split across multiple workers.

Optimistic concurrency checks can be used:

```sql
UPDATE account_state
SET balance = :nextBalance,
    last_event_seq = :nextSeq
WHERE account_id = :accountId
  AND last_event_seq = :expectedPrevSeq;
```

If 0 rows are updated, distinguish between a **duplicate event**, an **early/gap event**, or a **concurrent write**, and handle per business policy. The example above only illustrates the sequence guard: computing `nextBalance`, transaction boundaries, and event history must also be guaranteed atomic; never assume “0 rows = retry indefinitely”.

## 7. Restart, Retry, and Ordering

Some discrepancies appear only when a job fails and restarts:

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| `partition-2` finishes before `partition-1` fails | Side effects for larger IDs already occurred before smaller IDs | Use only if side effects are independent; for global output, defer publish until merge |
| Restart re-runs failed partitions | Already-completed partitions may not re-run | Do not rely on rerun order to construct output order; read metadata and staging |
| `gridSize` changes between runs | Range/hash partitioning changes, checkpoints no longer align | Keep partition version/policy fixed per `JobInstance` |
| Remote messages are redelivered | Same partition/record can cause repeated side effects | Idempotency keys, unique constraints, current-state verification, and retry policy |
| Input dataset receives inserts/updates mid-run | Paging/partition boundaries can drop or duplicate records | Snapshots/watermarks, proper isolation, keyset paging, and late-data handling rules |
| Merge fails when export file is nearly finished | Partial file might be misread by consumers | Write to a temporary name, publish atomically if storage supports it, or use a verified manifest/pointer |

`StepExecutionSplitter` is designed to support restarts and distinguish which `StepExecution`s must be re-executed. **Restartability protects execution metadata; it does not automatically guarantee business ordering or exactly-once side effects in external systems.**

In remote partitioning, replies/broker deliveries can also arrive out of order. Therefore, identify records by **business key + sequence** or **run key + record ID**, never using “message arrival order” as a sort key.

## 8. Testing Ordering Under Realistic Concurrency

Do not run just a single test on tiny data. Create tests that intentionally force workers to finish out of order: make higher-ID partitions sleep less, lower-ID partitions run slower, inject retries, and kill a worker mid-chunk.

### 8.1. Invariants to Verify

- **Complete and unique:** the output ID set equals the target input ID set; no omissions or duplicates.
- **Globally ordered (if required):** for every two consecutive rows, `(sort_key, id)` is non-decreasing with a deterministic tie-breaker.
- **Ordered per key (if required):** `event_seq` for each `account_id` increases per rules, with no disallowed gaps.
- **Isolated across runs:** staging data from two different `run_key`s never mixes.
- **Restart-safe:** output after restart matches a clean single run (in record set and ordering), without needing identical timestamps or partition completion order.

### 8.2. Recommended Test Suite

1. Generate 10,000 records, intentionally shuffling insert order and including duplicate sort keys with distinct IDs.
2. Run with `gridSize=1, 2, 4, 8` and varying fast/slow worker pools; compare business outputs.
3. Intentionally make `partition-0` slow and `partition-3` fast; verify the final file is still properly sorted.
4. Throw an exception mid-chunk and restart the same `JobInstance`; reconcile counts, checksums, and unique keys.
5. For messaging systems, send duplicate/reordered replies and verify idempotent handling and timeouts.
6. Insert new input data mid-run; verify snapshot/watermark rules.
7. Run two jobs concurrently with different `run_key`s and verify staging/output isolation.

Simultaneously measure `elapsed time`, p95/p99 per-partition duration, queue lag, commit latency, DB lock waits, staging size, merge duration, and retry counts. If the merge step dominates total runtime, adding more workers may no longer improve throughput.

## 9. Decision Matrix

| Business Requirement | Appropriate Architecture | What Must Be Protected |
| --- | --- | --- |
| Independent updates by primary key, ordered output not needed | Parallel partitioning, idempotent writer | Exact record set, avoiding duplicates and lock contention |
| Final report must be globally sorted | Partition → staging → merge/sort | Completion barrier, unique sort key, atomic publish |
| Output file sorted by range-splittable key | Range partition → separate sorted files → range-ordered concat | Non-overlapping ranges, per-file sorting, verified manifest |
| Events must follow order per customer/account | Business-key affinity + sequential worker + sequence guard | Never split same key, checkpoints, and gap handling |
| Every operation depends on prior result across all data | Sequential step or commit coordinator | Preserve business order, cap parallelism where useful |
| Heavy parallel computation needed alongside sequenced output | Parallel compute + ordered commit/publish | Bounded buffers, backpressure, retries, deadlock avoidance |

### Pre-Production Checklist

- [ ] Defined explicitly **at which level** ordering is guaranteed, with which **sort key and tie-breaker**.
- [ ] Partition boundaries, snapshots, and partition names stay stable across restarts.
- [ ] Map order, partition names, and queue delivery order are never treated as business order.
- [ ] No asynchronous writer inadvertently reorders events sharing the same key.
- [ ] Every side effect has idempotency or explicit replay protection.
- [ ] If global output order is required, publish happens only after all partitions succeed and merge is verified.
- [ ] Tests cover out-of-order completion, restarts, duplicate messages, skew, and late-arriving data.
- [ ] Metrics/alerts exist for slow partitions, barrier and merge durations, queue lag, and ordering/sequence-gap errors.

## References

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): `PartitionStep`, `PartitionHandler`, `Partitioner`, `gridSize`, and restarts.
- [Spring Batch 5.2 API — StepExecutionSplitter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/StepExecutionSplitter.html): how `StepExecution` sets are generated and partition count hints.
- [Spring Batch Reference — Spring Batch Architecture](https://docs.spring.io/spring-batch/reference/spring-batch-architecture.html): requirements for avoiding resource contention during parallel processing.

**Remember:** **Partitioning is a tool for splitting and running work in parallel, not an ordering mechanism**. To achieve high speed while staying correct, keep ordering within the narrowest scope the business genuinely requires (typically the business key); when global output order is needed, place an explicit merge step after partitions succeed.
