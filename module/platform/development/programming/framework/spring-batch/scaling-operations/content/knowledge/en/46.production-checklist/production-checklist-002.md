# Thread Safety Verified Before Running Spring Batch in Production

A Spring Batch job can run correctly when processing sequentially yet **read corrupt data, drop records, write duplicates, or fail to restart** once multiple threads are enabled. Failures do not necessarily surface as exceptions: race conditions may simply skew counts, ordering, or checkpoints. Therefore, the **"Thread safety verified"** item on a production checklist can only be marked complete when there is evidence that every component and shared state is safe under the **actual scaling model** being deployed.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, large workloads can be scaled using multi-threaded steps, parallel steps, partitioning, remote partitioning, or remote chunking. This guide provides a review workflow, Java examples, load-testing methods, and acceptance criteria so the system increases throughput while preserving data correctness, retry/restart capability, and operability.

## 1. What Does Thread Safety Mean in a Batch Job?

**Thread-safe** means that when multiple threads access an object according to its supported contract, the program preserves object invariants and produces valid results. In Spring Batch, this must be examined across **three distinct layers**:

1. **Java objects:** whether mutable fields are read/written by multiple threads, whether unsafe data structures are used, or whether libraries lack concurrent access support.
2. **Batch processing state:** whether cursors, file positions, page offsets, `ExecutionContext`, committed item counts, and restart metadata are managed consistently.
3. **Resources and side effects:** whether connections, transactions, output files, DB locks, APIs, message brokers, and target data hold up when multiple workers run concurrently.

Code can be **safe at the Java level yet still wrong at the business level**. For example, using an `AtomicLong` to generate sequence numbers across 8 threads prevents a race on the counter variable, but those sequence numbers are not guaranteed to match input order, survive crashes, or align with checkpoints. Similarly, a writer using a `ConcurrentHashMap` that is safe for individual map operations can still insert duplicates into a database without unique constraints and a proper retry protocol.

### Example of a Subtle Bug

A singleton `ItemProcessor` holds `currentCustomerId` and `runningTotal` fields to accumulate totals per customer. On a sequential Step, the code may produce right answers if the input is sorted. Once multiple threads are enabled:

- Thread A sets `currentCustomerId = 100`.
- Thread B sets `currentCustomerId = 200`.
- Thread A adds customer 100's amount into the total currently associated with customer 200.
- The job may still report `COMPLETED`, yet the data is corrupted.

**The proper fix** depends on business logic: turn the processor into a stateless per-item transformation, partition data by customer key with non-overlapping boundaries, or perform aggregation in a synchronized, transaction-controlled step. Simply placing `synchronized` around the method may hide the race while serializing processing, and still fails to solve ordering or checkpoint issues.

## 2. Identify the Exact Parallel Execution Model

Before auditing each bean, answer: **what is actually running concurrently?** Different models have different sharing scopes.

| Model | Concurrent Execution Unit | Key Points to Inspect |
| --- | --- | --- |
| **Multi-threaded step** | Multiple chunks within the **same `StepExecution`** | Reader/processor/writer callbacks can be invoked concurrently; checkpoint state and processing order require special scrutiny |
| **Parallel steps** | Multiple `StepExecution` instances of different Steps | Singleton beans, files, DB tables, business keys, pools, and listeners may be shared across Steps |
| **Local partitioning** | Multiple worker `StepExecution` instances, usually on threads in the same JVM | Dedicated reader/writer created per partition; non-overlapping data, independent state/checkpoints; singletons can still be shared |
| **Remote partitioning** | Worker Steps running across multiple processes/nodes | Worker independence, partition assignment, redelivery, JobRepository state, side effects, and idempotency |
| **Remote chunking** | Chunks sent over messaging to workers | Re-delivery, duplicate messages, result ordering, retries, and safety under concurrent message processing |

**A common misconception:** `@StepScope` means **one instance per `StepExecution`**, not one instance per thread. In a multi-threaded step, multiple threads share the same step-scoped bean because they belong to the same `StepExecution`. In partitioning, each worker partition normally has its own `StepExecution`, making `@StepScope` appropriate for creating a dedicated stateful reader per partition.

```mermaid
flowchart TB
    A["Choose scaling strategy"] --> B{"Execution model?"}
    B -->|"Multi-threaded step"| C["Same StepExecution\nAudit callbacks and shared state"]
    B -->|"Parallel steps"| D["Multiple StepExecutions\nAudit singletons and overlapping resources"]
    B -->|"Partitioning"| E["Per-partition StepExecution\nAudit StepScope and data boundaries"]
    B -->|"Remote worker"| F["Multiple processes/messages\nAudit redelivery and idempotency"]
    C --> G["Concurrency + restart + reconciliation tests"]
    D --> G
    E --> G
    F --> G
```

Do not conclude a component is safe simply because one 8-thread benchmark did not throw an exception. Thread safety must be evaluated through **component contracts, state design, and testing with data reconciliation**.

## 3. Map Objects and Shared State

For each Step, build an inventory table covering every bean in the processing pipeline: `ItemReader`, `ItemProcessor`, `ItemWriter`, `ItemStream`, listeners, services, clients, transaction helpers, caches, custom loggers, and coordination components.

| Component | Signals to Inspect | Common Remedies |
| --- | --- | --- |
| Reader with cursor/offset/page index | `read()` mutates internal position; `open/update/close` manage checkpoints | One reader per partition; or use an appropriate synchronized solution after assessing restart limitations |
| Processor with mutable fields | Counters, accumulators, parsers, collections, `lastProcessedId` fields | Make stateless; use immutable value objects or partition-isolated state |
| Writer holding buffers/caches | Pending flush lists, file writers, session/connection objects | Concurrency-safe writer or one writer per partition; flush/commit aligned with transactions |
| Singleton service | Mutable lists/maps, mutable formatters, temporary per-request state | Keep no per-item state on singletons; use thread-safe structures and verify business atomicity |
| Listener/interceptor | May be called from multiple threads within a Step | Thread-safe timers/counters; never write shared fields without synchronization |
| `ExecutionContext` | Holds offset/last ID or checkpoint data | Let Batch lifecycle manage it; avoid multiple threads mutating the same key with ordering assumptions |
| Database client | A `DataSource` pool is typically shareable; a specific `Connection` / cursor must not be shared arbitrarily | Acquire connection per transaction; check pool sizing and isolation |
| File/output destination | Multiple workers writing to the same file, object key, or target table | Separate files per partition then merge, or a proven concurrency-safe write mechanism |
| Message/API client | Client library concurrency contract; timeouts/retries | Verify client contract, idempotency keys, rate limits, and in-flight caps |

In the audit table, do not just write "thread-safe: yes/no". Document **why**: class/bean scope, callers, max threads, which fields are mutable, crash behavior, and test evidence or API documentation. Whenever a library's thread-safety contract cannot be confirmed, treat it as an open issue.

### Mandatory Questions for Every Component

1. **Who owns the state?** Is state scoped to an item, chunk, thread, StepExecution, JobExecution, or the entire application?
2. **Are there write paths from multiple threads?** Include main callbacks, listeners, retries, skips, timers, and shutdown hooks.
3. **Does the transformation depend on order?** If so, does the parallel model preserve that order?
4. **Is the state a checkpoint?** If a crash happens after commit or rollback, does the value persisted in `ExecutionContext` still accurately represent progress?
5. **Which side effects are covered by the transaction?** DB writes, files, HTTP calls, and messages may follow different commit protocols.
6. **Is the target destination idempotent?** When the same item/chunk is re-executed, will results be duplicated?

## 4. Distinguish Stateless, Immutable, and Thread-Safe

The most effective way to reduce risk is designing the processing pipeline as a **stateless** transformation: output depends solely on input data and immutable configuration, never on fields written by previous invocations.

### Example of a Concurrency-Safe Processor

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import org.springframework.batch.item.ItemProcessor;

record RawOrder(long id, String orderDate, BigDecimal amount) {}
record NormalizedOrder(long id, LocalDate date, BigDecimal amount) {}

public final class NormalizeOrderProcessor
        implements ItemProcessor<RawOrder, NormalizedOrder> {

    // DateTimeFormatter is immutable and safe for concurrent use.
    private static final DateTimeFormatter DATE_FORMAT =
            DateTimeFormatter.ISO_LOCAL_DATE;

    @Override
    public NormalizedOrder process(RawOrder input) {
        LocalDate date = LocalDate.parse(input.orderDate(), DATE_FORMAT);
        return new NormalizedOrder(
                input.id(),
                date,
                input.amount()
        );
    }
}
```

Each invocation produces a new output value; no fields change between `process()` calls. Both `record` and `BigDecimal` in this example are immutable. To declare the entire processor safe, you must still audit any dependencies called inside it (such as custom formatters, repositories, or caches).

### Anti-Pattern Example

```java
import java.text.SimpleDateFormat;
import java.util.Date;
import org.springframework.batch.item.ItemProcessor;

public final class UnsafeDateProcessor implements ItemProcessor<String, Date> {
    private final SimpleDateFormat parser =
            new SimpleDateFormat("yyyy-MM-dd");

    @Override
    public Date process(String input) throws Exception {
        return parser.parse(input);
    }
}
```

`SimpleDateFormat` holds mutable internal state and is not designed to be shared across threads. A singleton processor like this can silently corrupt parsed dates or throw unexpected exceptions under concurrency. Replace it with `DateTimeFormatter`, or instantiate a dedicated parser per call if needed.

**Note:** `synchronized` only guards the synchronized block and can degrade throughput. It does not automatically fix shared mutable state in other dependencies, transaction correctness, ordering, or checkpoints. `ThreadLocal` can isolate certain per-thread data, but risks state leaks when thread pools reuse threads, and it does not replace `StepExecution` or Batch context.

## 5. Audit ItemReader and Checkpoint Mechanisms

Readers are one of the biggest sources of bugs when enabling a multi-threaded step because many implementations maintain state such as cursors, row counts, page numbers, or file positions.

### 5.1. Safe Sequential Reading Does Not Mean Safe Parallel Reading

Points to examine against the actual implementation:

- Does the reader hold a `ResultSet`/cursor, `currentItemCount`, or iterator?
- Can `read()` calls overlap across threads?
- When are `ItemStream.open()`, `update()`, and `close()` invoked relative to `read()` calls?
- What state is written to `ExecutionContext`, and does that state match the **actually committed data**?
- If an item is read ahead and its chunk rolls back, will a restart re-read the exact set of uncommitted items?

A decorator such as `SynchronizedItemStreamReader` can serialize `read()` access for a compatible delegate, but **must not be assumed to guarantee restartability** in a multi-threaded step. The order in which items are read and the order in which chunks complete and commit can diverge; a read-position checkpoint does not necessarily describe all committed items accurately. Spring Batch documentation also warns about restart limitations when using synchronized readers in this execution model. Restart behavior must be proven via mid-run failure tests.

### 5.2. Partition Readers with Isolated State

With non-overlapping partitioned data, each worker Step can receive its own input slice and dedicated reader. Spring Batch 5+ example:

```java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<RawOrder> partitionReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['bucketId']}") Integer bucketId) {

    return new JdbcCursorItemReaderBuilder<RawOrder>()
            .name("partitionReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, order_date, amount
                FROM staging_orders
                WHERE batch_id = ? AND bucket_id = ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchId);
                ps.setInt(2, bucketId);
            })
            .rowMapper((rs, rowNum) -> new RawOrder(
                    rs.getLong("id"),
                    rs.getString("order_date"),
                    rs.getBigDecimal("amount")
            ))
            .saveState(true)
            .build();
}
```

This snippet is an example bean configuration assuming `RawOrder` is declared and the staging table already contains `bucket_id`. `@StepScope` creates one reader per **worker StepExecution**, giving each partition isolated state in local or remote partitioning. For correct restarts, you must still ensure:

- Each bucket's data range is **disjoint** and covers the entire batch.
- `batchId`, bucket count, hash rule, and data snapshot remain unchanged across restarts of the job instance.
- `ORDER BY id` uses a deterministic key that is unique within the read scope.
- The source data does not undergo inserts/deletes that shift checkpoint positions during execution or restart; otherwise, consider key-based checkpoints or a work-coordination table.

**Do not apply this reasoning to a multi-threaded step simply by adding `@StepScope`:** multiple threads in the same StepExecution still share the same reader.

## 6. Audit ItemProcessor, ItemWriter, and Listeners

### ItemProcessor

For processors, prefer:

- Using only local variables inside `process()` and immutable/thread-safe dependencies.
- Never storing `lastItem`, `currentTenant`, buffers, or running totals on a singleton processor accessed by multiple threads.
- When calling APIs, capping concurrency, timeouts, and retries; the client library may be thread-safe while the target API still enforces rate limits.
- Filtering by returning `null` must be independent of ordering or state from prior calls, unless explicitly protected by design.

### ItemWriter

Writers must be checked for both Java API safety and side effects:

- Does it hold mutable buffers, file writers, streams, or sessions shared across threads?
- Can two chunks write the same business key or the same file segment?
- Is there an idempotency mechanism or unique constraint when retrying after an ambiguous commit error?
- Are DB transactions configured properly, and are there non-transactional side effects (HTTP, files, queues)?
- Does synchronizing the writer accidentally serialize the entire Step or create lock contention?

For example, 8 workers upserting into a summary table by `account_id` may contend on locks or overwrite logic if updates rely on previously read values. An atomic SQL statement, pessimistic/optimistic locking, or partitioning by account may be necessary depending on the problem. `synchronized` inside one JVM provides no protection once workers span multiple JVMs.

### Listeners and Helpers

Callbacks such as `ItemReadListener`, `ItemProcessListener`, `ItemWriteListener`, or `ChunkListener` can run on threads involved in chunk processing. Avoid writing to unsynchronized `ArrayList`, `HashMap`, `long++` counters, or mutable singleton beans. For metrics, use thread-safe library counters/timers; never treat in-memory custom counters as crash-recoverable data.

An `AtomicLong` counting callback invocations **may be safe for basic counting**, but remains an in-memory counter only. It does not represent committed items, does not survive restarts, and does not replace `StepExecution.readCount`, `writeCount`, or target-side reconciliation.

## 7. Distinguish Database Safety from Bean Safety

In many Spring applications, a `DataSource`/connection pool bean is shared by design; that is very different from **sharing a specific `Connection`, `ResultSet`, `EntityManager`, or mutable cursor** across workers.

Checklist items to verify:

| Check Item | Why It Matters |
| --- | --- |
| Transactions created properly per chunk and execution thread | Transaction state is typically bound to the execution context; never pass connections/sessions arbitrarily across threads |
| Each worker uses an independent reader/cursor | Prevents contention on read positions and lifecycle |
| Connection pool sized for all concurrent Steps/workers | If the pool is exhausted, all workers wait or time out even when Java code is thread-safe |
| Lock/isolation level matches business requirements | Prevents lost updates, deadlocks, and unexpected phantom/snapshot reads |
| Indexed queries and clean data partitioning | Multiple workers re-scanning the same data can saturate the DB |
| Business keys/unique constraints on target data | Prevents duplicate writes on retry, restart, or message redelivery |

For example, a job with 12 concurrent partitions where each uses a connection for cursor reading plus connections for write transactions or metadata: **never assume a 12-connection pool is enough**; measure peak concurrent connections, connection wait times, and actual access flows across JobRepository, writers, and readers.

Cap executors, database pools, and API concurrency according to shared system limits. A thread-safe code path pushing 200 threads onto a database that handles 20 connections creates overload rather than extra throughput.

## 8. Checks by Scaling Architecture

### 8.1. Multi-Threaded Step

This model requires the greatest care with stateful readers. Threads processing different chunks can invoke the reader, processor, writer, and listeners of the same StepExecution.

**Verification criteria:**

1. Does the reader support concurrent access or have a proper serialization mechanism?
2. Can reading an item ahead and committing a different chunk earlier corrupt the checkpoint?
3. Are the shared writer and processor genuinely reentrant?
4. Is there any dependency on item order or commit order?
5. After restart, is the target item set exact when some chunks committed and others were in flight?

If items 2 and 5 cannot be proven with your current reader, consider **fixed-range partitioning** or another distribution model with clear restart semantics.

### 8.2. Parallel Steps

Each Step has its own StepExecution, yet Steps may still share a singleton repository, output file, service, or database table. Steps need clear input/output boundaries and data constraints.

**Failure example:** two Steps writing to the same CSV file through a singleton writer without ordering coordination can interleave lines or produce incomplete output. An easier-to-verify approach is having each Step write a separate file, followed by a merge step once both complete successfully.

### 8.3. Local Partitioning

Each worker partition should have isolated reader/writer state, non-overlapping inputs, and stable partition names so Spring Batch can re-associate state on restart.

**Example:** partitioning via `floorMod(hash(orderId), 32)`. The 32 buckets form the logical work units, while 8 threads control concurrency. Even with 8 threads, each bucket must map consistently using the same key, algorithm, and bucket count throughout the job instance's lifecycle.

Force a failure in one bucket and restart to verify that only the required work is re-processed and outputs are not duplicated. Assigning an item to a single partition **does not** guarantee single callback execution: rollbacks and retries can still replay it.

### 8.4. Remote Partitioning and Remote Chunking

When distributing work across multiple JVMs:

- In-process `synchronized`/`ReentrantLock` no longer protects data across different processes.
- Messages can be redelivered after timeouts or ack failures; understand broker/orchestrator delivery semantics.
- Workers must run compatible configurations and logic, with explicit idempotency/unique keys.
- Cap in-flight messages/partitions and queue backlog, and monitor bottlenecks per worker.
- Verify job/partition state and final output after restarts, worker crashes, or network partitions.

**Principle:** JVM-level thread safety is a **necessary condition for several models**, while distributed correctness also depends on data immutability, transactions, message delivery semantics, idempotency, and reconciliation.

## 9. Pre-Production Thread Safety Testing Strategy

Code review alone is insufficient. Assumptions must be tested under concurrent load and deliberate fault injection on a representative test dataset isolated from production.

### 9.1. Prepare a Reconcilable Dataset

Build a fixed input dataset containing:

- Unique item keys, evenly distributed plus several "hot" keys.
- Valid records, filtered records, and records triggering retry/skip policies.
- Business fields suitable for independent sums/checksums to detect discrepancies.
- Stable IDs on every record so missing, duplicate, or mismatched items can be traced.

Expected outputs should come from an **independent oracle**, such as a trusted sequential run or reference computation. Never validate data accuracy solely from `BatchStatus.COMPLETED`.

### 9.2. Run a Concurrency Test Matrix

| Test Case | Condition | What Must Be Proven |
| --- | --- | --- |
| Baseline | 1 worker, fixed dataset | Correctness and reference throughput |
| Low concurrency | 2–4 workers | Results match baseline, no sharing bugs appear |
| Target concurrency | Planned production thread/partition count | No missing/duplicate items, resources within limits |
| Burst or controlled overload | Higher concurrency, slow DB/API waits | System signals overload cleanly without corrupting data |
| Retry/rollback | Intentional failures in processor/writer | Final output dataset matches retry/skip policies |
| Restart | Kill job/worker mid-run then restart | Checkpoints and outputs match expectations |
| Message redelivery | For distributed architectures | Duplicate deliveries produce no duplicate side effects |
| Repeated runs | Launch fresh jobs on equivalent snapshots | No flaky failures, no resource leaks |

In concurrency tests, synchronize thread start times using `CountDownLatch` or `CyclicBarrier` to increase the likelihood of overlapping operations. Isolated ad-hoc tests **do not prove absolute absence of races**; combine code review, API contracts, repeated stress tests, and data reconciliation.

### 9.3. Reconcile Results

Suppose the input has N items with unique keys, K items filtered by business rules, and S items skipped by policy. For a simple workload where each valid item yields one output, the expected output count is:

\[
N_{\text{output}} = N - K - S
\]

This formula holds only when each item is counted once across sets, there is no output fan-out or aggregation, and there are no other side effects. For ETL jobs with joins, aggregations, or one-to-many outputs, define custom verification rules.

Numbers to reconcile:

- Unique input keys vs. unique output keys; missing or unexpected keys.
- Duplicate business keys in the output dataset.
- Group-level totals for amounts, quantities, or checksums.
- `StepExecution` `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`, interpreted accurately in the presence of retries.
- Actual callback invocation counts, failures, and retries, measured separately from committed item counts.

**Never infer thread safety from total row counts alone:** two swapped items or one miscalculated record can still leave the total row count intact.

### 9.4. Inject Faults at Difficult Boundaries

Test failures across multiple points:

1. After reading an item but before the processor finishes.
2. While the writer is executing.
3. After a non-transactional side effect but before updating the checkpoint.
4. Immediately before or after a chunk commit.
5. When one partition has finished while another is still running.
6. When the manager, worker JVM, or broker loses connectivity.

For each fault test, inspect `JobRepository` state, the final output dataset, and restart behavior. Bugs that occur only during out-of-order commits or rollbacks are typically missed if you only test the happy path.

## 10. Measure Contention and the Cost of Thread Safety

A synchronization change that makes code safe can also erase scaling gains. For example, locking all `read()` and `write()` calls on a single monitor can leave 16 threads spending most of their time waiting.

Metrics to observe over the same time window:

| Metric | Used to Detect |
| --- | --- |
| Wall-clock time and throughput (items/s) | Actual speedup gained by adding threads/partitions |
| CPU usage, GC pauses, allocation rate | CPU saturation or memory pressure |
| Thread states, blocked/waited time, lock contention | Threads waiting on monitors/locks instead of doing work |
| Reader/processor/writer latency | Which stage dominates runtime and whether it degrades as concurrency grows |
| Queue wait, active workers, rejected tasks | Backpressure or executor bottlenecks |
| DB connection waits, deadlocks, lock waits, commit latency | Bottlenecks outside the JVM |
| Retries, skips, rollbacks, restart states | Correctness under failure and reprocessing cost |
| Data reconciliation (missing/duplicate/mismatch) | Whether business outputs remain accurate |

**Distinguish cumulative time from wall-clock time:** when 8 threads run concurrently, the sum of per-call processor durations can exceed total Step wall-clock duration. This is normal; do not divide summed timers by wall-clock time to claim a Step's percentage share in parallel execution.

If throughput stops scaling from 4 to 8 threads, check CPU, database, connection pools, and locks—do not blindly blame Java thread-safety overhead. Conversely, higher throughput does not mean data is valid; reconciliation is still mandatory.

## 11. Production Assessment Template

Use this table during reviews before enabling scaling features. Every row requires verifiable **evidence** (PRs, test results, dashboards, logs, docs, or reconciliation queries). Never mark PASS based only on "we used `@StepScope`".

| Category | PASS Criterion | Evidence to Retain |
| --- | --- | --- |
| Execution model | Exact multi-thread/parallel/partition/remote type and concurrency caps documented | Step config, executor config, topology diagram |
| Reader state | No unsafe shared state; checkpoints remain valid after failure | Code review, restart test with uncommitted chunk |
| Processor | Stateless or shared state fully protected | Field/dependency review, stress test results |
| Writer | Thread-safe by contract or isolated instances; duplicate-safe output | Code review, unique keys, retry tests |
| Bean scopes | `@StepScope`/singleton/`@JobScope` match actual state ownership | Bean list and actual `StepExecution` scopes |
| Listeners & metrics | No unsafe shared mutable state; metrics handle concurrency | Listener review, logs, and dashboards |
| Partition data | Every item maps to a valid, non-overlapping range on a stable snapshot | Partition predicates, per-partition counts/checksums |
| Transactions | No unsafe connection/session sharing; deterministic commit/rollback | Transaction config, commit-boundary fault tests |
| Retry/restart | Re-runs cause no missing/duplicate records or wrong business totals | Crash/restart test report and reconciliation |
| Remote delivery (if used) | Duplicates/redeliveries handled cleanly | Redelivery test, idempotency design |
| Resource limits | Total workers/pools/connections within measured bounds | Load tests, pool waits, CPU, DB metrics |
| Rollback plan | Ability to disable scaling and re-run safely | Runbook, fallback to verified configuration |

### Final Verification Checklist

- [ ] Every `StepExecution` and concurrent callback path is clearly identified.
- [ ] Mutable fields across readers, processors, writers, listeners, and shared dependencies are audited.
- [ ] `@StepScope` is not confused with one instance per thread.
- [ ] Stateful readers use the proper scope; checkpoints are tested across rollbacks and restarts.
- [ ] Mutable `Connection`, `ResultSet`, `EntityManager`, or file handles are not shared arbitrarily.
- [ ] Writers enforce idempotency/unique constraints aligned with retries and message sources.
- [ ] Source partitions are verified non-overlapping and maintain the same snapshot on restart.
- [ ] Outputs are reconciled against baseline/business specs at target concurrency.
- [ ] Faults are actively injected after side effects, mid-commit, and during worker crashes.
- [ ] Throughput, lock contention, DB waits, GC, and backlogs are measured.
- [ ] PASS evidence and an accountable owner are recorded for every item.
- [ ] Rollout halt criteria are defined in case data anomalies appear.

## 12. Release Blockers and Handling Discovered Bugs

**Do not mark "Thread safety verified" complete** if any of these conditions remain:

- A mutable reader is shared across threads without a safety contract or restart verification.
- Mutable fields exist in a singleton processor/writer/listener without clear ownership.
- Partitions can process the same item or write the same key without protection.
- Retries or restarts produce duplicate/missing data or alter business totals.
- Output cannot be reconciled, or logs/tracing cannot pinpoint a failing partition.
- Higher concurrency triggers sustained deadlocks/timeouts, pool exhaustion, or data corruption under realistic load.

When an issue is detected during rollout:

1. **Halt new job launches or reduce concurrency** according to the runbook and orchestration controls.
2. Capture `jobExecutionId`, `StepExecution`, concurrency config, input snapshot, and committed data state.
3. Reconcile the target dataset and identify work needing reprocessing; never trigger repeated restarts without confirming whether the writer is idempotent.
4. Fall back to a verified safe configuration if possible, and remediate inconsistent data per business procedures.
5. Add a reproducing test, fix the root cause, and test both happy and failure paths before rolling out again.

Lowering concurrency mitigates risk during incident response, **not proof** that a race condition has been fixed.

## 13. Example Go/No-Go Decision

A job importing 10 million transactions runs with local partitioning: 32 buckets, 8 concurrent workers. Before release, the team has:

- A `@StepScope` reader dedicated per partition using fixed `batchId` and `bucketId`; all buckets cover disjoint data ranges.
- A stateless processor; a writer performing upserts by unique business key, verified under rollbacks and retries.
- Tests with 1, 4, and 8 workers producing identical key counts and business checksums, with zero missing or duplicate records.
- A kill test terminating a worker mid-write, where final post-restart data matches the baseline.
- Metrics confirming database pool usage and lock waits remain within operational thresholds.

When this evidence matches the exact code, dataset, and configuration slated for release, the thread safety check can be marked **PASS with evidence**, while continuing monitoring during rollout.

Conversely, if a singleton writer maintains a shared `ArrayList` buffer without synchronization or crash/restart testing, then even if 8 workers run 3x faster, the decision remains **NO-GO** for production until fixed and proven correct.

## 14. Self-Check Questions

1. Why does `@StepScope` not automatically make a reader safe in a multi-threaded step?
2. Can an `AtomicLong` counting processed items replace a Spring Batch checkpoint? Why or why not?
3. Parallel steps share a singleton service holding a `currentTenant` field. Where is the risk?
4. In partitioning, data ranges are disjoint, but the writer calls an API without an idempotency key. What happens if a worker crashes right after the side effect?
5. A processor uses `SimpleDateFormat` as a singleton field. Refactor it to be stateless and explain why.
6. Why must you test mid-commit failures and compare business checksums rather than merely checking `BatchStatus.COMPLETED`?
7. If scaling from 8 to 16 workers yields no throughput gain while DB lock waits rise, how do you diagnose and resolve it?

**Remember:** thread safety in Spring Batch Scaling Operations must be evaluated across **beans, Batch state, data, and transactions**, matching the exact parallel execution model deployed. Marking "verified" requires code review, stress/restart testing, data reconciliation, and resource metrics. Deploy only when higher speed preserves data integrity and fault recovery.
