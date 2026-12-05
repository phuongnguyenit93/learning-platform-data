# Thread-safe `ItemProcessor` in Spring Batch

In Spring Batch, `ItemProcessor<I, O>` transforms, validates, or filters each item between reading and writing. When a step runs sequentially, a stateful processor may appear to work properly. However, when a **multi-threaded step** is enabled, multiple threads can invoke `process(...)` **concurrently on the same processor instance**. Data race bugs in this scenario can easily produce incorrect results while the job still reports `COMPLETED`.

This lesson belongs to the **Thread Safety** chapter of **SPRING_BATCH_SCALING_OPERATIONS**: scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models. The goal here is to design processors that behave correctly under concurrency, recognize risks around retry/restart, test correctness, and know when to benchmark performance before increasing thread counts.

## 1. Understanding the Sharing Scope of `ItemProcessor`

Spring Batch's core contract is very concise:

```java
public interface ItemProcessor<I, O> {
    O process(I item) throws Exception;
}
```

- Takes an item of type `I` and returns a result of type `O`.
- Returns `null` to **filter** the item: that item does not go to the writer. This is not an error and does not mean skip.
- Throws an exception when it cannot process the item. The step will fail, skip, or retry depending on the fault tolerance configuration.

A `Step` is usually created with a single processor object and reuses that object across many items. When a `TaskExecutor` is configured for a chunk-oriented step, chunks can execute concurrently. Therefore, two `process` calls can overlap in time and concurrently access the processor's fields, caches, or dependencies.

```mermaid
flowchart TB
    S[Multi-threaded Step] --> T1[Thread A: chunk 1]
    S --> T2[Thread B: chunk 2]
    S --> T3[Thread C: chunk 3]
    T1 --> P[Shared ItemProcessor]
    T2 --> P
    T3 --> P
    P --> O[Result for each item]
```

The diagram shows **the same processor being called from different threads**, which does not mean Spring Batch always guarantees items are read or written in input order. With a multi-threaded step, processing order and commit order can vary.

**Thread-safe** means that when multiple threads concurrently use the processor, every item still receives a valid result according to business rules, with no race conditions, data leaking from other items, or intermediate state being observed inconsistently. This is a requirement for **correctness under concurrency**; it does not mean the processor is automatically retry/restart-safe or that the entire step is already thread-safe.

### Is a Singleton One Processor per Thread?

No. A Spring singleton bean is shared; `ItemProcessor` does not automatically create a copy per thread. `@StepScope` creates a bean per **`StepExecution`**, which does not mean creating a separate bean per thread processing chunks within the same `StepExecution`. In partitioning, partitions can have separate `StepExecution` instances, yet you still must verify the exact sharing scope and how context is passed to threads before relying on scope to protect state.

## 2. Identifying Shared Mutable State

The primary risk lies in state that is **both shared and mutated**: fields recording the most recent item, counters, collections, caches, non-thread-safe formatters, reused return objects, or stateful external dependencies.

An **unsafe** example:

```java
public class UnsafeOrderProcessor implements ItemProcessor<Order, Invoice> {
    private String lastOrderId;
    private long processedCount;

    @Override
    public Invoice process(Order item) {
        lastOrderId = item.id();
        processedCount++; // Non-atomic read-modify-write operation
        return new Invoice(lastOrderId, item.amount());
    }
}
```

Suppose thread A writes `lastOrderId = "A"` and then pauses; thread B writes `lastOrderId = "B"`; when A resumes, A's invoice can carry ID `B`. The `processedCount++` operation can also lose increments when two threads read the same old value simultaneously. Adding `volatile` neither fixes a non-atomic increment nor turns the entire read/write sequence into a single transaction.

Common warning signs:

| Sign in the processor | Risk under concurrent processing | Mitigation |
| --- | --- | --- |
| `currentItem`, `lastResult` fields, or temporary variables updated in `process` | One item reads another item's data | Move into local variables inside the method |
| Shared `ArrayList`, `HashMap`, `StringBuilder` with writes | Race conditions, data loss, inconsistent structure | Do not hold item state in fields; if sharing is truly required, use appropriate synchronization |
| `processedCount++`, accumulated totals | Incorrect counts/totals | Avoid accumulating in the processor; technical metrics can use atomic/`LongAdder` |
| Shared `SimpleDateFormat` | Date formatting output may be corrupted under concurrent calls | Use an immutable `DateTimeFormatter` or create local instances |
| Shared caches and clients with unclear thread-safety contracts | Corrupted cache/client state, inconsistent results | Check dependency documentation; use caches/clients suitable for concurrent access |
| Processor mutates input item directly when it may be reused | Side effects across steps/calls | Prefer immutable inputs and return new result objects |

## 3. Preferred Design: Stateless Processor

The easiest design to verify is making `process` a transformation based solely on **input parameters, immutable configuration, and thread-safe dependencies**. Each invocation has its own local variables; no fields are modified while processing an item.

```java
import java.math.BigDecimal;
import org.springframework.batch.item.ItemProcessor;

record Order(String id, BigDecimal amount, BigDecimal discount) {}
record Invoice(String orderId, BigDecimal netAmount) {}

public final class OrderToInvoiceProcessor
        implements ItemProcessor<Order, Invoice> {

    @Override
    public Invoice process(Order item) {
        // The records and BigDecimal in this example are immutable.
        BigDecimal net = item.amount().subtract(item.discount());
        if (net.signum() < 0) {
            throw new IllegalArgumentException(
                    "Discount exceeds amount for order " + item.id());
        }
        return new Invoice(item.id(), net);
    }
}
```

If two threads process orders A and B simultaneously, each invocation's `net` lives on its own execution stack, and `Invoice` is a separate result object. There is no shared mutable state for two calls to contend over when writing.

A processor with no fields can still be **non-thread-safe** if it calls a service with unprotected mutable state, uses static mutable fields, or mutates shared inputs. Inspecting only the processor class is not enough; you must trace every dependency that `process` uses.

### Practical Guidelines

1. Keep configuration `final` and read-only inside `process`; configuration objects themselves should also be immutable.
2. Keep intermediate data in local variables and construct new outputs; avoid mutating inputs.
3. Design shared dependencies with clear thread-safety contracts, especially formatters, caches, mappers, HTTP/DB clients, and delegate processors.
4. Do not use `ThreadLocal` to store business state or checkpoints. Threads in a pool are reused; retries/restarts do not necessarily run on the same thread.
5. If business state must be tracked across items, consider changing the architecture: aggregate at the writer/database by key or explicit partition rather than updating processor fields.

## 4. When Shared State Is Genuinely Needed

Not all shared state is wrong. What matters is the **purpose** and **consistency** of that state.

| Need | Appropriate approach | Limitations to keep in mind |
| --- | --- | --- |
| Counting invocations to observe load | `LongAdder` or thread-safe meter | Counts invocations, not committed items; retries can increment the count again |
| Enable/disable processing flag updated from another thread | `AtomicBoolean` or synchronized state | Only guarantees flag operations, not consistency across multiple related fields |
| Caching lookup data | Concurrent cache with size/TTL bounds | Must handle stale data, loading failures, and reload risk on retry |
| Updating multiple fields under one atomic rule | Lock or immutable state object updated via CAS | Locks can cause contention and negate the benefit of adding threads |
| Totals, balances, business sequence numbering | Transactional DB updates, constraints/locking, or a separate aggregation step | An in-JVM `AtomicLong` does not protect across multiple processes/pods and does not roll back with DB transactions |

Example of a counter **for telemetry only**:

```java
import java.util.concurrent.atomic.LongAdder;

public class CountingProcessor implements ItemProcessor<Order, Invoice> {
    private final LongAdder attempts = new LongAdder();
    private final OrderToInvoiceProcessor delegate =
            new OrderToInvoiceProcessor();

    @Override
    public Invoice process(Order item) throws Exception {
        attempts.increment(); // Counts every process invocation, including retries
        return delegate.process(item);
    }

    public long attempts() {
        return attempts.sum(); // Snapshot, not a business transaction
    }
}
```

`LongAdder` supports concurrent updates with low contention; calling `sum()` while threads are updating is not guaranteed to be a strictly atomic snapshot. Never treat `attempts` as the number of **successfully written** items. For business statistics, rely on committed data from the writer/DB and official `StepExecution` metadata, while accounting for rollback/retry cases.

Wrapping the entire `process` method in `synchronized` prevents races on a single instance, but forces invocations to run sequentially. If the processor is a CPU or I/O bottleneck, this approach typically eliminates the benefits of multi-threading. Only lock the state that truly needs synchronization, measure contention, or redesign to eliminate shared state.

## 5. Using a Processor Safely in a Multi-threaded Step

The configuration snippet below illustrates common Spring Batch 5.x APIs with a chunk-oriented step and a bounded thread pool. The `reader` and `writer` beans must be chosen/designed for the corresponding concurrency contract; a thread-safe processor is **not sufficient** to conclude the entire step is safe.

```java
@Bean
public ThreadPoolTaskExecutor batchTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("batch-worker-");
    executor.initialize();
    return executor;
}

@Bean
public Step transformStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Order> reader,
        ItemWriter<Invoice> writer,
        ItemProcessor<Order, Invoice> processor,
        @Qualifier("batchTaskExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("transformStep", jobRepository)
            .<Order, Invoice>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
```

Types such as `Step`, `StepBuilder`, `JobRepository`, `PlatformTransactionManager`, `ItemReader`, `ItemWriter`, `ItemProcessor`, `ThreadPoolTaskExecutor`, `TaskExecutor`, `@Bean`, and `@Qualifier` require the corresponding imports from Spring Batch/Spring Framework. This is an example step configuration snippet; actually running it also requires reader, writer, processor, job beans, and repository/transaction manager infrastructure.

Increasing `corePoolSize` from 4 to 16 **does not automatically make the job four times faster**. You must consider CPU cost of `process`, database connection pool size, downstream API limits, locks, read/write throughput, and chunk size. In particular, an unsafe stateful reader can produce duplicate or skipped items when read concurrently; a non-thread-safe writer can write corrupted output even when the processor is completely pure.

**Comparison across scaling models:**

| Model | Impact on processor | Questions to check |
| --- | --- | --- |
| Multi-threaded step | Calls within the same step can run concurrently on the same processor | Do the processor and its dependencies have shared mutable state? Are reader/writer safe? |
| Parallel steps | Different steps run concurrently; they may share singleton beans if configured that way | Are any processors/services/caches shared across steps? |
| Local partitioning | Each partition has its own `StepExecution`; workers may reside in the same JVM | What is the actual bean scope? Is partition data isolated? |
| Remote partitioning or remote chunking | Work is distributed across separate processes/hosts | In-memory state is not shared across processes; are idempotency and external state strict enough? |

Do not use `synchronized` or JVM-local counters to solve consistency across multiple distributed workers. Locking or transactions must happen where state actually lives, typically in a database or a storage service with proper coordination mechanisms.

## 6. Thread Safety Differs from Retry Safety and Restart Safety

Spring Batch processes work in **chunk transactions**. An item may be passed through `process` again on retry or when a chunk rolls back and is reprocessed; after a job restart, uncommitted items may go through the processor again depending on reader, checkpoint, and transaction configuration. Therefore, never assume `process` runs exactly once per ID.

Consider the following processor:

```java
public Invoice process(Order order) {
    paymentGateway.charge(order.id(), order.amount());
    return new Invoice(order.id(), order.amount());
}
```

Suppose the payment gateway call succeeds, but the transaction writing the invoice fails. A retry can call `charge` again, creating a duplicate payment transaction. Even if `paymentGateway` is thread-safe, **this business logic is still unsafe on retry/restart**.

To handle this properly:

- Prefer processors that only **compute/validate/filter**; move side effects to a place with a clear commit strategy.
- For unavoidable side effects to external systems, use a **stable idempotency key** (such as a unique business identifier), unique constraints, deduplication, or appropriate outbox/transactional messaging. Exact policy depends on the receiving system's guarantees.
- Avoid using clocks, random number generators, thread ordering, or mutable caches as sources of business decisions if an item must produce deterministic output across retries.
- Do not update `ExecutionContext` per item from multiple threads without an explicit synchronization/checkpoint design. State kept in processor memory is also not automatically persisted by Spring Batch for restarts.
- With `CompositeItemProcessor`, decorators, or processors calling external services, **the entire delegate chain** must tolerate concurrency and repeated invocations.

Distinguishing the three criteria:

| Criterion | Verification question |
| --- | --- |
| Thread-safe | Do two concurrent calls `process(A)` and `process(B)` produce correct outputs without state contention? |
| Retry-safe | Does re-running `process(A)` after an error cause extra side effects or incorrect results? |
| Restart-safe | After process termination and job restart, are remaining items processed accurately with checkpoints and external state? |

The three criteria complement one another but do not substitute for one another.

## 7. Verifying Before Increasing Concurrency

### Functional and Concurrency Testing

1. **Sequential unit tests:** same input produces same output; input is not mutated; verify `null` means filtering and exceptions match business rules.
2. **Concurrent invocation test on the same instance:** spawn 8–16 tasks sharing **one** processor instance, pass items with distinct IDs and data; overlap invocations using `CountDownLatch`, compare all outputs against a reference function, and assert no cross-ID corruption. Repeat under sufficient load to increase the chance of catching races, while never treating stress tests as absolute proof of race freedom.
3. **Dependency tests:** if the processor uses a shared cache, mapper, or client, mocks/stubs can block at the call site to force threads to interact concurrently. Check connection limits, timeouts, and error handling.
4. **Multi-threaded step integration test:** use an appropriate reader/writer, process a set of items with unique IDs; verify output ID set, counts, total values, filtered/skipped counts, and commit status against expectations. Do not look only at `BatchStatus.COMPLETED`.
5. **Fault tolerance and restart tests:** inject controlled failures in the processor/writer, exercise retry/rollback, restart from `JobRepository`, and verify no duplicate side effects, no lost items, and accurate final totals.

Example of a high-value assertion: given 10,000 unique input IDs, of which 200 items are filtered by clear rules, the output dataset must contain **the exact 9,800 expected IDs, with no duplicates**, regardless of thread completion order. If ordering must be preserved, design and test a dedicated ordering mechanism; a multi-threaded step is not a contract guaranteeing input order.

### Measuring Performance Alongside Correctness

Run a sequential baseline and then measure at 2, 4, and 8 threads on **the same data, infrastructure, and commit policy**. Track throughput (items/sec), job duration, CPU, heap/GC, queue depth, thread pool utilization, lock/DB connection wait times, external service p95/p99 latency, retries/rollbacks, and exact committed record counts.

If increasing threads leaves throughput flat or increases timeout errors, the bottleneck may lie in the reader, writer, connection pool, downstream rate limit, or synchronization inside the processor. In that case, adding threads usually increases contention. Consider partitioning with independent partition keys or changing I/O architecture based on needs and observed measurements.

## 8. `ItemProcessor` Review Checklist Before Production

- [ ] `process` does not write to fields holding current item state or reuse mutable output objects.
- [ ] Configuration fields are immutable after initialization; shared dependencies have thread-safe contracts.
- [ ] `@StepScope` is not mistaken for a separate processor instance per worker thread.
- [ ] Business results do not depend on processing order, commit order, or thread names.
- [ ] Shared counters/caches have synchronization and resource bounds; telemetry counts are not confused with commit counts.
- [ ] Processor tolerates retry/rollback/restart; external side effects have idempotency measures where required.
- [ ] Reader, writer, and DB/API infrastructure have also been evaluated for concurrency and transactions.
- [ ] Concurrency tests verify **result sets and values**, restart tests verify **side effects**, and benchmarks measure both correctness and performance.

**Rule of thumb:** start with a stateless processor, audit every dependency, decouple business state from the lifecycle of a thread or JVM, and increase concurrency only when measurements confirm a benefit. This is the foundation for multi-threaded steps, parallel steps, and partitioning to handle large workloads while preserving accurate results.
