# Partitioning for I/O-Intensive Workloads

## 1. When Does I/O Become the Batch Job Bottleneck?

In the **Partitioning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch for large data volumes while maintaining control over thread safety, retry/restart, and operational resources. A very common scenario is an **I/O-intensive (I/O-bound) workload**: item processing time is spent mostly **waiting** on databases, HTTP services, object storage, disks, or networks rather than running CPU computations.

For example, a job processes 4 million orders:

1. Read orders from the source database.
2. Call an HTTP service to fetch risk information for each order.
3. Write results to the target database.

If CPU per item takes only 10 ms while waiting on HTTP and databases takes 190 ms, processing one item at a time leaves the CPU idle most of the time. **Partitioning** divides the dataset into independent slices so multiple workers can read/process/write **concurrently**, overlapping part of the I/O wait time.

However, adding workers does not yield infinite speedups. All workers may contend on one connection pool, API rate limit, database lock, or IOPS ceiling. Sound design means **splitting work recoverably, bounding concurrency by real resources, and measuring throughput before scaling out**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish I/O-bound from CPU-bound workloads and identify the true bottleneck.
- Explain why partitioning can increase throughput when workers frequently wait on I/O.
- Design a `Partitioner` with non-overlapping data ranges, stable partition names, and dedicated `ExecutionContext`s.
- Configure local partitioning in Spring Batch 5.x with `@StepScope` readers and a bounded executor.
- Understand how to move processing to remote partitioning when one JVM or host lacks sufficient resources.
- Measure I/O wait times, connection pools, queues, API rate limits, retries, and the slowest partition's runtime.
- Handle restarts, checkpoints, mutating source data, and safe replay writes.

> **Core idea:** Partitioning does not make any individual query or HTTP call faster. It **allows multiple data slices to be processed simultaneously** to utilize I/O wait time, provided downstream services can handle the load and partitions have clean boundaries and restartability.

## 2. Characteristics of I/O-Intensive Workloads

A worker performs multiple operations sequentially:

```text
Worker A:
  [CPU] [  wait DB  ] [CPU] [       wait HTTP       ] [ write DB ]
```

The `wait DB/HTTP` portion can be far larger than the `CPU` portion. With independent partitions, the executor can run other workers while one worker is waiting:

```mermaid
gantt
    title Illustrating Overlapping I/O Wait Times
    dateFormat X
    axisFormat %s
    section Partition 0
    CPU, read, and API call   :a1, 0, 2
    I/O wait                  :a2, 2, 7
    Write results             :a3, 7, 9
    section Partition 1
    CPU, read, and API call   :b1, 0, 3
    I/O wait                  :b2, 3, 7
    Write results             :b3, 7, 9
    section Partition 2
    CPU, read, and API call   :c1, 0, 1
    I/O wait                  :c2, 1, 6
    Write results             :c3, 6, 8
```

The diagram only illustrates activities that can **overlap**; it is neither a benchmark nor the exact execution order of Spring Batch. With blocking JDBC/HTTP programming, a thread remains occupied while waiting; running more workers creates more in-flight waiting requests simultaneously. Thus **useful concurrency** must be balanced against downstream connection and request limits.

| Observed Symptom | Likely Cause | What to Check Next |
| --- | --- | --- |
| Low CPU yet long job runtime | Workers frequently waiting on I/O | HTTP latency, DB query time, connection waits, storage |
| Many threads `WAITING` or blocked on sockets | Blocking I/O or queues | Thread dumps, client metrics, timeouts |
| Adding workers raises items/s initially | Successfully overlapping wait times | Monitor API QPS, DB connections, CPU |
| Adding workers only increases timeouts and 429s | API has a rate limit or is overloaded | QPS, token bucket, retry-after, circuit breaker |
| Adding workers slows down the database | Pool, locks, IOPS, or write log saturated | Pending connections, lock waits, slow queries |
| One partition runs many times longer | Skewed data or slow shard/endpoint | Per-partition duration and item counts |

**Do not classify a workload solely from host CPU utilization.** Low CPU can stem from lock contention, connection starvation, or single-threaded sequential processing rather than network latency. Measure `read`, `process`, `write`, and `commit` phases before deciding.

## 3. At What Level Does Partitioning Increase Concurrency?

In Spring Batch, `Partitioner` creates a map of **partition name → `ExecutionContext`**. The manager uses a splitter and `PartitionHandler` to create/coordinate worker `StepExecution`s. Each worker typically has its own reader, context, and checkpoint, handling a specific slice of data.

```mermaid
flowchart LR
    M["Manager PartitionStep<br/>gridSize = 8"] --> P["Partitioner"]
    P --> C0["partition0<br/>ID 1..125000"]
    P --> C1["partition1<br/>ID 125001..250000"]
    P --> CN["... 6 other partitions"]
    C0 --> H["PartitionHandler"]
    C1 --> H
    CN --> H
    H --> W1["Worker A:<br/>read → HTTP → write"]
    H --> W2["Worker B:<br/>read → HTTP → write"]
    H --> W3["Worker C:<br/>read → HTTP → write"]
    W1 --> DB[("DB / API / Storage")]
    W2 --> DB
    W3 --> DB
```

In this example, `gridSize=8` and the partitioner **decides to create eight contexts**; the diagram showing three representative workers does not mean only three partitions exist. How many workers run simultaneously is governed by the executor or remote workers. Each worker still executes multiple chunks within its partition.

### Parameters Not to Confuse

| Parameter | Controls | Does Not Guarantee |
| --- | --- | --- |
| `gridSize` | Hint passed to `Partitioner.partition(gridSize)` | Exactly `gridSize` partitions or threads |
| Actual `partitionCount` | Number of entries returned in the partitioner's map | Number of concurrently executing workers |
| `poolSize` / remote consumers | Concurrent execution capacity | That the database/API can sustain the load |
| `chunkSize` | Max items batched per normal chunk/transaction cycle | Partition count or HTTP call count |
| `connectionPoolSize` | Concurrent connections managed by the pool | Linear throughput scaling with connections |
| Rate limit | Requests accepted by an external system per unit time | Every request succeeds or constant latency |

Partitioning fits when **independent datasets** can be identified and each worker can safely process its own slice. It is a poor fit if all workers must update the same summary record in a way that creates hot locks or write to the same single stream.

## 4. Designing Partition Keys for I/O-Heavy Workloads

A safe partition needs:

1. **No overlap:** No business item belongs to two partitions within the same run.
2. **Full coverage:** No item in the target snapshot/period is skipped.
3. **Reproducibility:** Partition names and ranges remain stable on restart of the same `JobInstance`.
4. **Reasonable load balance:** Avoid one giant partition making the manager wait.
5. **Checkpointability:** Readers/writers preserve per-partition progress.
6. **No unnecessary resource contention:** Separate files, shards, keys, or cap writes to match target capacity.

### Partitioning Strategies

| Method | Example | Advantages | Watch Out For |
| --- | --- | --- | --- |
| ID ranges | `id BETWEEN fromId AND toId` | Easy indexing and context passing | Uneven ID distribution, mutating source |
| Time ranges | One partition per day/month | Fits transactional data well | Daily load skew, timezones, late arrivals |
| Tenant/shard | Per tenant or shard | Aligns with independent resources | Large tenants cause stragglers |
| File list | One file per object in storage | Object-level independent I/O | Huge counts of tiny files add overhead |
| Hash/modulo | `MOD(id, N) = partitionIndex` | Relatively uniform key distribution | Consider index/query plans and fixed `N` on restart |

**Do not use thread names or task arrival sequence numbers as partition keys.** Task scheduling order can vary; partition keys must reflect **the data slice**, not which worker picked up the task.

### Non-Overlapping ID-Range Example

For IDs 1 through 1,000,000 and eight partitions:

| Partition | `fromId` | `toId` |
| --- | ---: | ---: |
| `partition0` | 1 | 125,000 |
| `partition1` | 125,001 | 250,000 |
| `partition2` | 250,001 | 375,000 |
| `partition3` | 375,001 | 500,000 |
| `partition4` | 500,001 | 625,000 |
| `partition5` | 625,001 | 750,000 |
| `partition6` | 750,001 | 875,000 |
| `partition7` | 875,001 | 1,000,000 |

Each reader uses `WHERE id BETWEEN ? AND ? ORDER BY id`. This approach is simple, yet **does not automatically create a consistent snapshot**: if rows are inserted/updated/deleted mid-run, the actual set read can diverge from expectations. For financial systems, freeze the run period via a watermark, snapshot, source status, or an immutable list of business IDs.

## 5. Spring Batch 5.x Code: Local Partitioning for DB + HTTP + DB

The example below illustrates a job reading orders, calling a read-only HTTP service for risk scores, and writing to a target table. This is an I/O-bound pipeline with two I/O types: **JDBC** and **HTTP**.

**Assumptions before running:**

- Project uses Java 17+, Spring Batch 5.x, and Spring Framework 6.1+ if using `RestClient`.
- `JobRepository`, `PlatformTransactionManager`, and `DataSource` are configured.
- Database has tables `order_source(id, amount)` and `order_score(order_id, amount, risk_score)` with `order_score.order_id` as a unique key.
- A `RestClient` bean connects to the risk service; the HTTP client has finite connect/read timeouts and appropriate concurrency/QPS limits.
- The ID range 1–1,000,000 is **stable sample data**, not an automatic metadata scan.

### 5.1. Partitioner and Dedicated Reader per StepExecution

```java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderIoComponents {

    record OrderRow(long id, BigDecimal amount) {}
    record RiskResponse(int score) {}
    record ScoredOrder(long id, BigDecimal amount, int score) {}

    @Bean
    Partitioner orderRangePartitioner() {
        return gridSize -> {
            long minId = 1L;
            long maxId = 1_000_000L;
            if (gridSize <= 0) {
                throw new IllegalArgumentException("gridSize must be > 0");
            }

            long total = maxId - minId + 1;
            int partitions = (int) Math.min(total, (long) gridSize);
            long span = (total + partitions - 1) / partitions;

            Map<String, ExecutionContext> result = new LinkedHashMap<>();
            int index = 0;
            for (long from = minId; from <= maxId; from += span) {
                long to = Math.min(maxId, from + span - 1);
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", from);
                context.putLong("toId", to);
                result.put("partition" + index++, context);
            }
            return result;
        };
    }

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> orderRangeReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {

        return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("orderRangeReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, amount
                FROM order_source
                WHERE id BETWEEN ? AND ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) -> new OrderRow(
                rs.getLong("id"),
                rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
    }
}
```

**Why is `@StepScope` important?** Each worker partition has its own `StepExecution` and context, so each `JdbcCursorItemReader` receives the appropriate ID range. Readers hold cursors/state; sharing a non-thread-safe singleton reader across partitions easily causes race conditions. `@StepScope` isolates instances **per StepExecution**, not per arbitrary thread.

### 5.2. Processor with HTTP I/O and JDBC Writer

```java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.web.client.RestClient;

// OrderRow, ScoredOrder, and RiskResponse
// are the records in OrderIoComponents from the previous section.

@Bean
ItemProcessor<OrderRow, ScoredOrder> riskProcessor(RestClient riskClient) {
    return order -> {
        // Read-only endpoint, e.g., GET /risk/{orderId}.
        RiskResponse risk = riskClient.get()
            .uri("/risk/{id}", order.id())
            .retrieve()
            .body(RiskResponse.class);

        if (risk == null) {
            throw new IllegalStateException(
                "Risk service returned empty body for " + order.id());
        }
        return new ScoredOrder(order.id(), order.amount(), risk.score());
    };
}

@Bean
JdbcBatchItemWriter<ScoredOrder> orderScoreWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<ScoredOrder>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO order_score (order_id, amount, risk_score)
            VALUES (:id, :amount, :riskScore)
            """)
        .itemSqlParameterSourceProvider(item ->
            new MapSqlParameterSource()
                .addValue("id", item.id())
                .addValue("amount", item.amount())
                .addValue("riskScore", item.score()))
        .build();
}
```

These beans illustrate only the core logic; to compile the example into a single Java file, place the methods and records inside the same `@Configuration` or import DTOs from a shared package. `riskClient` must be configured in the application with base URL, authentication, HTTP connection pool, timeouts, and metrics.

`JdbcBatchItemWriter` can be shared across workers once fully configured and immutable at runtime; it uses connections/transactions appropriate to the runtime. **Still, the database can bottleneck** on pools, locks, indexes, or write-ahead logs, even when the Java writer is thread-safe.

### 5.3. Worker Step, Executor, and Manager Step

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step orderIoWorker(
        JobRepository repository,
        PlatformTransactionManager tx,
        JdbcCursorItemReader<OrderRow> orderRangeReader,
        ItemProcessor<OrderRow, ScoredOrder> riskProcessor,
        JdbcBatchItemWriter<ScoredOrder> orderScoreWriter) {

    return new StepBuilder("orderIoWorker", repository)
        .<OrderRow, ScoredOrder>chunk(100, tx)
        .reader(orderRangeReader)
        .processor(riskProcessor)
        .writer(orderScoreWriter)
        .build();
}

@Bean
TaskExecutor ioPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(6);
    executor.setMaxPoolSize(6);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("order-io-");
    executor.initialize();
    return executor;
}

@Bean
Step orderIoManager(
        JobRepository repository,
        @Qualifier("orderIoWorker") Step worker,
        Partitioner orderRangePartitioner,
        @Qualifier("ioPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("orderIoManager", repository)
        .partitioner("orderIoWorker", orderRangePartitioner)
        .step(worker)
        .gridSize(12)
        .taskExecutor(executor)
        .build();
}

@Bean
Job orderIoJob(
        JobRepository repository,
        @Qualifier("orderIoManager") Step manager) {
    return new JobBuilder("orderIoJob", repository)
        .start(manager)
        .build();
}
```

With `gridSize(12)`, the partitioner in the example returns 12 ranges and the executor allows at most **six worker tasks** active at once; the remaining partitions wait to be dispatched. `queueCapacity(16)` is the number of queued tasks, **not 16 extra running threads**. Each worker runs multiple 100-item chunks under the supplied transaction manager.

**Practical processing note:** Calling HTTP inside `ItemProcessor` occurs within the chunk-processing lifecycle and can prolong transactions or hold read/write resources longer. Never leave HTTP timeouts unbounded. If data must be enriched via a slow API, consider a separate staging/enrichment step or asynchronous I/O architecture with backpressure instead of merely adding more workers.

## 6. Estimating Concurrency: How Much Do More Threads Help?

### 6.1. Overlapping Wait Time

Suppose each worker performs **one in-flight HTTP call at a time**, with average latency `L` seconds/request. With `C` workers calling the API, the ideal latency-bound throughput ceiling is:

\[
R_{\text{latency}} \lesssim \frac{C}{L}\quad\text{requests/sec}.
\]

For example:

- Average HTTP latency `L = 0.25` seconds.
- `C = 8` concurrent workers.
- Ideal limit from HTTP wait alone is `8 / 0.25 = 32` requests/sec.

However, if the API only allows **20 requests/sec**, sustainable throughput cannot exceed that cap regardless of whether you have 8 or 80 workers. If the target DB only writes 15 items/sec steadily, the ceiling drops even lower.

Approximate model:

\[
R_{\text{job}} \lesssim
\min(R_{\text{source}},\, C/L,\, R_{\text{API limit}},
R_{\text{destination}},\, R_{\text{other}}).
\]

This is a **steady-state intuitive estimate**, excluding overhead, retries, multiple sequential I/O calls per item, and tail-latency distributions. In real measurements, track successfully completed items/sec and P95/P99 latency rather than averages alone.

### 6.2. Little's Law and Backlog

In a stable system, Little's Law states:

\[
N \approx \lambda W,
\]

where `N` is the average number of requests in the system, `\lambda` is completion throughput in requests/sec, and `W` is the average residence time of a request in the system.

For example, to sustain 40 requests/sec at 300 ms average latency, average in-flight requests are roughly `40 × 0.3 = 12`. Yet you should not blindly set 12/20/50 workers without checking **API quotas, HTTP connection pools, memory, and DB pools**. If the target saturates, rising latency inflates the backlog further; high worker counts can **amplify an incident** instead of improving speed.

### 6.3. Why Increasing gridSize Is Not Enough

| Illustrative Configuration | Partitions | Max Parallel Workers | Practical Effect |
| --- | ---: | ---: | --- |
| `gridSize=2, poolSize=8` | 2 | 2 | Six threads have no partitions to process |
| `gridSize=8, poolSize=8` | 8 | 8 | Uses all eight workers if I/O has capacity |
| `gridSize=16, poolSize=8` | 16 | 8 | May reduce skew; workers process partitions back-to-back |
| `gridSize=128, poolSize=8` | 128 | 8 | Increases metadata/startup overhead, not necessarily faster |
| `gridSize=16, poolSize=2` | 16 | 2 | Most partitions wait; 16 workers never run together |

`gridSize` is only a hint passed to `Partitioner`; actual partition count comes from the returned map. This table assumes the partitioner honors the hint. Setting partition count slightly higher than worker count can improve load balance, but measure carefully because creating excessive `StepExecution`s, connections, and readers also consumes resources.

## 7. Controlling Connection Pools, Rate Limits, and Timeouts

### 7.1. Database Connection Pool

A worker reading with `JdbcCursorItemReader` may hold a connection/cursor for the duration of the step. Simultaneously, the worker writes data transactionally and Spring Batch updates metadata in `JobRepository`. Depending on datasource, transaction, and cursor configuration, **one worker can exert pressure on more than one connection or across multiple pools**.

Do not apply a rigid "poolSize equals worker count" formula everywhere. Measure active and pending connections, then reserve capacity for:

- Reader cursors or queries.
- Transactions and batch writes.
- `JobRepository` metadata transactions.
- Other jobs/steps sharing the same datasource.
- Admin and failover headroom.

If workers scale from 4 to 16 while the pool only has 8 connections, threads may spend most of their time waiting on the pool. Long-lived transactions also increase lock waits.

### 7.2. HTTP Rate Limits Are System-Wide Limits

A per-JVM rate limiter set to `20 requests/sec` does not enforce a **global limit** of 20 requests/sec across 5 worker JVMs: uncoordinated, the cluster can burst to 100 requests/sec. In remote partitioning, use a centralized limiter or allocate per-node quotas, and still handle `429 Too Many Requests` and `Retry-After` responses per the API contract.

**Never retry infinitely:** synchronized retries can trigger a *retry storm*. Use backoff with jitter, cap retry counts and total time, and separate transient errors from unrecoverable business errors.

### 7.3. Timeouts and Failure Isolation

Every HTTP/JDBC client must have finite timeouts aligned with SLAs. Common scenarios:

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| HTTP endpoint stops responding | Worker holds threads and transactions too long | Connect/read timeouts, bounded concurrency |
| API returns `429` | Quota exhausted; immediate retry worsens overload | Rate limiting, `Retry-After`, jitter |
| API returns 4xx due to bad data | Endless pointless retries | Classify non-retryable, skip/fail records per policy |
| DB deadlock | Chunk rolls back and replays | Short transactions, consistent update ordering, bounded retries |
| Remote worker loses connectivity | Manager unsure how far worker committed | Reconcile repository and target, idempotency |
| Slow object storage | Tail latency drags out entire partition | Watch P95/P99, reduce concurrency or re-split data regions |

Inside a worker chunk step, selective retries can be configured:

```java
// Example only of a retry policy for transient HTTP connection errors.
// Verify the actual exceptions thrown by the HTTP client in use.
.faultTolerant()
.retry(org.springframework.web.client.ResourceAccessException.class)
.retryLimit(3)
```

This snippet attaches to `StepBuilder.chunk(...)`—**it is not a standalone bean**. Never unconditionally retry all `Exception`s; classify `4xx`, validation errors, invalid data, authentication errors, and side-effecting calls before applying retries. Each retry adds API calls and lengthens transactions.

## 8. Thread Safety: Separating Partitions Does Not Eliminate All Contention

Partitioning is usually easier to reason about than multiple threads calling one stateful reader/writer because **each partition has its own `StepExecution`**. With `@StepScope`, readers get isolated state. Still, shared layers remain:

1. **Write target:** multiple writers updating the same table, index, or summary row can lock against one another.
2. **Singleton processors:** never share mutable collections, mutable sequences, or non-thread-safe caches.
3. **HTTP clients/pools:** must be thread-safe with bounded pools and timeouts.
4. **Filesystem:** two partitions must never open the same output file without concurrent write support.
5. **Metadata store:** many `StepExecution`s increase writes and connections against `JobRepository`.
6. **Combining multi-threaded steps inside a partition:** `@StepScope` still produces only one target instance **per StepExecution**, which does not make readers/writers safe if multiple chunk threads run inside the same partition.

**Design rule:** split data/targets first, choose bean scopes second, verify transactions last. If every worker must update a single counter row, partitioning can funnel all contention straight into the database even with race-free Java code.

## 9. Restart, Checkpoints, and Idempotency Under Heavy I/O

### 9.1. Per-Partition State

A partition typically has:

- Name `paymentWorker:partition0` (for example), identifying the work slice.
- `ExecutionContext` holding `fromId`/`toId` and reader checkpoints.
- `StepExecution` with `BatchStatus`, `ExitStatus`, read/write/skip/commit/rollback counts, and error info.

`JobRepository` persists this information. When restarting **the same `JobInstance`**, Spring Batch can skip `COMPLETED` partitions and rerun incomplete slices per restart policy. However, partition names and bounds must remain stable.

### 9.2. Special Concern: Mutating Source Data

`JdbcCursorItemReader` can save its read position for restarts, yet positional checkpoints only remain meaningful when **ordering and the source dataset stay stable**. If new orders arrive, rows are deleted, or sort columns mutate mid-run, resuming from "item #523" can skip or duplicate records.

Solutions based on business needs:

- Lock a watermark at job start, e.g., process only orders eligible before a cutoff timestamp.
- Use a staging table holding an immutable list of business IDs for the run.
- Use database snapshot/read consistency as required.
- Keep `gridSize`, partition keys, predicates, and read ordering compatible on restart.
- Reconcile output by business key rather than relying solely on read/write counts.

### 9.3. I/O with Out-of-Transaction Side Effects

In the earlier example, the HTTP call is a read-only `GET`; repeating it on retry is usually acceptable if the API allows it. If workers execute **payment POSTs, send notifications, or issue invoices**, a chunk rollback **does not roll back external side effects**. On replay, the operation can execute twice.

Safer options include:

- Stable idempotency keys tied to the business operation.
- Transactional outbox for publishing events from the database.
- Target-side deduplication by business key.
- Staging plus a separate publish step guarded by job-wide status checks.
- Compensation and reconciliation when distributed transactions are absent.

**`saveState(true)` does not mean exactly-once business effects.** Checkpoints recover technical progress; business-level once-only semantics depend on end-to-end design.

### 9.4. Single-Partition Failure Scenario

For example, 12 partitions where 11 are `COMPLETED` and one is `FAILED` due to an HTTP timeout:

1. Completed partitions may already have committed real data.
2. Manager aggregates status and the job may fail.
3. After fixing the endpoint and restarting the same `JobInstance`, the failed partition is typically eligible to rerun from its checkpoint; the 11 completed partitions are skipped by default.
4. If the worker already wrote several chunks before failing, the writer/target must handle continuation or replay safely.
5. Verify business key totals and source records before letting downstream steps publish results.

If you alter `gridSize` between failure and restart so the same partition name shifts to a different ID range, old checkpoints may no longer fit. **Do not alter the data-splitting algorithm of an in-flight JobInstance** without an explicit state-migration strategy.

## 10. Local vs. Remote Partitioning for I/O-Bound Workloads?

| Criterion | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Where workers run | Same JVM as manager | Separate JVMs/hosts via messaging |
| Typical bottlenecks | Shared threads/heap/JDBC pool, CPU, and I/O of one machine | Network/broker, system-wide API quotas, shared DB |
| Deployment complexity | Lower | Higher: broker, worker deployments, metadata |
| Scaling | Bounded by one machine and shared datasource capacity | Can add nodes, yet still cannot exceed target quotas |
| Retry/restart | `JobRepository` and per-partition checkpoints | Adds delivery, redelivery, timeouts, disconnected workers |
| When suitable | High I/O latency while a single JVM still has headroom | Need environment/geo/resource isolation or exceed one host's limits |

Remote partitioning assigns a **partition/`StepExecution`** to each worker; every worker reads its own source slice. This differs fundamentally from **remote chunking**, where the manager reads and ships chunks to workers. When the source reader can run in parallel across ID ranges and a single centralized reader would be the bottleneck, remote partitioning usually fits better than remote chunking.

**Do not choose remote simply because multiple machines are available.** If every worker shares one API capped at 100 requests/sec, adding 10 machines will not turn that quota into 1,000 requests/sec. Before adding nodes, measure target capacity and broker/repository operational overhead.

## 11. Measuring Throughput and Finding the Best Configuration

### 11.1. Reading Per-Worker Metadata

Each `StepExecution` persists status, read/write counts, and timestamps. You can query:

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
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY START_TIME, STEP_EXECUTION_ID;
```

In the results, worker names typically look like `orderIoWorker:partition0`, `orderIoWorker:partition1`…; the manager step has its own `StepExecution`. The manager may hold aggregated counts from workers, so **do not add manager counts to all worker counts** if you want to avoid double-counting.

### 11.2. Essential Metric Set

| Metric | Measured At | Question |
| --- | --- | --- |
| Items/s, chunks/s, job duration | Batch manager | Did performance genuinely improve? |
| Per-partition duration and read/write counts | `JobRepository`, APM | Which partition is the straggler? |
| JDBC query/commit latency | DB and workers | Are reads or writes slow? |
| Active/idle/pending connections | Connection pool | Are workers waiting for connections? |
| HTTP request rate, P50/P95/P99 latency, timeouts, 429s | HTTP client/API gateway | Are quotas exceeded or tail latencies spiking? |
| Active threads, queue size, heap, GC | Executor/JVM | Is adding workers overloading the app? |
| DB lock waits, IOPS, WAL/redo | Database/storage | Has the target hit physical limits? |
| Retry, skip, and rollback counts | Worker StepExecution | Is there a retry storm or bad data? |
| Business-key duplicates/missing, checksums | Target table/reconciliation | Is data accurate after restarts? |

### 11.3. Controlled Experiments

Test configurations against the exact same data snapshot and timeout/retry policy:

| Experiment | `gridSize` | Worker Pool | Purpose |
| --- | ---: | ---: | --- |
| A | 2 | 2 | Near-sequential baseline |
| B | 4 | 4 | Test initial gains from overlapping I/O |
| C | 8 | 4 | Test whether more partitions than workers reduces skew |
| D | 12 | 6 | Test moderate concurrency increase |
| E | 24 | 12 | Test threshold where database/API begins overloading |

Record **successful** items/s, HTTP 429s/timeouts, connection wait times, P95 latency, retry counts, the slowest `StepExecution`, and valid target records. If throughput stops rising from D to E while timeouts/lock waits spike, **lower concurrency** or optimize the target service instead of raising `gridSize` further.

### 11.4. Stragglers and Manager Completion Time

Even if 11 of 12 partitions finish quickly, the manager must usually wait for the final partition's result. When parallel partitions have sufficient resources, completion time can be dominated by:

\[
T_{\text{job}} \gtrsim \max(T_1,T_2,\ldots,T_P) + T_{\text{overhead}}.
\]

If workers are fewer than partitions, they run in waves so total time can be even larger. To reduce stragglers:

- Partition by **actual item count/cost** instead of ID-range width alone.
- Consider moderately more partitions than workers.
- Split "very heavy" shards/tenants into smaller slices if business logic permits.
- Ensure partition-mapping stability is preserved on restart.

## 12. Common Mistakes

| Claim / Practice | Problem | Remedy |
| --- | --- | --- |
| "CPU is low, so crank up tons of partitions." | May be waiting on pools/locks/quotas | Measure specific wait sources first |
| "`gridSize(16)` means 16 workers are running." | `gridSize` is a hint to the partitioner | Inspect actual pools/consumers |
| "`@StepScope` makes every bean thread-safe." | Only isolates targets per `StepExecution` | Check shared state/resources |
| "With 20 threads we need exactly 20 connections." | Readers, writers, and metadata use resources differently | Measure active/pending connections, add headroom |
| "Infinite HTTP retries guarantee the job succeeds." | Triggers retry storms and prolongs transactions | Bounded retries + backoff + rate limiting |
| "Wrapping API calls in a chunk transaction rolls back HTTP too." | JDBC transactions do not roll back external side effects | Idempotency/outbox/compensation |
| "Adding partitions makes a fixed-quota API faster forever." | Target still has a throughput cap | Operate within QPS budget |
| "Reader has saveState so changing source data still restarts fine." | Read positions may no longer align | Snapshots/watermarks/stable IDs |
| "Each partition succeeded so reconciliation isn't needed." | Counts do not prove complete business data | Check business keys/checksums |
| "Adding remote workers solves all I/O-bound limits." | May merely shift bottlenecks to broker or DB | Compare end-to-end latency and cost |

## 13. Hands-On Exercise: Processing Transactions Requiring API Lookups

**Scenario:** A job must process 2 million transactions, reading from PostgreSQL, calling a risk-classification API, and writing scores to a target table. The API service enforces a **system-wide limit of 60 requests/sec**; typical latency is 200–500 ms, with occasional `429`s. The job must be restartable and must never write duplicate results for the same business key.

Tasks:

1. Create a `Partitioner` splitting transactions by locked ID range or date range, assigning stable partition names and `fromId`/`toId` contexts.
2. Use `@StepScope` for the reader. Enforce `order_id` or `transaction_id` as a unique key in the target table; define an idempotent write policy.
3. Start with `gridSize=8`, a 4-worker executor, and chunk size 100. Measure items/s, P95 HTTP latency, and DB wait times.
4. Scale the executor to 6 and then 10 workers while keeping a shared 60 QPS rate limit. Observe whether latency/`429`s climb and whether throughput plateaus.
5. Simulate an HTTP timeout on the third partition mid-chunk, allowing bounded retries; verify `StepExecution` and target data have zero duplicate writes after restart.
6. Try raising `gridSize` to 16 while keeping six workers, checking whether finer splitting reduces stragglers or merely adds overhead.
7. Skew one partition with heavier records; propose a change to the data-splitting algorithm that **does not break restartability of in-flight JobInstances**.
8. Compare local partitioning with remote partitioning if adding more hosts becomes necessary. Assess whether the API quota and target database actually allow higher throughput.

**Self-check questions:**

1. Through what mechanism does partitioning improve I/O-bound workloads, and why does it not make a single HTTP call faster?
2. Must `gridSize`, partition count, and pool size always be equal?
3. Why is `@StepScope` appropriate for `JdbcCursorItemReader` in local partitioning?
4. If the API has a 60 QPS global limit, what risks arise when scaling from 6 to 24 workers?
5. Why can a successful HTTP `POST` still be called again after a chunk rollback?
6. Why is a reader checkpoint insufficient if source data mutates between two runs?
7. When should you move from local to remote partitioning, and how does remote chunking differ in where the reader lives?
8. Which metrics distinguish bottlenecks at the reader, HTTP layer, connection pool, and database writer?

## 14. References

- [Spring Batch Reference — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html).
- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).

**Takeaway:** For I/O-intensive workloads, partitioning increases the ability to **overlap I/O wait times** via workers with independent `StepExecution`s and contexts. Success depends on stable data splitting, thread-safe readers/writers, and realistic connection pool, API quota, timeout, and concurrency limits. Measure throughput alongside retries, latency, and target data; design checkpoints and idempotency upfront so scaling remains restartable and operationally reliable.
