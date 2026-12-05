# Avoiding Singleton Mutable State When Scaling Spring Batch

## 1. Problems That Surface When a Job Has Multiple Workers

A Spring Batch job running sequentially on a single thread often hides design flaws. For example, a singleton `ItemProcessor` with fields `currentCustomerId` and `processedCount` can appear to work "correctly" when processing one item at a time. Yet as soon as you enable a multi-threaded step, run parallel steps, or split into multiple partitions, **the exact same object can be used concurrently by multiple executions or threads**.

At that point, fields can be overwritten mid-flight, causing:

- Assigning data from one tenant/partition to an item from another tenant/partition.
- Under-counting or over-counting due to non-atomic `count++` operations.
- Corrupting cursors, buffers, or reader/writer state.
- Resuming at the wrong position after retry/restart, even when the job finishes with status `COMPLETED`.
- Flaky bugs: works with one worker, breaks as worker count increases.

This is the **"Avoiding Singleton Mutable State"** lesson, part of the **Step scope** chapter in the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and selecting architectures grounded in real resources.

After this lesson, you will be able to:

1. Distinguish **singleton**, **stateless**, **immutable**, and **thread-safe** — four concepts that are not synonymous.
2. Recognize dangerous mutable state in readers, processors, writers, listeners, and shared clients.
3. Choose between **stateless singletons**, **`@StepScope`**, and synchronization mechanisms when genuinely required.
4. Explain the limitations of `@StepScope` inside a **multi-threaded step** processing multiple chunks concurrently.
5. Design partitions with isolated state and reliable checkpointing/restarts.
6. Measure correctness and performance before and after increasing concurrency.

Examples use **Java 17+, Spring Batch 5.x, and Spring Boot 3.x**. Not every client or reader is thread-safe; always check the contract of each class and test under your application's actual concurrency model.

## 2. How Are Singleton Beans Shared?

Spring manages beans as **singletons per `ApplicationContext`** unless another scope is specified. When two `StepExecution` instances reference the same singleton bean, both can invoke methods on **the same object**. If that object holds state that changes per item or per partition, that state easily gets interleaved.

~~~mermaid
flowchart TB
    C[Spring ApplicationContext] --> P[Singleton OrderProcessor]
    S[Batch Job] --> M[Manager]
    M --> A[StepExecution partition-0]
    M --> B[StepExecution partition-1]
    A -->|Thread A: process| P
    B -->|Thread B: process| P
    P --> F[Mutable field: currentTenant / count]
    F --> X[Race condition / cross-partition contamination]
~~~

If you move a bean holding **per-partition** state to `@StepScope`, each `StepExecution` gets its own **separate target instance**:

~~~mermaid
flowchart TB
    SP[Step-scoped proxy] --> A[StepExecution partition-0]
    SP --> B[StepExecution partition-1]
    A --> PA[Reader target A: cursor/checkpoint A]
    B --> PB[Reader target B: cursor/checkpoint B]
    PA --> DA[ExecutionContext A]
    PB --> DB[ExecutionContext B]
~~~

The second diagram illustrates isolation **across `StepExecution` instances**. If **one `StepExecution` uses multiple threads**, all threads of that execution can still hit the same scoped target bean. Therefore, `@StepScope` **does not automatically guarantee** safety for a cursor-based reader running inside a multi-threaded step.

### Four Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Singleton** | One bean instance per Spring container (typically the default scope) | `@Component` or `@Bean` without an explicit scope |
| **Mutable** | Object whose fields or internal data change over its lifetime | `counter++`, `HashMap.put`, `ArrayList.add`, cursor position |
| **Stateless** | Method output does not depend on mutable state across invocations | Processor transforming an `Order` into a new DTO purely from input arguments |
| **Thread-safe** | Behaves correctly under concurrent access from multiple threads per its contract | A client documented as thread-safe, or an object properly synchronized |

**Singleton does not mean dangerous.** A **stateless** singleton `ItemProcessor`, an immutable service, or a thread-safe connection pool is usually completely appropriate. What you must avoid is **storing per-item, per-step, or per-partition mutable state inside a singleton without proper isolation or synchronization**.

## 3. Anti-Pattern: Processor Holding State From the Previous Item

Look at the following code. It holds two mutable fields shared across all `process` invocations:

~~~java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.stereotype.Component;

record Order(long id, String tenantId, long amount) {}
record Receipt(long orderId, String tenantId, long amount) {}

@Component // Singleton by default
public class UnsafeOrderProcessor implements ItemProcessor<Order, Receipt> {
    private String currentTenant;
    private long processedCount;

    @Override
    public Receipt process(Order item) {
        currentTenant = item.tenantId();
        processedCount++; // Non-atomic
        return new Receipt(item.id(), currentTenant, item.amount());
    }

    public long processedCount() {
        return processedCount;
    }
}
~~~

With thread A processing orders for tenant `ALPHA` and thread B processing orders for tenant `BETA`:

~~~text
Thread A                          Thread B
-------------------------------   -------------------------------
currentTenant = "ALPHA"
                                  currentTenant = "BETA"
return Receipt(..., currentTenant)
=> May wrongly record "BETA" for A's item
~~~

Even though `Receipt` is an immutable record, **values fetched from a shared mutable field can still be wrong**. `processedCount++` can also lose increments because the read-modify-write sequence is unsynchronized.

This bug may rarely show up in sequential unit tests and surface frequently under high CPU load, different thread scheduling, or scaled workers. Never rely on `volatile` to fix `count++`: `volatile` addresses visibility, **it does not make an increment operation atomic**.

### Other Places Prone to Mutable Singletons

| Component | Suspect Mutable State | Consequence of Improper Sharing |
|---|---|---|
| `ItemReader` | Cursor, current index, iterator, buffer, open file handle | Duplicate/missing items, mismatched checkpoints |
| `ItemProcessor` | `currentItem`, `currentTenant`, mutable `HashMap` cache | Corrupted data, cross-partition context leakage |
| `ItemWriter` | Buffering `List`, `StringBuilder`, transaction/session stored in fields | Missing/duplicate writes or writing to the wrong destination |
| `StepExecutionListener` | `currentStepExecution` field, job-wide totals | Mixing information across executions |
| `Tasklet` | `lastProcessedId` field, loop state | Broken restarts or race conditions |
| Custom service | `SimpleDateFormat`, misused RNG, mutable credentials/context | Formatting errors, race bugs, or data leaks |
| Custom `ExecutionContext` cache | Static `Map` keying execution ID to state | Memory leaks, lost state on JVM restart, cross-process errors |

Never judge thread safety solely by `@Component`, `@Service`, or the word "service". Inspect **actual fields** and how the object is invoked concurrently.

## 4. The Safest Design: Stateless Singletons, Data Flowing Through Parameters

The fix for the anti-pattern is removing unnecessary fields and deriving outputs strictly from the input item:

~~~java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.stereotype.Component;

@Component
public final class StatelessOrderProcessor
        implements ItemProcessor<Order, Receipt> {

    @Override
    public Receipt process(Order order) {
        // Never assign currentTenant or currentItem to instance fields.
        return new Receipt(
                order.id(),
                order.tenantId(),
                order.amount()
        );
    }
}
~~~

`Order` and `Receipt` here are the records from the previous example, containing final fields. Such a processor can be shared safely **provided the dependencies it calls are also safe and the method creates no conflicting side effects**.

**Rule:** per-item data belongs in **local variables, method parameters, or immutable DTOs**. Partition-specific state belongs in `ExecutionContext`/properly scoped beans. Static configuration belongs in immutable fields, for instance:

~~~java
public final class VatProcessor implements ItemProcessor<Order, Receipt> {
    private final long vatRateBasisPoints;

    public VatProcessor(long vatRateBasisPoints) {
        this.vatRateBasisPoints = vatRateBasisPoints;
    }

    @Override
    public Receipt process(Order order) {
        long fee = Math.multiplyExact(
                order.amount(), vatRateBasisPoints) / 10_000L;
        return new Receipt(
                order.id(),
                order.tenantId(),
                Math.addExact(order.amount(), fee)
        );
    }
}
~~~

`vatRateBasisPoints` is **immutable configuration**, not mutable per-item state. The code uses integers to avoid floating-point ambiguity in this fee calculation example; real applications require proper rounding rules and monetary types.

### Then How Do You Count Processed Items?

You do not need a manual singleton `processedCount` just to track throughput. Spring Batch already maintains metrics on `StepExecution`:

- `readCount`: number of items read per step semantics.
- `writeCount`: number of items written per step semantics.
- `filterCount`, `readSkipCount`, `processSkipCount`, `writeSkipCount`: assist in analyzing filtering/skips.
- `commitCount`, `rollbackCount`: indicate transaction costs and retries.

With partitioning, counts belong to **each `StepExecution`**; use an observability/aggregation system for job-wide reporting. If custom metrics are needed, use Micrometer counters/timers with controlled cardinality and clear semantics across retries/rollbacks.

## 5. When Beans Need State: Use `@StepScope` With Proper Boundaries

A reader normally has to hold a cursor, read position, and I/O resources. This is completely appropriate **when that state belongs to a single `StepExecution`**. In partitioning, Spring Batch provides `@StepScope` to instantiate a dedicated target reader per partition.

### 5.1. Partitioner Recording Data Slices in `ExecutionContext`

Assume the `orders` table uses a stable `id` key. The manager builds closed, non-overlapping ID ranges:

~~~text
partition0 -> minId=1,   maxId=250
partition1 -> minId=251, maxId=500
partition2 -> minId=501, maxId=750
partition3 -> minId=751, maxId=1000
~~~

Each line corresponds to a separate `StepExecutionContext`. Range values must be locked for the same job instance and stay stable across restarts.

Simple `Partitioner` example:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrderRangePartitioner implements Partitioner {
    private final long firstId;
    private final long lastId;

    public OrderRangePartitioner(long firstId, long lastId) {
        if (firstId > lastId) {
            throw new IllegalArgumentException("Empty ID range");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }
        long total = Math.addExact(
                Math.subtractExact(lastId, firstId), 1L);
        int partitions = (int) Math.min((long) gridSize, total);
        long base = total / partitions;
        long remainder = total % partitions;
        long start = firstId;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < partitions; i++) {
            long width = base + (i < remainder ? 1L : 0L);
            long end = Math.addExact(start, width - 1);
            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", start);
            context.putLong("maxId", end);
            result.put("partition" + i, context);
            if (i + 1 < partitions) {
                start = Math.addExact(end, 1L);
            }
        }
        return result;
    }
}
~~~

`OrderRangePartitioner` in this example **holds no mutable state while `partition(...)` executes**: `firstId` and `lastId` are final, and `start` and `result` are local variables. This is a far safer design than a singleton holding a mutable `currentRange` field written on every partition invocation.

### 5.2. Reader per `StepExecution`, Without Cursor Sharing

Spring Batch 5.x reader example retrieving ranges via SpEL:

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkerReaderConfiguration {

    @Bean
    @StepScope
    public JdbcCursorItemReader<Order> ordersReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        if (minId == null || maxId == null || minId > maxId) {
            throw new IllegalArgumentException(
                    "Missing or invalid partition range");
        }

        return new JdbcCursorItemReaderBuilder<Order>()
                .name("ordersRangeReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, tenant_id, amount
                    FROM orders
                    WHERE id >= ? AND id <= ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxId);
                })
                .rowMapper((rs, rowNum) -> new Order(
                        rs.getLong("id"),
                        rs.getString("tenant_id"),
                        rs.getLong("amount")
                ))
                .saveState(true)
                .build();
    }
}
~~~

Assumes the source table has columns `id BIGINT`, `tenant_id`, and `amount BIGINT`. `Order` is the immutable record from the earlier processor example.

Key points to note:

1. `@StepScope` defers target reader creation until a `StepExecution` is active. When wiring the step, Spring injects a **proxy**.
2. Each partition late-binds `minId`/`maxId` from its **own `stepExecutionContext`**.
3. The cursor and `ItemStream` state of each target reader are isolated per `StepExecution`.
4. The `@Bean` method returns **the concrete type `JdbcCursorItemReader`**, exposing the `open/update/close` lifecycle through the proxy.
5. `.name("ordersRangeReader")` sets a stable name for checkpoint keys. Multiple partitions sharing the same reader name remain safe because their contexts are separate.
6. `ORDER BY id` enforces deterministic read ordering. Never arbitrarily alter a partition's cutoff/range on restart.

**Never use `@StepScope` as an excuse to ignore JDBC pool limits.** If one pod runs 16 partitions concurrently, many cursors and transaction connections can stay open simultaneously. Budget per-pod and cluster-wide limits based on real usage.

### 5.3. Stateless Writers and Idempotent Operations

A writer can normally be a singleton **if the library guarantees safe concurrent usage and configuration stays fixed after initialization**. `JdbcBatchItemWriter` does not need to store `currentItem` or a mutable `List` inside an application bean.

PostgreSQL output example:

~~~sql
CREATE TABLE order_receipts (
    order_id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    total_amount BIGINT NOT NULL
);
~~~

~~~java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
public JdbcBatchItemWriter<Receipt> receiptWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<Receipt>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO order_receipts
                    (order_id, tenant_id, total_amount)
                VALUES (:orderId, :tenantId, :totalAmount)
                ON CONFLICT (order_id)
                DO UPDATE SET
                    tenant_id = EXCLUDED.tenant_id,
                    total_amount = EXCLUDED.total_amount
                """)
            .itemSqlParameterSourceProvider(receipt ->
                    new MapSqlParameterSource()
                            .addValue("orderId", receipt.orderId())
                            .addValue("tenantId", receipt.tenantId())
                            .addValue("totalAmount", receipt.amount()))
            .build();
}
~~~

In this example, `Receipt` is the immutable record from Section 3. Upserting on `order_id` yields consistent repeatable results for identical inputs; consider **last-write-wins**, versioning, and event ordering if business logic allows multi-version updates.

If the writer also sends messages or calls APIs outside the database transaction, idempotent SQL **does not make** those side effects automatically idempotent; you need stable message IDs, outboxes, or deduplication.

## 6. Step Configuration Does Not Force Processors to Be Stateful

While the reader holds per-step state, the processor can remain a stateless singleton and the writer a shared bean honoring its concurrency contract:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step ordersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<Order> ordersReader,
        StatelessOrderProcessor processor,
        JdbcBatchItemWriter<Receipt> receiptWriter) {

    return new StepBuilder("ordersWorkerStep", jobRepository)
            .<Order, Receipt>chunk(250, transactionManager)
            .reader(ordersReader)
            .processor(processor)
            .writer(receiptWriter)
            .build();
}
~~~

Inside a `@Configuration` class providing these dependencies, `ordersReader` is a scoped proxy injected into the step; the real target reader is instantiated per `StepExecution`. `StatelessOrderProcessor` holds no state across calls, so it does not need `@StepScope` merely because the step runs concurrently.

If you need a processor with immutable configuration per partition, you can declare `@StepScope` and late-bind:

~~~java
@Bean
@StepScope
public ItemProcessor<Order, Receipt> tenantProcessor(
        @Value("#{stepExecutionContext['tenantId']}") String tenantId) {

    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("Missing tenantId");
    }
    return order -> {
        if (!tenantId.equals(order.tenantId())) {
            throw new IllegalArgumentException("Unexpected tenant");
        }
        return new Receipt(
                order.id(), tenantId, order.amount());
    };
}
~~~

The lambda captures immutable `tenantId` with a step-scoped target bean. It is far safer than a singleton repeatedly calling `setTenantId(...)` before processing a partition. The example assumes each partition already carries `tenantId` in context; when using range partitions lacking that key, supply it from the partitioner or use the stateless processor shown earlier.

## 7. `@StepScope` Is Not Enough for Multi-Threaded Steps

This is the single most common point of confusion.

| Model | Number of `StepExecution`s | Who can access a `@StepScope` bean? |
|---|---|---|
| **Sequential step** | One | One sequential thread during normal execution |
| **Multi-threaded step** | Usually **one** | Multiple threads/chunks of **the same** `StepExecution` can invoke **one target** concurrently |
| **Local partitioning** | Many, one per partition | Each execution gets **its own target**; thread safety still requires checking dependencies |
| **Remote partitioning** | Many, across separate processes | Separate target per execution on workers; shared metadata and data still need consistency |
| **Parallel flows/steps** | Each step/flow has its own execution | Singleton beans can still be called concurrently by different executions if shared |

Suppose `FlatFileItemReader` is annotated with `@StepScope` in a multi-threaded step configured with a `TaskExecutor`. There is only one `StepExecution`, so there is only one target reader—not one reader per thread. Threads can contend over the cursor and corrupt checkpoints.

Approaches worth considering:

1. **Prefer partitioning**, giving each partition its own `StepExecution`/reader whenever data can be split independently.
2. For a non-thread-safe reader that must be shared, consider a decorator like `SynchronizedItemStreamReader` or synchronize per library contracts **only after understanding the trade-offs**.
3. Design a queue-based reader or source natively supporting contention while handing distinct items to each worker.
4. If checkpointing and ordering are complex, lower concurrency or use sequential steps rather than trading away correctness.

**Warning about `SynchronizedItemStreamReader`:** locking `read()` protects reading itself, yet does not automatically ensure safety across the entire `read/process/write` cycle, ordering, and restarts. When chunks complete out of read order, the restartability of a sequential reader can be compromised. Never treat a synchronized wrapper as "enabling thread safety and exactly-once".

### Why Can't `@JobScope` Replace `@StepScope`?

`@JobScope` creates beans per `JobExecution`, meaning a single target can be accessed by multiple steps or partitions within a job. For per-item or per-partition mutable state, that scope is **too broad**. Furthermore, job context is not automatically propagated onto manually spawned threads in multi-threaded/partitioned environments. For stateful partition readers, `@StepScope` is generally the right choice.

`@StepScope` and `@JobScope` are lifecycle management tools, **not distributed locks or transaction managers**.

## 8. Why Quick Fixes Are Usually Insufficient

### `volatile` Addresses Only Part of Visibility

~~~java
private volatile long processedCount;

void increment() {
    processedCount++; // Still non-atomic!
}
~~~

`processedCount++` comprises multiple logical operations; two threads can still read the same value and overwrite each other. `AtomicLong.incrementAndGet()` provides atomic counting **within a single JVM**, yet does not make the whole processor thread-safe or address chunk rollback/retry semantics. An in-memory counter also vanishes when the process dies and cannot replace `JobRepository` checkpoints.

### `synchronized` Trades Away Throughput

Marking the entire `process` method `synchronized` can prevent races within a JVM, but:

- Every thread waits on one lock, eliminating scaling gains.
- It does not synchronize with worker services in other JVMs.
- It does not make DB commits/rollbacks and external side effects atomic.
- It does not guarantee checkpoints and processing order recover properly.

Use synchronization **only when** a resource genuinely requires exclusive access, overhead has been measured, and state cannot be isolated.

### `ThreadLocal` Does Not Represent `StepExecution`

A `ThreadLocal` binds state to a **thread**, not a step or partition. In an executor pool, threads are reused across multiple executions; forgetting `remove()` leaks state to subsequent tasks. Nor is one execution always pinned to the same thread across every processing model. `ThreadLocal` does not survive JVM restarts or follow remote workers.

Therefore, never use `ThreadLocal` to hold checkpoints, business context, or partition tenants in place of `ExecutionContext` and proper bean scopes.

### `ConcurrentHashMap` Is Not a Silver Bullet

`ConcurrentHashMap` makes individual map operations concurrency-safe; it does not turn a "read–check–write" sequence into a transaction, nor protect mutable objects stored inside the map. Stuffing all partition state into a static map keyed by `stepExecutionId` also invites memory leaks, forgotten cleanup, and lost state on worker restarts.

If you must cache shared data, clarify whether the cache is immutable or mutable, define eviction, key isolation, concurrency semantics, and restart rebuild behavior; prefer caching infrastructure built for that purpose.

## 9. `ExecutionContext` Is for Checkpoints, Not a Shared Concurrent Map

`StepExecutionContext` belongs to **one `StepExecution`** and is persisted by Spring Batch via `JobRepository` along its lifecycle. For an `ItemStream`, the framework invokes:

~~~text
open(executionContext)
    -> restore reader position

read/process/write per chunk

update(executionContext)
    -> save current position before the corresponding commit

JobRepository persists metadata/checkpoint

close()
    -> release resources
~~~

Distinguish two groups of keys:

| Key | Example | Who manages it? |
|---|---|---|
| **Partition metadata** | `minId`, `maxId`, `tenantId`, `fileKey` | Partitioner/manager or orchestration code |
| **Checkpoint position** | `ordersRangeReader.read.count` and other internal keys | `ItemStream`/framework |

Never manually update a reader's internal checkpoint keys. Never use `ExecutionContext` as a status board concurrently `put` to by multiple threads: `ExecutionContext` is designed for execution metadata, **not as an arbitrary concurrent map**.

With many partitions, each context should stay small and serializable—such as ID ranges, file names, cutoffs, or manifest keys. Never stuff millions of record IDs, `DataSource` instances, open connections, Spring beans, or large mutable graphs into the context. Also never store secrets or credentials in metadata without adequate protection.

### Restarts Do Not Resurrect State Inside Singletons

If a singleton reader/processor keeps `lastProcessedId` in RAM without persisting it via `ItemStream`, a killed worker loses that position. A new process cannot infer committed items from a mutable field in a dead process.

For safe restarts:

- Use **the same identifying `JobParameters`** for the failed job instance.
- Keep `stepName`/partition names, cutoffs, and input scopes stable.
- Ensure the reader is an `ItemStream` properly registered in the lifecycle with appropriate `saveState`.
- Use deterministically ordered queries, file snapshots, or immutable manifests.
- Ensure writers are idempotent; for out-of-DB side effects, use outboxes, deduplication, or idempotency keys.
- Reconcile `readCount`, `writeCount`, commits, and business data after recovery.

## 10. When Scaling Horizontally, What Does Singleton Mean?

A Spring singleton is a singleton **within a single application context**, not a single global object across the entire cluster.

~~~mermaid
flowchart LR
    M[Manager] --> Q[(Request queue)]
    Q --> A[Worker pod A]
    Q --> B[Worker pod B]
    A --> S1[Singleton bean A]
    B --> S2[Singleton bean B]
    A --> DB[(Shared database)]
    B --> DB
    M --> JR[(JobRepository)]
    A --> JR
    B --> JR
~~~

Two pods can share the same `@Component` class yet run **two separate singleton instances**. Hence a counter in singleton A **does not** reflect the whole cluster. Conversely, both instances can modify the same DB row, cache key, or shared file; even without sharing Java objects, the application still faces **data-level concurrency**.

To keep multi-machine processing safe, layer these defenses:

1. Disjoint partition plans or explicit locking/leases.
2. Database transactions and unique constraints.
3. Idempotency for retries, broker redeliveries, or worker crashes post-commit.
4. Concurrency/connection-pool caps and cluster-wide monitoring.
5. Compatible message/context schemas when manager and workers upgrade independently.

**Never rely on Java `synchronized` or static maps to guard resources shared across multiple pods.** Those mechanisms apply only within a single JVM.

## 11. Concurrency Should Be Driven by Resources, Not Just Annotations

Suppose the manager creates 40 partitions, the system has 5 worker pods, and each pod can execute 2 `StepExecution`s simultaneously. The theoretical ceiling is:

\[
C_{\mathrm{active}} \le \min(40, 5 \times 2) = 10
\]

This figure is a **scheduling ceiling**, not a promise of a 10x speedup. If each execution holds a JDBC cursor, multiple DB transactions, and write operations, the database or per-pod pool may saturate well before CPU maxes out.

### Budgeting Connections

With `N` pods, each configured with a pool of up to `P` connections, and `M` connections reserved for the manager/metadata or other clients, an estimate of **maximum potential open connections** is:

\[
C_{\mathrm{cluster,max}} \approx N \times P + M
\]

Compare this against the database's `max_connections` and competing systems, keeping in mind that batch metadata, reader cursors, and writer transactions may draw separate connections depending on configuration. Never equate `pool max` with active connections; measure active/idle/pending counts and wait times.

| Measurement | Common Interpretation | Action |
|---|---|---|
| Low worker CPU, high DB pool pending | Threads waiting on connections instead of computing | Lower concurrency or raise pool carefully if DB has headroom |
| High worker CPU, idle DB/broker | Workload likely CPU-bound | Check worker distribution and CPU throttling |
| Wide variance in partition duration | Skewed data splits or one slow source | Improve partition plan/manifest |
| Retries/rollbacks rise with worker count | Lock contention or overloaded downstream | Reduce workers; optimize transactions and retries |
| Throughput flat while GC/heap rises | Concurrency overhead, buffers, or allocation pressure | Reduce in-flight workload; profile memory/GC |

Benchmark 1, 2, 4, and 8 workers on the same snapshot. Compare wall-clock duration, throughput, p95/p99 latency, DB pool waits, rollbacks, and **output correctness**—not just `COMPLETED` status.

## 12. Testing to Uncover Shared Mutable State

### 12.1. Unit Tests Must Exercise Concurrent Invocations

First, sequential tests verify business logic. Next, deliberately invoke the same processor instance from multiple threads and compare output `tenantId` values against their corresponding inputs.

Illustrative pseudo-test checking business invariants:

~~~java
// Set up a batch of Orders spanning multiple tenants.
// Use an ExecutorService to call process(order) concurrently.
// Assert for every i: result[i].tenantId().equals(order[i].tenantId()).
// Repeat across many iterations, varying interleaving to expose races.
// Never assert count alone; compare per item / tenant.
~~~

This is a **test pattern**, not a guarantee that the test catches every race. Concurrency bugs can depend on thread scheduling; increase confidence using barriers/latches or multi-round stress tests, while always combining testing with **designs that eliminate shared mutable state** rather than trusting test luck.

### 12.2. Testing Partitions, Checkpoints, and Restarts

A worthwhile integration test should:

1. Build a deterministic input snapshot and generate multiple `ExecutionContext` entries with non-overlapping ranges.
2. Run worker steps concurrently, collecting `readCount`/`writeCount` per `StepExecution`.
3. Verify the **set of output IDs** equals the set of input IDs with zero duplicates or gaps.
4. Deliberately inject a mid-chunk failure (after commits have occurred), then restart the same job instance.
5. Verify completed partitions are not improperly reprocessed and checkpoints restore accurately.
6. For remote workers, simulate crashes before ACK/reply and ensure business effects stay safe under request redelivery.

A test checking only total counts can miss **one ID processed twice and another ID skipped**; compare key sets, checksums, or business outputs.

### 12.3. Verifying Actual Bean Scope

In Spring Batch tests, `StepScopeTestUtils` (from `spring-batch-test`) can create a mock `StepExecution` and resolve scoped beans within that context:

~~~java
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.test.MetaDataInstanceFactory;
import org.springframework.batch.test.scope.StepScopeTestUtils;

StepExecution se = MetaDataInstanceFactory.createStepExecution();
se.getExecutionContext().putLong("minId", 1L);
se.getExecutionContext().putLong("maxId", 100L);

StepScopeTestUtils.doInStepScope(se, () -> {
    // Resolve the scoped bean from ApplicationContext.
    // Verify the target reader receives 1..100 without retaining any prior range.
    return null;
});
~~~

This is a **test skeleton**, not a complete standalone test. Real tests must set up `ApplicationContext`, a data source, and assertions. Create a second `StepExecution` with a different range to verify state does not bleed across executions.

## 13. Runbook When Data Breaks After Increasing Threads

When raising concurrency produces duplicate, missing, or cross-tenant records, investigate systematically:

1. From `jobExecutionId` and `stepExecutionId`, inspect the partition list, data boundaries, worker instances, and `ExecutionContext` keys.
2. Check whether the configuration actually uses a **multi-threaded step** or **partitioning**. In a multi-threaded step, how many threads share one reader target?
3. Inspect `ItemReader`, `ItemProcessor`, `ItemWriter`, listeners, and custom services for `current...` or `count` instance fields, mutable `Map`/`List` structures, or non-thread-safe clients.
4. Look for state placed in singletons/shared static `Map`s, `ThreadLocal` fields, or overly broad `@JobScope` beans.
5. Inspect `JobRepository`: are checkpoints persisting properly, and are specific partitions rolling back/retrying abnormally often?
6. Check the DB and broker: lock contention, constraint violations, redeliveries, file overlaps, timeouts; do not blame every data bug on a Java race.
7. Lower concurrency to isolate the issue, then fix the design via stateless operations or isolation per `StepExecution`. Avoid slapping `synchronized` across the whole pipeline as a default fix.
8. Re-run against a fixed snapshot, reconcile **every business key**, and test failure/restart scenarios before releasing.

## 14. Pre-Production Checklist

- [ ] Audited singleton beans: none hold unnecessary mutable per-item or per-partition state.
- [ ] Stateless processors use immutable DTOs and local variables; dependencies audited for thread safety.
- [ ] Cursor/stateful readers are isolated per `StepExecution` via `@StepScope` in partitioning.
- [ ] Clearly distinguished `@StepScope` across multiple `StepExecution`s from multiple threads inside **one** `StepExecution`.
- [ ] Neither `@JobScope` nor `ThreadLocal` is used to store partition checkpoints.
- [ ] `ExecutionContext` holds only small, serializable, lifecycle-aligned state; internal reader keys are untouched.
- [ ] Partition plans, names, cutoffs, and inputs remain stable across restarts.
- [ ] `ItemStream` lifecycle is properly registered and writers/side effects are idempotent.
- [ ] Budgeted DB/middleware pools per pod and cluster-wide, measuring waits and rollbacks under scale.
- [ ] Concurrent processing tests verify individual items, not just aggregate counts.
- [ ] Tested failure/restart and worker redelivery if distributed.
- [ ] Logs and metrics carry `jobExecutionId`, `stepExecutionId`, partition, and worker info without leaking sensitive data.

## 15. Practice Exercises and Self-Check Questions

### Exercise 1 — Finding a Race Condition

Using `UnsafeOrderProcessor` from Section 3, write a stress test with multiple tenants and 8 threads. List which fields are shared and which errors can appear. Then swap in `StatelessOrderProcessor` and compare outputs by individual ID.

### Exercise 2 — Moving From a Singleton Reader to `@StepScope`

Suppose you have a singleton `JdbcCursorItemReader` and four partitions covering 1..250, 251..500, 501..750, and 751..1000. Convert the reader to `@StepScope`, late-bind `minId/maxId`, and verify each partition gets an independent checkpoint. Explain why you should not manually create four readers inside a static map.

### Exercise 3 — Multi-Threaded Step vs. Partitioning

Run a step with a 4-thread `TaskExecutor` sharing a `@StepScope` reader. Analyze why it can still fail. Switch to local partitioning with 4 `StepExecution` instances and separate target readers; compare correctness, DB resource usage, and performance.

### Exercise 4 — Retry/Restart Without Sacrificing Correctness

Fail a partition after several chunks have committed. Restart with the same identifying `JobParameters` and immutable input. Inspect `ExecutionContext`, output rows, and writer idempotency. Add an event-publishing action and design an outbox or deduplication mechanism.

### Exercise 5 — Scaling Within a Resource Budget

The manager creates 40 partitions. Start with 4 pods running one worker each; then test 8 pods. Measure wall-clock time, JDBC pool pending counts, SQL lock waits, CPU, retry counts, and the slowest partition. Conclude when adding workers helps versus when the DB or partition plan needs tuning.

**Self-Check Questions:** Why aren't singletons inherently wrong? Why can't `@StepScope` fix every bug in a multi-threaded step? What does `AtomicLong` solve and what does it fail to solve? Why can't mutable state in a singleton serve as a restart checkpoint? Why can two singletons on separate worker pods share no Java fields yet still contend over data?

## 16. Conclusion

To scale Spring Batch safely, **place mutable state in the smallest scope matching its lifecycle**. A **stateless** singleton is often ideal for shared processors or services; reader state, cursors, and checkpoints normally belong to a single `StepExecution` and should be isolated with `@StepScope` in partitioning. Conversely, a multi-threaded step can let multiple threads access the same scoped target bean, so thread safety must still be evaluated against the actual execution model.

When moving from one thread to multiple threads, partitions, or worker processes, scale up concurrency only after verifying **data boundaries, restart/idempotency, connection pools, metrics, and item-level correctness**. Eliminating dangerous shared mutable state not only prevents race conditions, but also makes systems measurable, recoverable, and reliable under heavy data workloads.
