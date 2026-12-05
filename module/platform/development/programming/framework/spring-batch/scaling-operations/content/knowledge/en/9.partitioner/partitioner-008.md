# Meaning of gridSize in Spring Batch's partition()

> **Chapter:** Partitioner  
> **Objective:** Precisely understand the `gridSize` argument in `Partitioner.partition(int gridSize)`, distinguish partition count from thread/worker count, design non-overlapping data-splitting algorithms, and choose concurrency based on real resources. Illustrative Java code uses **Spring Batch 5.2.x** and Java 17.

## 1. Why Is gridSize Easily Misunderstood?

A job needs to import 1 million records into a database. An engineer configures:

```java
handler.setGridSize(8);
```

Then they expect eight workers to run concurrently, each receiving exactly 125,000 records. That expectation is **not always true**:

- `gridSize=8` is passed as a **work-splitting size hint** to `Partitioner`; Spring Batch does not infer your application's data boundaries on its own.
- The actual number of partitions is decided by the **`Map<String, ExecutionContext>` returned by `partition()`**.
- How many partitions **execute concurrently** also depends on `TaskExecutor`, worker process count, CPU, DB pool, I/O, and the orchestration strategy.
- Even with eight equal-width **ID ranges**, the actual record count or processing cost in each slice can vary drastically.

For the `SPRING_BATCH_SCALING_OPERATIONS` module, understanding this is essential to choosing between local and remote partitioning, measuring bottlenecks, and ensuring retry/restart safety at high volume.

**Short definition:** `gridSize` is an `int` parameter passed by the partitioning infrastructure to `Partitioner.partition(int gridSize)` to **suggest how finely to split data**. It is neither a strict contract to return that exact number of partitions nor a command to spawn that many threads.

## 2. Three Different Numbers in a Partitioning Job

| Number | Where Is It Determined? | Automatically Equal to `gridSize`? |
| --- | --- | --- |
| **Requested grid size** | `PartitionHandler` or manager step configuration | This is the requested value itself |
| **Actual partition count** | Entry count in `Map<String, ExecutionContext>` returned by `partition()` | **Not mandatory**; decided by the implementation |
| **Concurrent executions** | Executor pool, remote worker slots, and resource limits | **No**; can be smaller than the partition count |
| **Record count per partition** | Splitting algorithm and actual data distribution | **No**; counts can skew heavily |

Example of a manager with `gridSize=12` and a 4-thread pool:

```text
gridSize (hint)                     = 12
partition() returns                 = 12 partitions
TaskExecutor core/max pool size    = 4
partitions potentially running      ≤ 4 (in this example)
waiting partitions                  = remaining, scheduled as slots open
```

When a worker finishes its first partition, the thread can be reused for another partition. There is no guarantee that `partition0` always runs on `thread-0`.

If `partition()` returns **5 entries** even with `gridSize=12`, the handler only has **5 partitions to orchestrate**. The framework does not synthesize seven empty partitions just to reach 12.

## 3. Contract of Partitioner.partition(int gridSize)

Interface in Spring Batch 5.2:

```java
import java.util.Map;
import org.springframework.batch.item.ExecutionContext;

public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

An implementation returns:

- **Key**: a unique, stable partition name within a partitioned step, such as `partition0`, `partition1`.
- **Value**: an `ExecutionContext` carrying the info the worker needs to select its data slice (range, file path, shard ID, etc.). Do not stuff lists of millions of records into the context.
- **Entry count**: up to the algorithm. `gridSize` is only an advisory input.
- **Isolation**: partitions should represent non-overlapping data slices or follow a clear assignment rule so items are neither lost nor duplicated.

In practice, `PartitionStep` delegates to `StepExecutionSplitter` to create `StepExecution`s for each partition and uses `PartitionHandler` to run them.

```mermaid
flowchart TD
    M["PartitionStep / manager"] --> S["StepExecutionSplitter"]
    S --> P["Partitioner.partition(gridSize)"]
    P --> MAP["Map&lt;partitionName, ExecutionContext&gt;"]
    MAP --> X["One StepExecution per partition to run"]
    X --> H["PartitionHandler"]
    H --> A["Worker A"]
    H --> B["Worker B"]
    H --> C["Worker C"]
    A --> R["Aggregate status and counters"]
    B --> R
    C --> R
```

This is a conceptual diagram: how the infrastructure creates or reuses executions on restart depends on the state persisted in `JobRepository`.

### When Is gridSize Ignored?

A partitioner splitting **by a list of files** can return one partition per file regardless of `gridSize`:

```java
@Override
public Map<String, ExecutionContext> partition(int gridSize) {
    Map<String, ExecutionContext> parts = new LinkedHashMap<>();
    for (int i = 0; i < files.size(); i++) {
        ExecutionContext context = new ExecutionContext();
        context.putString("filePath", files.get(i).toString());
        parts.put("file" + i, context);
    }
    return parts; // Entry count equals file count, not necessarily gridSize.
}
```

This is completely valid, since the partitioner decides how many work units are actually needed. Spring Batch's built-in `MultiResourcePartitioner` is a classic example of resource-based partitioning: the number of resources dictates the partition count; `gridSize` does not automatically split one file into multiple files.

Conversely, a partitioner like `SimplePartitioner` may generate the exact `gridSize` contexts, yet that decision comes from the **concrete implementation**.

## 4. Arithmetic Example: gridSize=3 on 10 Records

Suppose a dataset is numbered contiguously from ID 1 to 10. We want to split it into three nearly equal partitions:

```text
IDs:       1  2  3  4  5  6  7  8  9  10
           └──── P0 ────┘ └─── P1 ──┘ └ P2 ┘

P0: minId=1, maxId=4  → 4 IDs
P1: minId=5, maxId=7  → 3 IDs
P2: minId=8, maxId=10 → 3 IDs
```

You can split in two equally complete ways: "give the remainder to the earlier partitions" or "use ceiling width and let the last partition be shorter". What matters is **no overlaps, no gaps, and no nonsensical intervals**.

Boundary cases:

| Available IDs | `gridSize` | Reasonable Partition Count | Why |
| ---: | ---: | ---: | --- |
| 10 | 1 | 1 | Single range |
| 10 | 3 | 3 | Split 4 / 3 / 3 |
| 10 | 10 | 10 | One ID per partition |
| 10 | 16 | 10 | No need to create six empty partitions |
| 1 | 8 | 1 | Cannot split one ID into eight independent slices |
| 0 | 8 | 0 or report empty input | Application needs an explicit policy |
| 10 | 0 | Configuration error | Invalid hint size |

**Careful:** "There are 10 IDs in the range 1–10" is different from "there are 10 real records". If IDs 4 and 7 were deleted, or IDs are extremely sparse, the ID domain can still be split cleanly while actual row counts are unbalanced.

## 5. RangePartitioner Using gridSize Appropriately

Below is a Spring Batch 5.2 implementation for a **known, immutable** ID range `[firstId, lastId]`. It treats `gridSize` as a **target partition count**, without creating empty partitions when there are fewer IDs than requested.

```java
package com.example.batch.partition;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class RangePartitioner implements Partitioner {

    private final long firstId;
    private final long lastId;

    public RangePartitioner(long firstId, long lastId) {
        if (firstId < 0 || lastId < firstId) {
            throw new IllegalArgumentException("Invalid ID range");
        }
        // Example assumes the ID range width fits within long arithmetic.
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException(
                    "gridSize must be greater than zero");
        }

        long totalIds = lastId - firstId + 1L;
        int partitions = (int) Math.min((long) gridSize, totalIds);

        long baseSize = totalIds / partitions;
        long remainder = totalIds % partitions;
        long nextId = firstId;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < partitions; i++) {
            // Earlier partitions take one extra ID if there is a remainder.
            long count = baseSize + (i < remainder ? 1 : 0);
            long minId = nextId;
            long maxId = minId + count - 1;

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", minId);
            context.putLong("maxId", maxId);

            result.put("partition%05d".formatted(i), context);
            nextId = maxId + 1;
        }
        return result;
    }
}
```

Example running the algorithm directly (purely to illustrate output):

```java
Partitioner p = new RangePartitioner(1, 10);
Map<String, ExecutionContext> parts = p.partition(3);

// partition00000 -> minId=1, maxId=4
// partition00001 -> minId=5, maxId=7
// partition00002 -> minId=8, maxId=10
```

### Why Does the Algorithm Use Quotient/Remainder?

With `totalIds=10`, `gridSize=3`:

- `baseSize = 10 / 3 = 3` (integer division).
- `remainder = 10 % 3 = 1`.
- Partition 0 gets `3 + 1 = 4` IDs; partitions 1 and 2 each get 3 IDs.
- Total work `4 + 3 + 3 = 10`, with no overlapping ranges.

Invariants to verify:

1. Every partition has `minId <= maxId`.
2. The first partition starts exactly at `firstId`.
3. The last partition ends exactly at `lastId`.
4. `maxId` of partition `i` plus 1 equals `minId` of partition `i+1`.
5. Partition count never exceeds available IDs and never exceeds `gridSize` in **this implementation**.

**Sample code limitation:** `lastId - firstId + 1L` can overflow if the span approaches `long` limits. Use `Math.subtractExact`/`Math.addExact` or `BigInteger` for huge ID ranges. This example also assumes positive/non-negative IDs, does not query `MIN(id)`/`MAX(id)` from a DB, and does not address tables updated while the job is running.

## 6. Worker Step Reading the Range Supplied by Partitioner

Once `partition()` creates an `ExecutionContext` holding `minId` and `maxId`, the worker uses `@StepScope` to bind those two parameters into each partition's dedicated reader.

Example using `JdbcCursorItemReader` (Spring Batch 5.2.x), source table `invoice_source(id BIGINT, amount NUMERIC)`:

```java
package com.example.batch.partition;

import java.math.BigDecimal;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class InvoicePartitionWorkerConfig {

    public record Invoice(long id, BigDecimal amount) {}

    @Bean
    @StepScope
    public JdbcCursorItemReader<Invoice> invoiceRangeReader(
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId,
            DataSource dataSource) {

        return new JdbcCursorItemReaderBuilder<Invoice>()
                .name("invoiceRangeReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, amount
                    FROM invoice_source
                    WHERE id >= ? AND id <= ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxId);
                })
                .rowMapper((rs, rowNum) -> new Invoice(
                        rs.getLong("id"),
                        rs.getBigDecimal("amount")))
                .build();
    }

    @Bean
    public Step invoiceWorkerStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceRangeReader")
                    JdbcCursorItemReader<Invoice> reader,
            @Qualifier("invoiceWriter") ItemWriter<Invoice> writer) {

        return new StepBuilder("invoiceWorkerStep", repository)
                .<Invoice, Invoice>chunk(200, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }
}
```

Here `invoiceWriter` is provided by the application; it must be transactional with the target resource and support retries/restarts as required. The reader/worker code above is **not a standalone runnable application**: the writer, database, and `Job` beans are omitted.

**Key thread-safety point:** `@StepScope` creates a reader per **`StepExecution`**, and each partition has its own `StepExecution`, so reader cursors are never shared across partitions. In this example, chunks inside each worker step still run **sequentially**; parallelism happens strictly at the partition level.

**Key consistency point:** `ORDER BY id` ensures deterministic read order **provided the snapshot/data source is stable**. When the source table undergoes `INSERT`/`DELETE`/`UPDATE` mid-job, queries and restarts can observe different datasets. For strict accuracy, use a frozen snapshot or watermark/version paired with an appropriate isolation policy.

## 7. How Does gridSize Flow from Manager to Partitioner?

A Spring Batch 5.2 local partitioning configuration using `TaskExecutorPartitionHandler`:

```java
package com.example.batch.partition;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class InvoicePartitionManagerConfig {

    @Bean
    public Partitioner invoicePartitioner() {
        return new RangePartitioner(1L, 1_000_000L);
    }

    @Bean
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("invoice-partition-");
        return executor;
    }

    @Bean
    public TaskExecutorPartitionHandler invoicePartitionHandler(
            @Qualifier("invoiceWorkerStep") Step worker,
            @Qualifier("partitionExecutor") ThreadPoolTaskExecutor executor) {
        TaskExecutorPartitionHandler handler =
                new TaskExecutorPartitionHandler();
        handler.setStep(worker);
        handler.setTaskExecutor(executor);
        handler.setGridSize(8);
        return handler;
    }

    @Bean
    public Step invoiceManagerStep(
            JobRepository repository,
            @Qualifier("invoicePartitioner") Partitioner partitioner,
            @Qualifier("invoicePartitionHandler")
                    TaskExecutorPartitionHandler handler) {
        return new StepBuilder("invoiceManagerStep", repository)
                .partitioner("invoiceWorkerStep", partitioner)
                .partitionHandler(handler)
                .build();
    }
}
```

**Correct interpretation:**

1. The manager uses a handler with `gridSize=8` to ask the partitioner to split the workload.
2. `RangePartitioner(1, 1_000_000)` returns **eight** intervals because the implementation picks up to eight partitions for a one-million-ID domain.
3. The worker step logically named `invoiceWorkerStep` runs independently for each `StepExecution`.
4. The pool has **at most four threads**, so eight partitions will never literally run all at once.
5. Each worker reads the IDs in its context; the database, connection pool, and reader govern actual throughput.
6. When one worker finishes, the executor reuses that thread for a queued partition.
7. `gridSize` and `maxPoolSize` can differ without conflict: the two parameters govern **two distinct layers**.

In this example, `gridSize=8` with a 4-thread pool intentionally **queues eight partitions while running up to four concurrently**. If you swap the partitioner for one returning one partition per file, the partition count can be more or fewer than eight.

## 8. Three Tests That Expose Misconceptions About gridSize

**Case A: gridSize larger than item count.** Source has IDs 1 through 5, `gridSize=10`.

```text
partition00000: [1,1]
partition00001: [2,2]
partition00002: [3,3]
partition00003: [4,4]
partition00004: [5,5]

Result: 5 partitions, not 10.
```

**Case B: gridSize smaller than resource count.** There are 24 independent CSV files, the partitioner creates one partition per file, and `gridSize=8`.

```text
Map has 24 entries
4-thread pool
→ Up to 4 partitions can run concurrently with this example executor;
  all 24 files are still processed across multiple rounds.
```

**Case C: gridSize does not balance data.** There are 8 equal ID ranges, yet 80% of records reside in the first range.

```text
P0 ████████████████████████████████ 80% records
P1 ██                               3%
P2 ██                               3%
P3 ██                               3%
P4 ██                               3%
P5 ██                               3%
P6 ██                               3%
P7 █                                2%
```

Eight partitions do not mean work is split evenly. After the seven small partitions finish, one worker still labors on P0 for a long time while the other workers sit idle.

**Takeaway:** `gridSize` is a work-splitting parameter, **not an automatic load balancer**. Data skew, transactions, and resources must be measured independently.

## 9. Choosing gridSize by Partitioning Strategy

| Input Type | Useful Meaning of `gridSize` | What to Watch Out For |
| --- | --- | --- |
| Contiguous ID range | Target number of intervals | Sparse IDs cause uneven record counts |
| Many independent files | Target file-group count or hint only | One-file-per-partition may ignore `gridSize` |
| By day/month | Expected number of time windows | Daily volume varies |
| Hash by business key | Target bucket count | Hash collisions, varying per-key workload |
| Pre-sharded fixed dataset | Desired granularity | Changing shard count breaks mapping/restarts |
| Remote partitioning | Work units to distribute across cluster | Not equal to remote worker count or in-flight messages |
| Small dataset | Cap on useful partitions | Empty partitions only add overhead |

A good starting point: set `gridSize` high enough to produce **more work units than effective workers** so workers finishing early can pick up remaining slices. However, there is no universal "always 2x or 4x worker count" rule for every workload: overly tiny partitions inflate reader-opening, transaction, and metadata-update overhead.

## 10. gridSize, Thread Pool, Chunk Size, and Connection Pool

These four parameters interact, yet are not interchangeable:

| Parameter | Controls | If Set Too High |
| --- | --- | --- |
| `gridSize` | Suggested partition count and split granularity | Adds overhead if `Partitioner` spawns too many entries |
| `TaskExecutor` pool size | Number of local partitions running concurrently | Exhausts CPU, I/O, JDBC pool; raises lock contention |
| Worker step `chunkSize` | Items per transaction / batch write | Long transactions, high memory, costly rollbacks |
| JDBC connection pool | Number of available connections | Too many connections strain DB; too few stall workers |

Illustrative scenario: `gridSize=16`, 4-thread pool, `chunkSize=500`, connection pool size 5.

- The handler has 16 partitions to orchestrate.
- Up to roughly four worker steps execute concurrently per the pool.
- Each worker chunk may need a JDBC transaction.
- `JobRepository` also needs connections unless backed by a separate datasource.
- If a cursor reader holds its own connection outside the chunk transaction, required connections can exceed the worker count.

**Never conclude a connection pool of 5 is guaranteed sufficient** just from `4 workers + 1`. Measure `active`, `idle`, `pending`, connection wait time, reader cursor lifetime, and metadata connection usage.

```text
Throughput = successfully written items / actual job duration

Speedup = runtime with 1 worker / runtime with N workers

T_job ≈ time of partition waves across effective workers
        + splitting/orchestration overhead
        + DB wait, I/O, and slowest-partition tail time
```

The final formula is an intuitive mental model, not an exact predictor. Measure `p95` duration per partition, item counts, retries/rollbacks, and DB waits to see whether increasing `gridSize` helps.

## 11. Restart Limitation: gridSize Must Not Alter Partition Identity

Spring Batch supports restarts using `JobRepository` and each partition's `StepExecution` status. However, restarting the same `JobInstance` with a **different partition map** easily causes duplicate processing or gaps.

Suppose run 1 had `gridSize=2`, range 1–100:

```text
partition00000 = [1, 50]    (COMPLETED)
partition00001 = [51,100]   (FAILED)
```

If on restart you switch to `gridSize=4` and regenerate names by index:

```text
partition00000 = [1,25]
partition00001 = [26,50]
partition00002 = [51,75]
partition00003 = [76,100]
```

The name `partition00000` is the same as before, yet carries a **different data meaning**. If restart metadata/logic reuses the old partition's `COMPLETED` status, treating the new slice as already processed creates data gaps. Depending on the restart path, the framework may reuse the old `ExecutionContext` instead of replacing it; the core rule is **never alter the mapping arbitrarily** within the same `JobInstance`.

To stay safe:

1. **Freeze source data:** snapshot ID/range, file manifest, or watermark.
2. **Keep the mapping stable:** partition name ↔ range/file/shard for the same `JobInstance` never changes.
3. **Persist manifest/version:** include manifest ID in identifying `JobParameters`.
4. **Never tweak `gridSize` casually on restart:** to re-split data, launch a **new `JobInstance`** and handle already-committed rows idempotently.
5. **Test end-to-end:** reconcile input and output business-key sets after mid-run kill/restart.
6. **Keep reader state valid:** `@StepScope` per-partition reader, deterministic source ordering, and never reuse checkpoints across different sources.

`Partitioner` must be **deterministic** for a given snapshot and `JobInstance`. Never number partitions from random directory listings or live mutating table scans.

### Scaling Out to Remote Partitioning

In remote partitioning, the manager distributes partitions across other JVMs. Even with many remote workers, `gridSize` remains just the manager's requested work-unit granularity; **it does not allocate worker nodes, enforce concurrency caps, or propagate transactions across processes**.

Each worker must read the right `StepExecution`/`ExecutionContext` and maintain independent transactions/checkpoints. You also need timeout protocols, idempotent dispatch, duplicate handling, and recovery when workers crash or replies are lost.

## 12. Retry, Skip, and Quality Gates When Raising gridSize

Each partition is usually an **independent `StepExecution`**. If the worker step configures:

```java
.faultTolerant()
.skip(InvalidInvoiceException.class)
.skipLimit(10)
.retry(TransientDataAccessException.class)
.retryLimit(3)
```

then `skipLimit(10)` applies **per partition `StepExecution`**, rather than automatically capping total skips at 10 across the whole job. With eight partitions, the job can accept far more than 10 bad items overall unless you add an explicit quality gate.

A safer design for critical data:

- Worker steps skip only **well-defined business errors**, routing failed items to quarantine.
- The manager or a post-partition validation step aggregates `readSkipCount`, `processSkipCount`, and `writeSkipCount` across all partitions.
- If a **job-wide threshold** is breached, block publishing outputs to downstream systems; trigger isolation or business-level rollback if designed.
- Use bounded retries for transient faults (DB deadlocks/network blips) paired with idempotency.
- Never use `skip(Exception.class)` to suppress step failures, and never assume `JobRepository` rolls back non-transactional side effects.

With concurrent partitions, one failing partition does not roll back other already-committed partitions. A larger `gridSize` can increase how many work units commit before an error surfaces. Weigh this trade-off when deciding concurrency and output publication.

## 13. Tuning gridSize Using Metrics Instead of Intuition

A practical tuning workflow:

1. **Baseline:** run one partition (or one worker), recording throughput, CPU, disk/DB waits, and duration.
2. **Increase partitioning:** test `gridSize=2,4,8,16` on a fixed data snapshot; verify the **actual** partition count created.
3. **Hold pool fixed:** e.g., 4 threads while varying `gridSize`, isolating splitting overhead and load balance.
4. **Scale workers carefully:** test pools of 1, 2, 4, 8 while there are enough partitions, monitoring the connection pool.
5. **Measure skew:** log `readCount`/`writeCount` and duration per partition; separate item counts from per-item cost.
6. **Test failures:** kill mid-run, induce DB timeouts, exhaust retry/skip limits, and restart with the **exact same snapshot + mapping**.
7. **Pick the best real-world config:** prioritize **successful write throughput**, error rate, restart reliability, and resource cost rather than maximum thread count.

**Hypothetical** benchmark table:

| `gridSize` | Partitions Created | Pool Threads | Duration | Observation |
| ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 4 | 300 s | Only one worker has work |
| 4 | 4 | 4 | 100 s | All 4 workers utilized |
| 8 | 8 | 4 | 86 s | Better balance without adding threads |
| 16 | 16 | 4 | 88 s | Overhead starts outweighing gains |
| 32 | 32 | 4 | 112 s | Too many partitions; metadata/DB waits climb |

These numbers only illustrate how to read performance results. `gridSize=8` is not a universal magic default; tune on production-like data.

### Which Logs and Metrics Should You Capture?

- `jobExecutionId`, `stepExecutionId`, partition name, requested `gridSize`, actual partition count created.
- Sanitized `minId/maxId` or file/shard ID for each partition.
- Duration, `readCount`, `writeCount`, `skipCount`, `commitCount`, `rollbackCount` per `StepExecution`.
- Executor active threads, queue depth, pending connections, and DB lock waits.
- Total input/output records, duplicate business keys, checksums, or manifest version.

Never put high-cardinality `stepExecutionId` or `partitionName` values into Prometheus metric labels; keep them in structured logs/traces while keeping metric tags low-cardinality (job name, worker step name, status).

## 14. Common Mistakes

| Symptom | Misconception / Cause | Fix |
| --- | --- | --- |
| `gridSize=8` yet only 4 threads run | `gridSize` does not configure the executor pool | Check `TaskExecutor` pool and DB/CPU headroom |
| `gridSize=8` yet 20 partitions exist | Partitioner returns one partition per file | Valid contract; group files if needed |
| `gridSize=8` yet one partition processes 80% of data | ID range does not reflect record/cost distribution | Split using data statistics or balanced buckets |
| `gridSize=100` with only 10 records | Spawning empty partitions adds overhead | Cap partition count at available data units |
| Missing/duplicate IDs across partitions | Buggy `minId/maxId` boundary math | Assert invariants; use consistent inclusive/exclusive bounds |
| Raising `gridSize` slows the job | Too many tiny partitions, DB contention | Measure overhead/lock waits; lower `gridSize` |
| Restart reads the wrong ID range | Partition name mapping shifted | Use immutable manifest and stable partition identity/`JobInstance` |
| Two `StepExecution`s race on one reader | Stateful singleton reader shared across partitions | Use `@StepScope` reader per partition |
| Worker DB connection timeouts | Executor pool too large; cursor readers hold extra connections | Measure pending connections, lower concurrency, tune pool |
| One partition `FAILED` yet target already has rows | Other chunks/partitions committed independently | Idempotent writer, validate outputs, controlled restarts |
| Total skips exceed SLA despite per-worker quota | `skipLimit` is scoped per `StepExecution` | Aggregate job-wide skips before publishing |

## 15. Exercises and Verification Lab

**Exercise A — `gridSize` is not thread count.** Create `RangePartitioner(1, 100)`, `gridSize=10`, and `TaskExecutorPartitionHandler` with a two-thread pool. Measure actual partition count, peak active threads, and progress. Explain why 10 ≠ 2.

**Exercise B — Small dataset.** Call `partition(20)` on ID range 1–7. Verify there are seven non-empty partitions, each ID appears once, and no range exceeds 7.

**Exercise C — File partitioning.** Create 15 CSV files and a partitioner returning one context per file; invoke with `gridSize=4`. Prove the map has 15 entries; run on a three-thread pool and measure real concurrency and completed files.

**Exercise D — Data skew.** Populate a table where the first 10% of IDs contain 90% of actual rows. Split by equal ID widths and measure `readCount` and duration. Propose splitting by row-count statistics, hash keys, or a balanced manifest.

**Exercise E — Invariant checks.** With 1,003 IDs and `gridSize=8`, write tests verifying contiguous, non-overlapping, full-coverage intervals that are nearly balanced (largest and smallest differ by at most one ID).

**Exercise F — Restart.** Run `gridSize=4`, fail one partition mid-way, then try changing to `gridSize=8` on restart in a test environment. Observe the mapping mismatch risk; fix the design with a pinned snapshot/manifest and confirm zero lost or duplicated target rows.

**Exercise G — Real tuning.** Run the same dataset with `gridSize=1/4/8/16`, holding a 4-thread pool and `chunkSize=200` fixed. Record throughput, `p95` partition duration, DB connections, rollbacks/retries, and determine the best partition count.

### Pre-Production Checklist

- [ ] Distinguished **`gridSize`**, **actual partitions**, and **worker concurrency**.
- [ ] `partition()` creates isolated contexts with zero overlaps or gaps.
- [ ] Handled `gridSize <= 0`, small datasets, and empty inputs.
- [ ] Partition names and data mappings stay stable across restarts of the same `JobInstance`.
- [ ] Readers scoped per `StepExecution`; transactions and writers are idempotent.
- [ ] Thread pool, DB pool, I/O, and queues can handle the partition load.
- [ ] Measured actual data distribution, skew, and real throughput.
- [ ] Job-wide skip totals / quality gates satisfy requirements.
- [ ] Ran failure, retry, restart, and source-to-target reconciliation tests.

## 16. Official Documentation

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Partitioner Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html)
- [Spring Batch 5.2 — SimplePartitioner Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimplePartitioner.html)
- [Spring Batch 5.2 — MultiResourcePartitioner Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/MultiResourcePartitioner.html)
- [Spring Batch 5.2 — TaskExecutorPartitionHandler Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html)
- [Spring Batch 5.2 — Late Binding / Step Scope](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html)
- [Spring Batch 5.2 — Restartability](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)

> **Version note:** Code targets Spring Batch **5.2.x** with `TaskExecutorPartitionHandler`, `Partitioner.partition(int)`, `StepBuilder`, and `@StepScope`. Builder/package APIs may change in Spring Batch 6; verify against your project's version. All benchmark figures and record counts in this lesson are illustrative examples, not measurements from a production system.

**Remember:** `gridSize` in `partition(int gridSize)` is a **hint for work-splitting granularity**, not a thread count, host count, or promise of an exact partition count. `Partitioner` decides the actual partitions; `PartitionHandler` and executor/worker infrastructure govern concurrency. Scaling safely requires non-overlapping data boundaries, stable mappings on restart, and measuring both throughput and resource cost.
