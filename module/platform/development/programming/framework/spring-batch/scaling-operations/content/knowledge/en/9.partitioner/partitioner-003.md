# Unique Partition Keys in Spring Batch

> **Chapter:** Partitioner
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models. This lesson focuses on defining **unique and stable partition keys**, splitting data without overlap, supporting retries/restarts, and monitoring workers at scale.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a partition key in the output of `Partitioner.partition(int gridSize)` is, and how it differs from record keys and `StepExecutionId`.
2. Identify the invariants that must hold: **unique names**, **non-overlapping data ranges**, **complete input coverage**, and **stable mapping across restarts**.
3. Implement an ID-range `Partitioner` in Java/Spring Batch, store boundaries in `ExecutionContext`, and read within those boundaries using a `@StepScope` reader.
4. Recognize bugs caused by randomly generated names, duplicate names, or changing partition counts or source data across runs.
5. Test, monitor, and operate partitioning properly under multiple threads, multiple JVMs, retries, and restarts.

## 1. What Is a Partition Key?

In Spring Batch's **partitioning** model, a **manager step** splits work into smaller units. `Partitioner` is invoked through the method:

~~~java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
~~~

Each entry in the `Map` is **one partition**:

- **Key (`String`):** Logical name/identifier of the partition, for example `range-0000`, `range-0001`, `file-0003`. The manager uses this name to distinguish worker step executions and thereby track units of work during orchestration and restarts.
- **Value (`ExecutionContext`):** Configuration data the worker needs to process the right range, such as `minIdInclusive`, `maxIdExclusive`, input file, shard ID, or tenant ID. Each partition has its own context.
- **`gridSize`:** Hint for the number of partitions the manager wants to create/orchestrate; this is **not** a partition name and does not automatically equal the number of concurrent threads.

~~~mermaid
flowchart TB
    P["Manager step<br/>Partitioner.partition(gridSize)"]
    P --> A["range-0000<br/>ExecutionContext: ID [1, 25001)"]
    P --> B["range-0001<br/>ExecutionContext: ID [25001, 50001)"]
    P --> C["range-0002<br/>ExecutionContext: ID [50001, 75001)"]
    P --> D["range-0003<br/>ExecutionContext: ID [75001, 100001)"]
    A --> W1["Worker StepExecution A"]
    B --> W2["Worker StepExecution B"]
    C --> W3["Worker StepExecution C"]
    D --> W4["Worker StepExecution D"]
~~~

In Spring Batch, a worker partition's `StepExecution` name is typically formed by combining the worker step name and the partition key, such as `orderWorkerStep:range-0000`. Therefore, a partition name must be **distinct within the manager's partition set** and **must not change arbitrarily between recovery runs of the same `JobInstance`**.

**Distinguishing different types of keys:**

| Concept | Example | Scope and Purpose |
| --- | --- | --- |
| Partition key (`Map` key) | `range-0002` | Identifies **a slice of work** created by `Partitioner` |
| Business data key | `order_id = 58213` | Identifies **a record/event**, used for reconciliation or duplicate prevention |
| Data splitting key | Range `id >= 50001 AND id < 75001` | Determines **which partition a record belongs to** |
| `StepExecutionId` | Metadata ID assigned by the repository | Identifies **a specific step execution attempt**, which may differ after restart |
| `JobInstance` and `JobExecution` | Job with a set of identifying parameters and an execution attempt | Distinguishes **the logical problem to run** from **a run/retry attempt** |

A partition name **does not have to be globally unique across the entire system forever**: multiple `JobInstance`s can each have a `range-0000` partition. What matters is that it does not collide within the set orchestrated by **one manager step**, and its meaning stays intact when restarting the same workload.

## 2. Four Invariants of Correct Partitioning

A sound `Partitioner` must simultaneously guarantee the following requirements.

### 2.1. Partition Names Must Be Unique

Because `partition()` returns `Map<String, ExecutionContext>`, two `put()` calls with the same key **do not create two partitions**. The later entry **overwrites** the earlier one silently by default:

~~~java
Map<String, ExecutionContext> partitions = new HashMap<>();
partitions.put("range-0000", firstContext);
partitions.put("range-0000", secondContext);

System.out.println(partitions.size()); // 1, not 2
~~~

If `firstContext` describes IDs 1–100 and `secondContext` describes IDs 101–200, the first partition **vanishes silently** and the first 100 records are skipped. For complex key-generation logic, use `putIfAbsent` to detect collisions:

~~~java
if (partitions.putIfAbsent(partitionName, context) != null) {
    throw new IllegalStateException(
        "Duplicate partition key: " + partitionName);
}
~~~

### 2.2. Data Ranges Must Not Overlap

Two partitions with different names **can still read duplicate items** if their data-filtering predicates overlap. For example:

~~~text
range-0000: id BETWEEN 1 AND 100
range-0001: id BETWEEN 100 AND 200
                             ^ id=100 appears twice
~~~

For numeric ranges, a **half-open** convention `[minInclusive, maxExclusive)` prevents boundary bugs:

~~~sql
SELECT id, order_code
FROM orders
WHERE id >= :minIdInclusive
  AND id < :maxIdExclusive
ORDER BY id;
~~~

Two adjacent intervals `[1, 101)` and `[101, 201)` share no IDs. If the input has multiple tenants with locally scoped IDs, the predicate must also include `tenant_id` or the appropriate sharding key.

### 2.3. Partitions Must Cover the Entire Input Set

Non-overlapping is not enough if **gaps** exist:

~~~text
range-0000: [1, 101)
range-0001: [201, 301)
              ^ missing [101, 201)
~~~

Let `D` be the set of items to process, and `Pᵢ` be the set of items belonging to partition `i`. The goal is:

\[
\bigcup_i P_i = D
\quad\text{and}\quad
P_i \cap P_j = \varnothing\ (i \neq j)
\]

With non-contiguous IDs (for example, some deleted rows), `[min, max)` intervals can still be valid: the range is split **across the key space**, without requiring every partition to have the same number of records. Coverage verification must check against the **actual input dataset**, not merely count the partitions.

### 2.4. Names and Ranges Must Stay Stable Across Restarts

For example, initial run:

| Partition Name | ID Range |
| --- | --- |
| `range-0000` | `[1, 25001)` |
| `range-0001` | `[25001, 50001)` |

If the job fails and you then change the partition count or boundaries while still naming a partition `range-0000` now representing `[1, 40001)`, the old name now stands for **different work**. The manager may try to match worker execution history against an identifier that no longer corresponds to the same slice; checkpoints and re-processing results will become hard to reason about.

**Rule:** For the same job requiring restartability, keep *partition key → data range* stable. If you must re-split the entire dataset, treat it as a **new execution plan** with new `JobParameters`/`JobInstance` or a dedicated recovery strategy, instead of silently changing the mapping.

## 3. Partition Key Naming Patterns

Good identifiers should be **concise, stable, observable, and independent of thread or execution timestamp**.

| Naming Approach | Example | Assessment |
| --- | --- | --- |
| Fixed-width sequence number | `range-0000`, `range-0001` | Good for fixed data ranges; easy to scan in logs and dashboards |
| File ID from an immutable manifest | `file-0012` | Good when mapping to a fixed file in a job manifest |
| Configured shard ID | `shard-ap-03` | Good when the shard is a stable processing unit |
| Current timestamp | `partition-20261126-091530` | Poor if every restart generates a new name |
| Random UUID on each call | `b7d9...` | Poor unless the mapping is persisted durably at planning time |
| Thread name | `pool-2-thread-1` | Wrong purpose: threads are pooled and change at runtime |
| Every partition named `default` | `default` | Wrong: entries in the `Map` overwrite one another |

You do not have to pack all data details into the key. You can use `range-0003` as the name and put exact `minIdInclusive`/`maxIdExclusive` bounds in `ExecutionContext`. If there is sensitive metadata (customer identifiers, internal paths), keep it in the context or a suitable configuration store rather than exposing everything in log-visible partition names.

**Note:** If a partition reads from a file, do not blindly use `file.getName()` alone as the key: two different directories can contain files with the same name. Use a unique **input manifest** ID or a key derived from a canonically normalized file location using deterministic rules.

## 4. Java Example: Partitioner Splitting an ID Range with Unique Keys

Suppose the `orders` source has IDs from 1 to 100,000 and needs to be processed by four worker partitions. We use half-open intervals and predetermined boundaries, without deriving keys from thread numbers or current time.

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrderRangePartitioner implements Partitioner {

    private final long firstIdInclusive;
    private final long lastIdExclusive;
    private final int fixedPartitionCount;

    public OrderRangePartitioner(
            long firstIdInclusive,
            long lastIdExclusive,
            int fixedPartitionCount) {

        if (firstIdInclusive >= lastIdExclusive) {
            throw new IllegalArgumentException("ID range must not be empty");
        }
        if (fixedPartitionCount <= 0) {
            throw new IllegalArgumentException("Partition count must be > 0");
        }

        this.firstIdInclusive = firstIdInclusive;
        this.lastIdExclusive = lastIdExclusive;
        this.fixedPartitionCount = fixedPartitionCount;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        // Example: partition count and data boundaries are fixed per JobInstance.
        // gridSize is a hint from the manager; here fixedPartitionCount is used intentionally
        // to keep the partition key -> range mapping stable across restarts.
        long total = lastIdExclusive - firstIdInclusive;
        long width = (total + fixedPartitionCount - 1L) / fixedPartitionCount;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (int index = 0; index < fixedPartitionCount; index++) {
            long min = firstIdInclusive + index * width;
            if (min >= lastIdExclusive) {
                break; // Avoid creating empty partitions when there are fewer IDs than slices.
            }
            long max = Math.min(lastIdExclusive, min + width);

            String key = String.format(Locale.ROOT, "range-%04d", index);
            ExecutionContext context = new ExecutionContext();
            context.putLong("minIdInclusive", min);
            context.putLong("maxIdExclusive", max);

            if (result.putIfAbsent(key, context) != null) {
                throw new IllegalStateException("Duplicate partition key: " + key);
            }
        }
        return result;
    }
}
~~~

In the example `new OrderRangePartitioner(1L, 100_001L, 4)`, the result is:

| Returned Key | `minIdInclusive` | `maxIdExclusive` | Selected IDs |
| --- | ---: | ---: | --- |
| `range-0000` | 1 | 25.001 | 1–25,000 |
| `range-0001` | 25.001 | 50.001 | 25,001–50,000 |
| `range-0002` | 50.001 | 75.001 | 50,001–75,000 |
| `range-0003` | 75.001 | 100.001 | 75,001–100,000 |

This is a **learning example** with a finite, relatively small range. In production, guard against arithmetic overflow when computing large boundaries, and determine `firstIdInclusive`, `lastIdExclusive`, and `fixedPartitionCount` from a plan/snapshot **persisted durably per `JobInstance`**. If the input is empty, handle it intentionally via a skip/no-op or a plan that spawns no workers, depending on the orchestration model used.

### Wiring the Partitioner into a Manager Step

Conceptual configuration example on Spring Batch 5.x:

~~~java
@Bean
Partitioner orderRangePartitioner() {
    return new OrderRangePartitioner(1L, 100_001L, 4);
}

@Bean
ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(4);
    executor.setThreadNamePrefix("orders-partition-");
    executor.initialize();
    return executor;
}

@Bean
Step orderManagerStep(
        JobRepository jobRepository,
        Step orderWorkerStep,
        Partitioner orderRangePartitioner,
        ThreadPoolTaskExecutor partitionExecutor) {

    return new StepBuilder("orderManagerStep", jobRepository)
            .partitioner(orderWorkerStep.getName(), orderRangePartitioner)
            .step(orderWorkerStep)
            .gridSize(4)
            .taskExecutor(partitionExecutor)
            .build();
}
~~~

Types `Step`, `JobRepository`, `StepBuilder`, and `ThreadPoolTaskExecutor` are imported from Spring Batch/Spring Framework according to the project version. `orderWorkerStep` is a separately configured chunk step with appropriate reader/processor/writer. In the example, `gridSize(4)` only reflects the desired split count; actual concurrent threads still depend on `TaskExecutor` and runtime resources.

### Each Worker's Reader Must Apply the Exact Boundaries

If there are four distinct contexts yet the reader still runs an unfiltered `SELECT * FROM orders`, all four partitions will read **the entire table**. The reader must consume the bounds assigned by the manager:

~~~java
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record OrderRow(long id, String orderCode) {}

@Bean
@StepScope
JdbcPagingItemReader<OrderRow> ordersByPartition(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minIdInclusive']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersByPartition")
            .dataSource(dataSource)
            .selectClause("SELECT id, order_code")
            .fromClause("FROM orders")
            .whereClause("WHERE id >= :minId AND id < :maxId")
            .parameterValues(Map.of("minId", minId, "maxId", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) ->
                    new OrderRow(rs.getLong("id"), rs.getString("order_code")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

Each **worker `StepExecution`** receives its partition's `ExecutionContext` and instantiates its own reader via `@StepScope`. The name `ordersByPartition` used for the reader's checkpoint can still be identical across partitions because every `StepExecution` has its own `ExecutionContext`. When paging, `ORDER BY id` must rely on a **unique and stable sort key** for pagination/restarts to be meaningful; `id` in the example is assumed to be the table's unique key.

The snippet above omits the worker's `ItemProcessor` and `ItemWriter`; they must still safely handle transactions, DB load, and the system's idempotency requirements.

## 5. Unique Partition Key vs. Unique Business Key

Two concepts are frequently conflated:

- **Unique partition key:** No two partitions share the same name in the `Map` produced by the manager.
- **Unique business key:** Each record/event has a business ID to distinguish it and prevent duplicate side effects at the destination.

For example, `range-0001` and `range-0002` are two distinct names, yet if both query `WHERE region = 'HCM'`, they still read the exact same items. Conversely, ranges might be disjoint while the writer receives a source event already written by a previous job; proper partitioning alone does not block duplicate writes at the destination.

| Layer | Control Mechanism | If Missing |
| --- | --- | --- |
| Orchestration | Unique, stable partition keys | Duplicate keys overwrite partitions, or names shift on restart |
| Source splitting | Non-overlapping, full-coverage predicates/files/shards | Same items read multiple times or skipped |
| Checkpoint | Per-worker `ExecutionContext`, stable partition identity | Restart struggles to identify completed slices |
| Data writing | Unique constraints, idempotency keys, or controlled upserts | Retries/replays may produce duplicate records or side effects |
| Observability | Log key + range + `StepExecutionId` + status | Cannot tell which partition is slow, failing, or missing data |

When partitioning by tenant, file, or time, do not check only the partition count. Reconcile **the full expected target record set** against the source by business key, including failure and restart scenarios.

## 6. When Source Data Changes During Execution

A partition can use valid keys and ID ranges yet still produce missing or duplicate results because the source **mutates**.

For example: the manager determines `[1, 100001)` at 01:00; worker A starts reading at 01:01; worker B starts at 01:10. During that window, the source system inserts/modifies records whose IDs fall inside a range or updates statuses so rows move into or out of the query filter. Two workers are observing **two different points in time**.

Suitable strategies depending on the data:

1. **Stable snapshot/cutoff:** Fix `maxIdExclusive`, a watermark, or a `snapshotId` for a `JobInstance`, applying a uniform selection predicate across all partitions.
2. **Immutable manifest:** For file-based input, build the list of files, paths/IDs, and versions/checksums prior to partitioning; on restart, read that exact manifest again.
3. **Consistent queries:** If a strict database snapshot is required, use snapshot/snapshot-isolation/CDC mechanisms appropriately. Fixing `maxId` alone does **not** prevent older rows from being updated mid-run.
4. **Idempotent writer:** Restarts or re-runs can still trigger replays; enforce business keys and clear duplicate-write policies at the target system.

Never assume `ORDER BY id` or unique partition keys alone deliver **exactly-once processing**. They are only one piece of a data-safe architecture.

## 7. Restart, Retry, and PartitionNameProvider

Spring Batch stores manager/worker execution history in `JobRepository`. When a job fails, completed partitions and incomplete partitions must be recognized by **partition identity**, even though a new `StepExecutionId` may be assigned when a worker re-executes.

Principles for restartability:

- Do not generate new UUIDs or timestamps as partition names on subsequent `partition()` calls.
- Do not change `partitionCount`, range assignments, or the file set for a `JobInstance` that has already started running unless a migration/recovery strategy is in place.
- Keep partition names and input ranges fixed to the finalized metadata/plan; reader checkpoints remain valid within that unit of work.
- Each worker has its own context and transactions; one worker failing does not automatically roll back other partitions that already committed.
- The writer must handle replay/idempotency if writes can occur outside a transaction or if a job must re-process already-handled data.

For advanced setups, Spring Batch provides `PartitionNameProvider` to supply the **set of partition names** on certain restart paths without regenerating every `ExecutionContext`. If an implementation acts as both name provider and `Partitioner`, the name list must **match exactly** the keys of the initially created partitions. This is an optimization for identity/restart, not an automatic fix for overlaps or changing datasets.

### A Restart Scenario That Causes Bugs

Suppose the initial run had four partitions `range-0000` through `range-0003`, and `range-0000`/`range-0001` completed. After a failure, an operator changes the configuration to split into two ranges while reusing `range-0000`/`range-0001`. There is a risk that the system treats the new slice as corresponding to old history even though the range changed, causing lost or duplicated data.

**Remediation:** Recover using the **original partitioning plan** and unchanged source IDs; if you decide to re-split from scratch, start a fresh processing run with target-side deduplication rules rather than mixing results from two plans under the same partition identifiers.

## 8. Testing Partition Keys and Partition Correctness

### 8.1. Quick Partitioner Logic Verification

With four hypothetical partitions:

~~~java
OrderRangePartitioner partitioner =
        new OrderRangePartitioner(1L, 100_001L, 4);

Map<String, ExecutionContext> result = partitioner.partition(4);

if (result.size() != 4) {
    throw new AssertionError("Must have exactly four partitions");
}

// Are all four expected keys present?
for (int i = 0; i < 4; i++) {
    String name = String.format(Locale.ROOT, "range-%04d", i);
    if (!result.containsKey(name)) {
        throw new AssertionError("Missing partition: " + name);
    }
}

// Check in expected order: no overlaps and no gaps at boundaries.
long expectedMin = 1L;
for (ExecutionContext ctx : result.values()) {
    long min = ctx.getLong("minIdInclusive");
    long max = ctx.getLong("maxIdExclusive");
    if (min != expectedMin || max <= min) {
        throw new AssertionError("Gap/overlap/invalid range");
    }
    expectedMin = max;
}
if (expectedMin != 100_001L) {
    throw new AssertionError("Input ID domain not fully covered");
}
~~~

This check relies on the insertion order of `LinkedHashMap` in the example implementation; if using a `Map` type that does not preserve order, sort partitions by `minIdInclusive` before verifying. Checking counts/keys **does not replace** testing SQL predicates and real data.

### 8.2. Cases to Test

| Scenario | What Must Be Proven |
| --- | --- |
| Calling partition creation twice with the same plan | Identical keys, identical boundaries, identical source |
| Unexpected change in `gridSize` | A restart does not accidentally alter key → input mapping |
| First/last IDs and boundary intervals | Every item belongs to exactly one partition, no boundary duplicates |
| Sparse source IDs | No existing IDs are lost despite gaps in the range |
| Partition count greater than ID count | Does not create excessive empty partitions or divide-by-zero errors |
| Two files with the same name in different directories | Manifest generates distinct, stable partition keys |
| Worker fails and restarts | Only work needing retry is re-processed under the right identity |
| Two workers write to target concurrently | Writer prevents duplicates and transactions remain consistent |
| Source changes while reading | Snapshot/watermark selection policy is enforced |

A strong reconciliation test compares the **expected input business key set** against the **successfully processed business key set**, while also checking for keys appearing more than once. Merely seeing the sum of worker `writeCount` values equal the source row count is not enough to conclude correctness.

## 9. Observability and Architecture Choices Under High Load

In a multi-threaded step, multiple threads can share a single `StepExecution`; in partitioning, each partition is **a separate worker `StepExecution`**, making checkpoints and per-slice tracking much clearer.

Metrics to record per partition:

- Partition name, worker step name, `JobExecutionId`/`StepExecutionId`, range or file ID, and source plan version.
- Status (`STARTED`, `COMPLETED`, `FAILED`, ...), start/end timestamps, duration.
- `readCount`, `writeCount`, filter/skip/rollback counts, items/sec rate.
- CPU, I/O, database latency, connection pool utilization, and retry count.

For example, if `range-0003` is consistently slower than the other three partitions, the cause may be **skewed data distribution** (the last range holds more rows), different query plans, or write lock contention. Increasing `gridSize` does not always help, since logical partition count, thread count, and database resources each have separate limits.

| Problem | Consideration |
| --- | --- |
| Uniformly distributed IDs with indexed queries | Range partitioning is a straightforward choice |
| Heavily skewed ID distribution | Split by pre-surveyed row counts, shard key, or suitable hash/buckets |
| Many independent files | Each file or file group uses a stable manifest key |
| Data spread across machines/shards | Remote partitioning, with durable partition/source identifiers and checkpoints |
| One partition causes a major bottleneck | Redesign the partition plan **for a new run**, instead of silently altering the plan on restart |

A hash strategy can balance data better than ranges in some cases, yet hash/modulo expressions on a column can prevent the database from using indexes efficiently. Measure query plans, rows per partition, and throughput before deciding.

## 10. Self-Check Scenario

**Context:** A job processes one million orders, split into four partitions. A developer generates names via `UUID.randomUUID()` every time `partition()` is called, then stores the ID range in `ExecutionContext`. When the job fails and restarts, new keys are generated. In another run, they change the partition count from 4 to 8 while keeping names `partition-0` through `partition-7`.

**Questions:**

1. Why does generating a new UUID on every call complicate restarts?
2. If `partition-0` still exists but its range changed, what can happen?
3. If all keys are unique yet two ranges both include `id=250000`, is the partitioning correct?
4. To scale up workers while preserving correctness and recoverability, which factors must be controlled?

**Answer guidance:** The partition name is part of the worker step's identity and must remain stable across restarts. Reusing a name with a different range can cause execution history/checkpoints to stop matching the new unit of work. Unique keys do not prevent overlaps; coverage and disjointness must be enforced at the predicate level. When scaling, pin the partitioning plan per `JobInstance`, isolate readers per `ExecutionContext`, use idempotent writers, and test both data reconciliation and performance metrics.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, worker/manager steps, and work distribution.
- [Spring Batch API — Partitioner](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/Partitioner.html): `partition(int gridSize)` contract and `Map<String, ExecutionContext>` output.
- [Spring Batch API — PartitionNameProvider](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/PartitionNameProvider.html): contract for partition name lists supporting restarts.
- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): using `stepExecutionContext` for per-worker late binding.

> **Remember:** A partition key must be **unique within the partition set and stable with respect to the work plan**, yet correctness also demands **non-overlapping inputs, full coverage, properly scoped checkpoints, and replay-tolerant writers**. This is the foundation for scaling Spring Batch while keeping runs restartable and reconcilable.
