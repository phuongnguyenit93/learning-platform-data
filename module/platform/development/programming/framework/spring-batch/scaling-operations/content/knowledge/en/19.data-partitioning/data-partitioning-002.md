# Hash Bucket Partitioning in Spring Batch

When a Spring Batch job has to process millions to hundreds of millions of records, a sequential Step may not meet the required completion time. If the data consists of independent records, we can split the input into multiple parts to run in parallel. **Hash bucketing** is a partitioning approach based on each record's stable key: the same key is always routed to the same bucket throughout a run.

This lesson belongs to the **Data Partitioning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal is to know how to design buckets, implement local partitioning in Spring Batch, check workload skew, respect resource limits, and preserve data correctness across retries and restarts. These concepts also form the foundation for moving to remote partitioning when a single JVM does not have enough resources.

## 1. What Is a Hash Bucket?

Suppose we have an input record set \(D\), where each record has a key \(k\). With **B** buckets, the partitioning rule is:

\[
\operatorname{bucket}(k)=\operatorname{floorMod}(h(k), B),\qquad B>0
\]

Where:

- **\(k\)**: a stable and deterministic key of the record, such as `order_id`, `transaction_id`, or a normalized business key.
- **\(h(k)\)**: a deterministic hash function, with a clearly defined algorithm and key encoding/normalization rules.
- **\(B\)**: the number of logical buckets for the workload.
- **`floorMod`**: non-negative modulo operation, producing a result in the range from `0` to `B - 1` even when the hash value is negative.

Two records with the same key and the same hashing rule will always belong to the same bucket. Each record belongs to **exactly one** bucket; different keys may fall into the same bucket. Bucket collisions are normal: the goal is load distribution, not generating unique identifiers.

For example, with 32 buckets, the system has groups `bucket-00` through `bucket-31`. Each worker processes records satisfying `bucket_id = i`. If there are only 8 processing threads, the 32 buckets can still be executed in multiple waves: the number of logical buckets and the number of active threads are two distinct parameters.

```mermaid
flowchart TB
    D["Dataset: records with stable key"] --> H["Hash function h(k) and floorMod(..., 32)"]
    H --> B0["Bucket 00"]
    H --> B1["Bucket 01"]
    H --> B2["Bucket 02"]
    H --> BM["..."]
    H --> B31["Bucket 31"]
    B0 --> P["Spring Batch PartitionStep"]
    B1 --> P
    B2 --> P
    BM --> P
    B31 --> P
    P --> W1["Worker Step / thread 1"]
    P --> W2["Worker Step / thread 2"]
    P --> W3["... / up to 8 threads"]
```

**Terminology distinction:** Hash bucketing here refers to **logically partitioning a dataset for processing**. It does not automatically create physical partitions in the database, nor does it mean Spring Batch automatically hashes each item during reading. We must provide how the bucket is determined for the data and the corresponding read predicate.

## 2. When Should You Use Hash Bucket Partitioning?

Hash bucketing is suitable when:

1. The record volume is large and many records can be processed independently.
2. There is a key stable enough to recompute the same bucket when a job fails and restarts.
3. There is a way to **read a single bucket's data directly** without repeating a full read of all data B times.
4. Both source and target systems have sufficient resources for multiple concurrent readers/writers.
5. There is no global ordering requirement across buckets, or ordering can be designed around an appropriate key.

Practical example: a job computing reporting data from an orders table for a fixed `batch_id`. Each `order_id` belongs to one bucket, and orders can be processed independently. Partitions can read, transform, and write results per bucket.

**Do not apply it blindly** if the business logic requires all transactions for the same account to be processed sequentially while you hash by individual transaction. In that case, the same account could scatter across multiple buckets, breaking ordering or balance invariants. You could choose `account_id` as the bucket key, but an oversized account risks creating a hot bucket; weigh business semantics and correctness first.

| Approach | Strengths | What to watch |
| --- | --- | --- |
| **Hash bucket** | Does not require uniform distribution of key values; easy to derive bucket from key; convenient to re-run | Depends on hash quality, hot keys, hash-based querying, and restart stability |
| **Range partition** | Fits ordered keys, favors index/range scans, easy to trace | Ranges can be unbalanced, data often clusters at trailing values |
| **Business partition list** | Easy control by tenant, region, or data source | Tenants/regions can be skewed; group counts and loads change |
| **Single sequential Step** | Simple, minimal resource and state sharing | Bounded by a single processing thread or single reader/writer |

## 3. Choosing the Key, Hash Function, and Bucket Count

### 3.1. The Key Must Be Stable

A good bucket key is **immutable for the lifetime of the workload**, reproducible across restarts, and diverse enough to distribute load.

- Suitable: immutable IDs of orders, transactions, or staging records; consistently normalized composite keys.
- Use caution: status, update timestamps, or fields that may be modified between reads.
- Unsuitable: row numbers after an unstable sort, page offsets that shift when rows are inserted/deleted, or IDs regenerated on each run.

If `customer_id` has millions of rows but a few customers account for most of the data, partitioning by `customer_id` can still suffer **skew** despite a good hash. A hash function distributes *keys*, and does not guarantee each bucket has the same number of *records* or equal processing time.

A `null` key must have an explicit handling rule: reject records missing a key, supply a business-meaningful key, or place them into a pre-designed dedicated group. Do not leave `null` handling implicitly dependent on library defaults.

### 3.2. The Hash Function Must Be Deterministic and Versioned

A Java example using SHA-256 produces a reproducible hash from a UTF-8 `String`. It takes only the first 32 bits as the hash value to illustrate the bucket formula:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class HashBuckets {
    private HashBuckets() {}

    public static int bucketFor(String stableKey, int bucketCount)
            throws NoSuchAlgorithmException {
        if (stableKey == null || stableKey.isBlank()) {
            throw new IllegalArgumentException("Missing stable key");
        }
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount must be > 0");
        }

        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(stableKey.getBytes(StandardCharsets.UTF_8));
        int firstWord = ByteBuffer.wrap(hash).getInt(); // signed 32-bit
        return Math.floorMod(firstWord, bucketCount);
    }
}
```

Given the same `stableKey`, the same normalization rules, the same algorithm, and the same `bucketCount`, the function returns the same bucket. SHA-256 is chosen here for determinism and clarity; a cryptographic hash is **not required** for data partitioning. For very high-throughput workloads, a faster hash can be used, provided you pin the algorithm, seed, data-type handling, and verify distribution.

Avoid common mistakes:

- Using `Object.hashCode()` on custom objects without defining value-based hashing: by default it can rely on object identity, which is unstable across runs.
- Computing buckets in Java with one algorithm while filtering in SQL with a different `HASH()` function: **two hash functions are not guaranteed to be equivalent**.
- Using `hash % B` with negative hashes and assuming the bucket is always non-negative.
- Ambiguous composite key concatenation such as `"12" + "34"` and `"1" + "234"` (both `"1234"`); use length prefixes, structured encoding, or escaping rules.
- Changing casing, whitespace, Unicode normalization, charset, or hash version without tying it to a data version.

### 3.3. Logical Bucket Count vs. Worker Count

Suppose the system has 8 concurrent threads. You might choose 32 buckets (4x the thread count) so each bucket is an independently schedulable and retryable unit of work. This is a **starting point for benchmarking**, not a mandatory rule.

| Scale | Benefit | Cost |
| --- | --- | --- |
| Few buckets, e.g., 4 buckets / 8 threads | Less metadata, fewer initialization steps | At most 4 partitions have work; large buckets make one worker drag out total time |
| Moderate, e.g., 32 buckets / 8 threads | Flexible distribution of work units, reduces impact of a slow bucket | More `StepExecution`s, readers, checkpoints, and queries |
| Very many buckets, e.g., 10,000 / 8 threads | Tiny work units, flexible for some workloads | JobRepository metadata, query setup, and transaction overhead can overwhelm the gains |

Actual throughput depends on CPU, I/O, connection pools, and target systems. Adding buckets does not make the database faster; adding threads when the database is already saturated can slow the job down due to lock and connection contention.

## 4. How to Store and Query Data by Bucket

There are two common approaches.

**Approach A — compute and store `bucket_id` during staging ingestion.** For example, a staging table has `batch_id`, `id`, `payload`, and `bucket_id`. The hashing rule runs once on ingest or is computed under a shared convention. Each partition only queries its own bucket:

```sql
-- Example on PostgreSQL.
CREATE INDEX idx_orders_batch_bucket_id
    ON staging_orders (batch_id, bucket_id, id);

SELECT id, payload
FROM staging_orders
WHERE batch_id = :batchId
  AND bucket_id = :bucketId
ORDER BY id;
```

When the input dataset is large enough, the `(batch_id, bucket_id, id)` index generally selects the exact subset and returns rows ordered by a stable key. Every bucket must read from **the same snapshot/batch of data**. Assigning `bucket_id` should sit inside a controlled ingestion pipeline that records the hash version and `bucketCount`.

**Approach B — compute the bucket inside the query predicate.** For example, a predicate like `WHERE floor_mod(stable_hash(id), :bucketCount) = :bucketId`. You must verify specifically how the database supports these functions, whether an expression index or generated column exists, and whether `EXPLAIN` shows index usage. If every partition performs a full table scan to filter, 32 buckets can trigger **32 table scans**, making partitioning slower than a single sequential Step.

The rest of this lesson uses **Approach A** because the SQL is explicit and read conditions are easy to measure and control.

## 5. Implementing Local Partitioning in Spring Batch

In Spring Batch, the **manager Step** uses a `Partitioner` to create `ExecutionContext`s; each context carries the parameters for a **worker Step** to process its own bucket. Worker Steps can run concurrently across multiple threads in the same JVM using a `TaskExecutor`.

```mermaid
sequenceDiagram
    participant M as Manager Step
    participant P as Partitioner
    participant R as JobRepository
    participant W as Worker Step
    participant DB as Staging DB
    M->>P: partition(gridSize)
    P-->>M: bucket-00..bucket-31 + ExecutionContext
    M->>R: Record StepExecutions
    loop Schedule within worker limit
        M->>W: Execute worker Step with bucketId
        W->>DB: SELECT ... WHERE bucket_id = :bucketId
        DB-->>W: Bucket records
        W->>R: Commit/checkpoint/status
    end
    W-->>M: Per-partition result
    M-->>R: Aggregated status
```

### 5.1. Creating Partitions with Stable Names

The following `Partitioner` creates exactly 32 buckets. The `gridSize` parameter is a hint Spring Batch passes to `partition(...)`; in this example, the bucket count is explicitly fixed and **not derived from the thread count**:

```java
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

import java.util.LinkedHashMap;
import java.util.Map;

public final class FixedHashPartitioner implements Partitioner {
    private final int bucketCount;

    public FixedHashPartitioner(int bucketCount) {
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount must be > 0");
        }
        this.bucketCount = bucketCount;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        for (int i = 0; i < bucketCount; i++) {
            ExecutionContext context = new ExecutionContext();
            context.putInt("bucketId", i);
            context.putInt("bucketCount", bucketCount);
            partitions.put(String.format("bucket-%04d", i), context);
        }
        return partitions;
    }
}
```

Giving partitions deterministic names (`bucket-0000`, `bucket-0001`, ...) allows JobRepository to associate state with each partition upon restart. In a real system, `bucketCount`, the hash version, and the snapshot/dataset ID should be stored with configuration that is **immutable per job instance**. If you change 32 buckets to 64 between runs of the same job instance, many records will switch partitions and old checkpoints can no longer be interpreted accurately.

### 5.2. Worker Reader Fetching the Bucket from StepExecutionContext

A Spring Batch 5+ example using `JdbcCursorItemReaderBuilder`, `@StepScope`, and staging data that already includes `bucket_id`. `@StepScope` gives each partition its own reader instance, receiving `bucketId` when the Step executes:

```java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

public record OrderRow(long id, String payload) {}

@Bean
@StepScope
public JdbcCursorItemReader<OrderRow> bucketReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['bucketId']}") Integer bucketId) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("bucketReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT id, payload
                 FROM staging_orders
                 WHERE batch_id = ? AND bucket_id = ?
                 ORDER BY id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchId);
                ps.setInt(2, bucketId);
            })
            .rowMapper((rs, rowNum) ->
                new OrderRow(rs.getLong("id"), rs.getString("payload")))
            .saveState(true)
            .build();
}
```

The snippet above illustrates **data routing**; `OrderRow` is declared at the appropriate file/class level in a real project. `batchId` is a JobParameter identifying a frozen batch of data. The `id` key in `ORDER BY` must be **unique and stable within the bucket** to recover read order. `saveState(true)` lets the reader maintain state, but **does not replace** the requirement to keep the underlying data and result set intact across restarts. Mutating source data between chunks or between restarts can make positional checkpoints no longer align with the original records.

### 5.3. Connecting the Worker Step and Manager Step

An example Step configuration using Spring Batch 5+ APIs, assuming an `ItemWriter<OrderRow>` bean that writes results idempotently:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Partitioner orderPartitioner() {
    return new FixedHashPartitioner(32);
}

@Bean
public TaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(32);
    executor.setThreadNamePrefix("bucket-");
    executor.initialize();
    return executor;
}

@Bean
public Step bucketWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<OrderRow> bucketReader,
        ItemWriter<OrderRow> writer) {

    return new StepBuilder("bucketWorker", jobRepository)
            .<OrderRow, OrderRow>chunk(500, transactionManager)
            .reader(bucketReader)
            .writer(writer)
            .build();
}

@Bean
public Step bucketManager(
        JobRepository jobRepository,
        Step bucketWorker,
        Partitioner orderPartitioner,
        TaskExecutor partitionExecutor) {

    return new StepBuilder("bucketManager", jobRepository)
            .partitioner("bucketWorker", orderPartitioner)
            .step(bucketWorker)
            .gridSize(8)
            .taskExecutor(partitionExecutor)
            .build();
}
```

Here **32** is the number of data units returned by `FixedHashPartitioner`; **8** is the maximum number of execution threads from the executor (assuming no other limiting factor). `gridSize(8)` is a scheduling hint for the partitioner/handler in this setup; since the partitioner fixes 32 buckets, `gridSize` is not used as the bucket count. Configuring the `Job` bean to run the manager Step and implementing the concrete writer depend on the application.

**Thread safety:** `JdbcCursorItemReader` must not be shared across partitions; `@StepScope` instantiates a reader per StepExecution. Writers/processors must have independent state, be thread-safe, or be scoped appropriately. Do not store counters or a shared `Connection` inside a singleton writer unless properly synchronized.

**Resources:** Having 8 workers does not mean only 8 connections are used: JobRepository, other datasources, writers, the transaction manager, and auxiliary tasks can also hold connections. Check pool sizing, DB query limits, and total application threads before increasing concurrency.

## 6. Ensuring Each Item Is Processed Exactly Once at the Data Level

If `bucket(k)` is a deterministic function, we get two logical partitioning properties:

**Completeness:** Every valid record in the workload falls into a bucket in `[0, B-1]`.

**Disjointness:** For two distinct buckets `i != j`, a single input record cannot simultaneously satisfy `bucket_id = i` and `bucket_id = j`.

However, **disjoint partitioning does not mean callbacks or writes execute only once**. Spring Batch can retry chunks, roll back transactions, or re-run partitions after failures. Especially when sending messages, calling HTTP APIs, or writing to systems outside the same transaction, side effects can happen before the checkpoint commits.

Several protective mechanisms:

1. **Immutable input:** use a staging table whose ingestion is complete, a fixed `batch_id`, or a controlled snapshot/watermark. Do not insert records mid-read if doing so alters the processing scope.
2. **Idempotent write keys:** enforce a unique constraint on `(batch_id, order_id)` and appropriate upsert logic; define exact semantics when a record already exists.
3. **Preserve bucket mapping:** freeze the algorithm, hash version, bucket count, and normalization rules for the entire job instance, including restarts.
4. **Per-partition checkpoints:** each `StepExecution` saves its own reader state via `ExecutionContext`, never sharing cursors or read positions across partitions.
5. **Real failure testing:** deliberately fail mid-run, roll back, and restart; reconcile output keys and business data rather than merely checking `BatchStatus.COMPLETED`.

When implementing remote partitioning, the manager dispatches bucket descriptors to remote workers, while the same rules for determinism, idempotency, and checkpointing still apply; you must also add messaging transport, heartbeat/timeouts, and worker observability.

## 7. Identifying Data Skew and Bottlenecks

A good hash only spreads out **key values**. Workloads can still skew heavily because one bucket has more records, its records are costlier to process, or many items contend on the same API/lock.

Before running, query the item distribution:

```sql
SELECT bucket_id, COUNT(*) AS item_count
FROM staging_orders
WHERE batch_id = :batchId
GROUP BY bucket_id
ORDER BY bucket_id;
```

Compare **the expected number of buckets** against buckets that actually contain data, and measure each partition's duration:

| Metric | Meaning |
| --- | --- |
| `max(bucket_count) / avg(bucket_count)` | Item count skew; values closer to 1 are generally better |
| p50 / p95 / max partition duration | Spots slow partitions and tail-latency dragging out the job |
| Throughput and read/process/write timer per partition | Identifies whether load comes from data volume, compute, or I/O |
| CPU / GC / disk / DB wait / connection wait | Checks which resource caps performance |
| Retries, rollbacks, errors per partition | Detects a bucket with bad data or error-prone operations |
| Total wall-clock time and job items/s | Measures actual benefit; do not sum partition times as wall-clock time |

Illustrative example: 12 million records with 32 buckets and 8 workers. Under a fairly even distribution, each bucket averages around **375,000 records/bucket**. But if one bucket holds **2 million records** due to skewed key distribution, it can keep running long after all other workers finish. In that case, adding workers does not speed up the largest chunk of work; revisit the key, split buckets further under a stable rule, or adjust work distribution to fit the domain.

**Measure and tune systematically:**

- Run a single-worker baseline; record throughput, read/process/write times, commit count, CPU, and DB wait.
- Test 2, 4, and 8 workers on **the same data snapshot** and the same bucket count; compare actual speedup.
- If the writer/database already saturates at 4 workers, do not expect 8 workers to halve runtime.
- If bucket skew is high, inspect key distribution and per-item cost. You can try more logical buckets for a **new job instance**, but never alter the partitioning rule of a job being restarted.
- Ensure JobRepository and the database can handle the concurrent `StepExecution`s, transactions, and connections.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `WHERE MOD(hash(key), B)=i` without index support | Every partition scans the huge table | Store `bucket_id` and index properly, or verify an expression index |
| Changing `B` on restart | Same item moves partitions; checkpoints no longer align | Persist immutable partitioning config per job instance |
| Hashing an unstable key | Items migrate across buckets after updates | Pick an immutable ID and snapshot the input |
| Hashing on `tenant_id` with a few giant tenants | Hot bucket, workers finish unevenly | Inspect load per key; only change keys if business rules permit |
| Sharing a singleton `JdbcCursorItemReader` | Cursor, state, and checkpoint contention | Declare reader `@StepScope` per StepExecution |
| Writer calling an API without idempotency | Duplicate writes after retry/restart | Design idempotency keys and reconcile results |
| 64 workers with only 16 DB pool connections | Most workers block, time out, and overload the DB | Size concurrency to measured capacity |
| Recording unique `StepExecutionId`/bucket ID as metric tags | Metric cardinality explodes | Use stable aggregate metrics; keep detailed IDs in logs/traces |
| Ignoring empty partitions in completion checks | Actual partition count mismatches expectations, lacking coverage proof | Verify generated bucket count, coverage, and item counts per bucket |

## 9. Benchmarking and Reconciliation Checklist

For a production job, capture a baseline record before and after enabling partitioning:

```text
Workload:
  batchId; totalInput; inputSnapshot; stableKey
  hashAlgorithmVersion; keyNormalization; bucketCount
Execution:
  workerConcurrency; chunkSize; DB pool size; retries
  wallTime; readCount; writeCount; filterCount
  commitCount; rollbackCount; skipCount
Per bucket:
  bucketId; plannedItems; processedItems; writtenItems
  duration; readLatency; processLatency; writeLatency
  failureCount; restartResult
Integrity:
  distinctInputKeys; distinctOutputKeys; duplicateOutputKeys
  missingKeys; unexpectedKeys; checksum/controlTotals
Resource:
  CPU; GC; DB CPU/lock time; connection wait; storage I/O
```

Minimum criteria to accept a new configuration:

- Total input items match the frozen dataset; no items are left outside or missed by bucketing.
- Outputs satisfy business invariants; duplicate, missing, and extra keys have been reconciled.
- Performance improves in **wall-clock** time without pushing source/target resources past their limits.
- A failed partition can be restarted with the exact hash/bucket configuration and yield valid data.
- Failing buckets can be pinpointed quickly via logs, `StepExecution`, and dashboards.

## 10. Practice Exercises

**Exercise 1 — Partitioning design.** A table has 8 million transactions, each with `transaction_id` and `account_id`. Each transaction must be processed independently, while account-level aggregates may only be written after all corresponding transactions finish. Choose the bucket key for the transaction-processing phase, then design the aggregation step so it never reads incomplete data.

**Exercise 2 — Skew diagnosis.** With 16 buckets, one bucket takes 30 minutes while the other 15 finish under 4 minutes. Identify the metrics needed to distinguish among: too many items, unusually heavy items, DB locks, or repeated retries.

**Exercise 3 — Restart.** A job with 32 buckets finishes 29 buckets and fails on 3. A new code change proposes 64 buckets. Explain why that change must not be used to restart the same job instance, and how to run a controlled new processing run if you really want to change `bucketCount`.

**Exercise 4 — Query design.** Compare `SELECT ... WHERE hash(id) % 32 = :bucket` with `WHERE batch_id = :batchId AND bucket_id = :bucket`. Use `EXPLAIN`, rows scanned, and observed runtime to justify your choice.

## Conclusion

Hash bucket partitioning is a way to **assign records to deterministic work units** based on a key and a stable hash function. In Spring Batch, the manager Step creates an `ExecutionContext` for each bucket, and the worker Step reads and processes that bucket's data. Solution quality hinges on **restart stability, workload balance, index-backed reading, retry correctness, and source/target system capacity**. Choose bucket and worker counts from empirical benchmarks before scaling out from local partitioning to a distributed model.
