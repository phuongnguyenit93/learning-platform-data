# Stateful Processors and Synchronization in Spring Batch

## 1. Why Does a Stateful `ItemProcessor` Become Dangerous When Scaling?

In Spring Batch, `ItemProcessor<I, O>` receives an item, processes it, and returns the resulting item or `null` to filter it out. In a single-threaded job, a processor holding a counter, cache, or computation state can appear to work properly for months. When switching to a **multi-threaded step**, chunks may be processed by different threads that all invoke the same processor instance. Updates to shared state then risk causing **race conditions**, data loss, non-deterministic results, and hard-to-reproduce bugs.

The topic **"Stateful Processors and Synchronization"** belongs to the **Thread Safety** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The broader goal of the module is to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models. When choosing an architecture, we must verify correctness, thread safety, retry/restart behavior, resource bottlenecks, and job operations—not merely increase the number of threads or workers.

For example: a job reads two million orders and assigns a processing sequence number. In the initial configuration, the processor increments a `long nextSequence` variable on every item. When eight threads are added, two threads can read the same value before updating it, generating duplicate sequence numbers. Even if fixed with `AtomicLong`, ordering by order ID is still not guaranteed and values can be incremented redundantly on retry/rollback. These are two distinct concerns: **concurrent operation safety** and **business correctness across transactions/restarts**.

After this lesson, you will be able to:

- Identify mutable state, how a processor is shared across threads, and common race conditions.
- Understand the limits of `@StepScope`, `synchronized`, locks, `Atomic*`, concurrent collections, and `ThreadLocal`.
- Prefer stateless processors; when state is unavoidable, choose the right ownership scope and synchronization mechanism.
- Design results that remain safe under retries, restarts, partitioning, and multiple JVMs.
- Measure bottlenecks and test correctness before deploying a multi-threaded step to production.

## 2. What Is a Stateful Processor?

A processor that is **stateless with respect to item processing** uses its input and read-safe dependencies to produce a result, without mutating shared state that depends on thread scheduling. For example, converting currency from the amount and exchange rate already present on the item, using `BigDecimal`, and returning a new object.

A **stateful** processor holds information that can change across `process()` calls:

| State category | Example | Risk when the same instance runs on multiple threads |
| --- | --- | --- |
| Mutable counter | `processedCount++`, `sequence++` | Lost updates, non-deterministic assignment order, wrong values after retry. |
| Accumulating collection | `ArrayList` of processed items, `HashMap` of totals per customer | Races on add/update, corrupted data structures, inaccurate totals. |
| Mutable cache | `HashMap<String, Price>` populated during processing | Unsynchronized access; stale data or duplicate loads. |
| Algorithmic state | `previousItem`, running balance, time window | Depends on item order; chunks may arrive out of order. |
| Mutable collaborator objects | Shared `SimpleDateFormat`, non-thread-safe client/buffer | Internal state contention even when the processor declares no mutable fields itself. |
| Side effects outside the JVM | Writing to DB, calling payment API, sending email inside `process()` | Retries/restarts can repeat side effects; local locks do not prevent this. |

**Stateful does not automatically mean wrong.** A processor with state that is read-only, immutable after initialization, or exclusively owned by a single thread can be safe. Problems arise when **mutable state is accessed concurrently** or when **state cannot recover accurately after a failure**.

### 2.1. Example of a Preferred Stateless Processor

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import org.springframework.batch.item.ItemProcessor;

record RawOrder(long id, BigDecimal amount, BigDecimal exchangeRate) {}
record NormalizedOrder(long id, BigDecimal convertedAmount) {}

public final class NormalizeOrderProcessor
        implements ItemProcessor<RawOrder, NormalizedOrder> {

    @Override
    public NormalizedOrder process(RawOrder order) {
        BigDecimal converted = order.amount()
                .multiply(order.exchangeRate())
                .setScale(2, RoundingMode.HALF_UP);

        return new NormalizedOrder(order.id(), converted);
    }
}
```

This method uses a local variable `converted`, retains no history across items, does not mutate `order`, and relies on no mutable processor state. Java `record` types and `BigDecimal` are suitable value objects here; ensure any other application inputs or dependencies remain equally safe if you extend the example.

The output does not depend on the order of `process()` calls. If Spring Batch processes the same item again due to a retry, this pure calculation still produces the same result.

## 3. How Is `ItemProcessor` Shared?

With a **multi-threaded step**, a `TaskExecutor` allows chunks of the **same `StepExecution`** to run concurrently. The reader, processor, and writer components registered on the step can generally be called by multiple threads; actual concurrency behavior also depends on framework configuration and component implementations.

```mermaid
flowchart TB
    SE["Single StepExecution: orderStep"] --> T1["Thread A: Chunk 1"]
    SE --> T2["Thread B: Chunk 2"]
    SE --> T3["Thread C: Chunk 3"]
    T1 --> P["Same ItemProcessor instance"]
    T2 --> P
    T3 --> P
    P --> S["Mutable state: counter / map / previousItem"]
    S --> E["Race, wrong order, non-deterministic data"]
```

**Crucial point:** `@StepScope` creates one bean per **`StepExecution`**, not one bean per thread or per chunk. When all three threads execute within the same `StepExecution`, a `@StepScope` processor can still be **the exact same instance** behind the scoped proxy. Therefore, merely adding `@StepScope` does not fix race conditions in a multi-threaded step.

In **local partitioning**, each partition typically gets its own worker `StepExecution`; a `@StepScope` bean is created for each `StepExecution`. If each worker step executes sequentially within its partition, processor-local state can stay isolated per partition. However, if that worker step itself is configured to run with multiple threads, that partition's processor is once again exposed to concurrent sharing. With **remote partitioning**, each worker JVM handles its own partition; shared data in a DB or API still requires cross-process consistency mechanisms.

| Scope/configuration | What it guarantees | What it does not guarantee |
| --- | --- | --- |
| Singleton bean (default) | One Spring bean reused across the container. | Not automatically thread-safe. |
| `@StepScope` | One bean per `StepExecution`, able to inject step context. | Not one instance per thread/chunk; does not automatically protect mutable fields. |
| `@JobScope` | One bean per `JobExecution`. | May be accessed by multiple steps/threads in the job; does not guarantee concurrency safety. |
| Prototype scope | Creates a new instance each time the container is asked for the bean. | Does not automatically create a new instance per `process()` call once injected into a long-lived step. |
| Stateless processor | No mutable state dependent on item execution schedule. | Dependencies, reader/writer, and target systems must still be verified. |

**Thread safety scope must cover the entire pipeline.** A pure processor is still insufficient if the reader has a non-thread-safe cursor, the writer shares a mutable buffer, a listener mutates `ExecutionContext` unsafely, or the DB receives duplicate updates.

## 4. Race Conditions: Lost Updates and Check-Then-Act

### 4.1. `++` Is Not an Atomic Operation

```java
import org.springframework.batch.item.ItemProcessor;

public final class UnsafeSequenceProcessor
        implements ItemProcessor<RawOrder, Long> {

    private long sequence = 0;

    @Override
    public Long process(RawOrder item) {
        return ++sequence; // Race condition when multiple threads call concurrently.
    }
}
```

Logically, `++sequence` is equivalent to **read → add one → write**. Two threads can interleave as follows:

| Time | Thread A | Thread B | `sequence` |
| --- | --- | --- | ---: |
| t0 | — | — | 10 |
| t1 | Read 10 | — | 10 |
| t2 | — | Read 10 | 10 |
| t3 | Compute 11, write 11 | — | 11 |
| t4 | — | Compute 11, write 11 | 11 |

Two items receive the same number 11 and one update is lost. Adding `volatile` only provides visibility/happens-before guarantees according to volatile semantics; **it does not make a multi-step increment atomic**.

### 4.2. Check-Then-Act Is Also Unsafe

```java
// Incorrect if seenIds is a shared HashSet with multiple threads:
if (!seenIds.contains(item.id())) {
    seenIds.add(item.id());
    return transform(item);
}
return null;
```

Two threads can both see the ID as "not present" and both execute `transform()`. Swapping `HashSet` for a concurrent set only makes individual method calls safe; the `contains()` followed by `add()` sequence still races. You can use:

```java
Set<Long> seenIds = ConcurrentHashMap.newKeySet();
boolean firstSeenInThisJvm = seenIds.add(item.id());
```

`add()` is an atomic check-and-insert operation within this data structure. Even so, the set is in-memory state: when a worker restarts, when multiple JVMs run, or when a transaction rolls back, it **does not provide reliable business deduplication**. If uniqueness across retries and restarts is required, use a unique/idempotency key in the database or an equivalent durable mechanism.

## 5. Synchronization Techniques and Their Limits

### 5.1. `synchronized` and `ReentrantLock`

For small mutable state that **must** be shared within a single JVM, the entire operation requiring atomicity can be placed inside a critical section.

```java
import org.springframework.batch.item.ItemProcessor;

public final class LockedSequenceProcessor
        implements ItemProcessor<RawOrder, Long> {

    private long nextSequence;

    @Override
    public synchronized Long process(RawOrder item) {
        return ++nextSequence;
    }
}
```

The example above prevents two threads from incrementing the counter concurrently on **the same instance**. However, every `process()` call on that instance must wait for every other call, drastically reducing processor scalability. Moreover, the counter is not rolled back when a transaction fails and disappears when the JVM stops.

If only a small section must be locked, keep the critical section short:

```java
private final Object sequenceLock = new Object();
private long nextSequence;

public Long process(RawOrder item) {
    // Independent calculation does not need locking.
    validate(item);
    long value;
    synchronized (sequenceLock) {
        value = ++nextSequence;
    }
    return value;
}
```

This snippet illustrates code inside a class with `validate(...)`; it resolves the in-JVM counter race, yet still has issues with ordering, retries, and restarts. If timeouts or interruptible acquisition are required, `ReentrantLock` supports `tryLock`; always call `unlock()` inside `finally`. Avoid holding locks while calling slow APIs or performing long I/O whenever redesign is possible.

### 5.2. `AtomicLong` and Atomic Classes

```java
import java.util.concurrent.atomic.AtomicLong;

private final AtomicLong processed = new AtomicLong();

public void observeProcessedItem() {
    processed.incrementAndGet();
}
```

`incrementAndGet()` atomically updates a variable within the JVM, suitable for certain metrics or temporary technical identifiers. However:

- Counting "how many times the processor was called" is **different** from "how many items were successfully committed"; retries can invoke the processor again.
- Atomics neither restore state after a restart nor guarantee monotonic ordering matching input order under multi-threading.
- An atomic on a single variable does not turn a rule spanning multiple variables or multiple API calls into an atomic transaction.
- `LongAdder` can fit scenarios where multiple threads only increment metrics and read approximate real-time totals, but it is unsuitable as a sequential ID generator with business semantics.

When durable sequence numbers are needed, consider sequences/identities allocated by the database, or use appropriate locking and transactions. If **strict ordering matching input order** is required, a DB sequence assigned at processing time is still insufficient; order must be determined by input keys or a controlled sequential sorting step.

### 5.3. `ConcurrentHashMap` and Per-Key Atomic Updates

`ConcurrentHashMap` supports concurrent operations by key, yet its exact semantics must still be understood. Example solely for in-memory per-group item statistics:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

private final ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<>();

public void record(String category) {
    counts.computeIfAbsent(category, ignored -> new LongAdder())
          .increment();
}
```

This is an in-process metric; do not use it for account balances, monetary limits, or state promised to recover accurately after a crash. Operations like `compute`/`merge` also have specific execution rules, per-key locking, and risks if the mapping function has side effects. Avoid calling external services or updating the DB inside mapping functions: retries or repeated invocations can duplicate side effects while the computation holds an internal lock and increases contention. Keep mapping functions short and pure whenever possible.

### 5.4. `ThreadLocal` Is Not a Checkpoint

`ThreadLocal` isolates data per Java thread; it can be useful for temporary scratch buffers, but thread pools reuse threads across multiple chunks and even across multiple jobs. Without calling `remove()` at the right time, stale state can "leak" into subsequent items or chunks.

More importantly, an item can be reprocessed on a **different thread** after a retry or restart, and `ThreadLocal` state is not persisted by Spring Batch to `JobRepository`. Never use `ThreadLocal` to remember "which items were already processed" or as a source of business data.

### 5.5. Summary of Options

| Technique | Safety scope | Main cost / limitation | When appropriate |
| --- | --- | --- | --- |
| Stateless/immutable processor | Multiple threads/JVMs if dependencies are also safe and input data fits. | May require moving stateful logic elsewhere. | **Default choice.** |
| `synchronized` / `Lock` | Single instance/JVM. | Lock contention, reduced parallelism; does not survive crashes. | Small transient state unrelated to business correctness. |
| `Atomic*` / `LongAdder` | Single instance/JVM. | Protects only specific operations on specific variables; not a business transaction. | Counters/metrics or short-lived technical state. |
| Concurrent collections | Single JVM; documented thread-safe operations. | Composite operations can still race; memory, retry, restart limits. | Shared caches and metrics not requiring durability. |
| `@StepScope` + partitioning | Isolates state across `StepExecution`s. | Unsafe if a single partition still runs multi-threaded; must manage checkpoints. | Partition-specific state. |
| DB unique constraint / atomic update | Governed by database transaction and isolation guarantees. | I/O, contention, deadlocks, transaction design. | Durable business state, cross-JVM/restart deduplication. |
| Single ordered processing stream | Sequential scope defined by contract. | Throughput ceiling. | Ordered running-total logic that cannot be parallelized. |

## 6. Multi-threaded Step Configuration Example and Checkpoints to Verify

A common configuration in Spring Batch 5.x:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
TaskExecutor batchTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("orders-step-");
    executor.initialize();
    return executor;
}

@Bean
Step ordersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<RawOrder> reader,
        ItemProcessor<RawOrder, NormalizedOrder> processor,
        ItemWriter<NormalizedOrder> writer,
        TaskExecutor batchTaskExecutor) {

    return new StepBuilder("ordersStep", jobRepository)
            .<RawOrder, NormalizedOrder>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(batchTaskExecutor)
            .build();
}
```

This snippet demonstrates wiring, **and is not safe to run merely because it has four threads**. Before enabling it in production, verify:

1. Does `reader` allow multiple threads to call `read()` concurrently? Several stateful readers are not thread-safe. If wrapping the reader with synchronization, reading can become the bottleneck; you must also check restart semantics because ordering and checkpoints change.
2. Are `processor` and all of its dependencies pure or thread-safe? Check caches, formatters, maps, listeners, and client SDKs.
3. Does `writer` avoid shared mutable buffers, avoid duplicate writes, and handle rollbacks properly?
4. Does an item being retried or chunks completing out of order affect business outcomes?
5. Are `JobRepository` and `ExecutionContext` used according to framework design? Never mutate the same context value from multiple threads in `process()` expecting a consistent checkpoint.
6. Do the thread pool, connection pool, DB, and downstream services have enough capacity? Four threads do not mean four times the throughput.

Spring Batch has API and concurrency changes across versions; check the documentation matching your application's dependency version when using actual configurations. The safe path is starting with a pure processor, enabling a small thread count, and measuring both correctness and resource usage.

## 7. Hard Problems: Running Balance, Dedup, and Ordering

### 7.1. Per-Account Running Balance

Suppose we want to compute the balance after each transaction:

```text
account=A, txn=1, delta=+100  => balance=100
account=A, txn=2, delta=-30   => balance=70
account=A, txn=3, delta=+10   => balance=80
```

If the processor holds `Map<AccountId, Balance>` and each thread reads-modifies-writes, even replacing `HashMap` with `ConcurrentHashMap` is not guaranteed to be right:

- Separate `get`/`put` calls do not make the entire read-modify-write atomic.
- Using `compute` locks per key to make one update atomic within the JVM, yet **does not** guarantee transaction 1 is processed before transaction 2.
- Chunk retries can apply `delta` twice; restarts or scaling to two JVMs can cause balance drift.

If the requirement is **final balance from summing commutative deltas**, consider grouping/aggregation in the DB or summing across independent partitions and merging results in a properly designed separate step. If the requirement is **balance after each transaction in event order**, ordering must be preserved per account—for example, routing all transactions of an account to the same partition and processing sequentially by `(eventTime, transactionId)` inside that partition. That partition should not additionally run a multi-threaded step that breaks ordering.

### 7.2. Business Deduplication Across Retries/Restarts

For example, a processor sends an HTTP request to create an invoice and marks the ID in a `ConcurrentHashMap` to prevent re-sending. If the service created the invoice but the worker crashed before committing the checkpoint, a restart will call it again. The in-memory cache is gone, and local locks cannot undo an already-sent request.

A more resilient strategy:

1. Choose a **stable idempotency key**, such as `invoiceId + businessVersion`, not a thread ID or an in-memory counter.
2. Send the key to the API if the API supports idempotency, or persist request state in a business table with a unique key.
3. If DB writes and event publishing must be coordinated, consider the **transactional outbox** pattern; separate event emission from `ItemProcessor` where appropriate.
4. On retry, check committed business state; do not assume the processor is called once per item.

These points matter even in single-threaded jobs. Concurrency simply makes bugs occur more frequently and become harder to diagnose.

### 7.3. When to Use Partitioning to Isolate State?

```mermaid
flowchart LR
    R["Transaction source"] --> K["Partition by accountId"]
    K --> A["Partition A: sequential reader, processor state A"]
    K --> B["Partition B: sequential reader, processor state B"]
    K --> C["Partition C: sequential reader, processor state C"]
    A --> O[("Durable / idempotent output")]
    B --> O
    C --> O
```

Partitioning gives each `StepExecution` its own `ExecutionContext` and `@StepScope` processor. However, you must guarantee that **a single business key never lands in two partitions** and that intra-partition ordering truly satisfies business rules. On restart, partition names, input splits, snapshots/cutoffs, and read state must remain stable. Transient state in processor fields does not automatically become a durable checkpoint just because the bean has `@StepScope`.

## 8. Retry, Rollback, and Restart: Synchronization Solves Only Part of the Problem

Consider two scenarios:

**Scenario A — rollback:** `process(item)` increments an `AtomicLong`, then `ItemWriter` fails and the chunk rolls back. The DB may roll back the writes, but the in-memory counter **does not automatically decrement**. On retry, the counter increments again. Thus, a counter inside the processor does not equal committed business items.

**Scenario B — restart:** a processor keeps a `HashMap` of totals per customer. The worker finishes a few chunks and the JVM crashes. Spring Batch metadata can store reader and step checkpoints, but does not by default serialize arbitrary processor fields. If the map is not restored consistently with already-written outputs, restarting the job yields wrong results.

Spring Batch provides `ExecutionContext` and the `ItemStream` mechanism for checkpointed state, but keep in mind:

- State is persisted to the repository at commit time as coordinated by the framework; in-memory mutable updates **do not automatically synchronize with business DB commits**.
- `ExecutionContext` is not a distributed cache or automatic concurrent counter; do not update overlapping keys from multiple threads without an explicit consistency design.
- If processing state is transactional or shared across multiple JVMs, **a business database with transactions/unique constraints** or a properly managed durable store is usually the better choice.
- Identify whether retries occur in `ItemReader`, `ItemProcessor`, or `ItemWriter`, and whether skips change the count of items included in calculations.

A key criterion is **idempotency**: reprocessing the same item or chunk causes no unintended business side effects. In algorithms requiring strict ordering, idempotency alone is insufficient; application order and data versioning must also be controlled.

## 9. Measuring the Impact of Synchronization on Throughput

Adding `synchronized` can fix a race condition while turning the processor into a bottleneck. For example, suppose a processor needs 12 ms of CPU per item plus 3 ms inside a shared critical section:

```text
On 1 thread: ~15 ms/item ~ 67 items/sec.

If the 3 ms section must be globally serialized, the theoretical ceiling
of the critical section alone is about 1 / 0.003 ~ 333 items/sec,
no matter how many threads are added.

Actual throughput is further bounded by CPU, DB, thread scheduling,
GC, reader/writer, and lock contention.
```

These numbers are illustrative only, not a Spring Batch benchmark. Measure under your application's actual conditions:

| Metric | What it reveals |
| --- | --- |
| Job/Step duration, items/s | Did end-to-end performance improve after increasing concurrency? |
| Processor time p50/p95/p99 | Is processing actually faster or is lock queuing growing? |
| Thread state, blocked time, lock contention | Are too many threads waiting on the same monitor/lock? |
| CPU, allocation, GC | Does adding threads cause contention or memory pressure? |
| DB pool active/pending, query/commit latency | Did the bottleneck shift to the database or connection pool? |
| Retry/rollback/skip count, duplicate keys | Did correctness degrade under higher load? |
| Per-partition duration, skew | Is one skewed partition forcing the whole job to wait? |

A practical measurement workflow:

1. Run a single-threaded baseline on representative data, recording duration and reconciling output.
2. Audit processor/reader/writer against thread-safety contracts before enabling a thread pool.
3. Test 2, 4, then 8 threads (if resources allow) on **the same input snapshot**, keeping other settings constant.
4. Measure incorrect/duplicate/failed/retried results alongside throughput and CPU/DB/lock metrics.
5. If throughput plateaus while blocked time rises, narrow the critical section, eliminate state, or switch to key-based partitioning; do not blindly keep adding threads.

## 10. Testing to Catch Concurrency and Restart Bugs

A green single-threaded test does not prove a processor is safe under concurrent threads. Two groups must be tested: **processing invariants** (correct results regardless of interleaving) and **recoverability** (retries/restarts do not corrupt state).

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Multiple threads calling the same processor | Run hundreds of items through a fixed-concurrency executor; intentionally increase interleaving. | No lost items, no unexpected duplicates. |
| Same business key across multiple chunks | Generate multiple interleaved items sharing an `accountId`. | Computation matches ordering and locking contract. |
| Check-and-insert cache | Have two threads arrive with the same ID near-simultaneously. | Does not rely on separate `contains` then `add`; consistent results. |
| Processor/writer retry | Inject transient errors so a chunk gets retried. | Committed business effects are not applied twice. |
| Kill JVM between commit and checkpoint | Simulate restart on a valid `JobInstance`. | Idempotent outputs; reader/partition restarts accurately. |
| Uneven partition speeds, multi-JVM execution | Make one partition/API artificially slow. | No dependence on completion order; no lost or duplicate data. |
| Varying worker counts | Run 1/2/4/8 workers on the same input. | All runs yield identical business results; performance is measured. |

### 10.1. Example Test to Reproduce a Race

The JUnit example below only verifies that **a single counter operation** preserves all increments under multi-threaded calls. It is not a substitute for testing `JobRepository`, transactions, real readers/writers, or restarts:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AtomicCounterConcurrencyTest {
    @Test
    void incrementsAreNotLost() throws Exception {
        AtomicInteger counter = new AtomicInteger();
        int workers = 8;
        int incrementsPerWorker = 10_000;
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        List<Future<?>> tasks = new ArrayList<>();
        try {
            for (int i = 0; i < workers; i++) {
                tasks.add(pool.submit(() -> {
                    try {
                        start.await();
                        for (int j = 0; j < incrementsPerWorker; j++) {
                            counter.incrementAndGet();
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }));
            }
            start.countDown();
            pool.shutdown();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                throw new AssertionError("Workers did not finish");
            }
            for (Future<?> task : tasks) {
                task.get(); // Surface task exceptions to the test.
            }
            assertEquals(workers * incrementsPerWorker, counter.get());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

With an unsynchronized implementation, a race may not appear on every run; do not write tests expecting occasional failures. Focus on invariants and integration tests following actual Spring Batch execution paths: **valid output counts, unique keys, business totals, required ordering, and post-restart results**. Barriers/latches can be used to actively trigger risky interleavings, combined with repeated runs and fault injection in test environments.

## 11. Checklist Before Deploying a Stateful Processor to Production

- [ ] Listed every mutable field on the processor and shared dependencies; identified which threads/partitions/JVMs can access them.
- [ ] Justified why state must be kept; evaluated converting the processor to stateless/immutable.
- [ ] If using `@StepScope`, verified awareness that a single `StepExecution` can still run across multiple threads when a multi-threaded step is enabled.
- [ ] If using locks/atomics/concurrent collections, identified **what is truly atomic**, per-JVM boundaries, and lock contention risks.
- [ ] For order-dependent data, established a strategy to preserve per-key ordering or necessary sequential processing.
- [ ] In-memory counters/caches/`ThreadLocal` are never used as the source of truth for business data across retries/restarts.
- [ ] Applied unique constraints/idempotency keys or proper transactions for side effects requiring durability.
- [ ] Reader, writer, listeners, and `ExecutionContext` have been individually checked against concurrency contracts.
- [ ] Tested retries, rollbacks, crashes, and restarts across multiple chunks/partitions.
- [ ] Measured baseline and compared throughput, blocked time, CPU, DB pool, and errors/duplicates across multiple concurrency levels.
- [ ] Metrics/logs exist to trace `jobExecutionId`, `stepExecutionId`, partition, item key, and errors without logging sensitive payloads.

## 12. Making the Right Choice in Real Projects

If a processor only transforms or validates items, **writing it stateless** is the first choice. If state is solely for monitoring, use thread-safe metrics and treat collected numbers as observability rather than business checkpoints. If durable business state must be updated, place that update inside proper transactions/idempotency at the storage layer. If logic requires ordering by a key, consider partitioning by that key and processing sequentially inside each partition. If logic requires global ordering, sometimes accepting a sequential segment or separating out a controlled sorting/aggregation step is far cleaner than trying to synchronize a shared processor.

**Synchronization makes specific concurrent operations safe, yet it does not by itself solve transactions, ordering, retries, or restarts.** Reliable Spring Batch scaling must uphold two commitments simultaneously: unchanged business results and performance proven by measurements.

### References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Spring Batch Reference — Item Processing](https://docs.spring.io/spring-batch/reference/processor.html)
- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html)
- [Spring Batch Reference — ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html)
- [Spring Batch Reference — Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html)
- [Java API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
