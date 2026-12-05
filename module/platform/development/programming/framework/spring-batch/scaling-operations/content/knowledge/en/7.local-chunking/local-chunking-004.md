# Each Thread Receives Its Own Chunk in Spring Batch

> **Chapter:** Local Chunking  
> **Scope:** Increasing the throughput of a chunk-oriented step within the **same process** using a `TaskExecutor`, while controlling thread safety, transactions, data ordering, retry/restart, and resource limits. Java examples target Spring Batch **5.2.x**.

## 1. Problem: A Sequential Step Is the Bottleneck

Suppose `importCustomersStep` has to read 1,000,000 records from a CSV file, normalize email addresses, look up auxiliary data, and write to a database. With `chunk(100)`, a sequential step typically performs:

1. Read up to 100 items for the current chunk.
2. Process the items and write the valid ones.
3. Commit the chunk's transaction and update the required state.
4. Repeat until the input is exhausted.

If one chunk takes 400 ms, roughly 10,000 chunks will take around 4,000 seconds for that processing alone (excluding initialization, errors, checkpoints, and overhead). When chunks are business-independent and spare resources are available, you can run **multiple chunks concurrently** to cut total runtime.

This is a **multi-threaded step**: a step that uses a `TaskExecutor` to run chunk executions across multiple threads. In this lesson, "local chunking" refers to parallelization **inside the JVM running Spring Batch**, not remote chunking over a message broker.

## 2. What Does "Each Thread Receives Its Own Chunk" Mean?

In the sequential model, only one chunk is processed at any moment. In a multi-threaded step, the framework can dispatch chunk-processing iterations to threads in an executor.

```mermaid
flowchart TD
    S["One StepExecution: importCustomersStep"] --> E["TaskExecutor / worker pool"]
    E --> T1["Worker thread 1"]
    E --> T2["Worker thread 2"]
    E --> T3["Worker thread 3"]
    T1 --> C1["Chunk A: read → process → write → commit"]
    T2 --> C2["Chunk B: read → process → write → commit"]
    T3 --> C3["Chunk C: read → process → write → commit"]
    C1 --> J["Step waits for all executions to complete"]
    C2 --> J
    C3 --> J
    J --> R["Finish StepExecution"]
```

**Understand this accurately:**

- **One chunk execution** is run by one worker thread; other chunks can execute concurrently on other threads.
- **A thread is not permanently bound to a single chunk**. Pool threads are reused and may handle chunk A, then chunk D, chunk G, and so on.
- Workers belong to the **same `StepExecution`**; this does not create a separate `StepExecution` per chunk or per thread.
- `chunk(100)` is simply the item-grouping threshold per transaction in the illustrative setup. The final chunk may be shorter, and skip/filter/retry rules affect how many items are actually written.
- There is no guarantee that "chunk 1 finishes before chunk 2" or that "rows 1–100 always go to worker 1 and rows 101–200 always go to worker 2." If a cursor-based reader is shared, `read()` calls from different workers can **interleave**; locking each read does not split the input into contiguous ranges per thread.

Abbreviated timeline example:

```text
Time      Worker-1                 Worker-2                 Worker-3
t0        read/process chunk A     read/process chunk B     read/process chunk C
t1        write & commit A         still processing B       write & commit C
t2        take chunk D             write & commit B         take chunk E
t3        write & commit D         take chunk F             write & commit E
```

The timeline is illustrative: **commit order can differ from read order**. This property must be acceptable to the business before enabling multi-threading.

### Comparison with Commonly Confused Models

| Model | Unit of parallelism | How work is created | Scope |
| --- | --- | --- | --- |
| Multi-threaded step (local chunking) | **Chunk executions within the same step** | `StepBuilder.taskExecutor(...)` | One step, one JVM |
| Parallel steps | **Independent flows/steps** | `FlowBuilder.split(taskExecutor)` | Multiple branches of one job |
| Local partitioning | Multiple **partition StepExecutions** | Partition manager splits data; workers execute partitions | One JVM |
| Remote partitioning | Partitions/steps on remote workers | Manager + coordination channel | Multiple JVMs/hosts |
| Remote chunking | Chunks sent to separate processing nodes | Messaging between manager and workers | Multiple JVMs/hosts |

If you have two independent workflows—"import customers" and "calculate invoices"—consider **parallel steps**. If one task applies the same logic to 100 cleanly keyed data segments, **partitioning** usually makes checkpointing easier to manage. A multi-threaded step fits when one step has many independent chunks and its reader/writer can coordinate safely.

## 3. TaskExecutor Orchestrates Chunks; Transactions Protect Each Chunk

In Spring Batch 5.2, a chunk-oriented step uses `TaskletStep`. When `.taskExecutor(executor)` is configured, the chunk repeat loop can dispatch work to the executor; each worker executes its portion within the step context.

A typical chunk has its own transaction boundary:

```mermaid
sequenceDiagram
    participant B as Batch Step
    participant X as TaskExecutor
    participant A as Thread A
    participant C as Thread B
    participant DB as Database
    B->>X: Loop and dispatch executions
    X->>A: Run chunk A
    X->>C: Run chunk B
    par Two independent transactions
        A->>DB: BEGIN, process, and write A
        DB-->>A: COMMIT A
    and
        C->>DB: BEGIN, process, and write B
        DB-->>C: COMMIT B (or ROLLBACK)
    end
    A-->>B: Chunk A result
    C-->>B: Chunk B result
```

This carries operational consequences:

- Chunk A's transaction is **not merged** with chunk B's transaction. If B fails, A's already-committed transaction is not rolled back automatically.
- Data across chunks can commit **out of read order**.
- An unrecoverable exception can fail the step, yet other chunks may have already finished or still be running. Do not assume "the whole step is one transaction."
- Reader, processor, and writer components may be invoked from multiple threads **within the same StepExecution**. Every piece of shared state must be audited.
- Operations outside the transaction (HTTP APIs, emails, external file writes) do not roll back with a JDBC transaction. Use appropriate idempotency or an outbox pattern.

If the data depends on order (running balances, order creation sequence, monotonically increasing numbering, or sequential updates to the same key), do not enable local chunking directly on that dataset without an ordering or key-grouping strategy.

## 4. Configuring a Multi-Threaded Step with ThreadPoolTaskExecutor

The following example uses Spring Batch **5.2.x**, Spring Framework, Java 17, and JDBC. It illustrates a complete way to attach an executor to a step. Before running, assume the database has table `customer_clean(id BIGINT PRIMARY KEY, email VARCHAR(...))` and file `data/customers.csv` with header `id,email`.

```java
import java.util.Locale;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemStreamReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.batch.item.support.builder.SynchronizedItemStreamReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class LocalChunkingConfig {

    public record InputCustomer(long id, String email) {}
    public record CleanCustomer(long id, String email) {}

    public static class InvalidCustomerException extends RuntimeException {
        public InvalidCustomerException(String message) {
            super(message);
        }
    }

    @Bean
    public ThreadPoolTaskExecutor localChunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("batch-chunk-");
        return executor; // Spring initializes and manages the lifecycle of this bean.
    }

    @Bean
    public ItemStreamReader<InputCustomer> customerReader() {
        FlatFileItemReader<InputCustomer> delegate =
                new FlatFileItemReaderBuilder<InputCustomer>()
                        .name("customerCsvReader")
                        .resource(new FileSystemResource("data/customers.csv"))
                        .linesToSkip(1)
                        .delimited()
                        .names("id", "email")
                        .fieldSetMapper(fs -> new InputCustomer(
                                fs.readLong("id"),
                                fs.readString("email")))
                        .build();

        // Serialize only read() calls on this stateful reader.
        return new SynchronizedItemStreamReaderBuilder<InputCustomer>()
                .delegate(delegate)
                .build();
    }

    @Bean
    public ItemProcessor<InputCustomer, CleanCustomer> customerProcessor() {
        // The processor holds no state across items.
        return source -> {
            String email = source.email();
            if (email == null || !email.contains("@")) {
                throw new InvalidCustomerException(
                        "Invalid email for customer id=" + source.id());
            }
            return new CleanCustomer(
                    source.id(),
                    email.trim().toLowerCase(Locale.ROOT));
        };
    }

    @Bean
    public JdbcBatchItemWriter<CleanCustomer> customerWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<CleanCustomer>()
                .dataSource(dataSource)
                .sql("INSERT INTO customer_clean (id, email) VALUES (:id, :email)")
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource("id", item.id())
                                .addValue("email", item.email()))
                .build();
    }

    @Bean
    public Step importCustomersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("customerReader")
                    ItemStreamReader<InputCustomer> reader,
            ItemProcessor<InputCustomer, CleanCustomer> processor,
            JdbcBatchItemWriter<CleanCustomer> writer,
            @Qualifier("localChunkExecutor")
                    ThreadPoolTaskExecutor taskExecutor) {

        return new StepBuilder("importCustomersStep", jobRepository)
                .<InputCustomer, CleanCustomer>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .skip(InvalidCustomerException.class)
                .skipLimit(10)
                .taskExecutor(taskExecutor)
                .build();
    }
}
```

**Reading the configuration by its key decision points:**

1. `chunk(100, transactionManager)` groups up to 100 items per chunk execution, using the application-supplied transaction manager.
2. `.taskExecutor(taskExecutor)` enables multi-threaded chunk processing **within the step**; no `split` or duplicate steps are needed.
3. `localChunkExecutor` caps the pool at **4 workers**. The queue holds waiting tasks when the pool is busy; it does not speed things up if the bottleneck is the DB or reader.
4. `SynchronizedItemStreamReader` synchronizes `read()` calls on `FlatFileItemReader`, because a file reader maintains a cursor and must not be read freely by multiple threads at once.
5. The processor returns a new object and mutates no shared data. The writer uses post-initialization configuration and JDBC batching; you must ensure no duplicate keys occur and transactions behave properly.
6. `skipLimit(10)` illustrates a cap on business errors; other errors (such as a database connection failure) are not skipped automatically. Actual skip counts may vary across runs because processing order is non-deterministic.

**Boundaries of the example:** `customerReader` is declared as a singleton for an illustrative configuration; **do not reuse the same reader instance across two concurrent JobExecutions**. In real systems, create a dedicated reader per step execution (e.g., a step-scoped reader design validated for the threading model) or choose partitioning where each partition has its own reader and data slice. The example also does not guarantee exact restart behavior when a stateful reader is used concurrently: Section 7 examines this limitation.

**Version note:** `.taskExecutor(...)` belongs to Spring Batch 5.2 `StepBuilder`/chunk steps. Concurrency throttling in Batch 5.x has an internal **throttle limit** (typically defaulting to 4); `.throttleLimit(...)` has been *deprecated* since Batch 5.0. If you need to exceed this limit, configure custom `RepeatOperations` via `stepOperations` according to your version's documentation rather than simply increasing `maxPoolSize` and assuming concurrency increases.

## 5. Thread Safety: Components Exposed to Concurrent Access

The safety of a multi-threaded step depends on **each individual component**. A properly configured executor does not automatically make a reader, processor, or writer thread-safe.

| Component | Common failure | Mitigation |
| --- | --- | --- |
| Cursor-based `FlatFileItemReader`, `JdbcCursorItemReader` | Two threads advance the read position, dropping or duplicating items | Serialize `read()` when appropriate; prefer independent per-partition readers for large datasets |
| Singleton processor holding `int count` or temporary `ArrayList` | Race conditions, lost counts, mixed results | Write stateless processors; use local variables or immutable objects |
| Writer holding shared mutable buffers/state | Duplicate writes, scrambled order, unexpectedly cleared buffers | Choose a thread-safe writer; avoid shared mutable buffers; enforce DB constraints |
| `ExecutionContext` updated by multiple threads | Checkpoint diverges from committed chunks | Define restart boundaries; isolate state by partition when needed |
| Connection pool | Connection exhaustion, chunks blocking each other | Bound the chunk pool and reserve headroom for `JobRepository`/other work |
| Data tables and business keys | Row locks, deadlocks, unique key conflicts | Partition keys, keep transactions short, use idempotent writes and bounded retries |
| Remote API / rate limits | Traffic spikes causing rejections | Semaphores, quotas, timeouts, backoff, and retries on transient errors |

### How Far Does SynchronizedItemStreamReader Go?

`SynchronizedItemStreamReader` guards **each `read()` call** on its delegate so that a stateful reader is not accessed directly by two threads at once. It does **not**:

- lock the entire `read → process → write → commit` pipeline;
- turn read items into contiguous per-thread segments;
- guarantee write order or commit order;
- make processors or writers thread-safe;
- automatically guarantee accurate restarts when checkpoints are updated concurrently with committed chunks.

Because only one thread can enter `read()` at a time, the reader can become the **new bottleneck**. If one read takes 20 ms while the processor takes only 2 ms, adding threads will not eliminate most of the read time.

### Why Doesn't `@StepScope` Solve Everything on Its Own?

`@StepScope` binds a bean to a `StepExecution`, which helps isolate state **across different step runs** and inject job parameters. However, in a multi-threaded step, all chunks still share **the same `StepExecution`**, so worker threads can still share a single step-scoped bean. Scope therefore does not create a separate reader per chunk or per thread.

Never place `currentItem`, `lastCustomerId`, or a mutable list in a field of a singleton processor expecting threads to "get their own copy." Per-item or per-chunk scratch data should live in local variables, while restart state requires an explicit contract.

## 6. Ordering, Consistency, and Idempotency

A sequential batch often makes developers **unconsciously** rely on input order. Local chunking invalidates that assumption.

Suppose the input contains three events for the same account:

```text
1. balance(account=42, amount=100)
2. withdraw(account=42, amount=20)
3. deposit(account=42, amount=10)
```

If the chunk containing step 3 commits before the chunk containing step 2, the system can produce wrong results when business rules depend on sequence. The fix is not merely tweaking thread counts. You must keep all events for the same account in an ordered pipeline, or design independent operations guarded by optimistic locking/version checks.

A better fit for local chunking is **normalizing each customer independently and upserting by customer ID**. Even if chunks finish out of order, the final result remains correct as long as the input has no conflicting duplicate keys and the target enforces a unique key.

Three rules help reduce risk:

1. **Stable identifiers:** Every item carries a `sourceId`/`businessKey` independent of thread and processing order.
2. **Repeatable writes:** Use unique constraints, conditional upserts, or idempotency keys where business rules permit; never assume retries or restarts will never happen.
3. **Isolate side effects:** Operations outside the transaction (sending emails, calling billing APIs) need an outbox or deduplication mechanism; never place irreversible actions inside a processor without protection.

Note: the SQL `INSERT` in Section 4's example fails if the same ID already exists. That makes error behavior easy to observe, **not a production idempotency strategy**. Replace it with an upsert/merge suited to your database and business overwrite policy.

## 7. Retry, Skip, Rollback, and Restart with Concurrent Chunks

When a chunk throws an exception, Spring Batch applies the step's fault-tolerance settings at the failing phase. However, other chunks have separate transactions, so the state of the whole step cannot be treated as atomic.

| Scenario | What can happen | What to verify |
| --- | --- | --- |
| Chunk A commits, chunk B hits a fatal error | A stays committed; B rolls back and the step may become FAILED | Database has no duplicate or missing records after rerun |
| Chunk B is retried | Items/chunk B may be reprocessed while other chunks continue running | Processor/writer and side effects are idempotent |
| Data error is skipped | Failing item may be skipped per skip policy without blocking other items | Skip count and step-wide quality thresholds |
| Application stops mid-flight across chunks | Some chunks are committed while others are running/uncommitted | Whether reader checkpoint and JobRepository reflect true progress |
| Restarting a failed StepExecution | Spring Batch creates a new StepExecution under the same JobInstance | Whether already-committed items are re-read/re-written or missed |

**Major challenge with stateful readers:** suppose chunk A reads records 1–100 and chunk B reads 101–200, yet B commits before A. A read checkpoint that reached 200 does not prove 1–200 were all committed. On failure and restart, **re-reads or skipped items** can occur if the reader/checkpoint is not designed for out-of-order commits. With a shared reader locked per read, items can also interleave across threads in subtle ways.

Therefore:

- Do not claim `SynchronizedItemStreamReader` guarantees safe restarts: it synchronizes **reading**, not atomicity between reader progress and every chunk.
- Test **kills/restarts at arbitrary points**, not just the happy path. Reconcile input IDs against output IDs to detect missing or duplicate records.
- For **exactly-once** requirements or strict zero-loss/zero-duplicate guarantees, consider partitioning by immutable key/range with dedicated per-partition readers and an idempotent writer—and still test recovery under failure.
- Do not use `saveState(false)` as a quick "fix" for checkpointing without re-evaluating restart requirements: disabling state saving can suit replayable/idempotent sources, but forfeits resuming from an earlier checkpoint.

Restarting a failed JobInstance **does not automatically roll back** chunks committed in earlier attempts. Coordinate with target-system transactions and data recovery policies.

## 8. Chunk Size, Pool Size, and Physical Resources

Three related but independent parameters:

- **`chunkSize`**: number of items grouped for processing/writing in one transaction (e.g., 100).
- **Effective concurrency**: number of chunks allowed to process simultaneously; bounded by the executor **and the step's throttle mechanism**.
- **Downstream resources**: connection pool, API rate limits, CPU, memory, disk I/O, DB locks, and transaction size.

With 4 concurrent chunks holding about 100 input items each, roughly 400 items may be held in active chunks at once, excluding reader/writer buffers, queues, and intermediate copies. This is an approximation; object size and retry buffers alter actual memory footprint.

```text
Throughput = successfully written items / elapsed time

Speedup = sequential runtime / multi-threaded runtime

T_parallel ≈ (parallelizable work / effective concurrency)
             + overhead + sequential portion + resource wait time
```

This is a hypothesis-building model, not an exact predictive formula, because DB locks, queue waits, and contention vary with load.

Illustrative measurement table on the same dataset:

| Effective workers | Chunk size | Duration | Items written/sec | Notes |
| ---: | ---: | ---: | ---: | --- |
| 1 | 100 | 400 s | 2,500 | Baseline |
| 2 | 100 | 225 s | 4,444 | Clear improvement |
| 4 | 100 | 135 s | 7,407 | Strong gain |
| 8 | 100 | 160 s | 6,250 | DB/connection pool contention begins |

These numbers only illustrate a trend. If you raise `maxPoolSize` to 8 while still throttled at 4, measurements may stay **unchanged**. If you add workers while `read()` is heavily contended under a lock, reading will dominate the critical path.

### Configuration Selection Workflow

1. Measure a **sequential baseline** with equivalent data volume and DB conditions.
2. Pick chunk size based on transaction cost, item footprint, memory budget, and rollback cost; start with an observable value such as 100.
3. Step effective concurrency up 1 → 2 → 4; re-measure throughput, p95 chunk duration, rollback counts, and DB wait times.
4. Check that the connection pool has enough capacity for **JobRepository, the step, and other app workloads**; do not hand every connection to workers.
5. Profile serialized `read()` speed, `process()` time, and `write()` time; locate the bottleneck before enlarging the pool or changing architecture.
6. Test DB failures, retries, kills/restarts, and full source-to-target key reconciliation before going to production.

## 9. Observing Logs and Metadata Across Multi-Threaded Chunks

All workers can share one `StepExecution`, so `stepExecutionId` is **identical** across their logs. To distinguish concurrent work, log thread names and appropriately scoped chunk context/correlation IDs—but never substitute thread names for business keys.

```text
10:01:00.110 INFO [batch-chunk-1] stepExecutionId=712 - read/process chunk
10:01:00.120 INFO [batch-chunk-2] stepExecutionId=712 - read/process chunk
10:01:00.410 INFO [batch-chunk-2] stepExecutionId=712 - chunk committed
10:01:00.540 INFO [batch-chunk-1] stepExecutionId=712 - chunk committed
```

The logs above are examples. In real applications, MDC/trace context must be attached **on the thread executing the chunk** and cleared once the chunk finishes; `TaskExecutor` does not automatically propagate every ThreadLocal from the step-invoking thread.

`StepExecution` exposes metrics such as `readCount`, `writeCount`, `filterCount`, `readSkipCount`, `processSkipCount`, `writeSkipCount`, `commitCount`, and `rollbackCount`. These are **step-wide aggregates**, not per-thread counters. Never mutate them manually from business code.

In operations, monitor:

| Metric | Meaning |
| --- | --- |
| Job/Step elapsed time | Total step duration; direct target of tuning |
| Successful items/s | True throughput, avoiding "fast" runs caused by heavy skipping |
| Executor active threads and queue depth | Whether multiple workers are truly busy or just queuing |
| DB active/idle/pending connections | Whether connections are exhausted or pressuring the database |
| Read/process/write latency | Which phase sits on the critical path |
| Lock wait, deadlock, timeout, retry | Signs of rising contention under concurrency |
| Commit/rollback/skip counts | Stability, data quality, and recovery cost |
| Memory/GC, disk I/O | Signals of oversized chunks or excessive concurrency |

Do not use `stepExecutionId` as a **Prometheus time-series label**, because cardinality grows with every execution. Keep IDs in logs/traces; use low-cardinality labels like job name, step name, and status for metrics.

## 10. Common Errors and Troubleshooting

| Symptom | Typical cause | Investigation path |
| --- | --- | --- |
| Enlarged pool but only 4 chunks run at once | Step throttle limit is capping concurrency | Check effective concurrency and your version's `RepeatOperations` API |
| Missing or duplicated data | Unsafe shared reader, or checkpoint out of sync with commits | Reconcile source/target keys; use per-partition readers or scoped synchronization |
| Output out of order | Chunks commit out of order | Switch models if order matters; never rely on write order |
| `ConcurrentModificationException` | Processor/writer mutating a shared collection | Make components stateless and keep per-item data isolated |
| Job gets slower after multi-threading | Serialized reader, DB locks, I/O or connection pool bottleneck | Break down read/process/write timings; measure DB waits |
| DB reports deadlocks or unique conflicts | Two chunks touch the same business key concurrently | Partition keys / use upsert, reduce contention, add bounded retries |
| Wrong data on restart despite synchronized reader | Read cursor and commit order are out of sync | Use partitioning with independent checkpoints; test kill/restart |
| Concurrent JobExecutions corrupt the reader | Stateful singleton reader bean reused across runs | Scope instances per step execution and control concurrent schedules |
| Worker logs missing step ID | MDC not propagated to worker threads | Bind context in a worker listener/wrapper and clear MDC in `finally` |

## 11. When Should You Avoid Local Chunking?

**Do not enable a multi-threaded step just because the input is large.** Base the choice on item/chunk independence and data safety guarantees:

| Workload characteristic | Approach to evaluate first |
| --- | --- |
| Independent items, spare CPU/IO, thread-safe reader/writer | Multi-threaded step with a bounded pool |
| Stateful file/cursor reader requiring strong checkpoint/restart | Partitioning with stable input ranges/keys and dedicated readers |
| Data must be processed in order per account/aggregate | Sequential per-key processing or ordered partitioning **within each key** |
| Multiple independent business branches | Parallel steps using `split` |
| One JVM lacks sufficient CPU/memory | Remote partitioning or remote chunking with idempotent protocols |
| DB already saturated while batch CPU is idle | Tune queries/indexes, batch inserts, pool sizing, and reduce contention before adding threads |

Local chunking has the advantage of relatively compact configuration while utilizing single-JVM resources. In return, stateful components and restart logic require extra verification when chunks share a `StepExecution`.

## 12. Hands-On Verification for "Each Thread Receives a Chunk"

**Exercise 1 — Observe concurrency.** Run a step with `chunk(50)`, a 4-worker pool, and a processor simulating short I/O waits. Log `stepExecutionId`, thread name, and chunk start/commit timestamps. Verify that chunks overlap in execution and a single thread handles multiple chunks over time.

**Exercise 2 — Sweep parameters.** Keep 50,000 items fixed and run with effective concurrency 1, 2, and 4 and chunk sizes 50 and 200. Record throughput, runtime, CPU, DB waits, rollbacks, and memory to find a fast yet stable configuration.

**Exercise 3 — Test a stateful reader.** Try an unsynchronized `FlatFileItemReader` and observe failures under load; then wrap it with `SynchronizedItemStreamReader`. Compare output ID completeness and throughput. Do not conclude that synchronizing the reader solves restarts.

**Exercise 4 — Failure/restart.** Force the writer to fail on one chunk after other chunks may have committed. Restart the same JobInstance and compare final input/output ID sets for missing or duplicate IDs. If the current model cannot guarantee safety, propose switching to range/key partitioning.

**Exercise 5 — Resource contention.** Set the database pool smaller than worker concurrency and measure timeouts/queue waits. Tune both the step pool and DB pool, and identify the bottleneck from metrics rather than thread count alone.

### Completion Criteria

- [ ] Can explain the difference between **thread**, **chunk**, **transaction**, and **StepExecution**.
- [ ] Verified via logs that chunks execute concurrently and can commit out of order.
- [ ] Distinguished step `.taskExecutor(...)` from flow `.split(executor)`.
- [ ] Verified reader/processor/writer thread safety or selected an alternative model.
- [ ] Implemented duplicate/rollback/restart controls and tested them under real failures.
- [ ] Selected concurrency based on throughput, DB connections, I/O, lock waits, and recovery time.

## 13. Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch — Multi-threaded Step](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Spring Batch — SynchronizedItemStreamReader](https://docs.spring.io/spring-batch/docs/5.2.1/api/org/springframework/batch/item/support/SynchronizedItemStreamReader.html)
- [Spring Batch — TaskletStep and chunk-oriented processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html)
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html)

> **Version scope:** Imports and examples for `StepBuilder`, `FlatFileItemReaderBuilder`, and `SynchronizedItemStreamReaderBuilder` target Spring Batch **5.2.x**. Spring Batch 6 may change packages and orchestration APIs; verify against your application's version documentation when upgrading.

**Takeaway:** In a multi-threaded step, the executor distributes **chunk executions** across threads in a pool; chunks belong to the same `StepExecution` yet run in separate transactions and can commit out of order. Scaling is safe only when the reader/processor/writer are designed for concurrency, outputs are verifiable, restarts are tested, and downstream resources actually have spare capacity.
