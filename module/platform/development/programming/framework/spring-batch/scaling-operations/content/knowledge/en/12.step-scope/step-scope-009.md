# Cross-Talk Between Worker Instances in Spring Batch

> **Chapter:** Step scope
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed patterns. This lesson focuses on **cross-talk (state leakage/mixing)** between workers, using `@StepScope` in the right places, and ensuring correctness under concurrency and retry/restart.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain cross-talk between worker instances and distinguish it from two partitions reading overlapping source data.
2. Identify mutable singletons, `static` fields, shared buffers, `ThreadLocal` leaks, and wrong scopes that pass mismatched configuration or state across `StepExecution`s.
3. Use `@StepScope` and late binding via `stepExecutionContext` to create readers/processors scoped to **the exact worker execution**, not per thread or per job.
4. Build tests that run multiple partitions concurrently and detect mixed tenants, ranges, or state.
5. Design metrics, logs, transactions, and restart/idempotency to catch bugs without confusing in-JVM isolation with destination write safety.

## 1. What Is Cross-Talk?

In Spring Batch **partitioning**, the manager creates partitions with distinct names and `ExecutionContext` instances—for example, two different tenants:

| Worker partition | `ExecutionContext` | Expectation |
| --- | --- | --- |
| `ordersWorkerStep:tenant-A` | `tenantId = "A"`, `minId = 1`, `maxIdExclusive = 1001` | Process only A's orders in that ID range |
| `ordersWorkerStep:tenant-B` | `tenantId = "B"`, `minId = 1001`, `maxIdExclusive = 2001` | Process only B's orders in that ID range |

**Cross-talk** occurs when state or configuration **belonging exclusively to worker A** is observed or mutated by worker B, or vice versa. For example:

- Worker A starts with `tenantId = A`, yet the processor reads a variable that worker B just overwrote with `B`.
- Reader A uses a cursor/offset updated by B, causing it to skip or re-read pages.
- A shared output buffer collects items from both tenants and the writer flushes them to the last tenant's destination.
- A `ThreadLocal` retains an old task's partition ID because it was not cleared when the thread pool reused the thread.

Cross-talk can cause **cross-tenant data leaks, writes to the wrong table, wrong totals, lost items, duplicates, or corrupted checkpoints**. It is an **execution state isolation** bug, not necessarily an input-splitting bug.

### Cross-Talk vs. Overlapping Source Data

| Bug | Example | Root Cause |
| --- | --- | --- |
| **State cross-talk** | B reads a `currentTenant` field set by A | Bean/state shared across workers |
| **Partition overlap** | Both A and B query `id BETWEEN 1 AND 100` | Partitioner/predicate splits data incorrectly |
| **Replay on retry/restart** | A sends an API command twice after a timeout | Insufficient transaction, checkpoint, or idempotency handling |
| **Destination write race** | Two workers concurrently update the same aggregate row | Concurrency/locking or transaction issues at destination |

These issues can compound one another. `@StepScope` solves **bean lifetime per step execution**, yet it does not fix overlapping SQL predicates or provide exactly-once side effects on its own.

## 2. Why Does This Bug Appear When Scaling?

Spring Framework creates `@Component` / `@Bean` definitions with **singleton scope by default**. When one worker step is reused across multiple partitions, worker `StepExecution` instances can concurrently invoke **the exact same singleton instance** of a reader, processor, writer, or listener.

If the singleton is **stateless** and its implementation is thread-safe, sharing can be safe. Risk emerges when it holds **mutable partition-dependent state**, such as `currentTenant`, `currentFile`, `cursor`, an accumulating `List`, or an unisolated cache.

~~~mermaid
sequenceDiagram
    participant A as Worker A / StepExecution A
    participant P as Singleton processor
    participant B as Worker B / StepExecution B
    A->>P: beforeStep(): currentTenant = A
    B->>P: beforeStep(): currentTenant = B
    A->>P: process(order of A)
    Note over P: currentTenant is still B
    P-->>A: Output tagged with tenant B
    B->>P: process(order of B)
    P-->>B: Output tenant B
~~~

In a sequential step, the bug may **stay hidden** because one step completes before the next begins. As you scale up workers, methods interleave and failures occur nondeterministically. Thus, "works on one thread" proves nothing about safety under partitioning.

### Code Vulnerable to Cross-Talk

~~~java
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.stereotype.Component;

@Component  // Singleton by default: all workers can share one instance.
public class UnsafeTenantProcessor
        implements ItemProcessor<OrderRow, OutputRow>,
                   StepExecutionListener {

    private String currentTenant; // Mutable state per partition!

    @Override
    public void beforeStep(StepExecution stepExecution) {
        currentTenant = stepExecution
                .getExecutionContext()
                .getString("tenantId");
    }

    @Override
    public OutputRow process(OrderRow item) {
        // Worker A may read worker B's currentTenant.
        return new OutputRow(item.id(), currentTenant, item.amount());
    }
}
~~~

In this example, `OrderRow` and `OutputRow` are custom domain types. The flaw **is not a missing `volatile`**: adding `volatile` only improves visibility, **it does not give each worker its own copy of `currentTenant`**. `synchronized` can prevent races within individual methods, yet unless `beforeStep()` and `process()` are locked as one long transaction spanning the entire partition, another worker can still overwrite the value.

## 3. What Does Step Scope Isolate?

`@StepScope` is a Spring Batch scope: **each `StepExecution` gets its own real instance of a step-scoped bean** when used within that scope. Spring usually injects a **scoped proxy** into the step configuration; the proxy resolves the target matching the active `StepExecution`.

~~~mermaid
flowchart TD
    D["One worker Step definition"] --> PA["@StepScope bean proxy"]
    PA --> A["StepExecution A<br/>target reader/processor A"]
    PA --> B["StepExecution B<br/>target reader/processor B"]
    A --> CA["ExecutionContext A"]
    B --> CB["ExecutionContext B"]
    CA --> IA["A's dedicated input/state"]
    CB --> IB["B's dedicated input/state"]
~~~

In local partitioning, A and B can run in **the same JVM on different threads**; step-scoped targets remain isolated because they belong to **two distinct `StepExecution`s**. In remote partitioning, each JVM has its own Spring container, yet proper scoping inside each worker is still required—especially when a single JVM handles multiple partitions.

**Step scope is not thread scope.** If a single worker `StepExecution` runs **multiple chunks concurrently** via a multi-threaded step, those chunk threads still belong to **the same worker execution** and can share one `@StepScope` target. A stateful reader **does not automatically become thread-safe** just by adding `@StepScope`.

| Scope/Lifetime | Where is it shared? | When to use |
| --- | --- | --- |
| Singleton | One instance per Spring application context | Stateless services, dependencies designed to be thread-safe |
| `@JobScope` | Instance per `JobExecution` within active scope | Job-level state; **does not** isolate individual partitions/workers |
| `@StepScope` | Instance per `StepExecution` | Readers, processors, writers, or state/config specific to each worker |
| `ThreadLocal` | Per thread, not per `StepExecution` | Supporting strictly managed thread context lifecycles; leaks easily when threads are pooled |
| Business key in DB | Per destination constraint/transaction | Preventing duplicate side effects/write races across multiple JVMs |

Spring Batch documentation notes that **job-scoped beans are not recommended** in multi-threaded or partitioned steps because the framework does not fully control every user-created thread. Never substitute `@JobScope` for `@StepScope` when holding per-partition cursors or tenant IDs.

## 4. Proper Configuration: Binding `ExecutionContext` Into Step-Scoped Beans

Suppose each worker receives:

~~~text
ordersWorkerStep:tenant-A
  tenantId       = "A"
  minIdInclusive = 1
  maxIdExclusive = 1001

ordersWorkerStep:tenant-B
  tenantId       = "B"
  minIdInclusive = 1001
  maxIdExclusive = 2001
~~~

### 4.1. Partitioner Providing Dedicated Contexts

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;

@Bean
Partitioner tenantPartitioner() {
    return gridSize -> {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        ExecutionContext tenantA = new ExecutionContext();
        tenantA.putString("tenantId", "A");
        tenantA.putLong("minIdInclusive", 1L);
        tenantA.putLong("maxIdExclusive", 1001L);

        ExecutionContext tenantB = new ExecutionContext();
        tenantB.putString("tenantId", "B");
        tenantB.putLong("minIdInclusive", 1001L);
        tenantB.putLong("maxIdExclusive", 2001L);

        partitions.put("tenant-A", tenantA);
        partitions.put("tenant-B", tenantB);
        return partitions;
    };
}
~~~

This example hardcodes two partitions for clarity. In production, keys and ranges must be **unique, non-overlapping, exhaustive over the input, and stable per `JobInstance` plan**. `gridSize` is a hint for work splitting, not a requirement that the partitioner always return that exact count.

### 4.2. Reader Scoped to the Exact Tenant and Range

~~~java
import java.math.BigDecimal;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record OrderRow(long id, String tenantId, BigDecimal amount) {}
record OutputRow(long id, String tenantId, BigDecimal amount) {}

@Bean
@StepScope
JdbcPagingItemReader<OrderRow> ordersReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['tenantId']}") String tenantId,
        @Value("#{stepExecutionContext['minIdInclusive']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, tenant_id, amount")
            .fromClause("FROM orders")
            .whereClause(
                "WHERE tenant_id = :tenantId "
                + "AND id >= :minId AND id < :maxId")
            .parameterValues(Map.of(
                "tenantId", tenantId,
                "minId", minId,
                "maxId", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new OrderRow(
                rs.getLong("id"),
                rs.getString("tenant_id"),
                rs.getBigDecimal("amount")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

**Why this prevents cross-talk:**

1. `@StepScope` instructs Spring to instantiate the target reader per **worker `StepExecution`**.
2. `@Value("#{stepExecutionContext['...']}")` is resolved **when step scope is active**, rather than when the application creates all singletons.
3. The reader uses bound values to query only the assigned tenant and ID range, instead of relying on a `currentTenant` variable mutable by other workers.
4. Each worker has its own `ExecutionContext`/checkpoint. Sharing the same `ordersReader` name remains safe because `StepExecution` states are separate.

A paging reader requires a **unique, stable sort key** within the query domain; the example assumes `orders.id` is unique. If IDs are only unique per tenant, since the query pins `tenant_id`, `id` is unique within the filtered slice; if a query spans tenants, choose a composite sort key.

**Note on bean declaration:** For an `ItemStream` reader, the `@Bean @StepScope` method should return a concrete type like `JdbcPagingItemReader<OrderRow>` (or at least a type exposing `ItemStream`) so Spring Batch detects `open/update/close` callbacks through the scoped proxy. Returning too narrow an interface like `ItemReader` can break lifecycle registration.

### 4.3. Stateless Processor per Worker

~~~java
import org.springframework.batch.item.ItemProcessor;

@Bean
@StepScope
ItemProcessor<OrderRow, OutputRow> tenantProcessor(
        @Value("#{stepExecutionContext['tenantId']}") String tenantId) {

    // tenantId is an immutable local variable within this worker's target.
    return item -> {
        if (!tenantId.equals(item.tenantId())) {
            throw new IllegalStateException(
                    "Wrong tenant: expected=" + tenantId
                    + ", actual=" + item.tenantId());
        }
        return new OutputRow(item.id(), tenantId, item.amount());
    };
}
~~~

The processor needs no `currentTenant` field that could be overwritten in a singleton. Side effects in the processor are also minimized; checking the tenant here provides **defense in depth**, though it does not replace filtering accurately at the source.

When a processor is completely stateless and every needed field already lives on the item, **a thread-safe singleton can also be the right choice**. Never blindly slap `@StepScope` onto every bean simply because a step runs in parallel.

### 4.4. Worker Step and Manager Step

~~~java
@Bean
Step ordersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcPagingItemReader<OrderRow> ordersReader,
        ItemProcessor<OrderRow, OutputRow> tenantProcessor,
        ItemWriter<OutputRow> ordersWriter) {

    return new StepBuilder("ordersWorkerStep", jobRepository)
            .<OrderRow, OutputRow>chunk(200, transactionManager)
            .reader(ordersReader)
            .processor(tenantProcessor)
            .writer(ordersWriter)
            .build();
}

@Bean
Step ordersManagerStep(
        JobRepository jobRepository,
        @Qualifier("ordersWorkerStep") Step workerStep,
        @Qualifier("tenantPartitioner") Partitioner partitioner,
        TaskExecutor partitionExecutor) {

    return new StepBuilder("ordersManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(2)
            .taskExecutor(partitionExecutor)
            .build();
}
~~~

This snippet demonstrates configuration wiring: `ordersWriter` and `partitionExecutor` are application-provided beans; `Step`, `StepBuilder`, `JobRepository`, `PlatformTransactionManager`, `ItemWriter`, `TaskExecutor`, and `Qualifier` are imported from Spring. If the writer holds state that varies by tenant/partition, it must also use per-step state or `@StepScope`. A **stateless, thread-safe** singleton writer can be safely shared.

## 5. Other Causes of Cross-Talk Even With `@StepScope`

`@StepScope` does not isolate all data referenced by a bean. Watch out for the following scenarios.

| Cause | Example | Resolution |
| --- | --- | --- |
| Mutable `static` state | `static String tenantId` | Remove worker-specific static state; store in dedicated target/context |
| Singleton helper with mutable fields | `sharedHelper.setTenant(...)` | Pass tenant as a method argument; use a stateless helper or per-step instance |
| Shared cache ignoring tenant | Cache key is only `orderId` | Include namespace/tenant in cache keys or scope caches properly |
| Shared mutable collection | `ArrayList<OutputRow>` shared across workers | Avoid collecting into a shared list; if required, use synchronization **and** clean partitioning |
| Uncleaned `ThreadLocal` | Reused thread retains `tenant=A` | Call `remove()` in `finally`; prefer explicit context passing |
| `@JobScope` on a per-tenant reader | One job-level instance serving multiple workers | Switch to `@StepScope` for partition-stateful beans |
| Manually spawned async tasks | `CompletableFuture` calls scoped proxy on another thread | Never assume step context propagates automatically; pass immutable data and manage context via proper APIs |
| Writer sharing a global target resource | Writing to the same temp file/FTP path | Parameterize output paths per partition or merge/synchronize by design |

### `ThreadLocal` Is Not a Drop-in Replacement for StepScope

Spring Batch binds step scope to the active `StepExecution` via its context management infrastructure, utilizing data attached to the executing thread. **This does not mean** applications should maintain their own `ThreadLocal<String> currentTenant` and treat it as a partition lifetime:

~~~java
private static final ThreadLocal<String> CURRENT_TENANT =
        new ThreadLocal<>();

void processWithTenant(String tenantId, Runnable task) {
    CURRENT_TENANT.set(tenantId);
    try {
        task.run();
    } finally {
        CURRENT_TENANT.remove(); // If using ThreadLocal, always clean up.
    }
}
~~~

This example highlights **the cleanup rule**, not a recommendation to replace `@StepScope` with manual `ThreadLocal` management. When async tasks run on different threads, these values do not propagate reliably without explicit plumbing. Favor immutable parameters or contexts bound properly to the worker lifecycle.

### Warning for Multi-Threaded Chunks Inside a Worker

Suppose a partition has one `StepExecution`, yet the worker step itself uses another `TaskExecutor` to run multiple chunks concurrently. In that case:

- `@StepScope` creates **one target reader for that StepExecution**, not one reader per thread.
- `JdbcPagingItemReader` and other stateful readers may not be safe when multiple threads concurrently mutate cursors/indexes/checkpoints.
- Chunks can finish out of order; restarts and read-position tracking require separate evaluation.

Therefore, **local partitioning with multiple worker steps** and **multi-threaded steps with multiple threads inside one worker** have different state-sharing models. Audit specific reader/thread-safety designs instead of blindly enabling concurrency at both layers simultaneously.

## 6. Step Scope, Restarts, and Checkpoints

Each worker `StepExecution` has an `ExecutionContext` holding range parameters and state needed to resume on restart, for instance:

~~~text
ordersWorkerStep:tenant-A
  input context:
    tenantId = A
    minIdInclusive = 1
    maxIdExclusive = 1001
  reader checkpoint:
    committed read position (key/format depends on reader)
~~~

If worker A fails after committing several chunks:

1. `JobRepository` persists `StepExecution` history and checkpoints via transactions and `ItemStream`.
2. `StepExecutionSplitter` determines which worker executions need re-running based on status and restart policy; `COMPLETED` partitions are usually skipped.
3. The new worker creates fresh `@StepScope` beans inside a **new StepExecution**, preserving the original partition identity/inputs while loading the saved checkpoint state.
4. Readers/writers resume or replay according to their restart capabilities and source/destination data consistency.

**Dangerous mistake:** After worker A fails, you edit configuration so `tenant-A` gets a new range while keeping the same partition key. The old checkpoint may now point to a position **no longer matching the current slice**. `@StepScope` isolates state, yet does not guarantee partition plan stability; freeze key-to-input mappings per `JobInstance`.

### Do Not Turn `ExecutionContext` Into a Shared Cache

`ExecutionContext` is metadata for passing parameters and saving a step's checkpoint. Never substitute a global mutable `Map` for workers to read/write concurrently. When referencing `stepExecutionContext`, values resolve per worker—yet if you place **a reference to the exact same custom mutable object** into multiple contexts, scope management does not automatically deep-copy arbitrary structures.

Store small, serializable values necessary for restarts; never store `DataSource` instances, sockets, cursors, live objects, or millions of records in context.

## 7. Local Partitioning vs. Remote Partitioning

### Local: Same JVM, Direct Object-Sharing Risks

`TaskExecutorPartitionHandler` executes multiple workers on an executor within the same JVM. Singleton or static mutable state can directly trigger cross-talk. Configuring `@StepScope` for per-worker stateful readers/processors alongside immutable configuration enforces clean isolation.

### Remote: Different JVMs, Still Vulnerable to Cross-Talk via Shared Resources

With `MessageChannelPartitionHandler` and remote workers, each JVM normally has its own heap; two JVMs do not share a Java singleton field. Yet one worker JVM may run **multiple partitions concurrently**, so proper scoping is still necessary. Moreover, workers still share external resources:

- Database tables, sequences, or distributed caches;
- Queues/topics and routing keys;
- S3/object storage prefixes, file paths, or buckets;
- External APIs and idempotency keys;
- `JobRepository` storing state for all workers.

For example, if two workers in different JVMs both write to `output.csv` in one bucket, separate `@StepScope` instances **will not** prevent file overwrites. Namespace output names by partition/JobInstance or use atomic merges, transactions, and unique constraints.

~~~mermaid
flowchart TB
    M["Manager partition step"] --> H["PartitionHandler"]
    H --> A["Worker A JVM<br/>@StepScope target A"]
    H --> B["Worker B JVM<br/>@StepScope target B"]
    A --> R[("Shared JobRepository")]
    B --> R
    A --> D[("Business DB / shared API")]
    B --> D
    D --> Q["Enforce idempotency,<br/>transactions, and namespacing"]
~~~

**Conclusion:** Step scope governs **beans inside a Spring application context**. Cross-machine correctness must also be enforced at **the destination system** and orchestration protocol.

## 8. How to Prove There Is No Cross-Talk

### 8.1. Intentionally Interleaving Two Partitions in Tests

With a buggy singleton processor like Section 2's, sequential tests can still pass. Force two workers to run **simultaneously** and assert the tenant on every output item.

Example simulating a race in a flawed class using `CountDownLatch` so both tasks overwrite the field before returning:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class BadSharedState {
    volatile String currentTenant;

    String processFor(String tenant, CountDownLatch bothReady)
            throws InterruptedException {
        currentTenant = tenant;
        bothReady.countDown();
        bothReady.await(); // Both have set the shared variable.
        return currentTenant; // Can return the wrong tenant for one task.
    }
}

void demoRace() throws Exception {
    BadSharedState shared = new BadSharedState();
    CountDownLatch ready = new CountDownLatch(2);
    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<String> a = pool.submit(
                () -> shared.processFor("A", ready));
        Future<String> b = pool.submit(
                () -> shared.processFor("B", ready));
        String resultA = a.get();
        String resultB = b.get();

        // At least one result will differ from the task's expected tenant.
        if (!"A".equals(resultA) || !"B".equals(resultB)) {
            System.out.println("Cross-talk detected");
        }
    } finally {
        pool.shutdownNow();
    }
}
~~~

This is a **simulation of a shared-field race**, not a Spring Batch integration test. `volatile` does not fix the issue. In real tests, run two workers with distinct contexts concurrently and verify:

- Each `StepExecution` reads the exact right **tenant/range** and holds an independent `ExecutionContext`.
- Zero outputs for A carry tenant B, and there are no duplicate business keys or missing records.
- Readers/processors/writers get instances matching the intended scope.
- Repeat the test many times, varying scheduling order, chunk sizes, worker counts, and load levels.
- Kill/restart one worker mid-chunk and reconcile data after completion.

### 8.2. Verifying Instances per `StepExecution`

Inside a controlled listener or log, you can record:

~~~java
@Override
public void beforeStep(StepExecution stepExecution) {
    log.info("stepExecutionId={} step={} tenant={}",
            stepExecution.getId(),
            stepExecution.getStepName(),
            stepExecution.getExecutionContext()
                         .getString("tenantId", "N/A"));
}
~~~

Note that `ExecutionContext.getString(key, defaultValue)` returns the default if the key is absent; the goal here is **logging identity**, not using logs to drive query ranges. In production, log only identifiers vetted as safe, avoiding tenant or sensitive data exposure if policy forbids it.

**Never rely solely on `Thread.currentThread().getName()` to identify a partition.** Thread pools reuse threads across workers. Rely on `JobExecutionId`, `StepExecutionId`, partition keys, and controlled source versions.

## 9. Observing Cross-Talk in Operations

Cross-talk may throw no exceptions: workers still report `COMPLETED` while writing under the wrong tenant. Thus, combine **framework metrics** with **business reconciliation**.

| Observation | Likely Cause | How to Verify |
| --- | --- | --- |
| Worker A produces output tagged with tenant B | Singleton/static mutable state or shared cache | Log identities; inspect code and source/target per tenant |
| Same business ID appears in two partitions | Overlap, wrong reader predicate, or reused cursor | Reconcile partition key + input range + business key |
| `readCount` looks right yet destination rows are missing | Dedupe/no-op, filtering/skip, or wrong write target | SQL reconciliation and insert/update/no-op metrics |
| Bug appears only when raising thread count | Race condition in processor/listener/reader | Stress test, vary scheduling, inspect bean scopes |
| A worker resumes at the wrong position on restart | Bad checkpoint/context or mutated partition plan | Compare JobInstance, keys, ranges, and read state |
| Logs display the previous task's tenant | Uncleaned `ThreadLocal`/MDC | Audit cleanup and context propagation |
| Remote workers overwrite the same file | Un-namespaced shared resource name | Check output paths, manifests, and lock/merge strategy |

Track `readCount`, `writeCount`, `filterCount`, skip/rollback counts, per-partition duration, alongside counts of **mismatched-tenant** records, duplicates/no-ops, and business-key match rates against the source. Never treat aggregate `writeCount` as proof that all data landed in the right partition.

With Prometheus/Grafana, watch label cardinality. Partition/`StepExecutionId` are great for **logs/tracing and `JobRepository` queries**, yet can explode time-series counts if attached to every long-lived metric.

### Are Thread Safety and Idempotency the Same Thing?

**No.** A thread-safe bean prevents in-JVM state races, yet two workers can still issue the same business request if inputs overlap or a broker redelivers a message. An idempotent writer prevents duplicate side effects, yet will not fix A wrongly tagging items as tenant B. You need **isolation**, **accurate partition predicates**, **transactions/locking**, and **idempotency** together.

## 10. Mistakes to Avoid

1. **Adding `@StepScope` while still reading config from a `static` variable.** Dedicated targets still point to shared state; late-bind from `stepExecutionContext` or pass immutable arguments.
2. **Using `@JobScope` for per-partition readers.** Job-level beans do not guarantee separate targets per worker and play poorly with multi-threading; prefer step scope.
3. **Assuming one worker = one thread forever.** Handlers/executors reuse threads; identity must rely on `StepExecution`.
4. **Slapping `synchronized` onto every reader to cure bugs.** That can destroy parallelism without fixing partition bounds or confused scopes.
5. **Using step scope as a substitute for transactions or unique constraints.** Destination deduplication is still required under retries, replays, or multiple JVMs.
6. **Changing partition keys/ranges on restart.** Checkpoints will no longer align with old logical inputs; freeze partition plans per `JobInstance`.
7. **Leaving `ThreadLocal` or MDC populated after a task finishes.** Thread pools reuse threads across partitions; always clean up in `finally`.
8. **Enabling multi-threading inside each worker without checking stateful readers.** Step scope does not clone readers per chunk thread.

## 11. Pre-Production Testing Checklist

| Scenario | What Must Be Proven |
| --- | --- |
| Run 2 different-tenant partitions concurrently | Each output carries the exact tenant with zero cross-talk |
| Run 8 partitions on a 4-thread pool | Thread reuse never leaks tenants/context across workers |
| Stateful reader with `@StepScope` | One instance per `StepExecution` with isolated checkpoints |
| Stateless singleton processor | Zero mutable per-partition fields; safe under concurrent calls |
| Shared mutable singleton processor | Tests catch races; redesign to per-step/immutable |
| Worker running multi-threaded chunks | Reader/writer explicitly audited for thread safety inside the worker |
| Restart after partial chunk commits | Context and partition plan stay unchanged; zero gaps/duplicates |
| Remote workers across multiple JVMs | Shared DB/files/caches/queues are namespaced and idempotent |
| Output using unique business keys | Writer blocks duplicates and reports conflicts cleanly |
| Metrics match yet tenant data is wrong | Business-key/tenant reconciliation catches bugs counters miss |

### Case Study Exercise

A job processes 10 million transactions across 8 partitions. The processor is declared as a default singleton `@Component` with field `private String activeTenant`. Each worker's `beforeStep` listener updates this field with its partition's `tenantId`. The job runs fine sequentially, yet with 8 threads many tenant A transactions get written under tenant B. Operations proposes enlarging the DB connection pool or switching from local to remote partitioning.

**Questions:**

1. Why won't enlarging the connection pool solve the bug?
2. Where does `@StepScope` help, and what are its limits?
3. If the processor is fixed properly yet the writer uses one shared output file name for all workers, is cross-talk eliminated?
4. What checks are needed to confirm safety after the fix?

**Solution direction:** The root bug is **mutable singleton state per partition**, not connection starvation. Convert the processor to step-scoped with late-bound `tenantId`, or make the processor stateless by reading the tenant directly from each item. Step scope creates targets per `StepExecution`, which does not guarantee safety if multiple chunk threads inside **one step** share that target. A shared output file in the writer still causes overwrites; split outputs per partition or perform controlled merges. Parallel and restart tests must reconcile business keys, tenants, duplicate rows, and valid output counts—never rely solely on `COMPLETED` or `writeCount`.

## 12. References

- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/step-scoped.html): step-scoped beans and context per `StepExecution`.
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope`, `stepExecutionContext`, and `@Value`.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and remote patterns.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and restart requirements.
- [Spring Batch API — ExecutionContext](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/ExecutionContext.html): per-execution state.

> **Remember:** `@StepScope` gives each **worker `StepExecution`** its own target bean and state; this is how you prevent cross-talk when multiple partitions run concurrently. It **does not** automatically make stateful beans thread-safe within a single worker, nor replace disjoint data splits, shared resource isolation, transactions, and cross-system idempotency.
