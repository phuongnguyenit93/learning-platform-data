# ItemProcessor Running Across Multiple Threads

When a **multi-threaded step** is enabled in Spring Batch, multiple threads can process chunks belonging to the same **StepExecution**. If the step has an `ItemProcessor`, `process(item)` calls from different chunks can **overlap in time on the same processor instance**. A processor that worked fine during sequential execution can therefore produce wrong numbers, race conditions, non-deterministic outputs, or hard-to-reproduce bugs when threads increase.

This lesson belongs to the **Multi-threaded Step** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module explores how to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, preserving thread safety, guaranteeing retry/restart, and choosing an architecture matched to real resources. This lesson focuses on **the behavior, design, configuration, testing, and operation of ItemProcessor when a step uses multiple threads**.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Explain why a **multi-threaded step** can call a single `ItemProcessor` from multiple threads and distinguish this from **parallel steps** or **partitioning**.
2. Identify processors with **mutable shared state**, non-thread-safe collaborators, retry-unsafe side effects, and `ThreadLocal` pitfalls.
3. Write **stateless** processors that depend solely on input and return new outputs, suitable for concurrent execution.
4. Understand the limit of `@StepScope`: scoped to a **StepExecution**, **not** allocating a fresh processor per thread.
5. Configure `TaskExecutor`, chunk size, reader/writer, and connection pool without promising processing order.
6. Test overlapping `process` invocations, verify data integrity, test failure/retry/restart, and measure actual throughput.

**Running scenario:** a job reads 500,000 sales transactions, normalizes currency, and calculates discounted amounts. Because the processor runs relatively CPU-intensive business validation and transformations, the operations team wants to use four threads instead of one. Results must preserve **exactly one record per transaction**, accurate amounts, and safe retry/restart without duplicate side effects.

## 2. How ItemProcessor Is Invoked in a Multi-Threaded Step

In a typical chunk-oriented step, processing is simplified as:

~~~text
read -> process -> write -> commit -> next chunk
~~~

When a `TaskExecutor` is attached to the step, multiple chunk executions can run concurrently. Conceptually:

~~~mermaid
flowchart TD
    S["One StepExecution"] --> T["TaskExecutor"]
    T --> A["Thread A: chunk #1"]
    T --> B["Thread B: chunk #2"]
    T --> C["Thread C: chunk #3"]
    A --> PA["processor.process(item)"]
    B --> PB["processor.process(item)"]
    C --> PC["processor.process(item)"]
    PA --> P["Same ItemProcessor bean"]
    PB --> P
    PC --> P
    A --> WA["writer / transaction A"]
    B --> WB["writer / transaction B"]
    C --> WC["writer / transaction C"]
~~~

Arrows from the three `process` calls pointing to the same processor depict **object sharing** in the common configuration; the diagram does not claim every processor bean in every application shares the same lifecycle. If a bean uses a custom scope, inspect how that scope actually behaves.

In a multi-threaded step:

- **Chunks** are the unit assigned to concurrent executions, with no guarantee each item always gets its own thread.
- **Chunk completion order** can differ from read order. A chunk read earlier may commit after another chunk.
- Multiple transactions may exist simultaneously; throughput depends on the reader, processor, writer, DB, CPU, and executor configuration.
- **A single StepExecution** still represents that step. By default, there is no separate StepExecution per thread like in partitioning.
- Adding threads **does not automatically make every component thread-safe**.

### Comparison with Other Scaling Models

| Architecture | Parallel unit | Impact on ItemProcessor |
| --- | --- | --- |
| Multi-threaded step | Multiple chunks within **one StepExecution** | Multiple threads can invoke the same instance |
| Parallel steps/flows | Multiple independent steps/flows | Processor is only shared if bean wiring or shared services cause it |
| Local partitioning | Multiple worker StepExecutions for partitions | `@StepScope` can provide an instance per **partition StepExecution**; singleton beans can still be shared |
| Remote partitioning/chunking | Work runs on workers across middleware | Must account for process boundaries, messaging, retry/redelivery, and idempotency |

Because the topic is **ItemProcessor running across multiple threads**, reader/writer/JobRepository issues are discussed where they directly impact processor safety and results.

## 3. What Does Thread Safety Mean for ItemProcessor?

**Thread-safe** means concurrent calls still uphold defined invariants without corrupting state or returning wrong results due to contention. For a processor, three aspects must be evaluated separately:

1. **Processor state:** are any fields mutated inside `process`? Does that data belong to a single item or is it shared state?
2. **Dependencies:** does the processor invoke a formatter, cache, DAO, HTTP client, collection, or service with mutable state?
3. **Side effects:** besides returning output, does the processor update a DB, send messages, call APIs, increment balances, or write files? If an item is reprocessed due to rollback/retry, is that impact still valid?

A processor can be **thread-safe** yet still **not restart-safe**. For example, using an `AtomicLong` to generate sequence numbers ensures threads do not collide within the same JVM, but the order depends on scheduling and the counter is lost on process restart. If that sequence is used as a business key, results become non-deterministic.

A processor can also **hold no fields at all** and still be unsafe if it calls into a shared non-thread-safe dependency.

## 4. Bad Processor Example: Shared Mutable State

Consider this processor:

~~~java
@Component
class UnsafeOrderProcessor implements ItemProcessor<Order, OrderResult> {
    private long sequence = 0;
    private final List<Long> processedIds = new ArrayList<>();

    @Override
    public OrderResult process(Order order) {
        sequence++;                   // Non-atomic read-modify-write
        processedIds.add(order.id()); // ArrayList is not thread-safe

        return new OrderResult(
                order.id(),
                sequence,
                order.amount());
    }
}
~~~

When two threads read the same `sequence` value and increment it, both items can receive the same sequence number. Concurrent writes to `ArrayList` can also drop elements or corrupt internal structure. Because scheduling varies, the bug might only surface under heavy load.

Switching `sequence` to `AtomicLong` and `processedIds` to a concurrent collection may resolve **some in-memory races**, but still fails to solve:

- **Business ordering:** which item gets `sequence=1` depends on thread scheduling.
- **Restart:** an in-memory sequence does not correspond to committed positions in `JobRepository`.
- **Rollback:** the processor may have incremented the sequence or added an ID even if the DB transaction rolled back.
- **Retry:** the same item can pass through `process` multiple times.

If business logic needs a stable ID, use a key from the input data, a DB sequence with an appropriate contract, or a durable identification strategy. Never use processor call order in a thread pool as an identifier.

### Non-Thread-Safe Dependencies Also Cause Failures

~~~java
// Unsafe if this formatter is called concurrently:
private final SimpleDateFormat formatter =
        new SimpleDateFormat("yyyy-MM-dd");

// Replace with an immutable, thread-safe java.time type:
private static final DateTimeFormatter FORMATTER =
        DateTimeFormatter.ISO_LOCAL_DATE;
~~~

`DateTimeFormatter` is immutable and safe to share. For caches or concurrently updated maps, never use a plain `HashMap` assuming operations are safe; however, `ConcurrentHashMap` only protects individual map operations and does not automatically make a multi-step business sequence consistent.

## 5. Preferred Design: Stateless, Deterministic, One Result per Item

Ideally, a processor behaves like a pure function:

~~~text
output = process(input, immutable configuration)
~~~

The same input and the same immutable rule set produce the same output; all intermediate variables live on the call stack. Never use mutable fields to hold the current item's data.

Spring Batch 5.x, Java 17+ example:

~~~java
record Order(
        long id,
        BigDecimal amount,
        BigDecimal discountRate,
        LocalDate businessDate) {}

record OrderResult(
        long orderId,
        BigDecimal netAmount,
        LocalDate businessDate) {}

class InvalidOrderException extends RuntimeException {
    InvalidOrderException(long id, String detail) {
        super("Order " + id + ": " + detail);
    }
}

@Bean
ItemProcessor<Order, OrderResult> orderProcessor() {
    return order -> {
        if (order.amount() == null
                || order.amount().signum() < 0
                || order.discountRate() == null
                || order.discountRate().compareTo(BigDecimal.ZERO) < 0
                || order.discountRate().compareTo(BigDecimal.ONE) > 0) {
            throw new InvalidOrderException(order.id(), "invalid amount/rate");
        }

        BigDecimal net = order.amount()
                .multiply(BigDecimal.ONE.subtract(order.discountRate()))
                .setScale(2, RoundingMode.HALF_UP);

        return new OrderResult(order.id(), net, order.businessDate());
    };
}
~~~

Because `BigDecimal`, `LocalDate`, and the input/output records in this example are used immutably, each invocation processes only that item's data and writes no shared state. The processor can be invoked concurrently on the same instance without `synchronized`.

**Determinism also depends on inputs and configuration.** If the processor reads `LocalDate.now()` or live exchange rates on every call, retries can yield different results. Fix the business date, rule version, or exchange rate in the input/job parameters/snapshot and pass it to the processor via an immutable dependency.

If you need to **filter valid items** (such as dropping canceled orders), the processor can return `null` per the Spring Batch contract. This increments **`filterCount`** and differs from throwing an exception and **skipping** a bad item.

## 6. Configuring a Multi-Threaded Step

A basic configuration using `TaskExecutor` in Spring Batch 5.x:

~~~java
@Bean
ThreadPoolTaskExecutor chunkExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("batch-chunk-");
    executor.initialize();
    return executor;
}

@Bean
Step orderStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Order> orderReader,
        ItemProcessor<Order, OrderResult> orderProcessor,
        ItemWriter<OrderResult> orderWriter,
        @Qualifier("chunkExecutor") TaskExecutor chunkExecutor) {

    return new StepBuilder("orderStep", jobRepository)
            .<Order, OrderResult>chunk(200, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .taskExecutor(chunkExecutor)
            .build();
}
~~~

This example focuses on step configuration: the reader and writer beans must be implemented appropriately for concurrent use. **Do not take this snippet as proof that every reader/writer is thread-safe.**

**Parameter meanings:**

| Parameter | Meaning | Risk if poorly chosen |
| --- | --- | --- |
| `chunk(200, ...)` | Each transaction normally processes up to 200 items | Large chunks increase memory, rollback duration, and lock hold time |
| Core/max threads = 4 | Caps worker threads executing chunk tasks in this executor | Too many threads can overload DB/CPU |
| Queue capacity = 8 | Bounds waiting tasks in the executor | Large queues hide bottlenecks; too-low bounds can trigger task rejection |
| Transaction manager | Manages chunk transaction boundaries | Side effects using non-participating resources may not roll back |
| DataSource pool | Supplies connections for read/write/metadata as used by the app | Pool exhaustion, starvation, and timeouts |

In several Spring Batch 5 releases, the legacy `throttleLimit` setting was **deprecated**; actual throttling behavior also depends on the version and repeat/throttle mechanism used. Never treat `maxPoolSize` as a hard guarantee of concurrent chunk count if another layer also enforces a limit. Check your version and measure active threads/chunks in the target environment.

### Readers and Writers Can Become Bottlenecks or Fault Sources

**A stateless processor cannot rescue a non-thread-safe reader/writer.** Many readers hold a cursor, read position, or mutable buffer and cannot be shared freely across chunks. Ways to address this:

- Choose a reader whose implementation documentation guarantees safe concurrent reads and disable state saving when aligned with your restart contract.
- If you must use a stateful reader, consider a synchronized wrapper like `SynchronizedItemStreamReader` for compatible readers, keeping in mind serialized reader access can become a bottleneck.
- **Synchronization does not make restarts automatically correct**: chunks processed out of order can leave reader checkpoints unrepresentative of committed items.
- When bounded, ordered restarts are required, consider **local partitioning** where each StepExecution/reader owns an independent input slice.
- The writer must be evaluated separately for concurrent calls, transactions, unique constraints, locks, and idempotency.

Never assume a `JdbcCursorItemReader`, `FlatFileItemReader`, or custom writer is safe just because the step has a `TaskExecutor`.

## 7. Why @StepScope Does Not Create a Separate Processor per Thread

A dangerous misconception:

~~~java
@Bean
@StepScope
ItemProcessor<Order, OrderResult> myProcessor() {
    return new StatefulOrderProcessor();
}
~~~

`@StepScope` binds bean lifecycle to **StepExecution**, not to each **thread** or each **item**. In a multi-threaded step, threads processing chunks of the same StepExecution can use **the exact same scoped processor instance**. Therefore, adding `@StepScope` **does not replace** thread-safety verification.

`@StepScope` remains useful when a processor needs job parameters:

~~~java
@Bean
@StepScope
ItemProcessor<Order, OrderResult> discountProcessor(
        @Value("#{jobParameters['discountVersion']}") String version,
        DiscountRulesRepository rulesRepository) {

    // Only read an immutable rule snapshot for the StepExecution.
    DiscountRules rules = rulesRepository.loadImmutable(version);

    return order -> new OrderResult(
            order.id(),
            rules.calculateNet(order.amount(), order.discountRate()),
            order.businessDate());
}
~~~

In this example, `DiscountRules` must genuinely be immutable or support concurrent reads. If `loadImmutable` returns an object with an unsynchronized mutable cache, adding `@StepScope` still does not make the processor safe.

**Comparison:** in **partitioning**, worker partitions get their own StepExecution, so `@StepScope` can create a separate instance per StepExecution. However, if a worker step itself enables multiple threads, the instance inside that partition can still be called concurrently.

## 8. When a Processor Must Hold State

Some problems require caching, rate limiting, statistics, or cross-item checks. Clearly separate **auxiliary state** from **state that determines business outcomes**:

| Need | Suggested design | Limits to remember |
| --- | --- | --- |
| Count calls for observability | `LongAdder`, Micrometer counter, or tagged metrics | Counters do not match committed items during rollbacks/retries |
| Cache lookup data | Immutable data or concurrent cache with safe loading strategy | Cache keys must include version/snapshot; watch eviction impact |
| Use formatters/rules | Choose immutable objects, pass via constructor | Never share mutable formatter instances |
| Record item history | Write transactionally with business keys and unique constraints | Never use an `ArrayList` in the processor as the source of truth |
| Group aggregations | Push aggregation to the DB, or design a reducer/partition by key | Results depend on order if the operation is non-commutative |
| Rate limiting | Use a thread-safe limiter in a dedicated service | Reduces throughput; can make global limits behave unexpectedly |

### Is Using `synchronized` a Solution?

~~~java
@Override
public synchronized OrderResult process(Order order) {
    return compute(order);
}
~~~

Synchronizing the entire `process` method prevents concurrent access to instance state, but essentially **serializes processing**. If the processor is the most CPU-intensive stage, this can wipe out the benefits of a multi-threaded step. Synchronization is only helpful when the critical section is short and invariants are well defined; measure actual contention.

### Does ThreadLocal Give Safe Per-Thread State?

`ThreadLocal` isolates values by thread, yet thread pools **reuse threads** across chunks, StepExecutions, and even jobs depending on configuration. It can retain stale data, leak memory, or mix up correlation IDs. If forced to use `ThreadLocal`, define its lifecycle, initialize and clean up with `try/finally` (`remove()`), and verify whether async callbacks switch threads. Never use `ThreadLocal` as checkpoint/restart state.

## 9. Retry, Skip, and Rollback Can Re-Invoke process(item)

In fault-tolerant chunk processing, read, process, or write errors can trigger retry/skip/rollback. Depending on the case, the framework can **re-invoke `ItemProcessor` for an item**. For a processor shared across threads, account for both conditions: **overlapping calls** and **repeated calls**.

Example:

~~~java
new StepBuilder("orderStep", jobRepository)
        .<Order, OrderResult>chunk(200, transactionManager)
        .reader(orderReader)
        .processor(orderProcessor)
        .writer(orderWriter)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidOrderException.class)
        .skipLimit(100)
        .taskExecutor(chunkExecutor)
        .build();
~~~

This snippet illustrates policy configuration, not a recommendation to skip or retry every exception type. `TransientDataAccessException` represents recoverable data errors; `InvalidOrderException` is a data error requiring an explicit business policy. Retry/skip listeners, metrics, and the writer must also be concurrency-safe.

### Distinguishing Filter, Skip, and Rollback

| Situation | Primary behavior | What to check |
| --- | --- | --- |
| Processor returns `null` | Item is **filtered**, not passed to writer | `filterCount`, filtering rules |
| Processor throws skippable exception | Item is **skipped** up to limit | `processSkipCount`, root cause, and logging |
| Transient error is retried | Call may be re-executed | Idempotency, retry limit, and backoff interval |
| Chunk rollback | Transactional writes may be rolled back | External non-transactional side effects may have occurred |
| Job/step restart | Reprocesses data according to checkpoint | Input snapshot, reader state, and duplicate-safe writer |

**Avoid sending emails, debiting accounts, or publishing events directly inside `process`** without deduplication or transaction alignment. A processor that is stateless in memory can still produce duplicate side effects upon retry.

### Idempotent Writer to Protect Output

PostgreSQL example for per-order computed data:

~~~sql
CREATE TABLE order_result (
    job_key       VARCHAR(100) NOT NULL,
    order_id      BIGINT NOT NULL,
    net_amount    NUMERIC(18, 2) NOT NULL,
    business_date DATE NOT NULL,
    PRIMARY KEY (job_key, order_id)
);

INSERT INTO order_result(job_key, order_id, net_amount, business_date)
VALUES (:jobKey, :orderId, :netAmount, :businessDate)
ON CONFLICT (job_key, order_id)
DO UPDATE SET
    net_amount = EXCLUDED.net_amount,
    business_date = EXCLUDED.business_date;
~~~

The `(job_key, order_id)` key ensures a reprocessed item still leaves **one result row** per logical job. However, UPSERT does not solve every business rule: if two evaluations compute different values, the last write overwrites the previous one. Pin snapshots/rules or use input versioning and conflict checks to preserve correctness. For side effects that emit external messages, you may need a transactional outbox and idempotent consumers.

## 10. Ordering, Isolation, and Concurrency vs. True Parallelism

A multi-threaded step does not guarantee `process(A)` finishes before `process(B)` simply because the reader read A before B. Likewise, the `write` and commit of the chunk containing A may happen after the chunk containing B.

Consequences:

- Do not build business rules relying on `process` being called in ascending ID order.
- If items are independent, out-of-order processing is usually fine; if sequential processing per account key is needed, partition by key or use a dedicated synchronization/transaction strategy.
- Never assume `readCount == writeCount` in every scenario; filters, skips, and failures affect counts.
- Two threads updating the same DB row can cause **lost updates**, lock contention, or deadlocks depending on SQL/isolation level. A stateless processor does not fix write contention.
- If **exact completion ordering** is required, a free-running multi-threaded step may not be suitable.

For **cumulative balance updates**, processing two transactions for the same account in parallel and adding onto a previously read value is unsafe. Options include atomic DB updates, sorting/isolating by account key, or partitioning by account instead of arbitrary chunk distribution.

## 11. Unit Testing a Pure Processor Before Testing the Step

Unit tests verify the processor computes accurately, is deterministic, and does not mutate input:

~~~java
@Test
void computesSameResultForSameInput() throws Exception {
    ItemProcessor<Order, OrderResult> processor = orderProcessor();
    Order input = new Order(
            8742L,
            new BigDecimal("120.00"),
            new BigDecimal("0.10"),
            LocalDate.of(2026, 11, 26));

    OrderResult first = processor.process(input);
    OrderResult second = processor.process(input);

    assertEquals(new BigDecimal("108.00"), first.netAmount());
    assertEquals(first, second);
    assertEquals(new BigDecimal("120.00"), input.amount());
}
~~~

However, **producing the same output for the same input across two sequential calls does not prove thread safety**. A racy processor may fail only when two calls overlap in time. Hence, an integration test that creates controlled concurrency is needed.

## 12. Integration Test: Proving `process` Runs on Multiple Threads

Do not merely time the job and conclude "it ran faster so it must be parallel." Runtime depends on CPU, CI, DB, GC, and data size. A more reliable test uses a **CountDownLatch** to hold two `process` invocations in flight simultaneously.

### 12.1. Test-Only Processor Probe

~~~java
final class ProcessorOverlapProbe implements ItemProcessor<Integer, Integer> {
    final CountDownLatch bothEntered = new CountDownLatch(2);
    final CountDownLatch allowFinish = new CountDownLatch(1);
    final AtomicInteger active = new AtomicInteger();
    final AtomicInteger maxActive = new AtomicInteger();
    final Set<String> threads = ConcurrentHashMap.newKeySet();

    @Override
    public Integer process(Integer item) throws Exception {
        threads.add(Thread.currentThread().getName());
        int now = active.incrementAndGet();
        maxActive.accumulateAndGet(now, Math::max);
        bothEntered.countDown();
        try {
            if (!allowFinish.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Timed out waiting for concurrency test");
            }
            return item * 2;
        } finally {
            active.decrementAndGet();
        }
    }
}
~~~

The probe records **the number of active process calls**. If the test observes both calls entered before releasing the gate (`maxActive >= 2`), that is direct proof of overlap. The `Set` of thread names detects execution on two threads, though thread name count alone **does not prove** calls overlapped in time.

### 12.2. Test Step with Two Items, One Item per Chunk

To decouple processor concurrency testing from JDBC reader complexity, use an **atomic** reader over an immutable list. This reader is strictly a test fixture, **has no durable checkpoint**, and must not replace a production reader.

~~~java
@TestConfiguration(proxyBeanMethods = false)
class ProcessorConcurrencyTestConfig {
    @Bean
    ProcessorOverlapProbe processorProbe() {
        return new ProcessorOverlapProbe();
    }

    @Bean
    @StepScope
    ItemReader<Integer> testReader() {
        List<Integer> values = List.of(10, 20);
        AtomicInteger position = new AtomicInteger();
        return () -> {
            int index = position.getAndIncrement();
            return index < values.size() ? values.get(index) : null;
        };
    }

    @Bean
    ThreadPoolTaskExecutor testChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("test-chunk-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step concurrentProcessorStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("testReader") ItemReader<Integer> testReader,
            ProcessorOverlapProbe processorProbe,
            @Qualifier("testChunkExecutor") TaskExecutor executor) {
        return new StepBuilder("concurrentProcessorStep", jobRepository)
                .<Integer, Integer>chunk(1, transactionManager)
                .reader(testReader)
                .processor(processorProbe)
                .writer(chunk -> { /* do not write to external systems */ })
                .taskExecutor(executor)
                .build();
    }

    @Bean
    Job processorConcurrencyJob(JobRepository jobRepository,
                                Step concurrentProcessorStep) {
        return new JobBuilder("processorConcurrencyJob", jobRepository)
                .start(concurrentProcessorStep)
                .build();
    }
}
~~~

With `chunk(1)`, the two items can belong to two distinct chunks; the executor configuration permits at least two threads. `@StepScope` here creates **a fresh reader per StepExecution**, while `AtomicInteger` guards position allocation when two threads access that reader. The reader still **lacks restartability**, as it is a scheduling test fixture.

### 12.3. JUnit 5 Integration Test

This assumes the test application has valid Spring Batch infrastructure (`JobRepository`, transaction manager, `DataSource`) and runs only one test using this probe per context instance. Use `@DirtiesContext` or create fresh fixtures per test if organizing multiple test cases.

~~~java
@SpringBatchTest
@SpringBootTest(properties = "spring.batch.job.enabled=false")
@Import(ProcessorConcurrencyTestConfig.class)
class ProcessorConcurrencyIT {
    @Autowired JobLauncherTestUtils jobLauncherTestUtils;
    @Autowired ProcessorOverlapProbe probe;
    @Autowired
    @Qualifier("processorConcurrencyJob")
    Job job;

    @Test
    void processorCallsActuallyOverlap() throws Exception {
        jobLauncherTestUtils.setJob(job);
        ExecutorService launcherThread = Executors.newSingleThreadExecutor();

        JobParameters params = new JobParametersBuilder()
                .addString("test.run.id", UUID.randomUUID().toString())
                .toJobParameters();

        try {
            Future<JobExecution> jobFuture = launcherThread.submit(
                    () -> jobLauncherTestUtils.launchJob(params));

            try {
                assertTrue(probe.bothEntered.await(15, TimeUnit.SECONDS),
                        "Two chunks must reach process concurrently");
                assertEquals(2, probe.threads.size());
                assertTrue(probe.maxActive.get() >= 2);
                assertFalse(jobFuture.isDone(),
                        "Job must still be waiting at probe");
            } finally {
                probe.allowFinish.countDown();
            }

            JobExecution execution = jobFuture.get(35, TimeUnit.SECONDS);
            assertEquals(BatchStatus.COMPLETED, execution.getStatus());

            StepExecution step = execution.getStepExecutions().iterator().next();
            assertEquals(2L, step.getReadCount());
            assertEquals(2L, step.getWriteCount());
        } finally {
            probe.allowFinish.countDown();
            launcherThread.shutdownNow();
        }
    }
}
~~~

In some Spring Batch/Boot setups, you must configure `JobLauncherTestUtils` or `JobLauncher` specifically for the test; the snippet assumes `@SpringBatchTest` is configured cleanly and has only the target job. Imports from JUnit 5, Spring Batch, Spring Boot Test, `java.util.concurrent`, and `java.util` are omitted to focus on the core idea.

**Why run `launchJob` on a separate thread?** In many setups, `launchJob` blocks until the job completes; if called on the test thread before awaiting the latch, the test could never open the gate for the processor. A separate executor for **launching the test** is distinct from the executor running chunks.

**Note on timeouts:** latch timeouts are **anti-hang safeguards**; they are not an assertion that production processors must finish in 15 seconds. On test failure, `finally` always releases the gate to avoid leaking parked threads. If the executor is swapped to single-threaded or `.taskExecutor(...)` is accidentally dropped, the test must fail because two calls cannot reach the latch together.

## 13. Testing Data Correctness, Failures, and Restarts

Overlap testing is **necessary**, but it only verifies concurrent execution structure. For real workloads, three additional layers of proof are needed:

| Test layer | Scenario | Key assertions |
| --- | --- | --- |
| **Data correctness** | Load N items with unique IDs, run with multiple threads | Zero missing/duplicate keys; accurate transformed values; expected filters/skips |
| **Fault tolerance** | Inject transient process failures or invalid records | Retry/skip obeys policy; zero duplicate side effects |
| **Restart** | Stop or fail mid-run after several chunks commit | Resumes cleanly as required, zero duplicate business effects |
| **Resource contention** | Shrink DB pool or have multiple workers write the same table | No lost updates; no unhandled deadlocks |
| **Performance** | Compare 1, 2, 4, 8 threads on the same workload | Throughput/CPU/GC/DB wait match the bottleneck hypothesis |

### Restart Tests Must Use Durable Sources

Do not use the `AtomicInteger` reader from Section 12 to conclude a production job restarts safely. It persists no durable checkpoint. For restart tests:

1. Use a stable database or input file with a fixed dataset and unique keys.
2. Record `JobExecution`, `StepExecution`, read/write/commit/rollback counts, and target data from the first run.
3. Inject a failure after several chunks have committed, causing the job to fail.
4. Restart the **same JobInstance** with consistent identifying `JobParameters` after fixing the fault cause.
5. Check the output key set and final values, and reconcile external non-transactional side effects.

A multi-threaded step can complete chunks out of order, so reader checkpoint/restart strategies must be verified **with extra rigor**. If the data source cannot precisely identify already-processed items on restart, consider partitioning into non-overlapping ranges or designing idempotent replay instead of relying solely on a single read position.

### Negative Testing to Prove Tests Can Catch Bugs

In a **dedicated test environment**, try:

- Switching the pure processor to one with a mutable `long counter`, generating many items, and verifying invariant checks catch duplicates/missing order as required.
- Swapping the executor for a sequential executor: the overlap test must **fail with timeout**, not hang.
- Having the writer throw a transient error after some items; verify retry/rollback and result idempotency.
- Deliberately slowing one thread down; verify nothing assumes commit order matches input order.

These intentionally broken variants are not production configurations and must never remain on the normal job execution path.

## 14. Measuring Bottlenecks Before and After Adding Threads

Adding threads helps when work is parallelizable and headroom remains. For example, if the processor is CPU-heavy while DB reads/writes are lightweight, running chunks concurrently can boost throughput. If most time is spent waiting for DB connections or inside a `synchronized` block, adding threads can make the job **slower**.

Track at minimum:

- **Throughput:** items read/written per second, total job duration, throughput per configuration.
- **Processor:** average and p95/p99 `process` time (if instrumentation allows), concurrent calls, errors/retries/filters.
- **Executor:** active threads, queue depth, rejected tasks, task wait time.
- **DB:** active/idle/waiting connections, commit latency, lock waits, deadlocks, batch write duration.
- **JVM:** CPU utilization, heap allocation, GC pauses, thread contention.
- **Batch metadata:** `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`.

Experiments can start like this:

| Trial | Thread pool | Chunk size | What to observe |
| --- | --- | --- | --- |
| A | 1 thread | 100 | Correctness and duration baseline |
| B | 2 threads | 100 | Is there remaining CPU/DB headroom? |
| C | 4 threads | 100 | Does throughput scale proportionally? |
| D | 4 threads | 200 | Do fewer commits outweigh higher memory/rollback cost? |
| E | 8 threads | 200 | Do queues/connection pools become the bottleneck? |

This is an **experiment matrix**, not universal optimal settings. During comparisons, keep the dataset, rule version, DB infrastructure, and load conditions as steady as possible. If the source uses caching, note warm-up effects.

Never draw conclusions solely from `maxPoolSize`: measure **actual overlapping processor calls**, reader/writer durations, and active connections. If the processor is purely CPU-bound and CPU is already saturated, adding threads mostly increases context switching.

## 15. Common Error Symptoms

| Symptom | Possible root cause | Resolution |
| --- | --- | --- |
| Random wrong data when multithreading enabled | Mutable fields, non-thread-safe formatter/cache | Make processor stateless; audit dependencies |
| Unstable item sequence numbers | Relying on a counter or `process` order | Use business keys/snapshots; remove scheduling dependence |
| Duplicate side effects after retry | Processor calls API/sends message outside transaction | Move side effects to outbox/idempotent operations |
| More threads but flat throughput | Synchronized reader, small DB pool, locked writer | Measure bottlenecks; consider partitioning |
| Job completes but data missing after restart | Reader checkpoint incompatible with out-of-order chunks | Test restarts; split into stable regions and deduplicate |
| Processor runs sequentially despite pool size 8 | Executor/throttle limit or another bottleneck | Run overlap probe, inspect active thread metrics, check configuration |
| Memory grows over time | Processor accumulates List/Map, uncleaned ThreadLocal, huge queue | Avoid retaining items, clean ThreadLocal, bound queue |
| Unexpected skip count | Confusing filter, skip, and rollback/retry | Reconcile per-item outcomes and `StepExecution` stats |

## 16. Practical Workflow for Applying to a Real Job

1. **Audit the existing processor:** list mutable fields, caches, formatters, listeners, called services, and non-transactional actions.
2. **Refactor to stateless:** immutable inputs, local intermediates, fresh outputs, immutable rule snapshots; use stable business keys.
3. **Check reader/writer:** verify thread-safety and restart contracts, transaction boundaries, unique constraints, and idempotency.
4. **Measure single-threaded baseline:** items/second, CPU, DB latency, GC, errors, and filter/skip rates.
5. **Enable bounded TaskExecutor:** start with 2 threads, scaling up gradually while metrics show headroom.
6. **Run overlap integration test:** use a latch to confirm `process` actually runs concurrently.
7. **Run data/fault/restart tests:** check counts and values, induce rollbacks, verify reruns do not duplicate effects.
8. **Monitor in production:** alert on throughput, backlog, connection waits, skips/retries, and data discrepancies; retain a knob to reduce concurrency if new bottlenecks appear.

### Pre-Production Checklist

- [ ] `ItemProcessor` and every dependency it calls are thread-safe, or hold no mutable shared state.
- [ ] Processor output does not depend on execution order or retry timing outside the business contract.
- [ ] `@StepScope` is properly understood as **StepExecution-scoped**, not per-thread scope.
- [ ] Reader/writer match concurrent chunk processing and the actual restart strategy.
- [ ] Write operations are guarded by transactions, unique keys, and idempotency where required.
- [ ] Concurrency latch tests, data correctness tests, rollback tests, and restart tests are in place.
- [ ] Executor, queue, and DB pool sizes are derived from measurements; never configure unbounded concurrency.
- [ ] Metrics, log correlation, and a fallback to lower concurrency on resource saturation are ready.

**Takeaway:** With a multi-threaded step, the core question is not just **"does Spring Batch spawn multiple threads?"** but **"when multiple threads call the same ItemProcessor, does it still return accurate results, survive retry/restart, and use resources efficiently?"**. Stateless design, immutable data, idempotent writers, and controlled concurrency testing form the foundation for scaling large workloads reliably.
