# Readers Still Read Sequentially in the Basic Model

## 1. Learning Objectives

In the **Multi-threaded Step** chapter of Spring Batch, one way to increase throughput is to have multiple threads process chunks within the same step using a `TaskExecutor`. However, having multiple threads does not automatically mean the data source can be read in parallel. Many readers maintain a shared cursor or read state; to use them safely, `read()` operations often must be serialized.

After this lesson, you will be able to:

- Distinguish **sequential reading** from **concurrent chunk processing** in a multi-threaded step.
- Explain why a stateful reader typically needs protection when accessed by multiple threads.
- Configure `SynchronizedItemStreamReader` and identify the limitations of this solution.
- Measure reader bottlenecks before deciding to move to partitioning or a distributed architecture.

> **Key point to remember:** The phrase "the reader still reads sequentially" describes a model that **deliberately synchronizes read operations**, not a default guarantee of Spring Batch. If you add `taskExecutor(...)` while sharing an unsafe reader across threads, `read()` calls can happen concurrently and cause errors or corrupted data.

## 2. From a Single-Threaded Step to a Multi-Threaded Step

### 2.1. Single-Threaded Step

In the basic chunk-oriented model, a single thread executes `read()`, `process()`, and `write()` in sequence:

```text
Main thread
  |-- read item 1
  |-- process item 1
  |-- read item 2
  |-- process item 2
  |-- ...
  |-- write(chunk 1)
  |-- commit
  |-- read / process / write(chunk 2)
```

Each chunk is processed sequentially. Because the reader maintains read-position state (such as the current file line or query cursor), a single thread makes managing that state straightforward.

### 2.2. Multi-Threaded Step with `TaskExecutor`

When you configure a `TaskExecutor` on a step, Spring Batch can distribute **chunk processing work** across multiple workers. Each worker executes the read, process, and write cycle for its assigned chunk. Because all workers invoke the step's reader, **never assume `read()` runs on only one thread**.

If the shared reader can safely handle concurrent calls, read operations may overlap. Conversely, if you use a stateful reader that is not thread-safe, you must ensure no two threads mutate the read state at the same time.

When wrapping the reader with a synchronized wrapper, whichever thread is calling `read()` holds the lock; other threads wait until that call finishes. After obtaining items, each thread can still run `process()` and `write()` concurrently with other threads, provided those components are designed safely.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Shared Reader
    participant B as Worker B
    participant DB as Data Destination
    A->>R: read() [holds lock]
    R-->>A: item A
    Note over A: process(item A)
    B->>R: read() [holds lock]
    R-->>B: item B
    Note over B: process(item B)
    par Write chunk A
        A->>DB: write(chunk A)
    and Write chunk B
        B->>DB: write(chunk B)
    end
```

The diagram only illustrates locking around each `read()` call; in practice, a worker reads multiple items to form a chunk, and chunk commit times do not necessarily follow the order in which items were read.

### 2.3. "Sequential Reading" Does Not Mean "Sequential Step"

| Activity | With a synchronized reader | Meaning |
| --- | --- | --- |
| `read()` on **the same reader** | Only one thread enters `read()` at a time | Prevents two threads from corrupting the read cursor |
| `process()` | Can run on multiple threads | Requires a processor without unsafe shared state |
| `write()` | Can run on multiple threads | Writer and target resource must tolerate concurrent writes |
| Chunk commits | Can finish out of read order | Do not assume output order matches input order |
| A **separate** reader per partition | Partitions can read in parallel | This is a different architecture from a single shared step reader |

## 3. Why Stateful Readers Usually Need Protection

Suppose a reader is reading a CSV file and tracking the current line position:

```text
currentLine = 41
Worker A: sees currentLine = 41
Worker B: sees currentLine = 41
Worker A: fetches line 42, updates position
Worker B: also uses old position or overwrites A's update
```

This is an example of a **race condition**. Depending on how the reader is implemented, consequences can include duplicate reads, skipped items, corrupted state, or thrown exceptions. This description is one possible scenario and does not mean every reader uses the same line-counting mechanism.

Some readers rely on cursors, file streams, or restart state and were not designed for concurrent calls. Other readers are stateless or have built-in coordination and may be thread-safe. Therefore, inspect the thread-safety contract of the **specific reader**, rather than relying on the `ItemReader` interface name.

Three questions to answer before using a reader in a multi-threaded step:

1. Does `read()` mutate shared state, use a cursor, or use a shared stream?
2. If two threads call `read()` concurrently, are they guaranteed to receive **two distinct items**?
3. Do `open()`, `update()`, `close()`, and restart checkpoints remain accurate if multiple chunks are in flight?

**Important:** Locking `read()` coordinates item retrieval, but **does not by itself prove restart correctness** or the safety of the full `ItemStream` lifecycle.

## 4. Configuration Pattern: Synchronize `read()`, Process Chunks Across Threads

The following example uses the Java configuration style of **Spring Batch 5.x**. Assume the system has a source table `trade_input(id, amount)`, an output table `trade_result(id, adjusted_amount)`, a configured `DataSource`, and a configured `JobRepository`.

```java
import java.math.BigDecimal;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.item.support.SynchronizedItemStreamReader;
import org.springframework.batch.item.support.builder.SynchronizedItemStreamReaderBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class TradeStepConfiguration {

    record Trade(long id, BigDecimal amount) {}
    record Result(long id, BigDecimal adjustedAmount) {}

    @Bean
    JdbcCursorItemReader<Trade> tradeDelegateReader(DataSource dataSource) {
        return new JdbcCursorItemReaderBuilder<Trade>()
            .name("tradeDelegateReader")
            .dataSource(dataSource)
            .sql("SELECT id, amount FROM trade_input ORDER BY id")
            .rowMapper((rs, rowNum) ->
                new Trade(rs.getLong("id"), rs.getBigDecimal("amount")))
            .build();
    }

    @Bean
    SynchronizedItemStreamReader<Trade> tradeReader(
            JdbcCursorItemReader<Trade> tradeDelegateReader) {
        return new SynchronizedItemStreamReaderBuilder<Trade>()
            .delegate(tradeDelegateReader)
            .build();
    }

    @Bean
    ItemProcessor<Trade, Result> tradeProcessor() {
        // Do not hold shared mutable state across workers.
        return item -> new Result(
            item.id(), item.amount().multiply(new BigDecimal("1.05")));
    }

    @Bean
    JdbcBatchItemWriter<Result> tradeWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Result>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO trade_result (id, adjusted_amount)
                VALUES (:id, :adjustedAmount)
                """)
            .itemSqlParameterSourceProvider(item ->
                new MapSqlParameterSource()
                    .addValue("id", item.id())
                    .addValue("adjustedAmount", item.adjustedAmount()))
            .build();
    }

    @Bean
    TaskExecutor tradeTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("trade-chunk-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step tradeStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            SynchronizedItemStreamReader<Trade> tradeReader,
            ItemProcessor<Trade, Result> tradeProcessor,
            JdbcBatchItemWriter<Result> tradeWriter,
            TaskExecutor tradeTaskExecutor) {
        return new StepBuilder("tradeStep", jobRepository)
            .<Trade, Result>chunk(100, transactionManager)
            .reader(tradeReader)
            .processor(tradeProcessor)
            .writer(tradeWriter)
            .taskExecutor(tradeTaskExecutor)
            .build();
    }
}
```

In this configuration:

- `tradeDelegateReader` is a stateful reader. `tradeReader` wraps the delegate and serializes **`read()` calls**.
- The pool has up to four active workers; `queueCapacity(8)` is the queue capacity, **not the number of concurrently running chunks**.
- The processor does not mutate shared state; `JdbcBatchItemWriter` is configured once and participates in each chunk's transaction. Writes to the target table must still obey key constraints, indexes, and idempotency.
- `chunk(100, ...)` means the step normally groups up to 100 items per chunk before writing, not that the reader fetches 100 items in a single atomic operation.

This example focuses on reader synchronization and step concurrency; before going to production, thoroughly test restartability, connection pool sizing, duplicate write policies, and failure behavior. The snippet declares a `Step` for use in a corresponding `Job`.

**Do not confuse with `@StepScope`:** Creating a step-scoped bean does not automatically create an independent reader instance for each worker thread of the **same** step. If the goal is for each unit of work to have its own reader, consider partitioning with step-scoped readers per partition.

## 5. Performance Bottleneck: When `read()` Becomes the Sequential Segment

Sequential reading can still yield substantial speedups when processing and writing consume most of the time. For instance, if each item requires heavy CPU computation while fetching an item from the source is very fast, multiple workers can process already-read items while another worker fetches the next item.

Conversely, if reading from the network or a slow query dominates total time, workers will frequently wait on the reader lock, and adding threads will barely improve throughput.

You can use **Amdahl's law** as an approximate intuition:

\[
S(N) \leq \frac{1}{f + \frac{1-f}{N}}
\]

Where `f` is the fraction of time that cannot be parallelized (such as the sequential read bottleneck), `N` is the ideal number of workers, and `S(N)` is the maximum speedup relative to a single thread.

If the sequential portion takes 30% of total time and you use four workers, the theoretical limit is:

\[
S(4) \leq \frac{1}{0.30 + 0.70/4} \approx 2.11
\]

This is only an illustration: real systems also incur overhead from lock contention, scheduling, transactions, connection pools, I/O, and uneven data across chunks.

### Metrics to Measure

| Metric | Symptom to observe | Investigation direction |
| --- | --- | --- |
| Throughput (items/s, chunks/s) | Fails to increase when scaling from 2 to 4/8 workers | Reader, writer, external resources, or pool limits |
| `read()` time and lock wait time | Workers frequently wait before getting an item | Reader is the bottleneck |
| `process()` time | High CPU, lots of independent work | Multithreading may help if sufficient CPU is available |
| `write()` and commit time | Lock waits, deadlocks, long transactions | Inspect DB, indexes, lock ordering, chunk size |
| Connection pool | Many threads waiting to acquire a connection | Align concurrency with actual available connections |
| Memory and GC | Large queues/chunks increase heap pressure | Bound workers, chunk size, and backlog |
| Read/write/skip/retry counts | Unexpected discrepancies | Inspect error handling, duplicate data, and restart state |

Practical measurement workflow: run a single-threaded baseline on a representative dataset; keep the data and general settings fixed and test 2 and 4 workers; compare throughput, unique record counts, and read/process/write durations. Stop increasing threads when throughput stops improving or operational risk rises significantly.

## 6. Thread Safety, Retry, and Restart: Three Distinct Concerns

**Thread safety of `read()`:** `SynchronizedItemStreamReader` protects `read()` calls to the same delegate. It does not make every collaborator, processor, or writer thread-safe. Avoid storing counters, mutable maps, or unsynchronized shared caches inside processors and listeners.

**Business-level exactly-once semantics:** Multiple threads may process, retry, or finish chunks out of order. Never infer commit order from item order. On the target table, use business keys/unique constraints, transactions, and replay-safe writes such as upserts if business rules permit. If the processor produces non-transactional side effects (calling APIs, sending notifications), design a dedicated deduplication mechanism.

**Restart after failure:** A shared reader may have advanced past the commit point of an in-flight chunk. Synchronizing `read()` alone **does not guarantee** that checkpoints in `ExecutionContext` accurately reflect all committed items. Documentation for `SynchronizedItemStreamReader` also warns that restarts may be unsafe if re-reading and reprocessing items is problematic. Disabling reader state saving also **does not automatically** provide exact resume capability; on rerun, you may need deduplication by business key.

At a minimum, run the following checks before production:

1. Run multiple workers on a dataset with unique IDs, and compare **distinct output ID counts** against input data.
2. Intentionally trigger errors while multiple chunks are running; perform a restart and verify zero missing records and zero duplicate writes under business semantics.
3. Test retry/skip in the processor and writer; verify side effects remain idempotent.
4. Monitor DB connection wait times, locks/deadlocks, and CPU/memory headroom as workers increase.

If exact restartability is required or data ranges should be divided independently, giving each partition its own reader is often better than locking a shared cursor.

## 7. When Should You Move Away from a Single Shared Reader?

| Workload condition | Approach worth considering |
| --- | --- |
| Fast reads, heavy CPU/computation, remaining components thread-safe | Multi-threaded step with a protected reader |
| Stateful reader, indivisible data, strict ordering required | Single-threaded step or redesigning the data flow |
| Data can be split by ID range, date, or shard; independent checkpoints needed | **Partitioning**: each partition has its own reader and state |
| Independent processing stages by branch, not contending on the same reader | **Parallel steps** |
| Need distribution across multiple machines, each work unit having clear boundaries | Remote partitioning or an appropriate distributed model |

For example, suppose a table holds 10 million transactions with contiguous IDs: instead of having eight workers contend on one `JdbcCursorItemReader`, you can split into eight ID ranges and create a range-scoped reader per partition. Each partition then owns its own query and checkpoint. Range splitting must cover all data without overlap; if data mutates while the job runs, consider snapshots or consistent filter conditions.

## 8. Common Misconceptions

| Claim | Accurate correction |
| --- | --- |
| "Adding `taskExecutor` still keeps `read()` on a single thread by default." | **False.** Workers can invoke a shared reader concurrently; you must verify the reader's thread safety. |
| "`SynchronizedItemStreamReader` turns the entire step sequential." | **False.** Only `read()` calls on the delegate are serialized; processing and writing can still run concurrently. |
| "Once the reader is synchronized, restart is guaranteed to be right." | **False.** Checkpoints and commits can diverge across in-flight chunks; testing and recovery design are required. |
| "Eight workers are eight times faster." | **Not guaranteed.** Speed is bounded by the sequential portion and physical resources. |
| "`@StepScope` gives each thread its own reader." | **False within a single step execution.** Separate step executions via partitioning if you need independent readers per partition. |
| "In multi-threaded processing, output order still matches source order." | **Not guaranteed.** Chunks can finish and commit in a different order. |

## 9. Self-Check Questions

1. In a multi-threaded step using a `TaskExecutor`, why can a shared `FlatFileItemReader` encounter a race condition?
2. When wrapping a reader with `SynchronizedItemStreamReader`, which operation becomes strictly sequential and which operations can still run concurrently?
3. Why is synchronizing `read()` insufficient to conclude that a job can restart safely?
4. If throughput stays nearly flat when scaling workers from two to eight, which metrics would you measure first?
5. When data can be partitioned by ID range, how does partitioning address the read bottleneck and checkpoint management?

**Takeaway:** In a multi-threaded step implementation with **a synchronized shared reader**, Spring Batch serializes *fetching individual items* while still allowing chunks to be processed and written across multiple threads. Actual speed depends on the proportion of sequential work, component thread safety, and resource limits. When the reader or restart mechanism becomes the bottleneck, consider partitioning with independent readers.
