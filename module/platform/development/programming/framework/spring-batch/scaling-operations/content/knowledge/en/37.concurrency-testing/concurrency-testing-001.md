# Test multi-threaded step

## 1. Objectives of the test

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and suitable distributed architectures. Adding a `TaskExecutor` to a Step only makes sense if it proves **real concurrent execution, accurate business results, safe retry/restart, and improved throughput within resource limits**.

This lesson belongs to the **Testing concurrency** chapter and focuses on **Test multi-threaded step**: designing test cases for a chunk-oriented Step configured for parallel execution.

Suppose a job processes 100,000 invoices:

1. `ItemReader` reads invoices by ID.
2. `ItemProcessor` calculates fees and validates business rules.
3. `ItemWriter` updates the `invoice_result` table with a unique key `invoice_id`.
4. The Step uses an executor with up to four workers.

The testing question does not stop at "did the job return `COMPLETED`?". It must answer:

- Are there **at least two calls overlapping in time**, or just multiple different thread names?
- Does each input invoice key have exactly one valid result in the output when there is no skip/filter?
- When the reader, processor, or writer fails, are the commit/rollback counts, retries, and checkpoints reasonable?
- Does restarting the same `JobInstance` after a failure skip or duplicate any data?
- When increasing concurrency, does the system hit CPU limits, connection pool limits, DB locks, timeouts, or executor queue limits?

We will separate testing **correctness** and **performance**. A throughput benchmark cannot replace race condition testing; a test with latches also does not prove an optimal configuration in production.

## 2. Identify the exact Spring Batch version before testing

The same `.taskExecutor(...)` method has different units of concurrent execution across Spring Batch generations. This is the root cause of many tests drawing wrong conclusions.

| Characteristic | Spring Batch 5.2 | Spring Batch 6.0 and later, chunk-oriented Step |
| --- | --- | --- |
| Work dispatched to worker | **The entire chunk**: read → process → write → commit | **`ItemProcessor.process(...)`** calls are executed concurrently |
| Reader | Can be called from multiple workers | Reads sequentially on the Step coordinator thread |
| Processor | Can be called concurrently | Can be called concurrently |
| Writer | Can be called from multiple workers | Writes sequentially on the Step coordinator thread |
| Transaction | Chunk transaction runs inside the chunk worker | Chunk transaction is on the coordinator thread; the transaction is not automatically propagated to processor workers |
| Chunk configuration style | `.chunk(size, transactionManager)` | `.chunk(size).transactionManager(transactionManager)` |
| Where to place concurrency probes in tests? | Can measure at the chunk cycle or processor, while also checking reader/writer | Place probes **inside the processor**; do not require the writer to run on multiple threads |

**Consequence:** In Spring Batch 6.x, a test that fails because the writer does not run concurrently is a **test with wrong expectations**. Conversely, in Spring Batch 5.x, if the reader uses a shared mutable cursor that is not thread-safe, a test that only checks the processor will miss risks.

Spring Batch 6.x provides `ChunkOrientedStepBuilder.taskExecutor(AsyncTaskExecutor)` for concurrent item processing. The legacy approach of running tasklet/chunk via `AbstractTaskletStepBuilder.taskExecutor(TaskExecutor)` has been deprecated since 6.0. When upgrading, both **test assumptions** and Step configuration must be updated.

## 3. PASS criteria set for a multi-threaded Step

Before writing tests, translate requirements into verifiable **invariants**.

| Category | PASS condition | Good evidence |
| --- | --- | --- |
| Concurrency present | At least two tasks execute `process` simultaneously (6.x), or two chunks execute concurrently (5.x) | `maxActive >= 2`; latch/phaser with timeout; timeline trace |
| Complete data | For N items, without filter/skip: N input keys appear in the target table | Reconcile key set and count from **committed DB** |
| No duplicates | Each business key has exactly one output record | `UNIQUE(invoice_id)` and query `GROUP BY ... HAVING COUNT(*) > 1` |
| Order-independent | Logical results match the sequential baseline, even if completion order differs | Compare `Map<BusinessKey, Result>` or sets; do not compare write order |
| Correct retry | Transient errors are retried according to policy, permanent errors are skipped/failed | Fault injection, retry attempt audit, Step status |
| Safe restart | Failed job restarted with the same identifying parameters neither misses nor duplicates | `JobExecution` history, checkpoint, final DB results |
| Data isolation | Two independent tests do not contend for the same JobInstance, metadata, and input | Dedicated fixtures, separate schema/job params, or properly scoped cleanup |
| Stable resources | No unexpected task rejections, thread/connection leaks, or deadlocks | Queue/active threads, Hikari, database locks, timeouts |
| Performance | Throughput improves while results remain accurate | Measured with the same dataset and background load; multiple runs |

**Do not equate:** `BatchStatus.COMPLETED` only states that the framework completed the processing flow as configured. It does not prove that data has no duplicates, no lost records, or no side effects outside the transaction.

## 4. Three-tier testing strategy

**Tier A — Component concurrency testing.** Invoke the processor multiple times from two or more threads, creating deliberate interleaving scenarios. Suitable for finding shared mutable state, shared resources, and race conditions; faster than running the entire job.

**Tier B — Step/Job integration testing.** Initialize Spring Batch with a real `JobRepository`, pass a `TaskExecutor`, and run a Step on a bounded fixture. Verify actual concurrency and written data. This is the focus of this lesson.

**Tier C — Production-like failure and performance testing.** Use a real database/container, larger datasets, pools/timeouts close to the real system; fault injection, restart, concurrent launches, stop/shutdown, and benchmarks. Only at this tier can you observe lock contention, connection pools, and isolation levels on the production DB.

For tests requiring checkpoints/restarts or multiple concurrent executions, use a **JDBC JobRepository** with an appropriate metadata schema. In Spring Batch 6.x, the default `@EnableBatchProcessing` configuration may use `ResourcelessJobRepository`, an implementation that is **not thread-safe, not persistent, and unsuitable for multi-threaded restart tests**. In the sample test below, we explicitly enable `@EnableJdbcJobRepository` and use H2.

## 5. Using a latch to prove two processors run concurrently

### 5.1 Why counting thread names or using sleep is not enough?

The following snippet is not strong enough:

```java
Set<String> threadNames = ConcurrentHashMap.newKeySet();

public ScoredInvoice process(Invoice invoice) {
    threadNames.add(Thread.currentThread().getName());
    return calculate(invoice);
}
```

Seeing two thread names does not prove they ran **overlapping in time**. An executor can alternate between multiple workers while only doing one piece of work at a time. Conversely, a test using `Thread.sleep(100)` and comparing total duration is easily flaky because CPU, GC, CI, and disk speeds vary.

A more reliable approach is to use a **`CountDownLatch`** so that two processor calls reach the same point before being allowed to finish. At the same time, measure the number of active calls:

```text
worker-1: process(1) -> active=1 -> arrived ----┐
                                                 ├── both arrived -> proceed together
worker-2: process(2) -> active=2 -> arrived ----┘

maxActive == 2    => at least two process(...) calls overlapped
maxActive == 1    => parallelism has not been proven
```

**Conditions for a valid test:** the pool must have at least two workers, the Step must have at least two independent items, and `chunkSize >= 2` in the Spring Batch 6.x example. The latch must **have a timeout** so that when misconfigured, the test fails with a clear error instead of hanging indefinitely.

### 5.2 JUnit Jupiter + Spring Batch 6.x integration example

The sample below sets up a two-item job where the processor uses a latch and the writer stores results in memory to demonstrate overlap verification. This is a **concurrency success test**, not yet a business data transaction/restart test: to test real rollback, replace the writer with JDBC and reconcile against the database as shown later.

Required on the test classpath: Spring Batch 6.x (`spring-batch-core`, `spring-batch-test`), Spring Test/JUnit Jupiter, Spring JDBC, and H2. The imports use **Spring Batch 6.x packages**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.job.Job;
import org.springframework.batch.core.job.JobExecution;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.StepExecution;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.configuration.annotation.EnableJdbcJobRepository;
import org.springframework.batch.infrastructure.item.ItemProcessor;
import org.springframework.batch.infrastructure.item.ItemReader;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.batch.test.JobOperatorTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.transaction.PlatformTransactionManager;

@SpringBatchTest
@SpringJUnitConfig(MultiThreadedStepTest.Config.class)
class MultiThreadedStepTest {

    @Autowired
    private JobOperatorTestUtils batchTests;

    @Autowired
    private OverlapProbe probe;

    @Autowired
    private Results results;

    @Test
    void processorsReallyOverlapAndAllItemsAreWritten() throws Exception {
        // JobOperatorTestUtils automatically generates unique JobParameters for this run.
        JobExecution execution = batchTests.startJob();

        assertEquals(BatchStatus.COMPLETED, execution.getStatus());
        assertTrue(probe.maxActive() >= 2,
                "Expected two overlapping process(...) calls");

        List<Long> actual = results.snapshot();
        assertEquals(2, actual.size(), "No missing/duplicate output");
        assertEquals(Set.of(10L, 20L), Set.copyOf(actual));

        StepExecution step = execution.getStepExecutions()
                .iterator().next();
        assertEquals(2L, step.getReadCount());
        assertEquals(2L, step.getWriteCount());
    }

    static final class OverlapProbe implements ItemProcessor<Long, Long> {
        private final CountDownLatch bothArrived = new CountDownLatch(2);
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicInteger peak = new AtomicInteger();

        @Override
        public Long process(Long id) throws Exception {
            int inFlight = active.incrementAndGet();
            peak.accumulateAndGet(inFlight, Math::max);
            try {
                bothArrived.countDown();
                if (!bothArrived.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "No overlap: check executor, chunk size and input");
                }
                return id * 10L;
            } finally {
                active.decrementAndGet();
            }
        }

        int maxActive() {
            return peak.get();
        }
    }

    static final class Results {
        private final List<Long> committed =
                new CopyOnWriteArrayList<>();

        void addAll(List<? extends Long> items) {
            committed.addAll(items);
        }

        List<Long> snapshot() {
            return List.copyOf(committed);
        }
    }

    @Configuration
    @EnableBatchProcessing
    @EnableJdbcJobRepository
    static class Config {

        @Bean
        DataSource dataSource() {
            return new EmbeddedDatabaseBuilder()
                    .setType(EmbeddedDatabaseType.H2)
                    .addScript(
                        "org/springframework/batch/core/schema-h2.sql")
                    .build();
        }

        @Bean
        PlatformTransactionManager transactionManager(DataSource dataSource) {
            return new JdbcTransactionManager(dataSource);
        }

        @Bean
        ThreadPoolTaskExecutor processorExecutor() {
            ThreadPoolTaskExecutor executor =
                    new ThreadPoolTaskExecutor();
            executor.setCorePoolSize(2);
            executor.setMaxPoolSize(2);
            executor.setQueueCapacity(2);
            executor.setThreadNamePrefix("test-process-");
            // Spring manages initializing/destroying this bean.
            return executor;
        }

        @Bean
        OverlapProbe overlapProbe() {
            return new OverlapProbe();
        }

        @Bean
        Results results() {
            return new Results();
        }

        @Bean
        ItemReader<Long> reader() {
            AtomicInteger nextId = new AtomicInteger();
            return () -> {
                int id = nextId.incrementAndGet();
                return id <= 2 ? (long) id : null;
            };
        }

        @Bean
        ItemWriter<Long> writer(Results results) {
            return chunk -> results.addAll(
                    new ArrayList<>(chunk.getItems()));
        }

        @Bean
        Step concurrentStep(
                JobRepository repository,
                PlatformTransactionManager transactionManager,
                ItemReader<Long> reader,
                OverlapProbe processor,
                ItemWriter<Long> writer,
                ThreadPoolTaskExecutor processorExecutor) {

            return new StepBuilder("concurrentStep", repository)
                    .<Long, Long>chunk(2)
                    .transactionManager(transactionManager)
                    .reader(reader)
                    .processor(processor)
                    .writer(writer)
                    .taskExecutor(processorExecutor)
                    .build();
        }

        @Bean
        Job testJob(JobRepository repository, Step concurrentStep) {
            return new JobBuilder("testConcurrencyJob", repository)
                    .start(concurrentStep)
                    .build();
        }
    }
}
```

**Conclusions from the example:**

- `bothArrived` only reaches 0 when **both processor calls have started**; if the Step runs sequentially or the pool has only one thread, the first worker waits up to five seconds and then fails.
- `active` is incremented before waiting on the latch and decremented in `finally`; `peak` records the maximum number of simultaneously active processors. The test asserts `peak >= 2` instead of strictly forcing only two workers in every run.
- Two input items `1L, 2L` produce `10L, 20L`. The test checks **both size and value set** so duplicate outputs do not slip through.
- `@EnableJdbcJobRepository` creates a JDBC repository with H2 metadata via the schema script, avoiding concurrency testing on `ResourcelessJobRepository`.
- `JobOperatorTestUtils.startJob()` is the recommended testing API in Spring Batch 6.x; the test has a single `Job` bean. If the context has multiple jobs, you must specify the target job using `setJob(...)`.
- In this illustrative configuration, the job is launched synchronously. If the application replaces `JobOperator` with an asynchronous launch mechanism, you must wait for the execution to reach a terminal state via the repository/explorer **with a timeout** before asserting.

**Intentional limitations:** the reader uses `AtomicInteger` which only generates data for a single run, and the writer uses an in-memory list and does not roll back. They **do not have persistent checkpoints** and do not verify write atomicity. Do not use this fixture to conclude that restart, transactional writers, or exactly-once are safe.

### 5.3 Actively driving a race condition

To test a stateful processor, use `CyclicBarrier` or `Phaser` to force two workers into the same point of updating shared state, such as near a `read-modify-write` operation. Write an intentionally unsafe version to **prove the test can catch the bug**, then replace it with a stateless/atomic design and re-run. Every barrier must have a timeout or cancellation mechanism, and the number of participants must not exceed the number of workers that can actually run concurrently.

Faulty example:

```java
class UnsafeCounterProcessor
        implements ItemProcessor<Long, Long> {
    private long count;  // shared mutable state

    @Override
    public Long process(Long id) {
        count++;         // non-atomic read-modify-write
        return id * 10L;
    }

    long count() {
        return count;
    }
}
```

`volatile long count` also does **not** make `count++` atomic. The best approach if the processor does not need to keep state is to remove `count` and compute the output purely from the input. If you need to measure invocation counts, use `AtomicLong` or an appropriate metric; never use a runtime counter as a job checkpoint.

## 6. Adjustments for Spring Batch 5.2

Spring Batch 5.2 is typically configured as:

```java
// Spring Batch 5.2: each chunk is executed on a worker.
new StepBuilder("invoiceStep", jobRepository)
        .<Invoice, InvoiceResult>chunk(100, transactionManager)
        .reader(invoiceReader)
        .processor(invoiceProcessor)
        .writer(invoiceWriter)
        .taskExecutor(taskExecutor)
        .build();
```

Item interfaces in Spring Batch 5.x use the `org.springframework.batch.item.*` package; Spring Batch 6.x interfaces use `org.springframework.batch.infrastructure.item.*`. In 5.x, the **read/process/write** work of multiple chunks can interleave across multiple workers, so testing thread safety of the reader and writer is mandatory if they share state.

An additional test plan for 5.x:

1. Run the reader with fixed-ID input and the writer writing to a table with `UNIQUE(invoice_id)`.
2. Increase the number of items enough to create multiple chunks, and use a latch in the processor to confirm overlap between at least two workers.
3. Collect the actual IDs read/written and reconcile no missing/duplicate rows in the DB; do not compare only `readCount`.
4. Check whether implementations like `FlatFileItemReader` or cursor readers guarantee thread safety. `SynchronizedItemStreamReader` can be used to synchronize `read()`, but it **does not automatically guarantee safe restarts** when retry/rollback causes items to be re-read.
5. Inject failures between two concurrent chunks and verify consistent checkpoints, even when chunks finish out of order.
6. Run benchmarks with actual concurrency limits. In the legacy mechanism, `throttleLimit` has been deprecated since 5.0; thread pool size does not always reflect the number of chunks allowed to run concurrently.

**Do not use `@SpringBatchTest` as a version indicator:** both 5.x and 6.x have this annotation. The difference lies in the test utility: Spring Batch 5.2 uses `JobLauncherTestUtils.launchStep(...)` / `launchJob(...)`; from 6.0 onward, `JobOperatorTestUtils.startStep(...)` / `startJob(...)` is recommended.

## 7. Verifying correctness with the committed DB

In-memory fixtures are suitable for measuring overlap, but business verification must observe results in the database or target system.

Suppose the input table `invoice_input` contains IDs from 1 to 10,000 and the result table has the structure:

```sql
CREATE TABLE invoice_result (
    invoice_id BIGINT PRIMARY KEY,
    fee_cents BIGINT NOT NULL
);
```

This table should belong to a dedicated test schema; the test needs to decide how to set up/clean up so as not to affect other data. For output with one row per key, the queries below check three types of errors:

**Missing data** — no corresponding result for an input:

```sql
SELECT i.invoice_id
FROM invoice_input i
LEFT JOIN invoice_result r
    ON r.invoice_id = i.invoice_id
WHERE r.invoice_id IS NULL;
```

**Unexpected results outside the input set** — writer wrote wrong data:

```sql
SELECT r.invoice_id
FROM invoice_result r
LEFT JOIN invoice_input i
    ON i.invoice_id = r.invoice_id
WHERE i.invoice_id IS NULL;
```

**Business logic errors** — compare results against an independently computed oracle:

```sql
SELECT r.invoice_id, r.fee_cents, e.expected_fee_cents
FROM invoice_result r
JOIN expected_fee e ON e.invoice_id = r.invoice_id
WHERE r.fee_cents <> e.expected_fee_cents;
```

The primary key `invoice_id` rejects two duplicate rows. If the target table does not yet have a unique key, add:

```sql
SELECT invoice_id, COUNT(*) AS copies
FROM invoice_result
GROUP BY invoice_id
HAVING COUNT(*) > 1;
```

**Define a clear oracle:** if there is filtering/skipping, the expected key set must reflect the business policy. When aggregating multiple records into a single record, do not use the naive formula `readCount = writeCount`. You can use a snapshot of sequential baseline results as the oracle, provided you verify that the baseline is actually correct and order-independent.

### Do not assert completion order

Do not write:

```java
assertEquals(List.of(1L, 2L, 3L, 4L), writtenIds);
```

if the business contract does not require ordered output. Workers may finish in a different order. Compare by key instead:

```java
assertEquals(expectedById, actualById);
assertEquals(expectedById.size(), writtenRows.size());
```

If ordering is a real requirement (for example, exporting a file sorted by timestamp), you must design a stable sorting stage or an ordered writer mechanism, and then **test the ordering contract as well**.

## 8. Fault injection to test retry, rollback, and restart

A Step that runs well when everything succeeds is not enough. For large workloads, the value of `JobRepository` and `ExecutionContext` is most evident when a job stops mid-way.

### Controlled reproducible scenario

Suppose the input has **40 items**, `chunkSize=10`, and output is written to a table with a unique key. Use a reader that supports `ItemStream` and checkpointing, such as `JdbcPagingItemReader` or an appropriately configured `FlatFileItemReader`. Trigger a single failure on item 25 or right before a chunk commits. With a non-retriable error, the first run finishes with `FAILED`.

Test steps:

1. **Setup:** load 40 fixed business keys, a dedicated metadata repository, and a clean output database.
2. **Run #1:** run with the identifying `JobParameters`; trigger the controlled failure. Verify `BatchStatus.FAILED`, that checkpoints/contexts exist, and that the output table contains only **committed** data.
3. **Fix the fault:** disable the fault injector, keeping persisted data and metadata intact; do not create a new identifying `run.id`.
4. **Restart:** restart via the version's `JobOperator` API using the failed execution. Verify the new execution belongs to the **same JobInstance**.
5. **Reconcile:** final status `COMPLETED`, the output table has all 40 keys with correct values and no duplicates; total reprocessed items may exceed 40 due to rollback/retry.
6. **Inspect metadata:** check `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and `BATCH_STEP_EXECUTION_CONTEXT` to confirm the restart position and rollback/skip counts.

Do not make a rigid assertion that failing at item 25 means **exactly 20 items** must have been committed before it: fault-tolerance, chunk rollback, buffering, processing order, and failure timing can cause counts to differ. Assert committed data and business semantics rather than guessing worker order.

### A toggleable fault injector

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class FailOnce {
    private final AtomicBoolean enabled = new AtomicBoolean(true);

    void maybeFail(long invoiceId) {
        if (invoiceId == 25L
                && enabled.compareAndSet(true, false)) {
            throw new IllegalStateException("Injected failure");
        }
    }

    void disable() {
        enabled.set(false);
    }
}
```

In processor/writer tests, call `maybeFail(...)` at a deliberate location. If retry is configured for that error, the first failure may be handled **within the same run**, so you must clearly decide whether the test aims to measure **successful retry** or **restart after FAILED**. For restart testing, disable retry or use an error exceeding `retryLimit`; keep the failure condition stable until the first run genuinely fails.

**Important for 6.x parallel processors:** do not let a processor perform external side effects and expect a chunk rollback on the main thread to undo them. Spring transactions are bound to threads; processor workers **do not automatically inherit the chunk's transaction**. Tests should place DB/API calls inside the processor into a separate matrix and verify an appropriate dedicated transaction or idempotency mechanism.

### Testing lost updates, duplicates, and idempotency

- **Lost update:** have two workers update the same business record/counter; use optimistic locking/atomic updates and assert the final version or value.
- **Duplicate:** intentionally retry a task that has already sent an API request or written output in a separate transaction; assert that an idempotency key or unique constraint blocks duplicate actions.
- **Poison item:** feed data violating validation, verify the item is skipped/failed per policy and does not turn into an infinite retry loop.
- **Timeout:** slow down DB/API calls; verify timeouts/bounded retries so the pool does not hang forever.
- **Stop/shutdown:** request stopping the job while multiple tasks are running; verify execution status, cleanup, and recovery policy.

Never label a job `exactly-once` simply because `JobRepository` reports completed. Metadata can help recover framework state, but external side effects require their own idempotency contract.

## 9. Testing transactions, thread context, and resource sharing

### 9.1 Transaction propagation

In Spring Batch 6.x, if the processor **does not explicitly open its own transaction**, callbacks on workers do not participate in the main thread's chunk transaction. You can place a probe inside the processor:

```java
boolean transactionActive =
    TransactionSynchronizationManager.isActualTransactionActive();

String thread = Thread.currentThread().getName();

// Only assert !transactionActive if the test guarantees that
// the processor is not wrapped by another transaction.
assertFalse(transactionActive);
```

Import `TransactionSynchronizationManager` from `org.springframework.transaction.support`.

If production code requires a transaction in the processor, you must test the **actual** `@Transactional` proxy and propagation. `@Transactional(MANDATORY)` can fail on a worker because there is no inherited transaction from the chunk. `@Transactional(REQUIRED)` on a Spring bean called through a proxy can start a new transaction, but that transaction is **independent of the chunk's commit/rollback**. Self-invoking an annotated method within the same object typically does not trigger the Spring proxy.

### 9.2 Race-prone states

| Component | Race to simulate | Verification |
| --- | --- | --- |
| Singleton processor | Shared mutable `HashMap`, `ArrayList`, counters | No lost updates/`ConcurrentModificationException`; prefer stateless |
| 5.x Reader | Cursor and position counter read in parallel | Each ID read per contract, no gaps/duplicates after rollback |
| 5.x Writer | Shared mutable buffer and I/O resources | Correct DB results, no records mixed across chunks |
| Database | Two workers updating the same row | Correct optimistic lock or atomic SQL update; no prolonged deadlocks |
| HTTP client | Saturated pool/request limit | Does not exceed concurrency limit, retries with backoff |
| `ExecutionContext` | Multiple threads writing the same key/checkpoint | Restart misses nothing; each partition has separate state when appropriate |
| `ThreadLocal`/MDC/security | Main thread context missing on worker | Intentional context propagation, no leaks across jobs |
| Thread pool | Queue full on task submission | Clear task rejection behavior, job fails/retries per policy |
| JobRepository | Two launchers start with the same identifying params | Does not create two running executions violating policy |

`StepScope` or `@Bean` **does not imply thread safety**. A step-scoped object can still be shared across workers within the same `StepExecution` depending on the architecture.

## 10. Stress testing and benchmarking without making tests flaky

**Deterministic concurrency tests** and **stress/benchmarks** serve different purposes:

- Tests with latches/phasers force specific concurrent situations and should run regularly in CI.
- Stress tests run on large datasets, across multiple pool/chunk sizes and multiple iterations, to uncover resource contention and low-probability races. They cannot guarantee that every thread schedule has been explored.
- Throughput benchmarks require the same dataset, hardware, DB configuration, JDK, warm-up, and background load. Do not use a threshold like "must run in under 50 ms" as a rigid unit-test logic assertion.

Example test matrix:

| Run | Worker pool | Chunk size | Input | Key metrics |
| --- | ---: | ---: | ---: | --- |
| Baseline | 1 | 100 | 100,000 | Duration, row count, errors |
| A | 2 | 100 | 100,000 | `maxActive`, throughput, CPU |
| B | 4 | 100 | 100,000 | Queue wait, DB connections, GC |
| C | 8 | 100 | 100,000 | Deadlocks, timeouts, retries, throughput |
| D | 4 | 500 | 100,000 | Commit count, heap, chunk latency |
| E | 4 | 100 | 100,000 | Fault injection + restart + DB reconciliation |

Notes:

- With Spring Batch 6.x, the number of concurrently running processors is also bounded by the **number of ready items in the chunk**, actual worker count, and scheduler. Simply increasing workers while keeping `chunkSize=1` will not allow testing an overlap of 2.
- If the processor takes very little time and the reader/writer is the bottleneck, adding threads will not produce noticeable speedup. Measure each phase instead of blaming the executor.
- When the processor mainly performs HTTP/DB calls, a large thread pool can turn the connection pool, rate limits, or database into the new bottleneck.
- `ThreadPoolTaskExecutor` has `corePoolSize`, `maxPoolSize`, and `queueCapacity`: `maxPoolSize` does not guarantee that many workers are always active. Tests must observe actual **active threads and queue size**.
- Compare throughput **alongside data correctness and error rates**; high throughput with duplicate records or excessive retries is not a valid improvement.

Collect: `items/s`, Step/Job duration, read/process/write time, active/queued tasks, `commitCount`, `rollbackCount`, retries/skips, CPU, GC, Hikari active/pending, DB lock wait, API latency. A dashboard showing only CPU and total time is usually insufficient to locate bottlenecks.

### Running multiple times with reproducible seeds

Stress data should vary in difficulty:

- Random IDs with a **fixed seed** to reproduce failed runs;
- Some very slow items to create worker timing skew;
- Items sharing the same logical key to test contention;
- Items triggering exceptions in read/process/write phases;
- Item counts not divisible by chunk size to test the final chunk;
- Empty input, single-item input, item counts smaller and larger than pool size.

When a stress test fails, save the seed, job params, Spring Batch/JDK versions, DB schema, thread dumps, error logs, and metadata state. Never rely on a single error-free run to conclude that a race condition has been eliminated.

## 11. Common pitfalls in concurrency testing

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Test passes even though Step runs sequentially | Only asserting `COMPLETED` or two thread names | Use latch/barrier and `maxActive >= 2` |
| Test hangs forever | Latch missing timeout; pool has 1 thread while barrier needs 2 | Add timeout to `await`, ensure chunk and pool are large enough, fail clearly |
| Test is flaky under high CI load | Comparing wall-clock duration against tight threshold; using sleep hoping for overlap | Remove fragile timing conditions; use deterministic coordination |
| Spring Batch 6.x test expects parallel reader/writer | Misunderstanding version differences | Place overlap probe in the processor |
| 5.x test misses lost items | Reader/writer uses non-thread-safe shared mutable state | Check first/last keys, retry/restart, and DB |
| `startJob()` does not run expected job | ApplicationContext has multiple `Job` beans | Specify the target job in the test utility |
| Re-running test throws `JobInstanceAlreadyCompleteException` | Reusing identifying params of an already completed instance | Use unique params for new tests; keep the same params when testing restart |
| Restart test always reads from the beginning | Using a reader without checkpoint support or creating a new instance | Use an `ItemStream` reader, JDBC repository, and matching params |
| Test sees data even though transaction fails | In-memory/file/HTTP writer is outside DB rollback | Verify with transactional JDBC writer; verify side effects separately |
| Test filters/skips but asserts `readCount == writeCount` | No business oracle constructed | Compute expected keys excluding filtered/skipped items |
| Heavy load tests on H2 while production uses PostgreSQL/Oracle | H2 has different isolation/locks/indexes than real DB | Add an integration suite on the same DB vendor, e.g., Testcontainers |
| Threads still running at CI shutdown | Executor or async client not cleaned up | Let Spring manage lifecycle; close pools, set timeouts, and clean up resources |

## 12. Minimum test matrix before going to production

| ID | Case | Expected outcome to verify |
| --- | --- | --- |
| MT-01 | 2 items, pool=2, chunk=2, latch | Two `process` calls overlap and Step completed (6.x) |
| MT-02 | Pool=1 (negative control) | Overlap proof fails, test catches misconfiguration |
| MT-03 | N unique items, concurrency=1/2/4 | Output by key matches baseline; no missing/duplicate items |
| MT-04 | Empty input, single item, partial final chunk | Completes validly without assuming concurrency is always present |
| MT-05 | Processor with unsafe shared state | Reproduce the bug, then confirm stateless/atomic version fixes it |
| MT-06 | Inject process/writer failure and retry | Attempt count and committed DB match policy |
| MT-07 | Fail after a few chunks, restart same JobInstance | No gaps/duplicates, accurate checkpoint and execution history |
| MT-08 | Saturate DB pool/HTTP pool/queue | Reasonable timeout/rejection, job does not hang |
| MT-09 | Stop/shutdown mid-processing | No orphaned tasks causing unexpected side effects |
| MT-10 | Increase pool and chunk on large dataset | Throughput/latency and resource metrics recorded |
| MT-11 | Two launchers submit same identifying params | JobRepository maintains instance/execution consistency |
| MT-12 | Same test suite on production-like DB | Confirms locks/isolation and restart match reality |

This matrix does not require running the entire stress suite on every commit. Small tests with latches and data reconciliation should run frequently; heavy DB scenarios, fault injection, shutdown, and benchmarks can run in periodic integration pipelines or before release.

## 13. Self-check questions

1. Why are **two different thread names** insufficient to prove that processors ran concurrently?
2. In Spring Batch 5.2 vs. 6.x, how do probes in the reader/writer differ in meaning?
3. Why can a latch with two participants cause a test to hang when the pool has only one worker? How do you prevent this?
4. Why check both `actual.size()` and `Set.copyOf(actual)` in the two-item example?
5. Why can't output from an in-memory writer be used as evidence of accurate rollback/restart?
6. When testing restart, how does changing an identifying `run.id` affect `JobInstance`?
7. Why do processors in Spring Batch 6.x workers not automatically participate in the chunk transaction? How do you test this case?
8. When a job has filtering/skipping, why is `READ_COUNT == WRITE_COUNT` no longer a mandatory condition?
9. If throughput increases but duplicates also increase, should the benchmark be considered PASS or FAIL?
10. In a system using PostgreSQL in production, why might H2 tests pass while a PostgreSQL suite is still necessary?

## 14. References

- [Spring Batch 6.0 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): multi-threaded Step, executor running processor, thread-bound transactions, local chunking, and partitioning.
- [Spring Batch 6.0 — Unit Testing](https://docs.spring.io/spring-batch/reference/6.0/testing.html): `@SpringBatchTest`, `@SpringJUnitConfig`, `JobOperatorTestUtils`, and step testing.
- [Spring Batch 6.0 — JobOperatorTestUtils API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/test/JobOperatorTestUtils.html): `startJob(...)` and `startStep(...)`.
- [Spring Batch 6.0 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/6.0/job/configuring-repository.html): JDBC repository, resourceless, and thread-safety requirements.
- [Spring Batch 6.0 — ChunkOrientedStepBuilder API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/builder/ChunkOrientedStepBuilder.html): `taskExecutor(AsyncTaskExecutor)`.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): legacy multi-threaded chunk model, thread safety, and reader synchronization.
- [Spring Batch 5.2 — Unit Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `JobLauncherTestUtils` and JUnit integration testing.
- [Spring Batch 6.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide): migrating infrastructure configuration, JDBC JobRepository, and appropriate APIs.

**Closing principle:** A multi-threaded Step is only considered well-implemented when tests prove **real concurrency**, while maintaining **data completeness, duplicate prevention, accurate retry/restart, and stable operation** under realistic resource configurations. Measure these properties independently, then combine them in an integration suite.
