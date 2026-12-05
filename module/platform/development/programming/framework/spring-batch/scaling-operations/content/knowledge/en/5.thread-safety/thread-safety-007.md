# Shared Mutable State in Jobs: Identification and Safe Handling

## Lesson Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch for large data workloads using **multi-threaded steps, parallel steps, partitioning, and distributed models**, while ensuring thread safety, retry/restart reliability, and operations matched to real resource capacity. This lesson belongs to the **Thread Safety** chapter and focuses on **shared mutable state in a Job**: state that can be accessed and modified concurrently by multiple threads or multiple job executions.

After this lesson, you will be able to:

- Identify where shared mutable state appears in Spring Batch: singleton beans, readers/writers, processors, listeners, caches, counters, `ExecutionContext`, and external resources.
- Distinguish **thread safety**, **job isolation**, **transaction safety**, and **restartability**; satisfying one property does not automatically guarantee the others.
- Analyze data races, lost updates, visibility issues, stale state, and cross-contamination between two concurrent `JobExecution`s.
- Choose the appropriate fix: immutable data, stateless components, `@StepScope`, partitioning by business key, staging tables with unique keys, or synchronization at the right scope.
- Test multi-threaded steps, parallel steps, partitioning, and restarts under realistic concurrency rather than relying solely on sequential unit tests.

> **Scope:** Java examples target **Spring Batch 5.2.x** and Spring Framework 6.x. Points concerning `@JobScope` and `@StepScope` follow the official documentation for the 5.2 line. For Spring Batch 6.x or newer concurrency models, check the documentation for your exact version before applying configuration.

## 1. What Is Shared Mutable State?

An object has **mutable state** if its internal values can change after initialization. State becomes **shared** when two or more independent execution contexts can access the same object or mutable data.

For example: a singleton `@Component` with field `long totalProcessed` where two parallel steps concurrently execute `totalProcessed++`. Both threads may read the same value, compute the same new value, and overwrite each other; the final count ends up smaller than the actual number of items.

```java
@Component
public class UnsafeJobStats {
    private long processedCount = 0L;
    private String currentRunKey;

    public void begin(String runKey) {
        currentRunKey = runKey;
        processedCount = 0L;
    }

    public void record() {
        processedCount++; // Non-atomic read-modify-write.
    }

    public long getProcessedCount() {
        return processedCount;
    }

    public String getCurrentRunKey() {
        return currentRunKey;
    }
}
```

Failure scenario:

1. Job A calls `begin("run-A")` and processes 5,000 records.
2. Job B launches in the same application, calls `begin("run-B")`, and resets the shared counter to 0.
3. Workers from A and B interleave calls to `record()`, updating the exact same field.
4. The counter suffers both **lost updates** from races and **cross-run mixing** because the singleton service does not distinguish `JobExecution`s.

Even when running only one job at a time, reusing a singleton across multiple launches while forgetting to reset—or resetting at the wrong point—still leaves stale state behind. Adding concurrency makes the bug harder to reproduce.

### Two Easily Overlooked Dimensions of Sharing

| Sharing dimension | Example | Failure mode |
| --- | --- | --- |
| **Across threads in the same step** | Multi-threaded chunk step using a singleton reader/counter | Races, duplicates/skips, corrupted checkpoints |
| **Across steps/flows in the same `JobExecution`** | Two parallel flows updating a `JobStats` bean | Lost updates, reading incomplete results |
| **Across partition `StepExecution`s** | Multiple partitions sharing a processor with a mutable cache | Cross-partition state mixing, wrong results |
| **Across `JobExecution`s in the same app** | Singleton bean holding `currentRunKey` or `businessDate` | Cross-run data contamination |
| **Across multiple JVMs** | Workers sharing the same status table or object store | Races/duplicates in DB or external systems; Java locks do not solve this |

Mutable `static` fields widen the sharing boundary even further. Objects like `SimpleDateFormat`, `StringBuilder`, mutable `HashMap`s, cursor readers, iterators, buffers, sets of "already processed" keys, token caches, or user context holders must also be evaluated.

## 2. Defining Four Distinct Correctness Properties

| Property | Core question | Appropriate mechanism |
| --- | --- | --- |
| **Thread safety** | Can two concurrent calls corrupt state or read torn/stale values? | Immutable objects, proper scope, atomics/synchronization, proper concurrent collections |
| **Job isolation** | Can Job A observe or mutate Job B's state? | `JobParameters`, run keys, isolated staging/keying, no per-job state in singletons |
| **Transaction safety** | Do DB writes and side effects commit/roll back consistently? | Transaction boundaries, isolation/locking, unique constraints, outbox if needed |
| **Restartability** | If the job crashes and restarts, does it resume cleanly without drops or duplicates? | `JobRepository`, `ExecutionContext` checkpoints, stable snapshots, idempotency |

For example, replacing `long` with `AtomicLong` fixes **lost updates within a single JVM**, yet fails to solve:

- Job A and Job B still share the same counter.
- The counter resets when the JVM restarts, losing unpersisted counts.
- The counter increments before a transaction rolls back, diverging from committed record counts.
- Two JVMs hold two distinct `AtomicLong` instances and do not share an accurate total.

**Do not equate "thread-safe" with "restart-safe" or "exactly-once."** Correctness under concurrent/distributed processing also demands storage-layer constraints and replay-protection mechanisms.

## 3. Scope and Lifecycle Model in Spring Batch

To control mutable state, you must determine **who owns the state** and its lifecycle.

```mermaid
flowchart TD
    App["ApplicationContext: singleton beans"] --> JA["JobExecution A"]
    App --> JB["JobExecution B"]
    JA --> SA["StepExecution A.1"]
    JA --> SB["StepExecution A.2"]
    JB --> SC["StepExecution B.1"]
    SA --> P0["Partition A.1 / scoped reader"]
    SA --> P1["Partition A.2 / scoped reader"]
    SB --> P2["Parallel step A.2"]
    App -. "Singleton mutable state may be shared" .-> SA
    App -. "Singleton mutable state may be shared" .-> SC
```

| Scope | Typical instance count | Risk to remember |
| --- | --- | --- |
| Default `@Component` / `@Bean` (singleton) | One bean instance per `ApplicationContext` | Multiple jobs/steps/threads invoke the same object |
| `@JobScope` | One bean instance per executing job when bound | Can be shared by multiple steps; **not recommended in multi-threaded/partitioned steps** |
| `@StepScope` | One target bean instance per `StepExecution` when properly bound | Fits partitioning because each partition has its own `StepExecution`; **not one instance per thread inside the same `StepExecution`** |
| Immutable `JobParameters` | Parameter set identifying `JobInstance` / passed to job | Good for configuration input; not a place to store mutable counters |
| `JobExecution.ExecutionContext` | Context for one `JobExecution` | Job-wide shared keyspace; has no concurrent atomic counter contract |
| `StepExecution.ExecutionContext` | Context for one `StepExecution` | Good for per-step checkpoints; still requires handling concurrent access if the *same* `StepExecution` has multiple threads |

### 3.1. `@StepScope` Is Not `@ThreadScope`

In **local partitioning**, each partition gets its own `StepExecution`, so a `@StepScope` bean generally gives each partition's reader a separate instance paired with its own `ExecutionContext`. That reduces the risk of sharing a cursor.

In a **multi-threaded step**, multiple chunks can run across multiple threads while belonging to **the exact same `StepExecution`**. A `@StepScope` bean bound to this `StepExecution` can still be accessed concurrently by those chunks. If the bean is a reader holding a mutable cursor, adding `@StepScope` **does not make the reader thread-safe**.

### 3.2. Caution with `@JobScope`

Per Spring Batch 5.2 documentation, `@JobScope` beans are **not recommended in multi-threaded or partitioned steps** because Spring Batch does not control every thread spawned in those models to establish the job context properly. Do not treat `@JobScope` as a default way to isolate beans across worker threads.

When a worker needs per-run inputs, it is usually safer to **pass immutable values via `JobParameters`** and bind them into `@StepScope` beans, or use a partition's `StepExecutionContext` for partition-specific settings. Do not stuff a large mutable object into `JobExecutionContext` and share its reference across all workers.

### 3.3. Do Not Scope the `Step` Bean Itself

A `Step` is a job definition whose execution lifecycle is managed by Spring Batch. When late binding is needed, place `@StepScope` on the **tasklet, reader, processor, writer, or step component**, not arbitrarily on the `Step` bean itself. For beans implementing `ItemStream`, declare a sufficiently specific return type so the proxy invokes `open/update/close` properly.

## 4. Common Data Race Bugs

### 4.1. Lost Updates on Counters

```java
class BadCounter {
    long value;

    void increment() {
        value++; // Involves read -> +1 -> write.
    }
}
```

If two threads both read `value=40`, both may write `41`; the expected `42` is lost. `volatile long` helps with visibility guarantees but **does not make `value++` atomic**.

`AtomicLong.incrementAndGet()` or `LongAdder.increment()` solves concurrent counting **within a single JVM**, yet should be restricted to transient telemetry—not committed record counts or durable checkpoints without transaction/snapshot handling.

### 4.2. Check-Then-Act on a `Set`/`Map`

```java
if (!processedIds.contains(id)) {
    sendPayment(id);
    processedIds.add(id);
}
```

Two threads can both see the ID as absent, both call `sendPayment(id)`, and only then add the ID to the set. `ConcurrentHashMap.newKeySet()` with atomic `add(id)` prevents two threads in **the same JVM** from entering the block simultaneously, yet leaves several gaps:

- The set disappears on process restart.
- If a thread adds the ID first and the side effect fails, the next attempt is wrongly blocked.
- Multiple worker JVMs hold separate sets and still process duplicates.
- External transactions are not atomically bound to an in-memory set.

For payment or critical business operations, use an **idempotency key on the target system** or write transactionally to an inbox/outbox/unique-key table; never use an in-memory set as the source of truth.

### 4.3. Shared Cursor/Iterator

```java
@Component
class BadReaderState {
    private Iterator<Long> ids;

    Long next() {
        return ids.hasNext() ? ids.next() : null;
    }
}
```

When multiple workers share a non-thread-safe iterator, `hasNext` and `next` can interleave; records get duplicated, skipped, or throw exceptions. Synchronizing every call reduces races but serializes reading, while checkpoints and restarts still require separate design.

### 4.4. Shared Mutable Configuration

A singleton holding `currentBusinessDate`, `runKey`, `tenantId`, or `maxRecordId` and mutating it per `JobParameters` causes two concurrent jobs to see each other's settings. For per-job inputs, prefer **immutable value injection** over mutating singleton fields.

## 5. Good Design: Immutable Inputs and Stateless Services

### Anti-Pattern: Writing Job Config into a Singleton

```java
@Component
class UnsafeImportService {
    private String businessDate;

    void setBusinessDate(String businessDate) {
        this.businessDate = businessDate;
    }

    InvoiceSummary convert(Invoice invoice) {
        // Another job may have just changed businessDate.
        return InvoiceSummary.of(invoice, businessDate);
    }
}
```

For per-job inputs, pass data as **immutable parameters** to methods:

```java
@Service
class InvoiceSummaryService {
    InvoiceSummary convert(Invoice invoice, LocalDate businessDate) {
        return InvoiceSummary.of(invoice, businessDate);
    }
}

@Bean
@StepScope
ItemProcessor<Invoice, InvoiceSummary> invoiceProcessor(
        InvoiceSummaryService service,
        @Value("#{jobParameters['businessDate']}") String dateText) {

    final LocalDate date = LocalDate.parse(dateText);
    return invoice -> service.convert(invoice, date);
}
```

Here, the processor bean closes over an immutable `LocalDate`, while the singleton service stores no per-job state. Two jobs with different `businessDate` values never fight over a `businessDate` field.

**Limitation:** If the step above is a multi-threaded step, the same processor instance can be invoked by multiple threads; this example is safe because it mutates no internal data. If you introduce a mutable cache or external side-effect API calls, re-evaluate concurrency and idempotency.

### Keeping Names and Parameters Stable

Values such as `businessDate`, `snapshotId`, `runKey`, and data partitions should stay consistent throughout a logical processing run. For restarts, supply the exact identifying `JobParameters` to resume the intended `JobInstance`, rather than generating a fresh run key inside a singleton or on each JVM startup.

## 6. Good Design: Isolating Mutable State per Partition

Suppose a job processes 1,000,000 trades by ID, split into four ranges. We use a `Partitioner` to create non-overlapping contexts and a reader scoped to each `StepExecution`.

### 6.1. Creating an `ExecutionContext` per Partition

```java
@Bean
Partitioner tradePartitioner() {
    return gridSize -> {
        long firstId = 1L;
        long lastId = 1_000_000L; // Demo: in production use a deterministic snapshot.
        int count = Math.max(1, gridSize);
        long width = (lastId - firstId + count) / count;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < count; i++) {
            long from = firstId + i * width;
            if (from > lastId) {
                break;
            }
            long to = Math.min(lastId, from + width - 1);

            ExecutionContext ctx = new ExecutionContext();
            ctx.putLong("fromId", from);
            ctx.putLong("toId", to);
            result.put("partition-" + i, ctx);
        }
        return result;
    };
}
```

Keys like `partition-N` and data ranges must stay stable when restarting the same `JobInstance`. A snapshot/watermark prevents workers from reading a dataset that mutated between runs. `LinkedHashMap` in the example does not guarantee partition completion order.

### 6.2. Reader Scoped to `StepExecution`

```java
@Bean
@StepScope
JdbcPagingItemReader<Long> tradeIdReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcPagingItemReaderBuilder<Long>()
            .name("tradeIdReader")
            .dataSource(dataSource)
            .selectClause("SELECT id")
            .fromClause("FROM trade")
            .whereClause("WHERE id BETWEEN :fromId AND :toId")
            .sortKeys(Map.of("id", Order.ASCENDING))
            .parameterValues(Map.of("fromId", fromId, "toId", toId))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .build();
}
```

Each partition gets its own `StepExecutionContext`, so the reader receives its exact `fromId/toId`; there is no need for a singleton `currentPartitionRange`. When paging state must be persisted, the reader also participates in the `ItemStream` lifecycle to checkpoint per `StepExecution`.

Notice the guarantee boundaries:

- **Local partitioning:** Each partition has a separate `StepExecution`; a step-scoped reader isolates reader instances across partitions.
- **Multi-threaded step:** The same `StepExecution` can still have multiple threads. A step-scoped reader can still be accessed concurrently; you need a thread-safe reader or partitioning if state access is a bottleneck.
- **Remote partitioning:** Each worker in a separate process has its own bean instance; writes to **shared DBs, queues, or files** still require idempotency/transaction constraints.

### 6.3. Durable Writes Keyed by Business Key

Suppose there is a `processed_trade` table with unique key `(run_key, trade_id)`. The writer can rely on idempotent SQL:

```sql
INSERT INTO processed_trade (run_key, trade_id, processed_at)
VALUES (:runKey, :tradeId, CURRENT_TIMESTAMP)
ON CONFLICT (run_key, trade_id) DO NOTHING;
```

Two partitions accidentally encountering the same `trade_id`, or a worker re-running, will not create two duplicate rows. Still, a unique key **does not replace** data coverage verification, and whether `DO NOTHING` is right depends on business rules: if records must update by version, use a conditional UPSERT or optimistic locking instead.

A reliable way to measure actual completion count is querying the target table by `run_key` or reading `StepExecution` metadata after commit. Never treat a singleton `processedCount` incremented in the processor as accounting truth.

## 7. `JobExecutionContext`: Use for Handoff, Not as a Shared Counter

Spring Batch has two kinds of `ExecutionContext`:

- **`StepExecutionContext`:** bound to one `StepExecution`; in a chunk-oriented step, typically persisted at commit points to support checkpoint/restart.
- **`JobExecutionContext`:** bound to one `JobExecution`; persisted by the framework at step boundaries according to job orchestration.

Both are key/value stores for the framework to serialize/persist state; **neither is designed as distributed shared memory or an atomic cross-thread counter**.

### Anti-Pattern: Two Parallel Steps Updating the Same Key

```java
void updateTotal(StepExecution stepExecution, long delta) {
    ExecutionContext context = stepExecution
            .getJobExecution()
            .getExecutionContext();

    long old = context.getLong("total", 0L);
    context.putLong("total", old + delta);
}
```

If two flows call this method concurrently, both can read the same `old` value and one update is overwritten. Framework persistence at a later boundary cannot recover the lost update.

Furthermore, calling `putLong` **does not automatically commit the value inside the current business transaction**. If a thread increments the total before a chunk rolls back, the counter can diverge from successfully committed records.

### Safer Strategy: Per-Step State, Then Aggregate After the Barrier

```mermaid
flowchart LR
    A["Flow A: process A, save isolated output"] --> J["Join: both flows finish"]
    B["Flow B: process B, save isolated output"] --> J
    J --> M["Merge/summary step: aggregate by run_key"]
    M --> O["Publish report"]
```

For example, each step writes to isolated staging or with key `(run_key, source_name, record_id)`. A final step running **after the join** reads and aggregates:

```sql
SELECT source_name, COUNT(*) AS completed_items
FROM processed_record
WHERE run_key = :runKey
GROUP BY source_name;
```

Neither flow touches a shared Java counter object. If aggregating status from metadata, use `JobExplorer`/the `StepExecution`s after workers finish and distinguish each run, rather than adding/subtracting on a singleton field.

### Is `ExecutionContextPromotionListener` Sufficient?

`ExecutionContextPromotionListener` is useful for promoting **designated keys from `StepExecutionContext` to `JobExecutionContext`** at step boundaries upon matching exit status. It fits passing small values from an earlier step to a subsequent step in a sequential flow.

However, **it is not an atomic reducer for two parallel flows writing the same key**. When multiple branches promote `total` or multiple threads mutate shared job context, ordering, lost-update, and persistence issues still occur. For parallel steps, use independent keys and a verified join point or explicit staging/transactions.

### Do Not Put Live Resources in `ExecutionContext`

Avoid placing `DataSource`, `Connection`, sockets, streams, complex bean proxies, large caches, or external-bound mutable objects into `ExecutionContext`. Persisted values must work with Spring Batch serialization and metadata schemas; oversized contexts add I/O overhead and recovery risks. Store only compact scalars or essential checkpoint state such as cursors, ranges, watermarks, and run keys.

## 8. Synchronization: When It Helps and When It Doesn't

When shared state within a single JVM is genuinely necessary, Java concurrency offers these tools:

| Mechanism | Helpful for | Does not solve |
| --- | --- | --- |
| `final` + immutable values | Unchanging configuration/data, thread-safe by design | DB/external side effects or mutable objects referenced inside |
| `AtomicLong`, `LongAdder` | In-memory counts across multiple threads | Job isolation, transaction rollback, durability across restarts |
| `ConcurrentHashMap` | Per-key access/updates with proper concurrent operations | Coordinating multi-step compound operations or external correctness |
| `synchronized`, `ReentrantLock` | Critical sections within the same JVM/instance | Coordination across JVMs/hosts, distributed transactions, restart metadata |
| `ThreadLocal` | Temporary per-thread state within a lifecycle-managed request/task | Job scope, thread-pool reuse safety, async propagation, restarts |
| DB unique keys/locking | Coordinating writes to shared resources across JVMs | Proper data partitioning or side-effect-free processing |
| Outbox/inbox + idempotency keys | Preventing duplicate side effects on retry/redelivery | Automatically enforcing all business ordering rules |

### Be Careful with `ThreadLocal`

Thread pools routinely **reuse threads**. If task A sets a `ThreadLocal<RunContext>` and fails to call `remove()` in `finally`, a task from Job B scheduled on the same thread may read stale state. `ThreadLocal` also **does not automatically propagate** across executor/broker threads and is not a place for restart state.

In Spring Batch, prefer `JobParameters`, `StepExecutionContext`, and keyed business data over inventing a global "current job" holder.

### A Synchronized Reader Does Not Guarantee Accurate Checkpoints

Spring Batch offers wrappers such as `SynchronizedItemStreamReader` to synchronize delegate reads in certain scenarios. This prevents concurrent calls to a non-thread-safe reader, yet **cannot imply safe restartability in every multi-threaded step**: chunks can finish out of order, so reader state and side effects may no longer map cleanly to a single sequential pointer.

When correctness and restartability are hard to prove, use **range-based partitioning** so each `StepExecution` owns an independent reader, or select another suitable concurrency model.

## 9. Production Scenario: Two Settlement Jobs Running Concurrently

Suppose job `dailySettlement` processes dates D and D+1 in the same Spring Boot process. Each job has 4 partitions of 2,000,000 trades each. The application uses a singleton `CurrentRunState` holding `businessDate`, `totalAmount`, and `processedCount`.

When the two jobs run concurrently:

- `CurrentRunState.businessDate` flips from D to D+1 while workers for D are still running.
- `processedCount++` loses updates.
- `totalAmount` gets incremented even when a chunk rolls back, drifting from the DB.
- If the JVM crashes, in-memory counters vanish.
- If workers scale onto another JVM, each JVM keeps its own counter, making the "job total" even more inaccurate.

### Alternative Design

1. `businessDate` and `snapshotId` are immutable inputs via identifying `JobParameters`; all partitions of one `JobInstance` share the same snapshot.
2. `Partitioner` places `fromId/toId` into each `StepExecutionContext`, with stable mappings across restarts.
3. Stateful `ItemReader`s are created with `@StepScope` per partition.
4. `ItemProcessor` is stateless, taking required values via parameters; it never updates a singleton `currentRun` field.
5. `ItemWriter` uses transactions and unique key/UPSERT on `(run_key, trade_id)`; non-DB side effects use idempotency/outbox accordingly.
6. After the manager partition step succeeds, a summary step reads committed data or completed metadata to produce reports.
7. Dashboards track throughput, partition skew, resource pools, rollbacks/retries, and end-to-end latency.

```mermaid
flowchart TD
    J["JobParameters: businessDate, snapshotId, runKey"] --> M["Manager / Partitioner"]
    M --> C0["StepExecutionContext: range 0"]
    M --> C1["StepExecutionContext: range 1"]
    M --> C2["StepExecutionContext: range 2"]
    C0 --> W0["Step-scoped reader + stateless processor"]
    C1 --> W1["Step-scoped reader + stateless processor"]
    C2 --> W2["Step-scoped reader + stateless processor"]
    W0 --> D[("DB staging, unique (runKey, tradeId)")]
    W1 --> D
    W2 --> D
    D --> A["Summary step after barrier"]
    A --> P["Publish"]
```

This model cleanly separates **data scope**, **side-effect transactions**, and **the join barrier**; there is no need for an in-memory singleton to count or remember "the current job."

## 10. Testing to Catch Races and Cross-`JobExecution` Contamination

Single-threaded unit tests can pass consistently while production fails. Tests should deliberately trigger interleavings:

1. **Two concurrent `JobExecution`s:** launch the same job with different `businessDate/runKey` values; verify outputs never mix and singleton beans retain no current run state.
2. **Scaling concurrency:** compare outputs at `gridSize=1, 2, 4, 8` or multi-threaded step with 1/4/8 threads; business output sets must stay identical.
3. **Force thread interleaving:** use `CountDownLatch`/`CyclicBarrier` in tests so two threads read the same value before writing; confirm buggy counter behavior is reproducible, then swap in the fixed design and retest.
4. **Restart after commit:** deliberately fail one partition after several chunks commit; restart the same `JobInstance` and reconcile DB records by key and checkpoint.
5. **Rollback and retry:** inject transient errors and roll back a chunk; final totals must reflect committed data, not processor invocation counts.
6. **Duplicate messages/redelivery:** for remote partitioning, simulate reprocessing the same ID; unique/idempotency keys prevent duplicate side effects.
7. **Resource stress:** monitor connection pools, DB lock waits, CPU, GC, throughput, and timeouts when multiple jobs run simultaneously.

### Example: Testing Lost Updates with `CountDownLatch`

The test snippet below illustrates forcing two threads to read the same initial value; it is not Spring Batch-specific and serves solely to demonstrate a data race:

```java
class UnsafeCounter {
    long value;
}

UnsafeCounter counter = new UnsafeCounter();
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch resume = new CountDownLatch(1);

Runnable work = () -> {
    long snapshot = counter.value;
    bothRead.countDown();
    try {
        resume.await();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return;
    }
    counter.value = snapshot + 1;
};

ExecutorService pool = Executors.newFixedThreadPool(2);
Future<?> first = pool.submit(work);
Future<?> second = pool.submit(work);

bothRead.await();
resume.countDown();
first.get();
second.get();
pool.shutdown();

// Both threads write back 1 even though we expect 2.
assertEquals(1L, counter.value);
```

In production code, do not "fix" this merely by making the counter atomic and treating it as the committed count. For telemetry, atomic counters/metrics APIs can be suitable. For business figures, derive totals from committed DB rows or reliable metadata after partitions finish.

### Quick Verification Matrix

| Change | Test question |
| --- | --- |
| Singleton → stateless bean | Can two `JobExecution`s run with different parameters without affecting each other? |
| Reader → `@StepScope` | Does each partition `StepExecution` get its own target reader instance? |
| Multi-threaded step | Can any stateful component be accessed concurrently by chunk threads? |
| Using `ExecutionContext` | Can two threads write the same key concurrently? Are values serializable and persisted at proper boundaries? |
| Idempotent writer | Do retries/restarts/redeliveries produce duplicate side effects? |
| Using `ThreadLocal` | Is context cleared at task end without leaking to another job? |
| Partitioning → remote | Does cross-JVM coordination rely on DB/broker transactions and business keys instead of Java locks? |

## 11. Choosing an Architecture Based on State Sharing

| Requirement | Implementation direction | Notes |
| --- | --- | --- |
| Single step with pure-function processor, independent items | Multi-threaded step if reader/writer and checkpoints fit | Scope does not split per thread; check each component's Javadoc |
| Reader holds a cursor, dataset splits by ID range | Local partitioning + `@StepScope` | Each partition has its own `StepExecution`, stable naming/bounds |
| Two independent business steps sharing one snapshot | Parallel steps, isolated outputs then join | Avoid shared in-memory accumulators; watch `JobExecutionContext` |
| Multiple JVMs/hosts needed for the same logic | Remote partitioning | Idempotency, shared metadata, transport/retries, no JVM locks |
| Ordered event updates per business key | Key-affinity partitioning + sequence guard | Never route the same key to two independent workers |
| DB/API already saturated | Tune SQL/indexes/pools and lower concurrency | Adding threads rarely fixes shared resource contention |

### Production Readiness Checklist

- [ ] No mutable singleton `currentJob`, `currentRunKey`, `currentPartition`, or business counters shared across job executions.
- [ ] Every shared component has an explicit thread-safety policy: immutable, stateless, properly scoped, or appropriately synchronized.
- [ ] `@StepScope` is not mistaken for "one bean per thread" in a multi-threaded step.
- [ ] `@JobScope` is not relied upon in multi-threaded/partitioned steps where version docs warn against context-binding issues.
- [ ] `JobExecutionContext` is never used as a concurrent distributed cache or atomic total counter.
- [ ] `ExecutionContext` stores small, serializable state sufficient for restarts along commit/step boundaries.
- [ ] Partition keys, bounds, snapshots, and identifying `JobParameters` stay stable across restarts.
- [ ] Writers enforce idempotency; post-retry/rollback results match committed data.
- [ ] Tested two concurrent `JobExecution`s, race interleavings, retries, restarts, and load against real resources.
- [ ] Monitor read/write/commit/rollback/skip counts, p95 partition duration, pool pending waits, and business reconciliation discrepancies.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): reader/writer thread-safety limits in multi-threaded steps and partitioning/parallel step models.
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html): `@StepScope`, `@JobScope`, and warnings for multi-threaded or partitioned steps.
- [Spring Batch 5.2 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `JobExecution`, `StepExecution`, `ExecutionContext`, persistence lifecycle, and restarts.
- [Spring Batch 5.2 — Preventing State Persistence](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): step checkpoints and restart conditions.
- [Java Concurrency — AtomicLong](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): atomic update operations for counters within a single JVM.

**Key takeaway:** Shared mutable state in Spring Batch is dangerous because it can be shared concurrently **across threads, steps, partitions, and multiple `JobExecution`s**. The most durable strategy is **minimizing shared state**: immutable inputs, stateless workers, `StepExecution`-scoped stateful readers, business data committed with unique keys, and post-barrier aggregation. Java synchronization addresses only part of in-JVM races; thread safety, transactions, and restartability must each be designed, measured, and verified independently.
