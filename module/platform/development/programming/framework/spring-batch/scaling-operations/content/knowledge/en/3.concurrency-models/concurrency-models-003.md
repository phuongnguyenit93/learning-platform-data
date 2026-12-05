# Multi-threaded Step in Spring Batch

A default chunk-oriented `Step` normally reads, processes, and writes one chunk at a time sequentially. If most of each chunk's duration is spent waiting on a database or an external service, letting **multiple chunks run concurrently within the same step** can significantly shorten job completion time. A **Multi-threaded Step** is one such scaling option in Spring Batch.

However, merely adding a `TaskExecutor` to a step configuration is not enough to make a job both fast and correct. Threads can simultaneously access the `ItemReader`, `ItemProcessor`, `ItemWriter`, and step state; chunk completion order is no longer guaranteed, and a cursor-based or checkpointed reader may not be safe when shared. You must understand the unit of concurrency, transactions, and restart boundaries before applying it to large datasets.

This lesson is part of the **Concurrency Models** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. It places multi-threaded steps in the broader context of scaling Spring Batch via parallel steps, partitioning, and distributed models, alongside bottleneck measurement, thread-safety verification, retry/restart handling, and resource-based configuration choices.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the model in which multiple threads process chunks of **a single StepExecution**.
2. Configure a bounded `TaskExecutor` to increase concurrency for a chunk-oriented step.
3. Identify thread-safety risks across readers, processors, writers, listeners, `ExecutionContext`, and bean scopes.
4. Understand why concurrently running chunks may **commit out of read order** and how this impacts restarts.
5. Design retry/skip/idempotency mechanisms to guarantee business correctness across rollbacks or worker failures.
6. Measure throughput, latency, DB connections, CPU, locks, and queues to choose an appropriate concurrency level.
7. Compare multi-threaded steps with parallel steps, partitioning, remote chunking, and remote partitioning.

## 2. What does a Multi-threaded Step actually parallelize?

A chunk-oriented step reads data in batches, optionally invokes an `ItemProcessor`, and passes the resulting batch to an `ItemWriter`. Each chunk has a transaction boundary managed in part by `PlatformTransactionManager`.

In a **sequential step**, a single thread walks through chunks one by one:

~~~text
read chunk 1 -> process -> write -> commit
read chunk 2 -> process -> write -> commit
read chunk 3 -> process -> write -> commit
~~~

In a **multi-threaded step**, the framework uses a `TaskExecutor` to execute chunk processing cycles across multiple threads, depending on the dispatch mechanism and version-specific concurrency limits:

~~~text
                         ┌─ worker-1: chunk A -> process -> write -> commit
Step/StepExecution ──────┼─ worker-2: chunk B -> process -> write -> commit
                         ├─ worker-3: chunk C -> process -> write -> commit
                         └─ worker-4: chunk D -> process -> write -> commit
~~~

Items within a given chunk can still be processed sequentially local to that chunk, but **different chunks can run concurrently** and finish out of order. You must not assume that a chunk read earlier will commit earlier.

~~~mermaid
sequenceDiagram
    participant S as Step / Repeat Loop
    participant T1 as Worker thread 1
    participant T2 as Worker thread 2
    participant DB as Database
    S->>T1: Dispatch chunk A processing
    S->>T2: Dispatch chunk B processing
    T1->>T1: read/process/write A
    T2->>T2: read/process/write B
    T2->>DB: commit B
    DB-->>T2: OK
    T1->>DB: commit A
    DB-->>T1: OK
    Note over S,DB: Commit order B then A can occur
~~~

**Key point:** A multi-threaded step is still **one logical step**, with one step name, usually sharing **one StepExecution** and common metadata. It does not automatically create a separate StepExecution for each worker thread. This is a major difference from **partitioning**, where each partition has its own StepExecution and `ExecutionContext`.

### 2.1. Limits that TaskExecutor does not solve

- `ItemReader` may still be a sequential bottleneck or share a single cursor.
- The database only has finite connections, CPU, IOPS, and lock-handling capacity.
- `ItemWriter` may synchronize internally or contend on a shared business key.
- More threads do not automatically add **CPU cores**.
- Reader/step state can be harder to checkpoint consistently when chunks complete out of order.
- Retries on failure can cause an item to be reprocessed; **both single-threaded and multi-threaded steps need idempotency considered**.

## 3. When is this model beneficial?

A multi-threaded step makes the most sense when:

1. Items/chunks are relatively independent and do not require global commit ordering.
2. Chunk work includes I/O wait time that can overlap across threads.
3. The reader, processor, writer, and all shared resources are genuinely safe under concurrency.
4. Both the data source and write destination allow increased concurrency without overloading.
5. Checkpoint/restart policies are verified by testing, especially after crashes and rollbacks.

For example: a job enriches 500,000 customers by querying an internal API and writing results keyed by `customer_id`. If the API responds slowly but has sufficient quota, concurrent chunks can hide network wait time. However, if the API allows at most 30 concurrent requests or the writer hits a DB with hot locks, ramping up to 100 threads will create backlogs and errors instead of speedups.

### 3.1. Theoretical estimation before benchmarking

Suppose each chunk has 200 items and averages 1 second to complete on its own. With four independent chunk workers, the ideal ceiling at the **chunk layer** is:

\[
R_{\text{ideal}} \approx
\frac{4\ \text{chunk}}{1\ \text{s}} \times
200\ \text{item/chunk}
=800\ \text{item/s}.
\]

This is only an estimate. If the reader supplies at most 300 items/s or the writer commits at most 450 items/s, actual throughput cannot reach 800 items/s no matter how many worker threads are added.

For blocking I/O workloads, a rule of thumb often used as a starting point is:

\[
N_{\text{threads}} \approx
N_{\text{CPU}}\left(1+\frac{T_{\text{wait}}}{T_{\text{CPU}}}\right).
\]

For instance, with 4 cores, each task using 20 ms CPU and waiting 80 ms on I/O, the formula suggests around 20 threads. This is **not a guaranteed optimal number**: HikariCP constraints, API limits, locks, memory, and scheduling overhead must still be measured separately. When threads are waiting on **exhausted DB connections**, adding threads is the wrong direction.

## 4. Java configuration with Spring Batch

The example uses **Spring Batch 5.2.x / Spring Boot 3.x**. This is a **skeleton** configuration: `InputOrder`, `OutputOrder`, reader, processor, writer, datasource, and transaction manager must be appropriately defined in the project.

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class MultiThreadedStepConfig {

    @Bean
    public TaskExecutor chunkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-chunk-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step enrichOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InputOrder> safeOrderReader,
            ItemProcessor<InputOrder, OutputOrder> safeOrderProcessor,
            ItemWriter<OutputOrder> safeOrderWriter,
            @Qualifier("chunkExecutor") TaskExecutor chunkExecutor) {

        return new StepBuilder("enrichOrdersStep", jobRepository)
                .<InputOrder, OutputOrder>chunk(200, transactionManager)
                .reader(safeOrderReader)
                .processor(safeOrderProcessor)
                .writer(safeOrderWriter)
                .taskExecutor(chunkExecutor)
                .build();
    }
}
~~~

The most important part of this example is not `setCorePoolSize(4)`, but the preconditions for the three beans named `safe...`: **those beans must actually be safe under concurrent invocation and failure recovery**. Renaming a bean to "safe" does not manufacture safety. If the reader bean reads from a shared non-thread-safe cursor, the code may still compile and succeed a few times while failing randomly under heavy load.

### 4.1. Understanding executor parameters properly

| Parameter | Meaning |
| --- | --- |
| `corePoolSize` | Number of core threads retained per executor policy |
| `maxPoolSize` | Ceiling of threads the executor may create |
| `queueCapacity` | Number of tasks queued while waiting for an available thread |
| `threadNamePrefix` | Helps trace tasks and thread dumps |
| `rejectedExecutionHandler` | Policy when both the pool and queue are full; must align with the dispatch mechanism |

If `corePoolSize=4`, `maxPoolSize=4`, and `queueCapacity=8`, then **4** is the executor's maximum executing thread count—**12 is not the concurrency level**. A queue of 8 only holds tasks waiting their turn and can increase time spent in the system.

When using `ThreadPoolTaskExecutor` with `maxPoolSize > corePoolSize` and space still left in the queue, the executor normally queues tasks first before growing threads beyond core size. Thus setting `maxPoolSize=32` does not mean the job immediately runs 32 chunks in parallel.

**Do not use an unbounded `SimpleAsyncTaskExecutor` assuming it is a bounded thread pool**. That creates additional threads/tasks beyond DB and API capacity. Use an executor with bounded concurrency, measure queue depth and rejections, and choose an appropriate backpressure mechanism.

### 4.2. Concurrency limits depend on the Spring Batch version

Some Spring Batch 5.x versions still rely on repeat operations throttling; `throttleLimit` was marked **deprecated in Spring Batch 5.0**, so it should not be treated as a long-term tuning mechanism. The documentation recommends customizing `RepeatOperations` via `StepBuilder.stepOperations(...)` when throttling alternatives are needed, potentially backed by an executor with a bounded queue.

Consequently, **pool size does not always equal the number of chunks actually running in parallel**: limits at the step/repeat operations layer, executor, reader locks, DB pool, and downstream services can all be lower. When using Spring Batch 6.x or newer configurations, verify the exact API and corresponding documentation. The sample in section 4 targets Spring Batch 5.2.x and does not assert that all APIs remain unchanged across major versions.

Do not arbitrarily add `throttleLimit(...)` just to force concurrency based on an old example, and do not assume `maxPoolSize` is the step's sole ceiling.

## 5. ItemReader thread safety: the biggest risk

`ItemReader.read()` typically maintains state such as cursor position, current line number, next page, or caches. Many readers are designed for a single calling thread, not multiple threads calling **one instance** simultaneously.

Suppose a reader uses an unsynchronized `position` field:

~~~java
// WRONG EXAMPLE: illustrates a data race, not a production reader.
class UnsafeReader {
    private int position;

    String read() {
        int i = position; // two threads can read the same i
        position = i + 1;
        return loadByIndex(i); // same item fetched twice
    }

    private String loadByIndex(int index) {
        return "row-" + index;
    }
}
~~~

If two threads both read `position=42` before either writes back, both can return item 42. Another item gets skipped or written twice. Such bugs often cannot be reproduced on a single thread and must be tested under concurrent load.

### 5.1. Using a synchronized reader when appropriate

Spring Batch offers `SynchronizedItemStreamReader` to synchronize `read()` calls on a delegate:

~~~java
import org.springframework.batch.item.ItemStreamReader;
import org.springframework.batch.item.support.SynchronizedItemStreamReader;
import org.springframework.batch.item.support.builder.SynchronizedItemStreamReaderBuilder;

public SynchronizedItemStreamReader<InputOrder> synchronizedReader(
        ItemStreamReader<InputOrder> delegate) {

    return new SynchronizedItemStreamReaderBuilder<InputOrder>()
            .delegate(delegate)
            .build();
}
~~~

This approach can make `read()` calls safer when the delegate is not thread-safe, however:

- It **only synchronizes reading through the wrapper**; it does not make all internal state/side effects of the delegate concurrency-safe.
- It can **serialize reads**, turning the reader into a bottleneck when reading is slow.
- Spring Batch documentation warns that using `SynchronizedItemStreamReader` may make a job **not properly restartable** if reprocessing items causes issues; chunk checkpoints and commit order still require testing.
- Do not use `saveState(false)` as a "simple fix" if business rules require restarting from a checkpoint. Disabling state saving generally means the reader cannot resume from the committed position on its own.

This is a candidate solution for workloads with safe duplicate handling, not a blanket guarantee that every stateful reader supports multi-threaded steps.

### 5.2. Paging readers also require contract checks

Some JDBC paging readers can support multi-threaded access to a certain extent, but thread safety must be verified by **reader type, version, lifecycle conditions**, and `saveState`. Never conclude that "because pagination is used, it is restartable with multiple threads by default."

If using query paging, you need a **unique, stable sort key**, an appropriate data snapshot, and an anti-overlap strategy if the source mutates. Putting `ORDER BY` on a non-unique column can cause records to duplicate or disappear across pages.

### 5.3. Why is @StepScope not enough?

In **a multi-threaded step**, multiple worker threads typically share **the same StepExecution**. A bean marked `@StepScope` is managed per **StepExecution**, and does not automatically create a new instance for each chunk thread. Therefore:

~~~text
One StepExecution
    ├─ thread A -> same StepScopedReader instance
    ├─ thread B -> same StepScopedReader instance
    └─ thread C -> same StepScopedReader instance
~~~

`@StepScope` is useful for late-binding `jobParameters` or `stepExecutionContext`, but it **does not automatically** resolve data races within the same StepExecution.

With **partitioning**, each partition gets its own StepExecution; when the worker step uses `@StepScope`, partitions can own independent readers and contexts. If data splits cleanly by file, ID range, or shard and restartability is a high priority, this is usually easier to control.

## 6. ItemProcessor, ItemWriter, and listeners must also be safe

A stateless processor is usually straightforward to run concurrently:

~~~java
import java.math.BigDecimal;
import org.springframework.batch.item.ItemProcessor;

public final class TaxProcessor implements ItemProcessor<Invoice, InvoiceTotal> {
    @Override
    public InvoiceTotal process(Invoice invoice) {
        BigDecimal tax = invoice.amount()
                .multiply(new BigDecimal("0.08"));
        return new InvoiceTotal(invoice.id(), invoice.amount().add(tax));
    }
}
~~~

This example uses an immutable data model (`Invoice`/`InvoiceTotal` are application-defined immutable classes or records). There are no shared mutable instance fields like `currentInvoice` or `runningTotal`, reducing data race risks. You still must inspect services the processor calls: a non-thread-safe client or rate limit can still cause issues.

A **wrong** example:

~~~java
class UnsafeProcessor {
    private long processedCount = 0; // data race if called by multiple threads

    Output process(Input input) {
        processedCount++;             // lost updates, not durable
        return transform(input);
    }
}
~~~

`processedCount++` is not atomic; even replacing it with `AtomicLong` **does not** magically ensure correctness across rollbacks, retries, or restarts because it is an in-memory application counter rather than committed transaction progress. Obtain transaction counts from `StepExecution`/appropriate metrics or use a purpose-built transactional persistence mechanism.

For the writer, check:

- Does it use mutable instance fields or shared buffers?
- Does its SQL write to the same records and contend for row locks?
- Is the writer transaction-aware, and does it hold a DB connection while calling external services?
- If a chunk rolls back or reruns, do writes duplicate or double-credit balances?
- If the writer calls an API with side effects, is there an idempotency key or outbox?
- Do listeners (`ItemReadListener`, `ChunkListener`, `StepExecutionListener`, etc.) share unsynchronized state?

Not every `ItemWriter` implementation offers the same thread-safety guarantees. Read the contract of the **specific implementation** and test concurrency under the actual workload, even when the bean appears to have no obvious instance fields.

## 7. Transactions, commit order, and retries

Each chunk normally has its own transaction, but when running with multiple threads, transactions can **commit out of read order**.

Suppose chunk A contains an older event for account X, while chunk B contains a newer event for the same account:

~~~text
Thread A: updates X state <- version 1, processes slowly
Thread B: updates X state <- version 2, commits first
Thread A: commits version 1 afterward
=> final state of X is overwritten with stale data
~~~

If data depends on ordering by a key, a multi-threaded step needs a strategy for per-key ordering, version checks, optimistic locking, or routing keys onto sequential pipelines. You cannot rely on "the reader returned version 1 before version 2" to guarantee commit order.

### 7.1. Idempotency protects against reprocessing

PostgreSQL upsert example for deterministic aggregated output:

~~~sql
CREATE TABLE order_enrichment (
    order_id BIGINT PRIMARY KEY,
    score INTEGER NOT NULL,
    source_version BIGINT NOT NULL
);

INSERT INTO order_enrichment (order_id, score, source_version)
VALUES (:order_id, :score, :source_version)
ON CONFLICT (order_id)
DO UPDATE SET
    score = EXCLUDED.score,
    source_version = EXCLUDED.source_version
WHERE order_enrichment.source_version <= EXCLUDED.source_version;
~~~

This example assumes business data carries a monotonically increasing `source_version`. The `WHERE` clause prevents stale results from overwriting newer versions, while the primary key prevents duplicate rows. For **equal versions with conflicting payloads**, additional conflict-detection rules are needed; do not treat upsert as sufficient for every business case by itself.

Conversely:

~~~sql
-- Not idempotent: retrying the same item can add the amount multiple times.
UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;
~~~

When crediting balances, sending emails, or calling payment gateways, use durable idempotency keys, unique constraints, a transactional outbox, or a target-appropriate mechanism. **A thread or transaction rollback cannot automatically roll back an HTTP API call that already completed on another system.**

### 7.2. Retries and skips with multiple threads

Spring Batch fault-tolerant steps support retry/skip policies, yet when chunks run concurrently:

- Retries can cause sudden load spikes on an already slow database or API.
- An item or transaction may be retried; writers must tolerate repeated execution.
- Error log ordering may differ from input data ordering.
- Skip/retry counters and step statuses must be observed through framework primitives and proper metrics; do not manage global counters using unsafe mutable variables.
- Skipping an item is only valid when business rules explicitly define acceptable errors with logging and quality reconciliation.

When timeouts or rate limits rise, increasing threads and unbounded retries will trigger a **retry storm**. Configure backoff, retry limits, in-flight quotas, and classifiable error reporting.

## 8. Restartability and ExecutionContext: conditions to verify

Some jobs still run normally after adding `taskExecutor(...)` yet **fail to recover properly after a crash**. The cause usually lies not in StepBuilder, but in how the reader/processor/writer use shared state and how checkpoints relate to out-of-order chunk commits.

For example, a sequential reader emits items 1–400 to two chunks:

~~~text
Chunk A: items 1..200 -> processes slowly, not yet committed
Chunk B: items 201..400 -> commits first
          |
          v
If the checkpoint advances to 400 while A fails,
restarting from 401 may lose items 1..200.
~~~

This is an **illustrative risk scenario**; exact checkpoint behavior depends on the reader implementation, how `ItemStream` state is saved, framework version, and transaction boundaries. The lesson is to **prove** that the checkpoint matches the set of items truly committed, rather than inferring it from `read()` call order.

`ExecutionContext` stores state for restarting a step. In a multi-threaded step, multiple chunks participate in one StepExecution, so threads must not arbitrarily overwrite shared context keys without proper concurrency and transaction design.

### 8.1. Pre-deployment restart checklist

1. Is the reader stateful? Does it share a cursor/position across threads?
2. Are `ItemStream.open/update/close` used in accordance with lifecycle and metadata contracts?
3. If a later chunk commits before an earlier chunk, does the checkpoint preserve uncommitted items?
4. Can the data source be re-read deterministically by key/snapshot?
5. Is the writer idempotent/transaction-aware?
6. If a thread crashes or the process stops abruptly, can outputs and JobRepository recover consistently?
7. If the job triggers API side effects, is there deduplication or reconciliation upon restart?
8. Should you switch to **partitioning with separate StepExecutions** to simplify restarts?

A setting that disables `saveState` can avoid checkpoint conflicts in certain readers, but it usually trades away read-position recovery. Treat this as an **intentional business choice**, not a universal fix for jobs needing restartability.

## 9. Bounding pool size by DB and downstream limits

Suppose there are 8 worker threads, each chunk transaction checks out a DB connection, and HikariCP has `maximumPoolSize=4`:

~~~text
TaskExecutor: 8 busy threads
             ├─ 4 threads hold JDBC connections, processing DB work
             └─ 4 threads wait to borrow a connection
HikariCP: 4 max connections
~~~

If each transaction holds a connection for long, only four chunks can work against the DB simultaneously. Increasing to 16 worker threads may simply increase wait times and the risk of `connectionTimeout`.

You must reserve connections for `JobRepository`, other steps, and other pods sharing the same database. A pool of 8 connections **per pod** across 5 pods reaches a ceiling of 40 connections from this group alone, excluding online traffic.

### 9.1. Simulated benchmark scenario

Assume a fixed chunk size of 200 items, representative data, and no other DB load:

| Worker threads | Commit throughput (items/s) | Pending DB connections | p95 chunk latency | Assessment |
| ---: | ---: | ---: | ---: | --- |
| 1 | 300 | 0 | 700 ms | Baseline |
| 2 | 570 | 0 | 750 ms | Clear speedup |
| 4 | 1,020 | 0 | 900 ms | Still beneficial |
| 8 | 1,160 | 3 | 1,900 ms | DB bottleneck emerging |
| 12 | 1,120 | 7 | 3,400 ms | More waiting, lower throughput |

**These are simulated numbers**, not an official Spring Batch benchmark. In this situation, choosing 4 threads may be better than 8 because throughput is already near saturation, latency is lower, and headroom remains for restarts.

Do not decide based solely on a single job completion time. Measure **p95/p99 chunk latency, CPU, I/O, DB locks, Hikari pending count, retry rate, and final correctly written item count**.

### 9.2. Chunk size and concurrency are two separate axes

- `chunk(200)` means each chunk normally commits after 200 items, not 200 threads.
- Pool size 8 means the executor can run at most 8 concurrent tasks (in the illustrative config), not that every task is doing useful work.
- Large chunks reduce commit overhead but hold transactions/locks longer and enlarge the work needing reprocessing on error.
- Small chunks create more transactions and overhead, but typically shorten lock duration and narrow rollback scope.

Tune **one variable at a time**: fix chunk size while choosing pool size, then optimize chunk size for throughput, memory, locks, and recovery.

## 10. Comparing Spring Batch concurrency models

| Model | Unit of parallelism | Metadata/checkpoint | Best suited when |
| --- | --- | --- | --- |
| **Multi-threaded step** | Multiple chunks of **one step** via executor | Usually shares one StepExecution; restarts with shared state require great care | Items/chunks are independent, reader/writer are concurrency-safe, simple throughput boost needed in one JVM |
| **Parallel steps** | Independent steps/flows | Each step has its own StepExecution | Multiple unrelated pipelines/branches exist |
| **Local partitioning** | Multiple partitions of a worker step in one JVM | Each partition has its own StepExecution/ExecutionContext | Data can be split by file, ID range, or stable key |
| **Remote chunking** | Manager reads/splits chunks; workers process/write over middleware | Manager tracks reads/chunks; worker request/reply requires reliability | Centralized reader is fast enough, processor/writer are heavy and must scale across hosts |
| **Remote partitioning** | Multiple worker step executions on remote machines | Partition metadata and restarts coordinated via JobRepository/transport | Workload splits cleanly by shard; both data and workers can be distributed |

No single approach is "always fastest." For example:

- If a **sequential DB reader** is already the bottleneck, remote chunking does not scale the reader by itself.
- If a **stateful reader is hard to synchronize**, local partitioning with separate readers usually preserves correctness more easily.
- If there are clearly independent steps, parallel flows can save substantial effort compared to making an entire step thread-safe.
- If the DB writer is already saturated, scaling from 4 threads to 40 worker pods will not add useful throughput and may induce transaction failures.

### 10.1. Notes on bean scope

`@StepScope` on a partitioned worker typically creates an instance per **partition's StepExecution**. In a multi-threaded step, multiple chunk threads share one StepExecution and therefore **may share the same StepScoped bean instance**.

For `@JobScope`, Spring Batch has practical limitations in multi-threaded or partitioned execution because the framework does not always control context propagation on user-created threads. Avoid treating JobScope as a state-synchronization solution; check the guidance for your active version.

## 11. Observing performance and correctness

At minimum, record job/step metrics alongside resource charts:

| Group | Metrics | What to determine |
| --- | --- | --- |
| Batch | `readCount`, `writeCount`, `commitCount`, `rollbackCount`, `skipCount` | Are there abnormal progress stalls, errors, or rollbacks? |
| Chunk | duration p50/p95/p99, committed items/s | Are more items actually completing, or are more tasks just queued? |
| Executor | active threads, queue size, rejected tasks | Is concurrency exceeded or is the queue growing? |
| JDBC pool | active/idle/pending/acquire timeouts | Are threads waiting on connections, or is the DB saturated? |
| Database | CPU, locks, wait events, IOPS, query latency | Is the bottleneck at the DB and row/index contention? |
| HTTP/broker | concurrency, latency, rate limits, retries | Are upstream APIs or middleware throttling? |
| JVM | CPU quota, heap/GC, thread count | Do more threads create memory or scheduling pressure? |
| Data quality | unique keys, totals, reconciliation | Are there duplicate reads, missing records, or bad writes after restart? |

When using Micrometer/Spring Boot Actuator, exact metric names depend on version and configured instrumentation. Do not infer behavior from metrics that are not emitted. Include `jobExecutionId`, `stepExecutionId`, and thread name in logs when investigating races; avoid high-cardinality metric labels per item ID.

### 11.1. Do not rely on StepExecution counts as sole proof

In a multi-threaded step, threads share a StepExecution, so aggregated `readCount`/`writeCount` can indicate progress, yet **do not prove output correctness**. Reconcile source and destination data using business keys, record counts, checksums/totals, or other invariants. When chunks retry or skip, read counts also do not necessarily equal final durably written records.

In benchmarks, verify:

~~~text
Unique business IDs written
    == valid expected unique IDs

No missing IDs
No duplicate business effects
All committed outputs satisfy reconciliation
Job restart preserves the same final result
~~~

## 12. Practice scenario: processing 1 million orders

Context: `orderEnrichmentJob` processes 1,000,000 orders; each item calls a scoring service and saves `score` into PostgreSQL. There are 8 CPU cores, the HTTP API allows at most 40 concurrent requests, and HikariCP caps batch DB connections at 12.

**Step 1 — define the target:** complete within 25 minutes, requiring completion throughput:

\[
1{,}000{,}000/(25\times60)\approx667\ \text{item/s}.
\]

**Step 2 — baseline:** one thread achieves 120 items/s; increasing to 4 threads yields 430 items/s; 8 threads reach 650 items/s; 12 threads only achieve 670 items/s while API p95 latency climbs. These measurements are **hypothetical for explanation**.

**Step 3 — evaluate the bottleneck:** if the API is already near quota, raising threads from 8 to 16 may just increase timeouts. Analyze API service time and in-flight requests. If each item sends one request and average API latency is 10 ms, then 667 requests/s requires around 6.67 in-flight requests on average per Little's law; however, p95 and quota still matter. With 100 ms average latency, the same throughput corresponds to roughly 67 in-flight requests, **exceeding the quota of 40**, making the target infeasible without improving service time/rate limits or changing the processing design.

**Step 4 — protect results:** use output `order_id` as a unique key, upsert by source version, and verify retries do not cause duplicate writes. The reader must be safe across chunk threads; if checkpoint behavior cannot be proven, split orders into ID ranges and switch to partitioning.

**Step 5 — validate SLA:** a 25-minute target is not met if the job is fast only on happy-path runs while crashes/restarts lose data or exceed the window. Measure recovery and downstream publishing as well if they are part of the SLA.

### 12.1. Minimum concurrency test suite

| Test | Execution | Expected result |
| --- | --- | --- |
| Sequential baseline | Run 1 thread with fixed input | Accurate data and comparison metrics |
| Concurrency 2/4/8 | Step up concurrency with constant input/chunk size | Measured throughput curve; final output matches baseline |
| Reader race | Intentionally slow down read I/O or interleave threads | No missing/duplicate IDs, or identify current reader as unsuitable |
| Out-of-order commit | Make an earlier chunk slower than a later chunk | Newer business state is not overwritten by stale data |
| Rollback + retry | Inject a DB timeout in one chunk | Bounded retry succeeds; durably written data is accurate |
| Mid-run process kill | Stop after several chunks commit, then restart same JobInstance | No lost items, no duplicate side effects |
| Pool exhaustion | Shrink Hikari pool / simulate slow DB | Job does not queue unboundedly; timeouts and metrics are clear |
| API 429/503 | Simulate rate limiting | Backoff and concurrency bounds hold; no retry storm |
| Peak and skew | Some items take several times longer | Deadlines and tail latency stay under control |

In particular, distinguish **one successful test run** from **proven restart safety**. If the reader lacks provable checkpointing, kill/restart tests are often the clearest evidence to **choose partitioning** rather than trying to add more threads to a single StepExecution.

## 13. Common misconceptions

| Claim | Problem |
| --- | --- |
| "Adding `taskExecutor(...)` is enough to make the step thread-safe." | Reader, processor, writer, and listeners may still hold shared mutable state. |
| "Each thread gets its own StepExecution." | Multi-threaded steps normally share **one StepExecution**; partitioning creates one StepExecution per partition. |
| "`@StepScope` creates a separate reader for every thread." | Scope is per StepExecution, not per chunk thread. |
| "A synchronized reader means safe restarts." | Synchronizing `read()` does not solve out-of-order commits or checkpoint skew. |
| "Chunk A was read first so it will definitely commit before chunk B." | Thread scheduling or the DB may let chunk B commit first. |
| "`maxPoolSize=32` means 32 chunks always run concurrently." | Queue, core size, throttling/repeat operations, and downstream limits can cap execution lower. |
| "When connections bottleneck, adding threads will make it faster." | Usually just adds queued tasks and increases timeouts. |
| "An atomic counter in the processor equals committed progress." | Counters can include rolled-back/retried items and are lost on restart. |
| "A JDBC writer prevents reprocessing by default." | You still need explicit transactions, unique keys, idempotency, and version rules. |
| "The job runs faster, so failure testing isn't needed." | Concurrency can expose bugs that appear only after crashes, retries, or restarts. |

## 14. Checklist before enabling Multi-threaded Step in production

- [ ] Quantitative rationale to scale: CPU/I/O profile, current throughput, target SLA.
- [ ] Clear understanding that the **unit of concurrency** is chunks within one StepExecution.
- [ ] Reader has a verified thread-safety contract or data reading is cleanly partitioned.
- [ ] Processor/writer/listeners do not use unsynchronized shared mutable state.
- [ ] Business logic does not rely on global commit order, or enforces proper ordering/version rules.
- [ ] Writer and external side effects are transactional/idempotent enough for retries.
- [ ] Reader, checkpoints, and ExecutionContext verified across rollbacks and restarts.
- [ ] Executor has bounded concurrency/queue and understood rejection/backpressure behavior.
- [ ] Total JDBC/HTTP/broker connections across all steps and pods fit downstream budgets.
- [ ] Benchmarked at 1, 2, 4, 8 threads with representative input, changing one variable at a time.
- [ ] Monitoring commit throughput, tail latency, active/pending pools, DB locks, and error counts.
- [ ] Tested process kill/restart, output reconciliation, and prepared rollback runbook to a safe config.
- [ ] If restarts are hard to guarantee, evaluated migrating to local/remote partitioning.

## 15. Self-check questions

1. Does a multi-threaded step parallelize **chunks** or create multiple `JobExecution` instances? How does it differ from partitioning?
2. If a reader holds `position` in an instance field and 8 chunk threads call it concurrently, what bugs can happen?
3. Does `@StepScope` guarantee a separate reader instance for each chunk thread?
4. Why is a synchronized `read()` not sufficient proof of accurate restart after a later chunk commits before an earlier chunk?
5. An executor has core=4, max=8, queueCapacity=100. Can you assume it scales to 8 threads as soon as 5 tasks arrive?
6. A step runs 16 threads while Hikari max=4; every chunk holds a connection throughout its transaction. What should you measure and how should you adjust?
7. A job processes version 1 and version 2 events for the same order. If version 1 commits after version 2, what must the writer do?
8. If a job needs exact restartability per file or ID range, which model generally makes separate readers/checkpoints easier?
9. If throughput plateaus at 8 threads while HTTP 429 errors climb, what risks come from increasing `maxPoolSize` to 32?
10. How do you prove final results remain accurate across retries, rollbacks, and process crashes?

**Hints:** (1) Multiple chunks of one StepExecution; partitioning creates a StepExecution per partition. (2) Duplicate reads or skipped items. (3) No, it scopes to StepExecution. (4) Checkpoints may drift from the actually committed item set. (5) No, the queue normally fills before scaling beyond core size. (6) Hikari pending count, acquire latency, connection hold time, and DB waits; consider lowering threads/optimizing transactions or scaling DB capacity after measuring. (7) Version checks/optimistic locking or per-key routing. (8) Partitioning. (9) Retry storms, queueing/timeouts, and DB/API overload. (10) Failure tests with data reconciliation and actual JobRepository state verification.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and remote processing.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, checkpoints, and step restarts.
- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): StepExecution scoping and practical limits in multi-threading/partitioning.
- [Spring Batch API — SynchronizedItemStreamReader](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/support/SynchronizedItemStreamReader.html): synchronized `read()` and restartability warnings.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `ThreadPoolTaskExecutor`, queues, and pool parameters.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): relationship between connection pools and database capacity.

**Bottom line:** A Multi-threaded Step can improve throughput by allowing **multiple chunks of the same step to run concurrently**. Those gains are only sustainable when readers, processors, writers, and checkpoint state are properly designed; commit order and speedups are not guaranteed automatically. Bound concurrency to real resource budgets, measure committed throughput, and reconcile data after retries/restarts. If per-shard state and checkpoint isolation are needed, consider partitioning.
