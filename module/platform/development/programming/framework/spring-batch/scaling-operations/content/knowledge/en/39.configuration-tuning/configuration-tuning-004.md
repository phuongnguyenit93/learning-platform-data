# Tuning gridSize in Spring Batch: Partition Data Right Before Adding Workers

> **Chapter:** Configuration Tuning  
> **Scope:** Tuning `gridSize` when scaling Spring Batch with local/remote partitioning, multithreading, and large data workloads. Examples are based on **Spring Batch 5.2.x**, **Java 17**, JDBC `JobRepository`, PostgreSQL, and `TaskExecutorPartitionHandler`.  
> **Goal:** Distinguish `gridSize` from thread pool and chunk size; design non-overlapping, gap-free partitions; choose partition counts via benchmarks; understand overhead, restarts, skew, thread safety, transactions, and how to verify effectiveness in operations.

## 1. Scenario: Increasing gridSize from 8 to 64 makes the job slower

A job ingests 8 million records from PostgreSQL into a data warehouse, partitioned by `event_id` ranges. The manager uses 8 worker threads. An operator assumes `gridSize=64` means 64 workers and changes the config without scaling threads or DB connections.

Hypothetical outcome:

| Configured gridSize | Executor max threads | Actual partitions | Job duration | Symptom |
| ---: | ---: | ---: | ---: | --- |
| 4 | 8 | 4 | 1,600 seconds | Only about 4 partition tasks can run |
| 8 | 8 | 8 | 1,000 seconds | Good utilization of 8 threads |
| 16 | 8 | 16 | 910 seconds | Smaller partitions improve load balance |
| 32 | 8 | 32 | 990 seconds | Metadata, connection, and startup overhead rises |
| 64 | 8 | 64 | 1,180 seconds | More tasks/`StepExecution`s, no extra concurrency |

These numbers are **illustrative only**, not measured benchmarks. The key takeaway is that **`gridSize=64` still runs at most 8 worker threads in this example**; the remaining work waits in the executor/handler according to actual implementation and configuration.

Why can 16 beat 8? If certain key ranges contain more rows or higher processing cost, splitting into smaller tasks reduces **stragglers**. Why can 64 lose to 16? Creating `StepExecution`s, opening readers, establishing connections, writing to `JobRepository`, staging files, dispatching, and scheduling overhead can outweigh load-balancing gains.

**Opening takeaway:** `gridSize` must be tuned alongside **how `Partitioner` splits data**, **actual concurrency**, **downstream resources**, and **restart rules**. Do not increase it simply because the CPU has many cores.

## 2. Defining gridSize in the partitioning architecture

Spring Batch partitioning uses these components:

- **Manager `PartitionStep`**: Coordinates a single work split.
- **`StepExecutionSplitter`**: Creates or reuses worker `StepExecution`s.
- **`Partitioner`**: Returns a map of partition names and `ExecutionContext`s containing data ranges.
- **`PartitionHandler`**: Executes worker steps via a thread pool or remote infrastructure.
- **Worker `Step`**: Executes chunks/tasklets with each partition's own reader/writer and transaction.
- **`JobRepository`**: Persists status, execution contexts, and checkpoints.

```mermaid
flowchart TD
    JOB["JobExecution"] --> M["PartitionStep: manager"]
    M --> SPLIT["StepExecutionSplitter"]
    SPLIT --> PART["Partitioner.partition(gridSize)"]
    PART --> C1["ExecutionContext P0<br/>id [0, 1M)"]
    PART --> C2["ExecutionContext P1<br/>id [1M, 2M)"]
    PART --> CX["... ExecutionContext Pn"]
    C1 --> HANDLER["PartitionHandler"]
    C2 --> HANDLER
    CX --> HANDLER
    HANDLER --> EXEC["TaskExecutor / remote worker pool"]
    EXEC --> W1["Worker StepExecution A"]
    EXEC --> W2["Worker StepExecution B"]
    EXEC --> WN["Worker StepExecution ..."]
    W1 --> DB[("Business DB")]
    W2 --> DB
    WN --> DB
    W1 --> REPO[("JobRepository")]
    W2 --> REPO
    WN --> REPO
```

Conceptual diagram: in real implementations, `PartitionHandler` receives `StepExecution`s from `StepExecutionSplitter` and invokes the worker `Step`; each `ExecutionContext` is not directly "sent" from `Partitioner` to the handler as a fixed network protocol.

### Original interface signature

```java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

`gridSize` is a **hint parameter** for work granularity when creating partitions. `Partitioner` is responsible for deciding the **actual number of entries and each entry's range**. A custom `Partitioner` might return 50 file partitions even when `gridSize=8`.

Per [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) and [PartitionStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html), this parameter should not be treated as a hard cap on thread count or partition count across **every** custom implementation.

## 3. Distinguishing four variables: gridSize, partitions, threads, chunkSize

| Property | What it truly is | Where configured | Impact |
| --- | --- | --- | --- |
| `gridSize` | Requested partition granularity / hint | `PartitionStepBuilder.gridSize(...)` or `PartitionHandler.setGridSize(...)` | Influences partitioning/splitter depending on implementation |
| **Actual partition count `P`** | Number of child `StepExecution`s created/restored | Output of `Partitioner`/splitter and metadata | Task count, contexts, overhead |
| **Max concurrency `C`** | Worker executions able to run simultaneously | Local `TaskExecutor` or remote worker capacity, DB pools | Actual parallelism |
| **`chunkSize K`** | Target items per chunk transaction | Worker `StepBuilder.chunk(K, txManager)` | Commit/checkpoint frequency and latency |

Example with **100 files**, where a "one file per partition" Partitioner always returns 100 entries:

```text
gridSize hint              = 8
actual partitions P        = 100
executor threads C         = 8
chunkSize K                = 200 items

=> Up to 8 partitions can execute concurrently,
   ~92 partitions remain queued (depending on handler/queue).
   Each partition runs multiple chunk transactions,
   not one partition = one transaction.
```

Conversely, if `Partitioner` creates 8 key ranges for `gridSize=8`, there are 8 worker `StepExecution`s; do not assume each partition processes only 200 rows simply because `chunkSize=200`.

### gridSize is not throttleLimit

`throttleLimit` (deprecated since Spring Batch 5.0 for multi-threaded steps) governs a different aspect of repeat execution. `gridSize` belongs to **partitioning** and must not be used in place of bounding executor queues, database connections, or remote dispatch. Letting `gridSize` indirectly drive request/task volume in a partition execution **does not provide complete system-wide backpressure**.

## 4. Performance dynamics: More partitions can help or hurt

Let:

- `N`: total workload volume (items, bytes, or weighted cost).
- `P`: actual partition count.
- `C`: concurrently running worker executions.
- `K`: chunk size.
- `h`: average per-partition overhead: metadata, reader init, connections, dispatch.
- `w_i`: useful processing time for partition `i`.

For a balanced workload, a very rough approximation:

\[
T_{\text{job}} \approx
T_{\text{manager}}
+\left\lceil \frac{P}{C} \right\rceil
\left(\frac{T_{\text{useful,serial}}}{P}+h\right)
+T_{\text{finalize}}.
\]

**This is an illustrative model**, not an exact operational formula: tasks do not fall into neat uniform "waves," DB contention varies worker speeds, and the slowest worker can dictate total completion time.

When `P < C`, available concurrency goes underutilized (assuming each partition runs on only one worker). When `P` exceeds `C` moderately, smaller tasks help smooth out skew. Yet overly large `P` causes:

- Many `StepExecution`/`ExecutionContext` rows in `JobRepository`.
- Frequent file/cursor/connection opens and setup SQL.
- Extra tail chunks (short final chunks), plus commit/metadata overhead.
- Manager/handler overhead tracking many `Future`s/messages.
- Long executor queues, heap/GC pressure.
- More remote requests/replies and broker overhead.
- Harder debugging across thousands of partition names/traces.

**Never assume "larger P is faster."** Find the balance through testing and constraints.

## 5. When does gridSize equal the exact partition count?

It depends on the implementation:

| `Partitioner` | `gridSize=8` | Possible actual partitions | Reason |
| --- | --- | --- | --- |
| `SimplePartitioner` | 8 | 8 | Creates exactly 8 empty `ExecutionContext`s |
| Custom range partitioner splitting 8 ranges | 8 | 8 | Honors the hint |
| Range partitioner capped by ID count | 8 | 3 | Source only has 3 IDs in example |
| File-per-partition on 120-file manifest | 8 | 120 | One entry per file, ignores hint |
| Custom partitioner grouping files into 8 buckets | 8 | 8 | Grouped by byte weight |
| Restarting a `JobInstance` | 16 in new config | May retain old layout | Splitter/`JobRepository` preserves partition identity/checkpoints |

`SimplePartitioner` creates `partition0` ... `partitionN` with empty contexts. It **does not automatically split the input dataset** just because partition names exist. Workers must receive range parameters; if every partition queries the entire table, increasing `gridSize` simply **duplicates reads/writes**.

### Look at real counts, do not infer from properties

In integration tests or observability, count worker `StepExecution`s belonging to the corresponding manager/job. When a manager uses an aggregator, **do not add the manager row to the worker leaves** when calculating item throughput.

## 6. Questions to answer before tuning

1. Is the workload primarily **CPU-bound, I/O-bound, DB-bound, or remote-service-bound**?
2. Can inputs be split **without overlap** by ID range, file, tenant, or business key?
3. Are file/row/byte counts and **size/processing-cost skew** high?
4. How long does each partition take to start, open its reader, query the DB, and write checkpoints?
5. How many active threads does the executor have, and how deep is its queue?
6. How much of the DB connection pool is allocated to workers vs. `JobRepository`? How many **concurrent connections** does each worker use?
7. Does the writer contend on the same table or hot business keys?
8. As `gridSize` grows, how do total `rollbackCount`, deadlocks, and retry attempts change?
9. Must the job stop gracefully before a deadline? How long does the longest partition/chunk take?
10. On restart, can **the exact same input snapshot and partition map** be preserved?
11. What prefetch/in-flight limits and broker redelivery policies apply to remote workers?
12. Does the SLO prioritize **completion time**, **business goodput**, **worker cost**, or **impact on shared DBs**?

If correctness/restart questions remain unanswered, tuning `gridSize` only triggers failures faster.

## 7. Tuning gridSize for local partitioning

Spring Batch 5.2 example with separate manager and worker Steps:

```java
package com.example.batch.tuning;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class PartitionManagerConfiguration {

    @Bean("partitionExecutor")
    ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(128);
        executor.setThreadNamePrefix("partition-");
        return executor;
    }

    @Bean("importManager")
    Step importManager(
            JobRepository jobRepository,
            @Qualifier("rangePartitioner") Partitioner partitioner,
            @Qualifier("importWorker") Step worker,
            @Qualifier("partitionExecutor")
                    ThreadPoolTaskExecutor executor,
            @Value("${batch.import.grid-size:16}") int gridSize) {

        if (gridSize <= 0) {
            throw new IllegalArgumentException(
                    "batch.import.grid-size must be > 0");
        }

        return new StepBuilder("importManager", jobRepository)
                .partitioner("importWorker", partitioner)
                .step(worker)
                .gridSize(gridSize)
                .taskExecutor(executor)
                .build();
    }
}
```

**This is an illustrative configuration, not a complete application.** You must supply `@Bean("rangePartitioner")`, `@Bean("importWorker")`, datasource, transaction manager, reader, writer, and `Job`. In production runs, the input snapshot metadata must remain stable.

```yaml
# application.yml (example)
batch:
  import:
    grid-size: 16
```

With Spring Framework property injection, `@Value("${batch.import.grid-size:16}")` reads the configured value; the default 16 is only an example, **not a Spring Batch recommended value**.

### Why does maxPoolSize=8 not spawn 16 threads?

`gridSize=16` may create 16 partitions, yet `ThreadPoolTaskExecutor` above has **8 core/max threads**. At any moment at most 8 executor threads execute tasks; the remaining partitions wait in the queue/handler.

When `queueCapacity` is large enough, `ThreadPoolTaskExecutor` also prioritizes queuing before scaling beyond core. Setting both core and max to 8 gives this example explicit concurrency; production must tune pool/queue/rejection policies to available capacity.

### When using an explicit PartitionHandler

```java
TaskExecutorPartitionHandler handler =
        new TaskExecutorPartitionHandler();
handler.setStep(importWorker);
handler.setTaskExecutor(partitionExecutor);
handler.setGridSize(16);
```

When the builder uses `.partitionHandler(handler)`, **do not assume `.gridSize(...)`/`.taskExecutor(...)` on the builder automatically override a handler you supplied**. Configure the handler/splitter directly and verify the Javadoc for your version.

## 8. Key-range Partitioner: Never overlap or skip IDs

For a `source_event` table with numeric IDs, a clean split uses **half-open intervals**:

```text
P0: [1, 1001)      → IDs 1..1000
P1: [1001, 2001)   → IDs 1001..2000
P2: [2001, 3001)   → IDs 2001..3000
```

Worker query:

```sql
SELECT event_id, payload
FROM source_event
WHERE event_id >= :start_inclusive
  AND event_id < :end_exclusive
ORDER BY event_id;
```

Never make both ranges inclusive at boundary 1000, e.g., `[1,1000]` and `[1000,2000]`: ID=1000 would be processed by both.

### Equal-width range splitting algorithm

Use only when input is **a snapshot with a known ID span**; equal ID widths **do not imply equal record counts or equal cost**.

```java
package com.example.batch.tuning;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class IdRangePartitioner implements Partitioner {

    private final long minInclusive;
    private final long maxExclusive;

    public IdRangePartitioner(long minInclusive, long maxExclusive) {
        if (maxExclusive <= minInclusive) {
            throw new IllegalArgumentException(
                    "Non-empty ID span required for this example");
        }
        this.minInclusive = minInclusive;
        this.maxExclusive = maxExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be > 0");
        }

        // Fail fast if span is too large and causes overflow.
        long width = Math.subtractExact(
                maxExclusive, minInclusive);
        int count = (int) Math.min((long) gridSize, width);
        long base = width / count;
        long extra = width % count;

        Map<String, ExecutionContext> map =
                new LinkedHashMap<>();
        long start = minInclusive;

        for (int index = 0; index < count; index++) {
            long span = base + (index < extra ? 1 : 0);
            long end = Math.addExact(start, span);

            ExecutionContext context = new ExecutionContext();
            context.putLong("startInclusive", start);
            context.putLong("endExclusive", end);

            map.put("range-" + String.format(
                    java.util.Locale.ROOT, "%05d", index),
                    context);
            start = end;
        }

        if (start != maxExclusive) {
            throw new IllegalStateException("Range coverage mismatch");
        }
        return map;
    }
}
```

Splitting formula: with `W = maxExclusive - minInclusive`, `P = min(gridSize, W)`, each partition gets `⌊W/P⌋` ID slots and the first `W mod P` partitions receive one extra slot.

**Conditions/limits:**

- `W` must be > 0 and fit in `long`; overflow is checked via `Math.subtractExact`.
- `gridSize` must be > 0; for a span of only 3 IDs, `gridSize=8` yields **3 partitions** instead of spawning 5 empty partitions.
- Empty input needs a **dedicated no-op/job policy branch**; do not silently turn it into "nothing processed" if data was expected.
- `Math.addExact` catches boundary addition overflow.
- ID spans with large **gaps** produce partitions with zero rows; performance will skew.
- Names like `range-00000` remain stable **only if min/max/gridSize and dataset snapshot stay fixed**. Changing `gridSize` when restarting a `JobInstance` can bind `range-00001` to a **different** data span—unsafe.
- If rows are added or deleted after freezing a snapshot, range queries can still read a shifted dataset. You need immutable snapshots, watermarks, or version filters, not just range boundaries.

## 9. Step-scoped reader reading boundaries from ExecutionContext

The worker Step reads only its assigned key range instead of querying the entire table:

```java
package com.example.batch.tuning;

import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RangeReaderConfiguration {

    public record SourceEvent(long id, String payload) {}

    @Bean("rangeReader")
    @StepScope
    JdbcCursorItemReader<SourceEvent> rangeReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['startInclusive']}")
                    Long start,
            @Value("#{stepExecutionContext['endExclusive']}")
                    Long end) {

        JdbcCursorItemReader<SourceEvent> reader =
                new JdbcCursorItemReader<>();
        reader.setName("rangeReader");
        reader.setDataSource(dataSource);
        reader.setSql("""
            SELECT event_id, payload
            FROM source_event
            WHERE event_id >= ? AND event_id < ?
            ORDER BY event_id
            """);
        reader.setPreparedStatementSetter(ps -> {
            ps.setLong(1, start);
            ps.setLong(2, end);
        });
        reader.setRowMapper((rs, rowNum) ->
                new SourceEvent(
                    rs.getLong("event_id"),
                    rs.getString("payload")));
        return reader;
    }
}
```

The reader here is an `ItemStream` checkpointed per `StepExecution`. With local partitioning, each worker `StepExecution` gets its own step-scoped reader. However:

- `@StepScope` does **not** create one instance per thread in a **non-partitioned multi-threaded chunk step**.
- `JdbcCursorItemReader`/cursors must configure driver/fetch size/connections for large workloads without buffering millions of rows in memory.
- `ORDER BY event_id` ensures deterministic read ordering within a snapshot; if the table allows duplicate IDs, define a composite ordering/key.
- Since `start`/`end` are `Long`s bound via SpEL, tests must verify they are non-null and valid before opening the reader.
- Snapshots require a fixed version/watermark in `JobParameters`/manifest so restarts do not pick up newly inserted records.
- Do not assume the reader and Step transaction share the same physical JDBC connection in all setups. Design isolation/restart and datasources for your actual implementation.

## 10. Worker chunk size and gridSize act at two different layers

Spring Batch 5.2 worker skeleton:

```java
@Bean("importWorker")
Step importWorker(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("rangeReader")
                JdbcCursorItemReader<RangeReaderConfiguration.SourceEvent> reader,
        @Qualifier("eventWriter")
                ItemWriter<RangeReaderConfiguration.SourceEvent> writer) {

    return new StepBuilder("importWorker", repository)
            .<RangeReaderConfiguration.SourceEvent,
              RangeReaderConfiguration.SourceEvent>
                    chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

The `ItemWriter` must be supplied by the application, thread-safe for the required scope, and safe under replay/idempotency. `JobRepository`/transaction manager must be declared in the Batch configuration.

Suppose 80,000 items are split evenly across 8 partitions with `chunkSize=200`:

```text
P=8 partitions
~10,000 items/partition
~50 data chunks/partition
~400 data chunks for the entire job
```

If `gridSize` increases to 16 for the same 80,000 items:

```text
P=16 partitions
~5,000 items/partition
~25 data chunks/partition
~400 data chunks for the entire job
```

These figures only **estimate data-bearing chunks**: Spring Batch's actual `commitCount` may include empty/final iterations, retries, recovery writes, and tasklet transactions. More partitions also create more **partial final chunks** when item counts do not divide evenly, so total transactions can increase.

**Do not conclude `commitCount = ceil(writeCount/chunkSize)`** or that `gridSize=16` exactly doubles commits. `gridSize` changes **the scale of each `StepExecution`**; `chunkSize` changes **item grouping per transaction**.


## 11. Tuning gridSize for files: One file or multiple files per partition?

For file workloads, `gridSize` must be considered alongside an **immutable manifest** and file sizes/characteristics, not merely file counts.

### One file per partition

A custom `Partitioner` can create one entry per file from a manifest:

```java
package com.example.batch.tuning;

import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OneFilePerPartitioner implements Partitioner {

    public record FileInfo(long fileId, String uri, String version) {}

    private final List<FileInfo> publishedFiles;

    public OneFilePerPartitioner(List<FileInfo> publishedFiles) {
        this.publishedFiles = List.copyOf(publishedFiles);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> partitions =
                new LinkedHashMap<>();
        Set<Long> seen = new HashSet<>();

        for (FileInfo file : publishedFiles.stream()
                .sorted(Comparator.comparingLong(FileInfo::fileId))
                .toList()) {

            if (!seen.add(file.fileId())) {
                throw new IllegalStateException(
                        "Duplicate file ID: " + file.fileId());
            }

            ExecutionContext context = new ExecutionContext();
            context.putLong("fileId", file.fileId());
            context.putString("uri", file.uri());
            context.putString("version", file.version());

            partitions.put("file-" + file.fileId(), context);
        }

        // Partition count = file count, which may DIFFER from gridSize.
        return partitions;
    }
}
```

Here `gridSize` is **intentionally ignored**. With 12,000 files, the builder would still create 12,000 worker `StepExecution`s even if `gridSize=8`, causing severe overhead. This snippet demonstrates data partition correctness, **not advice to create per-file `StepExecution`s for millions of files**.

**Each file/version must bind to a unique manifest identity.** If multiple `JobInstance`s or remote workers might pick up the same file, you need atomic claiming or an idempotent writer, since `Partitioner` is not a distributed lock.

### N files in one partition via a manifest

If there are 200,000 small files:

- Create **P stable groups**, each holding multiple file IDs.
- Keep only `manifestGroupId` in `ExecutionContext`; an immutable manifest table stores the ordered file/version list for each group.
- Readers consume the published snapshot and checkpoint both group/file index and line offset if needed.
- Workers claim files before processing; never assign the same `fileId` to two groups.
- Keep the `groupId → file IDs` mapping and group names immutable across restarts.

**Do not stuff tens of thousands of paths/URIs into `ExecutionContext`** because the context is persisted in `JobRepository`, inflating metadata size and serialization cost.

### Grouping by total bytes/estimated cost

If file sizes vary wildly, grouping by **file count** creates stragglers. Compute an estimated work weight:

\[
w_f \approx \alpha \cdot \text{bytes}(f)
+\beta \cdot \text{records}(f)
+\gamma \cdot \text{remoteCalls}(f).
\]

Coefficients come from benchmarks and pipeline semantics, not fixed physical laws.

An illustrative "largest processing time first" strategy:

1. Sort files descending by estimated weight, breaking ties by stable file ID.
2. Initialize `P` groups with weight=0.
3. Assign each next file to the group with the smallest total weight, breaking ties by group ID.
4. Persist the group mapping with the manifest ID.
5. Assert no file ID appears in two groups and the union covers the entire input.

Because groups change if `P` changes, **never rebuild the mapping of a restarting `JobInstance`**.

## 12. Data skew: Equal ID widths but unequal load

Suppose an ID space spans 10 million slots split into 8 equal ranges. Yet 80% of actual records sit in the last 10% of the ID space because the source uses sequential IDs filtered by date.

```text
range-0  [0, 1.25M)    100K records
range-1  [1.25, 2.5M)  120K records
range-2  [2.5, 3.75M)  130K records
...
range-7  [8.75, 10M)   4.5M records  ← straggler
```

Raising `gridSize` from 8 to 16 may split some heavy spans, but if data or processing-cost distribution is severely skewed, the slowest worker can still dominate total runtime.

Ways to reduce skew:

| Strategy | Benefit | Conditions/risks |
| --- | --- | --- |
| Equal ID width | Easy to compute, index-range friendly | Unbalanced row counts when sparse/skewed |
| Equal row count boundaries | Balanced record counts | Requires snapshot/counts/quantiles and query planning |
| Equal estimated cost | Better CPU/IO balance if weights are accurate | Cost estimates can be inaccurate |
| Hash partition by key | Can spread IDs/tenants evenly | SQL indexes/queries, per-key ordering, restart map |
| Immutable file group balancing | Effective for skewed file sizes | Persist mapping, stable group IDs |
| Dynamic queue / work claiming | Workers pull work when idle | Ownership, leases, fencing, queue metadata |
| Split one giant file into ranges | Prevents one file from dominating | Record boundaries, checksums, offset restarts |

### GridSize cannot fix a broken partitioner

If a custom `Partitioner` always returns 4 hardcoded partitions, changing the builder to `gridSize(64)` **will not generate 64 ranges**. Likewise, if data ranges overlap, raising partition count only triggers duplicate-write bugs faster.

**First**, verify how `Partitioner` receives and uses `gridSize`, then measure actual partitions and work distribution.

### Measuring stragglers accurately

Metrics:

\[
\mathrm{skewRatio} =
\frac{\max(\mathrm{partitionDuration})}
{\operatorname{median}(\mathrm{partitionDuration})}
\]

and

\[
\mathrm{workSkew} =
\frac{\max(\mathrm{estimatedWorkPerPartition})}
{\operatorname{median}(\mathrm{estimatedWorkPerPartition})}.
\]

Meaningful only when at least one partition performed work and median > 0; never include NULL durations or 0 from unstarted steps as completed partitions. Comparing the two ratios helps separate **skewed work assignment** from **one partition stalling due to DB locks**.

## 13. Computing the concurrency budget from thread pool and datasource

`gridSize` should be tuned only after establishing how many worker executions can **genuinely run concurrently**.

Suppose:

```text
Node CPU                16 vCPU
Partition executor      max 12 threads
Business DB pool        max 24 connections
Connections reserved    8 for other endpoints/JobRepository
Estimated connections   2 per worker (cursor + write TX)

DB-backed capacity      floor((24 - 8) / 2) = 8 workers
=> Safe effective C may be <= 8,
   even though executor is configured for 12.
```

This is an **illustrative budget**, not a universal rule that every worker uses two connections. A `JdbcCursorItemReader` may use a separate connection from the transaction depending on configuration/driver; writers, the metadata repository, or nested transactions change connection usage.

An approximate check:

\[
C \cdot k_{\mathrm{conn/worker}}
+ C_{\mathrm{reserved}}
\le C_{\mathrm{pool}}
\]

Use real measurements to determine `k`, accounting for **peak concurrency** and multiple jobs sharing the pool.

### If the DB pool is exhausted

Increasing `gridSize`:

- does not cause the DB to supply more connections;
- creates more queued tasks, holding memory and risking timeouts;
- worsens retries/deadlocks/latency if the DB is already near saturation;
- lowers throughput despite higher `StepExecution` counts.

Monitor `HikariCP active/idle/pending`, connection acquisition latency, DB active sessions, lock waits, transaction duration, query p95, and business goodput.

### Do not mechanically "match gridSize to core count"

- **CPU-bound:** concurrency near effective cores makes sense; `gridSize` is sometimes higher to smooth skew.
- **I/O-bound:** helpful when partitions wait on I/O, yet still bounded by DB pools, network, and downstream quotas.
- **Hot row/serialized DB work:** adding workers typically increases contention.
- **Rate-limited remote APIs:** high `gridSize` cannot bypass rate limits; enforce throttling, backpressure, and proper retry policies.

## 14. Executor queues and task rejections when partitions are excessive

`TaskExecutorPartitionHandler` dispatches worker steps to a `TaskExecutor`. If a custom `Partitioner` produces 500 partitions while the pool has 8 threads and a bounded queue of 128, **`TaskRejectedException`** can occur when the handler submits more tasks than the full queue can accept, depending on implementation.

```text
P partitions               = 500
active executor threads    = 8
available task queue slots = 128
handler submits many tasks
→ May exceed bounded capacity → rejection/failure
```

Do not assume "P=500, C=8" **will automatically run cleanly in 63 waves**: inspect the handler's submission model, executor rejection policy, and task-awaiting mechanics in your actual implementation.

Remedies:

- Keep partition count aligned with overhead and capacity.
- Group many small files into one partition with a clear lifecycle.
- If millions of files need dynamic queuing, use durable work claiming with bounded workers instead of creating one `StepExecution` per file.
- For remote handlers, enforce dispatch/in-flight caps, backpressure, and ACK/reply monitoring.
- Do not use `CallerRunsPolicy` merely to "avoid exceptions" without checking side effects: it can force the manager thread to execute worker tasks, distorting performance and deadlines.

### TaskExecutor queues do not replace database queues

A worker can hold a thread while waiting a long time on a DB connection or lock. Even if the executor queue is short, business throughput drops. Watch **both queues**: unstarted queued tasks and running workers blocked downstream.

## 15. Restart: Changing gridSize between runs can corrupt checkpoints

Suppose a fixed input snapshot has IDs `[0, 1000)`.

First run:

```text
gridSize=4

range-00000: [0, 250)
range-00001: [250, 500)  ← processed up to ID=420
range-00002: [500, 750)
range-00003: [750, 1000)
```

After a crash, the operator changes `gridSize=8`:

```text
gridSize=8

range-00000: [0, 125)
range-00001: [125, 250)  ← old name, new data!
...
```

Without safeguards preserving old partition metadata, `range-00001` can inherit an `ExecutionContext`/checkpoint from **`[250, 500)`** and apply it to **`[125, 250)`**. That risks skipped or duplicated data.

Spring Batch provides `StepExecutionSplitter` and `JobRepository` to **restore executions requiring restart**; the `AbstractPartitionHandler.setGridSize` Javadoc notes that the splitter may **ignore grid size on restart** to preserve input partitions. Therefore:

1. **Never promise** that changing `gridSize` after a crash will repartition remaining work.
2. **Never rebuild a different map** for the same `JobInstance` without a checkpoint migration plan.
3. Persist manifest ID, min/max, `gridSize`, and partition names/mappings in versioned metadata/audit tables.
4. On restart, verify worker `ExecutionContext`s still reference the **original range/file version**.
5. Change partitioning strategies only on a **new `JobInstance` or a workflow with explicit migration/reconciliation**—never raw-edit `BATCH_STEP_EXECUTION_CONTEXT`.
6. With an idempotent writer, replay may be safe, yet it **cannot turn a broken mapping into a correct one**: unread source events can still be silently skipped.

### GridSize for a new run differs from restart

If tomorrow's business date introduces a fresh input snapshot and a new `JobInstance`, you can experiment with `gridSize=16` instead of 8. When restarting an incomplete run, prioritize **checkpoint and identity correctness** over untested runtime tweaks.

### PartitionNameProvider during recovery

`PartitionNameProvider` returns partition names on restart without regenerating the entire map in certain configurations. Provided names must stay consistent with the original `Partitioner`. Never back a provider with names pulled from a mutating directory; anchor it to an immutable manifest.

## 16. Remote partitioning: gridSize, worker replicas, and dispatch capacity

Remote partitioning still uses manager/splitter/`Partitioner`, while the handler dispatches `StepExecution`s to separate JVMs/pods via middleware/integration.

```mermaid
flowchart LR
    M["Manager gridSize=24"] --> P["Splitter / Partitioner<br/>24 tasks if implementation returns 24"]
    P --> Q["Transport / dispatcher"]
    Q --> W1["Worker pod 1<br/>concurrency=2"]
    Q --> W2["Worker pod 2<br/>concurrency=2"]
    Q --> W3["Worker pod 3<br/>concurrency=2"]
    W1 --> DB[("Business database")]
    W2 --> DB
    W3 --> DB
    Q --> BACKLOG["Pending tasks / replies"]
```

3 pods × 2 concurrent executions = **6 execution slots**, not 24. `gridSize=24` defines work granularity, whereas concurrent execution capacity follows **worker capacity** and transport/backpressure.

When raising `gridSize` in remote partitioning:

- Dispatched messages, replies, and metadata updates may increase.
- Smaller partitions can smooth skew and reduce stragglers.
- Workers may initialize Steps/readers more frequently.
- The manager pays correlation/aggregation and partition-tracking overhead.
- If worker pods have high queue prefetch, one worker may hoard tasks while another sits idle, depending on broker policies.
- Lost ACKs/replies can trigger duplicate dispatch/recovery; require idempotent writers and ownership checks.
- A high `gridSize` does not raise the rate limit of the business DB.

**Do not treat `gridSize` as "desired Kubernetes replica count."** Replica count, worker threads, middleware prefetch, and partition count are distinct knobs.

### Remote chunking does not use gridSize like partitioning

In remote chunking, the manager ships **chunks** over middleware and workers process chunk requests. It does not rely on `Partitioner.partition(gridSize)` as its primary API for spawning worker `StepExecution`s. Never carry a remote partition manager's `gridSize` over as a general parameter for remote chunking; for remote chunking, tune chunk size, manager reader, transport prefetch, worker consumers, timeouts, and reply handling.

## 17. Parallel steps and multi-threaded steps differ from partitioning

| Scaling technique | Primary control variables | Role of `gridSize` |
| --- | --- | --- |
| Multi-threaded chunk step | `TaskExecutor`, chunk size, reader/writer thread safety | **None** (`Partitioner.partition(gridSize)` not used) |
| Parallel flows/steps | Independent flows/steps, split `TaskExecutor` | **Unused** unless a flow contains a `PartitionStep` |
| Local partitioning | `Partitioner`, `gridSize`, `TaskExecutor`, and chunk worker | **Yes** — partition count hint |
| Remote partitioning | `Partitioner`, `gridSize`, `PartitionHandler`, remote capacity | **Yes** — task split hint |
| Remote chunking | Chunk size, broker concurrency, worker listener capacity | **Not used as a partitioning SPI** |
| Custom dynamic file queue | Queue/claim concurrency, leases/fencing | May not use `gridSize` |

You can combine partitioning with a multi-threaded worker chunk step, which introduces **two nested levels of concurrency**:

\[
C_{\mathrm{potential}} \approx
C_{\mathrm{partitions}} \times
C_{\mathrm{chunkThreadsPerPartition}}.
\]

This is only a **conceptual upper bound**, not guaranteed active threads: pools may be shared, schedulers may throttle, and the DB pool can bottleneck. Stacking two parallel layers sharply increases oversubscription, reader state races, and metadata contention risks.

For example, 8 partitions × 4 chunk threads/partition could activate up to 32 chunk units **if** executor and DB capacity permit. Do not configure it that way just because multiplication produces a big number.

## 18. Transactions, retries, and commitCount when changing gridSize

Each partition owns its own `StepExecution` and `ExecutionContext`, so:

- Chunks are read/written within the worker step's transactions.
- Failure of one partition does not roll back other already-committed partitions.
- Restarts can re-execute only incomplete partitions according to metadata.
- Chunk rollbacks/retries/skips make actual work exceed raw input counts.
- If the writer is not idempotent, replay can cause double effects even with non-overlapping partition maps.

### Metrics must not double-count manager and workers

`DefaultStepExecutionAggregator` can aggregate worker counters such as `readCount`, `writeCount`, `commitCount`, and `rollbackCount` onto the manager `StepExecution` by summation.

```text
importManager             writeCount=8,000,000  (aggregate)
importWorker:range-00000  writeCount=1,000,000
...
importWorker:range-00007  writeCount=1,000,000

SUM of all 9 rows = 16,000,000  ← double-counted.
```

When computing throughput/rates for a `gridSize` experiment:

- Use the **manager aggregate after completion** if its semantics are verified;
- or sum **only worker leaf `StepExecution`s**;
- never sum both.
- If the writer uses `ON CONFLICT DO NOTHING`, `writeCount` does not necessarily equal **newly applied business rows**; measure unique applied events separately.

### Transaction pressure can grow even for identical input

As `P` rises, each partition incurs its own final/partial chunk, reader/`StepExecution` metadata, and connection lifecycle. If partitions become too tiny, transaction/commit/retry/restart overhead grows.

Conversely, partitioning along non-overlapping **business keys** can reduce deadlocks compared to fewer partitions mixing hot keys. Therefore analyze the **type of contention**, not just total rollback counts.

## 19. Checkpointing and graceful stop: Both oversized and tiny partitions have a price

The system must stop before a 06:00 maintenance window. For each partition:

- **Too large:** One worker can run long; with small chunks and proper reader checkpoints it still stops between chunks, though a giant file/range leaves a large backlog for the next window.
- **Too small:** Many tasks/contexts generate heavy initialization and metadata updates; on stop, many queued/remote tasks may still be unstarted.
- **Chunk too large:** Time to reach a safe stop point stays high even with a large `gridSize`.
- **Unbounded external I/O timeouts:** Even a small-item partition can hang for a long time.

**Distinction:** `gridSize` determines work splitting; **stop latency** also depends on chunk duration, timeouts, transaction/DB locks, remote replies, and cancellation policies. Do not expect raising `gridSize` alone to make `JobOperator.stop(...)` instantaneous.

### Scenario to test

```text
window 01:00–06:00
softStopAt 05:54
hardDeadline 06:00

gridSize=8, 16, 32
worker concurrency=8, chunkSize=200

Test:
  1) send stop while all workers have in-flight chunks;
  2) verify StepExecution/JobExecution reaches STOPPED;
  3) verify checkpoints and outputs have zero gaps/duplicates;
  4) restart with the same manifest and partition mapping;
  5) measure stop latency vs gridSize/queue depth.
```

Never alter `gridSize` mid-restart within the same `JobInstance` test when validating stable recovery policies.


## 20. Controlled gridSize benchmarking workflow

The goal of tuning is not finding a value that was "fastest once," but finding a configuration that **repeatedly meets correctness, deadline, and resource budgets**.

### Step 1 — Lock the workload and baseline

Save an immutable manifest/snapshot:

```text
jobName          = importEvents
snapshotId       = events-2026-11-25-v1
inputRecords     = 8,000,000
inputBytes       = 18 GiB
schemaVersion    = v12
invalidRecords   = 0 per fixture
workerStrategy   = local-partitioning
readerOrdering   = event_id ASC within partition
targetSemantics  = idempotent UPSERT/event ledger
```

Benchmarks need verified outputs and fixed source data. If each test writes to the same table with `ON CONFLICT DO NOTHING`, subsequent runs behave differently because they **skip real inserts**. Reset target test state per snapshot or use an isolated target namespace.

### Step 2 — Hold other variables constant

When tuning only `gridSize`:

- Fix `chunkSize`, worker `TaskExecutor`, and queue policy.
- Fix JDBC fetch/batch sizes, schemas/indexes/query plans.
- Fix `JobParameters` carrying the business snapshot, while creating a **valid run namespace per fresh benchmark** in the test environment.
- Fix DB class, connection pools, isolation level, and background online load if present.
- Fix worker pods/CPU/memory, Java/GC, and Spring Batch/JDBC driver versions.
- Ensure no concurrent benchmark interferes with the DB.

**Change only one primary variable per experiment** to avoid misattributing causes. After picking `gridSize`, run a separate tuning round for pool/chunk size while checking interactions across knobs.

### Step 3 — Pick candidate values from real C

With `C=8` worker executions, an initial test set might be:

```text
P candidates (requested gridSize):
    4, 8, 16, 24, 32, 64

Not a universal recommendation.
Measure actualPartitionCount for each candidate.
```

A useful rule of thumb for data skew is testing `P≈C`, `P≈2C`, and `P≈4C`, **without treating 2–4× as a proven optimum**. If a custom `Partitioner` ignores `gridSize`, changing the property while `P` stays constant is **meaningless**.

### Step 4 — Repeat methodically

- Run warm-up passes per protocol to reduce cold-start anomalies.
- Repeat each candidate at least 3–5 times during exploration; increase repetitions and estimate variance before production decisions.
- Alternate/randomize candidate order to avoid time-correlated DB cache or background drift.
- Never mix **fresh runs** with **restarted runs** on the same chart.
- Record `FAILED`/`STOPPED` runs in reliability reports, marking them invalid for "completed workload" baselines unless covered by a dedicated protocol.
- Never quietly discard unexpectedly slow runs without an experimental justification.

### Step 5 — Compare across multiple dimensions

Each candidate should capture:

| Group | Metrics |
| --- | --- |
| Correctness | Eligible IDs, duplicate effects, payload conflicts, reconciliation mismatches |
| Performance | End-to-end elapsed, business goodput, p95/p99 chunk latency |
| Partitioning | Requested `gridSize`, actual partitions, max/median partition duration, skew ratio |
| Concurrency | Active threads, pending executor queue, remote in-flight messages |
| DB | Active/pending connections, lock waits/deadlocks, DB CPU/IO, query latency |
| Batch | read/write/skip/commit/rollback counts, failed partitions, restart attempts |
| Runtime | JVM CPU, GC pauses, heap, network bytes, object/file throughput |
| Control | Stop latency, deadline misses, `JobRepository` write/lock contention |
| Cost | Worker-seconds, DB consumption, events/s/core, or cost/million events |

### Step 6 — Decide using guardrails

Select the configuration that satisfies:

1. **Zero lost, duplicated, or corrupted data**.
2. Stays within DB, memory, file handle, and broker constraints.
3. Meets business deadlines/SLOs across representative runs.
4. Verified stop/restart behavior.
5. Meaningful performance improvement over baseline with acceptable overhead.

If `gridSize=16` and 32 deliver nearly identical throughput while 32 doubles `StepExecution`s, prefer the **simpler option** unless 32 markedly cuts tail latency, skew, or stop latency.

## 21. Results table and proper interpretation

Assume each configuration ran multiple times on the same workload and this table reports **medians across valid runs**:

| Requested gridSize | Actual P | Workers C | Median job elapsed | Business goodput | Max/median partition duration | DB lock wait |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 4 | 4 | 8 | 1,600 s | 5,000 events/s | 1.3× | Low |
| 8 | 8 | 8 | 1,000 s | 8,000 events/s | 1.5× | Moderate |
| 16 | 16 | 8 | 910 s | 8,791 events/s | 1.15× | Moderate |
| 32 | 32 | 8 | 990 s | 8,081 events/s | 1.1× | High |
| 64 | 64 | 8 | 1,180 s | 6,780 events/s | 1.05× | High |

`goodput` numbers are illustrated from 8,000,000 business events / elapsed and rounded. These are **not real benchmarks**. If a writer performs no-ops, newly applied events can differ from `inputRecords`, in which case compute the table from actual business effects.

Observations:

- `P=4`: Only four partitions exist to process; eight executor slots cannot split one partition into two `StepExecution`s.
- `P=8`: Uses all slots, cutting elapsed time noticeably.
- `P=16`: More tasks than slots helps absorb range skew.
- `P=32`: Skew ratio drops, yet overhead/DB contention climbs and total elapsed worsens.
- `P=64`: Overly fine work granularity incurs coordination cost exceeding load-balancing gains.

**Do not conclude "P=16 is always optimal."** If tomorrow's input grows 10×, file distribution shifts, or the DB upgrades, the optimum can move.

### Speedup against the reference configuration

Taking `P=8` as the baseline with `T_8=1000s`:

\[
\mathrm{speedup}_{16\text{ vs }8} =
\frac{1000}{910}\approx1.10.
\]

This is a **roughly 1.10x speedup** (9% time reduction from 1,000 to 910 seconds), not 2x throughput just because partitions doubled. You can compare business goodput similarly while keeping numerator/denominator semantics consistent.

### Read tail latency, not just medians

A `gridSize` with a strong median but terrible p95 job duration due to file skew or DB deadlocks can miss operational windows. With only a few benchmark runs, run-level p95 is noisy; gather more samples or combine max partition duration, p99 chunk latency, and locking metrics.

## 22. Verifying actual partitions and durations via JobRepository

With a JDBC `JobRepository` using default table names, `BATCH_STEP_EXECUTION` stores every worker `StepExecution`, its counts, status, and timestamps.

**Read-only** PostgreSQL query:

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    EXTRACT(EPOCH FROM (END_TIME - START_TIME))
        AS elapsed_seconds
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :job_execution_id
  AND STEP_NAME LIKE 'importWorker:%'
ORDER BY STEP_NAME, STEP_EXECUTION_ID;
```

The `LIKE` clause reflects an **example naming convention**: with `.partitioner("importWorker", ...)`, worker names may look like `importWorker:range-00000`. When applications use other names, filter by actual topology instead of hardcoding `LIKE` across jobs.

Aggregating worker leaves:

```sql
WITH worker AS (
    SELECT
        STEP_EXECUTION_ID,
        STEP_NAME,
        STATUS,
        READ_COUNT,
        WRITE_COUNT,
        COMMIT_COUNT,
        ROLLBACK_COUNT,
        EXTRACT(EPOCH FROM (END_TIME - START_TIME))
            AS elapsed_seconds
    FROM BATCH_STEP_EXECUTION
    WHERE JOB_EXECUTION_ID = :job_execution_id
      AND STEP_NAME LIKE 'importWorker:%'
)
SELECT
    COUNT(*) AS actual_partition_executions,
    COUNT(*) FILTER (WHERE STATUS='COMPLETED')
        AS completed_partition_executions,
    SUM(READ_COUNT) AS read_items,
    SUM(WRITE_COUNT) AS written_items,
    SUM(COMMIT_COUNT) AS total_commit_count,
    SUM(ROLLBACK_COUNT) AS total_rollback_count,
    MAX(elapsed_seconds) AS slowest_partition_seconds,
    percentile_cont(0.5) WITHIN GROUP
        (ORDER BY elapsed_seconds)
        FILTER (WHERE STATUS='COMPLETED')
        AS median_completed_partition_seconds
FROM worker;
```

**Accurate interpretation:**

- `COUNT(*)` counts **`StepExecution` rows**, not necessarily unique partition names if multiple attempts/restarts occurred. Scoped to the current `JOB_EXECUTION_ID`, each worker execution has its own row; summing across restarts requires explicit duplicate/replay handling.
- `START_TIME/END_TIME` for running executions can be NULL; never substitute 0.
- `percentile_cont` over completed partitions excludes unfinished workers from the median; while the job is non-terminal, do not use this as a full-run baseline.
- `manager StepExecution` already aggregates counts and will double-count if summed with workers.
- `COMMIT_COUNT`/`ROLLBACK_COUNT` belong to step transactions, not failed item counts or global DB transactions.
- `WRITE_COUNT` need not equal newly inserted business rows when using an idempotent no-op writer.
- Queries assume the default schema prefix; adjust if using a custom prefix or schema.
- Use bind parameters and read-only privileges; **never `UPDATE` status/`ExecutionContext`/Version** to patch dashboards.

### Live monitoring during execution

You can query `JobExplorer` for `JobExecution`/`StepExecution` snapshots; repository data persists per lifecycle hooks and does not promise strict real-time precision. Do not poll metadata 10 times/second from dozens of dashboard instances while `JobRepository` itself is under bottleneck pressure.

## 23. Micrometer, Executor, and DB metrics in one dashboard

Per [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html), the framework exposes timers prefixed with `spring.batch` such as:

| Metric | Type | Measures |
| --- | --- | --- |
| `spring.batch.job` | Timer | Job duration |
| `spring.batch.job.active` | Long-task timer | Active jobs |
| `spring.batch.step` | Timer | Step duration |
| `spring.batch.step.active` | Long-task timer | Active steps |
| `spring.batch.item.read` | Timer | Item read time |
| `spring.batch.item.process` | Timer | Processing time |
| `spring.batch.chunk.write` | Timer | Chunk write time |

These metrics **do not automatically supply everything** about actual partition count, executor queue depth, skew ratio, newly applied business events, DB deadlocks, or remote redeliveries. Add custom instrumentation and/or pull from `JobRepository`, Actuator, HikariCP, and DB/broker exporters.

### Suggested dashboard layout

```text
Job / cohort
  inputSnapshotId, gridSizeRequested, actualPartitions
  workerMode, configuredThreads, activeThreads
  elapsed, businessGoodput, status, reconciliation

Partition health
  completed / total partitions
  median / max / p95 step duration
  rows / bytes per partition
  failed / retrying / stale workers

Contention / backpressure
  executor active / queued tasks
  Hikari active / idle / pending connections
  DB lock waits / deadlocks
  remote broker in-flight / redelivery / reply latency

Correctness
  distinct business events applied
  duplicate no-op count
  payload conflicts / missing events
  checkpoint/restart status
```

**Metric label cardinality:** Never attach `stepExecutionId`, `partitionName` with hundreds of thousands of values, `fileId`, or `eventId` as default Prometheus labels. Use low-cardinality labels like `jobName`, `workerRole`, and `status`; store per-partition details in structured logs/`JobRepository`/reporting DBs.

### Do not average per-worker p95 values

Given two workers with 50 and 50,000 chunk samples, `avg(p95_workerA,p95_workerB)` is **not cluster-wide p95**. To aggregate percentiles, configure compatible histogram buckets and sum buckets before calling `histogram_quantile`; do not assume Spring Batch's default `Timer` exports histogram buckets without enabling distribution/export settings.

## 24. Regression thresholds when tuning gridSize

Tuning alters the partitioning granularity itself. Therefore maintain **two benchmark types**:

- **Within-config regression:** Same requested/actual `gridSize`, worker pool, and input class; catches code or infrastructure slowdowns.
- **Between-config experiment:** Varying `gridSize` on the same snapshot/conditions; compares throughput/latency/cost and correctness.

Never roll a `gridSize=8` baseline together with `gridSize=64` runs into one cohort and claim a regression or speedup without recording the config variable.

An illustrative policy:

```yaml
tuningPolicy:
  baselineScenario: "events-8M-local-partition"
  workerConcurrency: 8
  chunkSize: 200
  requestedGridSizes: [4, 8, 16, 24, 32, 64]
  minHealthyRunsPerCandidate: 5
  guardrails:
    businessMismatchCount: 0
    duplicateBusinessEffectCount: 0
    rollbackPressureMax: 0.03
    deadlineSeconds: 1200
    databasePoolPendingMax: 4
  releaseDecision:
    requireCorrectness: true
    requireRestartTest: true
    preferLowerMetadataCostWhenGoodputSimilar: true
```

This is an **illustrative policy schema**, not a built-in Spring Batch configuration file. Thresholds like 3%, 1,200s, and 4 pending connections are hypothetical; production values must match SLOs and resources.

### Evaluation order

1. Correctness: zero missing/duplicated items, accurate payloads/sequences.
2. Stability: no `JobRepository` errors, thread starvation, memory pressure, or failed partitions.
3. Deadline: elapsed time and stop/restart behavior meet requirements.
4. Performance: business goodput/latency gains are significant, not noise.
5. Cost: metadata, connection, CPU, and broker overhead remain reasonable.

A single fast run is insufficient evidence to change production config. When sample counts are lacking, the verdict should be **INSUFFICIENT_DATA**, never auto-PASS.

## 25. Unit testing Partitioner: Coverage, no overlap, and determinism

One `gridSize` test matters even before the first benchmark: **proving every partition splits accurately**, especially at min/max boundaries.

```java
package com.example.batch.tuning;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Comparator;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class IdRangePartitionerTest {

    @Test
    void coversSpanWithoutGapsOrOverlap() {
        for (int requested : new int[]{1, 2, 3, 8, 64, 2_000}) {
            var partitioner = new IdRangePartitioner(1L, 1_002L);
            var partitions = partitioner.partition(requested);

            // Contexts must be sorted by range, not map hash order.
            List<ExecutionContext> ranges =
                    partitions.values().stream()
                    .sorted(Comparator.comparingLong(
                        c -> c.getLong("startInclusive")))
                    .toList();

            long cursor = 1L;
            for (ExecutionContext range : ranges) {
                long start = range.getLong("startInclusive");
                long end = range.getLong("endExclusive");

                assertEquals(cursor, start);
                assertTrue(end > start);
                cursor = end;
            }
            assertEquals(1_002L, cursor);
            assertEquals(
                Math.min(requested, 1_001),
                partitions.size());
        }
    }

    @Test
    void sameInputsCreateSameNamesAndRanges() {
        var partitioner = new IdRangePartitioner(100L, 1_100L);
        var first = partitioner.partition(8);
        var second = partitioner.partition(8);

        assertEquals(first.keySet(), second.keySet());
        for (String key : first.keySet()) {
            assertEquals(
                first.get(key).getLong("startInclusive"),
                second.get(key).getLong("startInclusive"));
            assertEquals(
                first.get(key).getLong("endExclusive"),
                second.get(key).getLong("endExclusive"));
        }
    }

    @Test
    void rejectsInvalidGridSize() {
        var partitioner = new IdRangePartitioner(1L, 100L);
        assertThrows(IllegalArgumentException.class,
            () -> partitioner.partition(0));
    }
}
```

**Additional checks in real systems:**

- `gridSize` larger than the number of source IDs.
- Sparse, non-contiguous IDs, negative minimums, or longs near overflow.
- Empty input, single-row input, and data containing `Long.MAX_VALUE` (exclusive upper bounds require special handling).
- File/ID partitions must cover exact **business-eligible input**, not just an arithmetic span.
- For hash partitioning, test negative IDs, seeds/versions, and shard-count growth rules.
- Across renames/restarts, a `JobInstance`'s mapping must remain unchanged.
- No two range SQL queries may ever read the same business event.

### Testing against real data ranges

After `partitioner.partition(16)` returns contexts:

1. Run read-only SQL count/ID list queries for each range against the **same immutable snapshot**.
2. Merge the multiset of IDs across all partitions.
3. Compare against the multiset of eligible source IDs.
4. Assert no event ID appears twice or goes missing.
5. With an idempotent sink, run end-to-end and reconcile business effects.

Never just assert `partitions.size() == 16` and assume correctness. A `Partitioner` can return 16 contexts **all holding the exact same range**.

## 26. Benchmark integration tests: Do not let test setup mask bottlenecks

`spring-batch-test` provides `@SpringBatchTest` and `JobLauncherTestUtils` for integration testing.

Checklist per grid candidate:

```text
Given immutable source snapshot S
And correct target database reset for fresh run
And fixed worker executor C=8, chunkSize=200
And fixed DB connection pool + benchmark host

When launch new controlled benchmark JobInstance with gridSize=P

Then:
  JobExecution is COMPLETED
  source eligible IDs == sink business IDs
  distinct business effects == expected
  no wrong payload/version
  actual worker StepExecution count == partitioner result
  all worker partitions terminal
  total elapsed/goodput/resource telemetry captured
  no metadata double counting
```

**Prerequisites for concurrency tests:**

- Executor actually runs in parallel—avoid accidental `SyncTaskExecutor`.
- DB pool is large enough to permit multiple active connections during throughput tests; otherwise you only measure pool waits.
- Use PostgreSQL schemas/isolation matching production; never assume H2 behaves like PostgreSQL.
- Test seed data is **COMMITTED** before worker threads start; a JUnit test thread's transaction does not automatically propagate to worker threads.
- Jobs have clear identifying parameters; each fresh benchmark in test environments uses a valid run namespace and isolated output.
- If `JobLauncher` is async, poll until terminal status and quality reconciliation before recording elapsed time.
- Enforce per-run timeouts, shut down executors, and clean up file handles.
- Never run stress tests against production sinks with real side effects.

For **remote** tests, run real broker/worker replicas in the test environment; unit tests calling `Partitioner` cannot test network dispatch, prefetch, ACKs/replies, or lease failures.

## 27. Troubleshooting when tuning gridSize has no effect

| Symptom | Possible cause | Check/remediation |
| --- | --- | --- |
| Raised `gridSize` yet actual partitions unchanged | Custom `Partitioner` ignores hint or restart reuses old layout | Inspect `Partitioner` logic, `StepExecution` names, snapshot/version |
| Raised `gridSize` yet max threads unchanged | Executor pool remains capped | Measure active threads and pool size |
| Large thread pool yet low CPU | Waiting on DB/HTTP/file I/O | Inspect Hikari pending, DB waits, network, profiler |
| More partitions makes job slower | Init/metadata/dispatch overhead | Measure partition startup, `JobRepository` load, context count |
| Raising `gridSize` throws `TaskRejectedException` | Bounded queue too small for submissions | Adjust partition count or dispatch model; avoid unbounded queues |
| One worker still does most of the work | Data/file skew, hot keys | Split by rows/bytes/estimated cost; measure critical path |
| DB rollbacks/deadlocks increase | Contention, hot rows, lock ordering | Lower concurrency; fix lock ordering/queries/indexes |
| `JobRepository` pool exhausted | Too many `StepExecution`s/checkpoints | Lower P or group work; tune DB pool/schema |
| Output doubles input | Overlapping ranges or manager/worker double-counting | Reconcile business IDs; verify SQL partition bounds |
| Output missing IDs | Gaps/unstable manifest, reader restart bug | Verify coverage and snapshot-pinned checkpoints |
| Restart after changing `gridSize` reads wrong range | Partition name/context mismatch | Keep old layout; never raw-edit metadata |
| Remote job builds queue backlog | Worker capacity below dispatch rate, slow ACKs | Cap in-flight tasks, balance prefetch, scale workers if DB allows |
| `writeCount` grows while business rows stay flat | Duplicate no-ops, upserts, replays | Measure newly applied business effects |
| Median is good yet deadlines miss | Slow tail partition/worker | Measure max/p95 partition duration and stop latency |
| Exploding count of file partitions | File-per-partition ignores `gridSize` | Group via immutable manifest or durable dynamic queue |
| Raising `gridSize` triggers reader thread-safety errors | Worker step uses shared mutable reader | Use `@StepScope`/per-partition readers in proper scope |
| Memory spikes at high `gridSize` | Queue/context/log/connection overhead | Profile heap/GC and bound tasks |

### 7-step investigation workflow

1. **Confirm the deployed config version**; log requested `gridSize`, `JobExecutionId`, manifest ID, and pool settings.
2. **Count actual worker partitions** via `JobExplorer`/JDBC metadata; never infer from YAML.
3. **Measure max active workers** and queue depth; if `P` changed while `C` did not, do not expect doubled concurrency.
4. **Measure items/bytes/estimated cost per partition** to expose skew.
5. **Inspect DB/broker/`JobRepository` bottlenecks** plus retry/rollback/metadata overhead.
6. **Reconcile correctness and restart behavior** before evaluating optimizations.
7. **Re-run the same snapshot across the candidate matrix**, keeping baselines pinned and deciding via median/tail metrics alongside guardrails.

Never mutate `JobRepository` metadata, never remap ranges mid-restart on an existing `JobInstance`, and never raise `retryLimit` indefinitely to mask contention.

## 28. Guided practice exercises and experiments

**Exercise A — Distinguishing the four variables.** Given `gridSize=24`, a `Partitioner` returning 30 contexts, an executor with max 8 threads, and a worker with `chunk(200)`. Identify `P`, `C`, and `K`, and explain why queued tasks can be high while concurrency stays capped at 8.

**Exercise B — SimplePartitioner.** Run `SimplePartitioner.partition(8)` and inspect the eight `ExecutionContext`s and partition names. Explain why empty contexts **do not split the dataset yet**.

**Exercise C — Custom Partitioner ignoring the hint.** With 100 files/manifest, create one file per partition and test `gridSize` 4/8/16. Does `P` change? Measure `StepExecution`s and executor concurrency.

**Exercise D — Half-open ranges.** Run `IdRangePartitioner(1,1002)` with `gridSize` 1/2/3/8/64/2000. Use an oracle verifying zero overlaps/gaps and full coverage of `[1,1002)`.

**Exercise E — Sparse IDs.** Source IDs are `1,2,3,1000000`. Split the ID range evenly into 8 partitions; identify empty partitions and compare against splitting by actual row quantiles.

**Exercise F — One-row input.** `gridSize=16` yet only one valid ID exists. Verify the `Partitioner` returns one range if width-capped and the worker processes exactly one event.

**Exercise G — Empty input.** Choose a policy for an empty snapshot: no-op `JobInstance`, a no-op Step, or a configuration error. Never let empty partitions mask failed source ingestion.

**Exercise H — ID boundary overflow.** Test `Math.subtractExact`, negative long mins, and `maxExclusive` near `Long.MAX_VALUE`. Never emit overflowed/gapped ranges.

**Exercise I — StepScope late binding.** Two partitions have distinct `startInclusive/endExclusive`. Open two independent `JdbcCursorItemReader`s per `StepExecution`; verify neither queries the whole table.

**Exercise J — Controlling threads.** Hold `gridSize=16` constant, run executor with 2/4/8 threads, and record active threads, queue depth, and duration. Do not confuse changing pool size with changing `P`.

**Exercise K — Isolated chunk size.** Hold `P=16`, `C=8` constant, run chunks 50/200/500; measure p95 chunk duration, `commitCount`, DB lock waits, and stop latency.

**Exercise L — Partition granularity.** Hold `C=8` constant, test P=4/8/16/24/32/64 on the same snapshot; record elapsed time, business goodput, metadata overhead, and reconciliation results.

**Exercise M — File skew.** 16 files where one file equals the combined size of the other 15. Compare one file/partition, grouping by file count, and grouping by weighted bytes.

**Exercise N — Grouped manifest restart.** Freeze 200,000 file IDs into manifest groups. Kill a worker mid-group, restart, and verify file/line checkpoints without altering group mappings.

**Exercise O — DB pool saturation.** 12-thread executor, 16-connection DB pool, each worker holding cursor + writer connections. Measure pending/lock waits; lower concurrency or redesign to improve.

**Exercise P — Queue rejection.** A custom `Partitioner` returns 500 tasks; the executor has 8 threads/128 queue. Observe behavior when submissions exceed capacity and design bounded dispatch/grouping.

**Exercise Q — Remote partitioning.** Manager creates 24 partitions across 3 worker pods × 2 slots. Measure in-flight/queued requests and explain why `gridSize=24` does not spawn 24 workers.

**Exercise R — Remote chunking contrast.** Build a remote chunking pipeline, vary only chunk size/consumer concurrency, and explain why `PartitionStep`'s `gridSize` is not the primary knob.

**Exercise S — Changing gridSize on restart.** First run uses `gridSize=4` and checkpoints `range-00001`; try changing the property to 8 before restarting. Inspect the actual persisted mapping and prove old names must not be reinterpreted as new ranges.

**Exercise T — Data quality regression.** Introduce boundary partition overlap causing duplicate output event IDs. The quality guardrail must FAIL even if elapsed time improves.

**Exercise U — Rollbacks/deadlocks.** Create hot account rows and run P=8/16/32. Measure `rollbackCount`, SQLSTATEs, lock waits, and business goodput. Try partitioning by business key to cut contention.

**Exercise V — Manager double-count.** Read `DefaultStepExecutionAggregator` manager counters and 8 worker counters. Prove `SUM(all rows)` is not the true total.

**Exercise W — SQL metadata dashboard.** Use the query from section 22 to pull actual partitions, max/median duration, and counts. Correlate with executor metrics and record `JobExecution` ID.

**Exercise X — Graceful stop.** With P=8/16/32, invoke `JobOperator.stop(...)` while workers are committing chunks; measure `STOPPING→STOPPED` latency and restart on the exact snapshot.

**Exercise Y — Benchmarks and baselines.** Repeat each P candidate multiple times, alternate order, record source version and result statuses; compute median/variance instead of using the single best run.

**Exercise Z — Capacity decision.** Configuration P=16 runs 8% faster than P=32 with lower metadata cost, whereas P=32 cuts max partition duration on severely skewed inputs. Decide based on explicit SLOs and measured evidence rather than a fixed answer.

### Minimum output of an experiment

Every tuning experiment should record:

- `snapshotId` and `JobInstance/JobExecution ID`;
- requested `gridSize`, actual partitions, actual max concurrency;
- source/target eligible event counts and mismatches;
- job duration, goodput, and partition durations;
- DB/CPU/memory/broker/`JobRepository` saturation;
- fail/stop/restart statuses and exceptions;
- root-cause conclusion and next experiment.

**A faster experiment that writes wrong data is a failure, not a successful optimization.**

## 29. Production checklist before changing gridSize

- [ ] Verified whether custom `Partitioner` actually uses or ignores `gridSize`.
- [ ] Measured **actual P** and **max concurrent C**; did not assume P=C.
- [ ] Distinguished `gridSize`, worker thread pool, chunk size, and throttle/broker concurrency.
- [ ] Input snapshot/manifest is immutable; partition mapping is persisted and versioned.
- [ ] Partition names and `ExecutionContext` remain stable across restarts.
- [ ] SQL ranges use half-open boundaries without gaps/overlaps, with tested coverage.
- [ ] File grouping never assigns the same file/version to two partitions.
- [ ] Readers/writers are properly scoped with no thread-unsafe shared mutable cursors.
- [ ] DB pool/`JobRepository` pool and per-worker connection demand are measured.
- [ ] Executor queue capacity/rejection policy fits actual P.
- [ ] Metadata overhead/`StepExecution` count stays within capacity.
- [ ] Measured file/row/CPU cost skew, especially max partition duration.
- [ ] Business writer is idempotent to survive retries/restarts/redelivery.
- [ ] `gridSize` is not altered unpredictably when restarting an older `JobInstance`.
- [ ] Remote partitions have dispatch/in-flight/ACK limits and a worker ownership strategy.
- [ ] Dashboards do not double-count manager aggregates and worker rows.
- [ ] Fresh-run baselines exist for the same snapshot/DB/worker pool/chunk size.
- [ ] Correctness guardrails are enforced before optimizing throughput.
- [ ] SLOs cover runtime, stop latency, and deadlines.
- [ ] Fail/stop/restart behavior tested under the chosen `gridSize`.
- [ ] Rollback config and property-change audit are in place for safe operations.
- [ ] Never directly edit Batch metadata tables to force repartitioning.

## 30. Official references

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2.6 — PartitionStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html)
- [Spring Batch 5.2.6 — Partitioner Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/support/Partitioner.html)
- [Spring Batch 5.2.x — SimplePartitioner Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x-SNAPSHOT/api/org/springframework/batch/core/partition/support/SimplePartitioner.html)
- [Spring Batch 5.2.6 — TaskExecutorPartitionHandler Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html)
- [Spring Batch 5.2.6 — AbstractPartitionHandler Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/support/AbstractPartitionHandler.html)
- [Spring Batch 5.2.6 — DefaultStepExecutionAggregator Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/support/DefaultStepExecutionAggregator.html)
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html)
- [Spring Batch 5.2 — Spring Batch Integration (Remote Partitioning)](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html)
- [Spring Batch 5.2 — Spring Batch Test](https://docs.spring.io/spring-batch/reference/5.2/testing.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL — SELECT and row locking](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL — Ordered-set aggregate percentile_cont](https://www.postgresql.org/docs/current/functions-aggregate.html)
- [Micrometer — Timers and Histograms](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)

> **Scope and limits:** This guide targets **Spring Batch 5.2.x** and PostgreSQL. Some Java snippets are configuration fragments for integration—you must provide the `Job`, `@Bean rangePartitioner` reading the proper snapshot, worker writer, `DataSource`, transaction manager, schema, and application integration tests. `gridSize` may carry different semantics in custom splitters/partitioners or remote implementations; verify the exact API/config in use. All performance tables and thresholds in this lesson are **illustrative examples**, not measured benchmarks. Spring Batch 6 may alter builders, packages, or runtime behavior; check Javadocs before upgrading.

**Key takeaway:** **Tuning `gridSize` adjusts the work-splitting granularity of `PartitionStep`, not directly "adding more threads."** Actual partition count is determined by `Partitioner`/splitter and restart state; concurrent execution is capped by the executor/remote workers/DB pool. Pick `P` large enough to distribute load and tame stragglers, yet not so large that metadata/dispatch overhead dominates. Above all, enforce **non-overlapping partitions, immutable sources, stable checkpoints, idempotent writers, and workload-matched benchmarks**. Only adjust `gridSize` after measuring actual P/C, business goodput, contention, stop/restart, and correctness—never from a single isolated config number.
