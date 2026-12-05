# @StepScope for Partitioned Processors in Spring Batch

In a Spring Batch job handling large volumes of data, **partitioning** splits data into multiple slices and runs worker Steps concurrently. Each worker may require dedicated information: a tenant ID, key range, processing rule version, or a partition-specific business parameter. If the `ItemProcessor` is a singleton storing that information in mutable fields, concurrent partitions can overwrite each other's configuration and produce wrong results even while the job reports success.

**`@StepScope`** allows creating **one bean instance per `StepExecution`**, while also loading parameters from `stepExecutionContext` and `jobParameters` when the Step actually executes. This is the right mechanism to supply partition-specific configuration to a processor, provided thread safety, transactions, retries, and restarts are also properly guaranteed.

This lesson belongs to the **Step scope** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Within the scope of scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed workers, you will learn exactly when a processor needs `@StepScope`, how to declare and validate the configuration, and the limits of scope in a multi-threaded environment.

## 1. The Problem: One Singleton Bean, Multiple Partitions

Suppose a job imports orders from three shops:

- `shop-a`: multiplies the amount by a factor of `0.95`.
- `shop-b`: multiplies the amount by a factor of `0.90`.
- `shop-c`: multiplies the amount by a factor of `1.00`.

The Manager Step creates three partitions. The Worker Step in each partition reads data for the corresponding shop, processes each order, and writes the result. If you use a singleton processor with fields `tenantId` or `factor` and update those fields per partition:

```java
// Wrong example: a mutable singleton shared across multiple partitions.
public final class UnsafeOrderProcessor
        implements ItemProcessor<OrderRow, OutputOrder> {

    private String currentTenant;
    private BigDecimal currentFactor;

    public void configure(String tenant, BigDecimal factor) {
        this.currentTenant = tenant;
        this.currentFactor = factor;
    }

    @Override
    public OutputOrder process(OrderRow order) {
        // Another partition might have just called configure(...).
        // This method may use another shop's currentTenant/currentFactor.
        return new OutputOrder(
                "demo", order.id(), currentTenant,
                order.grossAmount().multiply(currentFactor));
    }
}
```

The issue lies not in the `ItemProcessor` interface, but in **state ownership**: multiple partitions share a single mutable object. Even if the fields are declared `volatile`, reads of `currentTenant` and `currentFactor` are not guaranteed to belong to the same logical configuration. Adding `synchronized` can negate the benefits of parallel execution while still failing to fully resolve errors in destination data or checkpoints.

The solution is usually simpler: each `StepExecution` owns an immutable configuration and its own processor instance.

## 2. What Scope Does `@StepScope` Exactly Create?

`@StepScope` is a specialization of Spring's `@Scope("step")`, typically registered with a **scoped proxy** so a bean can be referenced in Step configuration before the Step begins executing. Spring defers creating the actual target object until an active step context exists. In local partitioning, worker partitions each have their **own `StepExecution`**, so step-scoped beans are instantiated separately per worker StepExecution.

```mermaid
flowchart TB
    JM["Job / Manager Step"] --> P["Partitioner"]
    P --> EC1["ExecutionContext: tenant=shop-a"]
    P --> EC2["ExecutionContext: tenant=shop-b"]
    P --> EC3["ExecutionContext: tenant=shop-c"]
    EC1 --> S1["Worker StepExecution A"]
    EC2 --> S2["Worker StepExecution B"]
    EC3 --> S3["Worker StepExecution C"]
    S1 --> PR1["Processor instance A\nStepScope"]
    S2 --> PR2["Processor instance B\nStepScope"]
    S3 --> PR3["Processor instance C\nStepScope"]
```

| Scope | How many instances typically exist? | Suitable for per-partition parameters? |
| --- | --- | --- |
| `singleton` (default) | One bean instance per `ApplicationContext` | Only when configuration is safely shared; cannot hold mutable fields per partition |
| `@JobScope` | One instance per `JobExecution` | Unsuitable for holding distinct mutable state per partition in the same job |
| **`@StepScope`** | One instance per `StepExecution` | **Yes**, when each partition runs under its own worker StepExecution |
| `prototype` | Creates a new instance each time the container is asked for the bean | Does not automatically bind lifecycle or context to a worker StepExecution |

**Crucial limitation:** `@StepScope` **is not a thread scope**. In a **multi-threaded step**, multiple threads can process different chunks belonging to **the same StepExecution**, and therefore still **share** the same step-scoped processor. The bean is only safe if it is itself reentrant/thread-safe or invocations are properly guarded.

One partition normally corresponds to one worker StepExecution, yet do not infer from that "one bean per thread" or "a new bean per item/chunk". A step-scoped bean is not recreated for every `process()` call.

## 3. Late Binding Mechanism From ExecutionContext

Spring Batch exposes contexts accessible via SpEL while a Step is active:

| Expression in `@Value` | Source | Use Case |
| --- | --- | --- |
| `#{stepExecutionContext['tenantId']}` | `ExecutionContext` of the worker `StepExecution` | Tenant, bucket, range, or file path of the partition |
| `#{stepExecutionContext['startId']}` | `ExecutionContext` of the worker | Start boundary of a data slice |
| `#{jobParameters['batchId']}` | Job parameter of the current job | Snapshot/batch identifier |
| `#{jobParameters['factor']}` | Job parameter of the job | Consistent configuration across partitions |
| `#{jobExecutionContext['version']}` | Job `ExecutionContext` | Shared job metadata if designed immutably and used within proper lifecycle |

`stepExecutionContext` is populated when the worker Step executes. Thus, code like the following works only when the bean is registered as step-scoped and its real instance is not resolved prematurely:

```java
@Bean
@StepScope
public ItemProcessor<OrderRow, OutputOrder> partitionProcessor(
        @Value("#{stepExecutionContext['tenantId']}") String tenantId,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{jobParameters['factor']}") String factorText) {
    return new PartitionOrderProcessor(
            tenantId,
            batchId,
            new BigDecimal(factorText)
    );
}
```

Placing `@StepScope` on the `@Bean` method lets Spring generate a proxy compatible with Step configuration. Dependencies such as `tenantId` are resolved only when an actual StepExecution exists, rather than when the ApplicationContext initializes. The application must register StepScope via the appropriate Spring Batch configuration (e.g., batch configuration or auto-configuration); do not attempt to bypass scope context by calling the bean's Java method directly.

**Never blindly use `@Value("#{stepExecutionContext[...]}")` inside a singleton bean** expecting Spring to know which partition is running. Singletons are typically created when no Step context exists, or will lock onto a single fixed configuration shared across Steps.

## 4. End-to-End Example: One Shop Processed per Partition

The example below uses Spring Batch 5+, Java 17+, JDBC, and a staging table keyed by `batch_id`. Each partition reads orders for one tenant. The processor validates the item's tenant and applies the job's multiplier factor. The example emphasizes **scope and data routing**; when moving into an application, add table definitions, migrations, `Job` configuration, and proper reconciliation.

### 4.1. Data Types and Processor with Immutable Configuration

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;
import org.springframework.batch.item.ItemProcessor;

public record OrderRow(
        long id, String tenantId, BigDecimal grossAmount) {}

public record OutputOrder(
        String batchId, long id, String tenantId, BigDecimal amount) {}

public final class PartitionOrderProcessor
        implements ItemProcessor<OrderRow, OutputOrder> {

    private final String tenantId;
    private final String batchId;
    private final BigDecimal factor;

    public PartitionOrderProcessor(
            String tenantId, String batchId, BigDecimal factor) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.batchId = Objects.requireNonNull(batchId);
        this.factor = Objects.requireNonNull(factor);
    }

    @Override
    public OutputOrder process(OrderRow item) {
        if (!tenantId.equals(item.tenantId())) {
            throw new IllegalStateException(
                    "Wrong partition for order id=" + item.id());
        }

        BigDecimal amount = item.grossAmount()
                .multiply(factor)
                .setScale(2, RoundingMode.HALF_UP);

        return new OutputOrder(
                batchId, item.id(), tenantId, amount);
    }
}
```

The processor's three fields are `final`; each `process` call uses the input item and immutable configuration without retaining state from previous items. With this design, the direct benefit of `@StepScope` is **binding the partition's exact configuration when the Step launches**, while keeping instances isolated in case worker-specific dependencies are added later.

A completely stateless processor that needs no data from `StepExecutionContext` and uses only thread-safe dependencies **does not necessarily require** `@StepScope`. Use the scope when you need per-execution parameters or lifecycle isolation, rather than annotating every processor with StepScope by default.

### 4.2. Partitioner Creating ExecutionContext per Tenant

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class TenantPartitioner implements Partitioner {

    // Example: this list is fixed for the entire job instance.
    private final List<String> tenantIds =
            List.of("shop-a", "shop-b", "shop-c");

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (String tenantId : tenantIds) {
            ExecutionContext context = new ExecutionContext();
            context.putString("tenantId", tenantId);
            result.put("tenant-" + tenantId, context);
        }
        return result;
    }
}
```

`gridSize` is a hint to `Partitioner`; this example fixes three partitions for illustration and does not use `gridSize` to determine the count. In production, the tenant list must come from a **frozen snapshot/input** with stable naming rules. Never allow the tenant set or partition-name mapping to change arbitrarily when restarting the same job instance.

**Correctness note:** `@StepScope` does not automatically isolate database records. The reader itself must fetch only the data matching the `tenantId` assigned to the worker. If two partitions read overlapping records, data can still be written twice even when each processor has its own instance.

### 4.3. Reader Also Scoped Separately and Sharing tenantId

To make the example work as a cohesive pipeline, the worker reader filters by `batchId` and `tenantId`. Each worker StepExecution gets its own reader:

```java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<OrderRow> tenantReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['tenantId']}") String tenantId,
        @Value("#{jobParameters['batchId']}") String batchId) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("tenantReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, tenant_id, gross_amount
                FROM staging_orders
                WHERE batch_id = ? AND tenant_id = ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchId);
                ps.setString(2, tenantId);
            })
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getLong("id"),
                    rs.getString("tenant_id"),
                    rs.getBigDecimal("gross_amount")))
            .saveState(true)
            .build();
}
```

The SQL assumes `staging_orders` has columns `batch_id`, `tenant_id`, `id`, and `gross_amount`. You should have an appropriate index on `(batch_id, tenant_id, id)`, with `id` serving as a deterministic, unique sort key within the reader's slice. `saveState(true)` enables reader checkpointing but **does not guarantee correct restarts if the source mutates**: staging data must stay immutable throughout the job instance.

### 4.4. Declaring the Step-Scoped Processor as a Bean

The configuration snippet below uses the processor from Section 4.1. The `@Bean` methods belong inside an application `@Configuration` class:

```java
import java.math.BigDecimal;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public ItemProcessor<OrderRow, OutputOrder> tenantProcessor(
        @Value("#{stepExecutionContext['tenantId']}") String tenantId,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{jobParameters['factor']}") String factorText) {

    return new PartitionOrderProcessor(
            tenantId, batchId, new BigDecimal(factorText));
}
```

With `jobParameters['factor'] = "0.95"`, every tenant's processor uses `0.95` in this example. If each tenant needs a **different** factor, place the corresponding `factor` into **each partition's ExecutionContext**, rather than mutating a shared field after the bean is created:

```java
// Inside TenantPartitioner, when each tenant has its own factor:
context.putString("factor", factorForThisTenant);

// Inside the @Bean @StepScope method:
@Value("#{stepExecutionContext['factor']}") String factorText
```

The two snippets above describe an **alternative** to the shared job parameter example; do not enable both `factor` configurations without an explicit precedence rule. In production, the `factor` computation rule must be defined, validated, and locked before processing. For instance, if `shop-a` has `0.95`, `shop-b` has `0.90`, and `shop-c` has `1.00`, each `ExecutionContext` carries that tenant's exact value.

### 4.5. Writer and Worker Step

The example writer writes to PostgreSQL and uses the unique key `(batch_id, id)` so the operation can be repeated without duplicating records. This demonstrates database-level idempotency; a real system must decide whether an upsert matches its business rules.

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<OutputOrder> outputWriter(
        DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<OutputOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO processed_orders
                    (batch_id, id, tenant_id, amount)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (batch_id, id)
                DO UPDATE SET
                    tenant_id = EXCLUDED.tenant_id,
                    amount = EXCLUDED.amount
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setString(1, item.batchId());
                ps.setLong(2, item.id());
                ps.setString(3, item.tenantId());
                ps.setBigDecimal(4, item.amount());
            })
            .build();
}
```

The `ON CONFLICT` clause requires an actual unique constraint/index on `(batch_id, id)` and uses PostgreSQL syntax. In some domains, `DO NOTHING` or detecting mismatches on key collision is preferable to updating; decide based on correctness requirements. A shared writer is safe only when its implementation, configuration, and dependencies support concurrent use; making the processor `@StepScope` **does not make the writer thread-safe**.

Worker Step using Spring Batch 5+:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step tenantWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<OrderRow> tenantReader,
        ItemProcessor<OrderRow, OutputOrder> tenantProcessor,
        JdbcBatchItemWriter<OutputOrder> outputWriter) {

    return new StepBuilder("tenantWorkerStep", jobRepository)
            .<OrderRow, OutputOrder>chunk(200, transactionManager)
            .reader(tenantReader)
            .processor(tenantProcessor)
            .writer(outputWriter)
            .build();
}
```

When creating the `tenantWorkerStep` bean, Spring wires the **scoped proxies** for the reader and processor into the Step configuration. When each partition executes, the proxies resolve to the concrete objects bound to that StepExecution.

### 4.6. Manager Step Coordinating Workers

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public ThreadPoolTaskExecutor tenantExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(3);
    executor.setMaxPoolSize(3);
    executor.setQueueCapacity(3);
    executor.setThreadNamePrefix("tenant-worker-");
    executor.initialize();
    return executor;
}

@Bean
public Step tenantManagerStep(
        JobRepository jobRepository,
        Step tenantWorkerStep,
        TenantPartitioner tenantPartitioner,
        ThreadPoolTaskExecutor tenantExecutor) {

    return new StepBuilder("tenantManagerStep", jobRepository)
            .partitioner(tenantWorkerStep.getName(), tenantPartitioner)
            .step(tenantWorkerStep)
            .gridSize(3)
            .taskExecutor(tenantExecutor)
            .build();
}
```

To run the code above, register `TenantPartitioner` as a bean and place `tenantManagerStep` inside a `Job`. The three tenants in the example produce three worker StepExecutions; the executor runs up to three tasks concurrently. When scaling up the number of tenants, evaluate submitted partition count, queue capacity, database connection pools, and load throttling. `gridSize` is neither a thread-safety ceiling nor a guarantee that every `Partitioner` produces only that exact number of slices.

**Transaction note:** If the reader and writer use different data sources, never assume the worker's transaction manager commits atomically across both systems. Define transaction boundaries, checkpoints, and idempotency according to your actual architecture.

## 5. Observing Bean Lifecycle Across Workers

The initialization model can be visualized as follows:

1. Spring initializes the `ApplicationContext`, building the `Job` and Step configuration with the processor proxy.
2. The manager invokes `Partitioner`, producing stable partition names and one `ExecutionContext` per partition.
3. Each worker StepExecution is bound to its context when it starts running.
4. The first time the worker invokes the proxy, Spring creates `PartitionOrderProcessor` with the `tenantId`/`factor` specific to the current StepExecution.
5. The worker calls `process(item)` repeatedly on **that same instance** within the scope of that StepExecution.
6. When the Step ends, the step-scoped bean and its lifecycle terminate; when another StepExecution runs, a different instance is created.

This flow explains why `final` fields holding partition configuration fit well: the worker never has to keep re-reading metadata elsewhere, and there is no "swap processor configuration" step between items.

**The guaranteed isolation level applies to the bean instance per StepExecution**, not to automatically creating a new transaction per processor, nor to automatically protecting static fields, application-wide caches, or shared databases.

## 6. When Should Configuration Come From the Partition vs. Job Parameters?

| Information | Appropriate Source | Reason |
| --- | --- | --- |
| Shared `batchId` of the run | `jobParameters` | Every partition reads the same snapshot and batch |
| `tenantId`, `bucketId`, `startId`, `endId` | `stepExecutionContext` | Each worker handles a distinct data slice |
| Shared immutable algorithm version | Job parameter or config frozen per job instance | Restarts must reapply the exact same rules |
| Per-tenant factor/rule | `stepExecutionContext` if locked per partition | Each processor must receive its exact rule rather than reading a singleton field |
| Read/write progress and offsets | Reader/writer checkpointing via `ExecutionContext` | Safe recovery scoped to the StepExecution |
| Transient `process()` call counts | Thread-safe metrics, if needed | For observability only, not as a business checkpoint |

You must **distinguish immutable metadata** from mutable progress. Finalized configuration can be passed into the constructor. For state that must persist, use `ExecutionContext` via proper lifecycle hooks or durable storage; fields inside a processor are lost when the process stops.

Some workers use the processor to look up tenant-specific tokens or API clients. Scope isolates instances, but **does not throttle concurrency or make underlying client libraries thread-safe**. If multiple partitions call a downstream service simultaneously, you need dedicated rate limits, bounded queues, and retry/backoff strategies.

## 7. `@StepScope` Does Not Solve All Concurrency Bugs

### 7.1. Multi-threaded Steps Still Share the Processor

Suppose there is only **one** StepExecution, yet the worker Step is configured to process chunks across 8 threads. `@StepScope` still supplies **one shared processor instance** for this StepExecution. If the processor mutates state across items, race conditions will still occur.

**Approach:** favor stateless processors; or if mutable state is genuinely required, design proper synchronization and re-evaluate throughput and correctness when chunks commit out of order. If per-group state is needed, partitioning by business key into independent StepExecutions is usually much easier to verify.

### 7.2. Singleton Dependencies Can Still Be Shared

A step-scoped processor can inject a singleton service:

```java
public final class PartitionOrderProcessor {
    private final PricingService pricingService; // May be a singleton.
    // ...
}
```

If `PricingService` holds a mutable `currentTenant` while workers call it concurrently, the bug remains. The scope of **dependent beans** must be audited according to actual usage; making one bean step-scoped does not change the scope of all dependencies it invokes.

### 7.3. Static Fields and Shared Resources Lie Outside StepScope

`static Map` instances, shared output files, overlapping DB write locks, shared connections/cursors, and message brokers are not isolated by `@StepScope`. Even when every partition gets its own processor, two partitions can still write to the same resource and contend.

### 7.4. Scope Does Not Guarantee Idempotency or Ordering

If a transaction fails, the processor can be invoked again. With partitioning or remote workers, the same item can be reprocessed after a crash or message redelivery. Having a fresh instance per StepExecution does not prevent duplicate side effects if the processor calls APIs or the writer performs out-of-transaction writes. Processing order across partitions is also not guaranteed.

**Recommendation:** keep `process()` as pure and side-effect-free as possible; confine writes to transactional writers and/or enforce idempotency by business key.

## 8. Retries, Rollbacks, and Restarts with Step-Scoped Processors

### Before Running

Lock down `batchId`, data boundaries, partition mappings, algorithm versions, and business parameters. Ensure each partition reads a deterministic, non-overlapping slice of data.

### During Processing

Within a `StepExecution`, a processor instance may serve multiple chunks. If a chunk rolls back, items in that chunk may be re-read/reprocessed depending on the reader, retry/skip settings, and transaction state. Never assume `process()` executes at most once per item.

### On Restart

JobRepository manages `StepExecution`/`ExecutionContext` state. For a partitioned Step, per-partition state determines which slices need further processing, depending on configuration and prior outcomes. **A step-scoped processor is instantiated for the current execution's StepExecution**, so internal cache/counter fields **do not automatically recover** from the previous run.

If the processor needs configuration data to reproduce results, retrieve it again from immutable job parameters, stable partition context, or a versioned configuration source. Never query "current live pricing" without freezing a version: restarting the next day could produce different outputs when the same item is reprocessed.

### Options for Mutable State

- Counters for observability: use metrics, never treat them as checkpointed state.
- Aggregations by key: use an explicit aggregation step, or DB transactions/locks with compatible partitioning; avoid ad-hoc accumulating fields.
- Read progress: let the reader checkpoint via `ItemStream` and `ExecutionContext`.
- Business state requiring recovery: persist durably and transactionally; never keep it solely in the processor.
- Re-executable side effects: use idempotency keys, unique constraints, upserts, or outboxes as fit for the architecture.

## 9. Common Errors and Symptoms

| Error | Consequence | Fix |
| --- | --- | --- |
| Forgetting `@StepScope` while using `stepExecutionContext` in a singleton bean | Wrong binding timing or inactive scope | Register a step-scoped bean and let the framework resolve it when the Step runs |
| Putting `@StepScope` on processor assuming each thread gets a fresh instance | Race condition in multi-threaded step | Recognize shared StepExecution; make logic reentrant/thread-safe |
| Injecting a step-scoped bean then manually invoking the factory method outside the container | Bypasses proxy/context and gets wrong config | Obtain the bean via Spring container and inject it normally into the Step |
| Setting a mutable `tenantId` field after creating a singleton | One partition can pick up another partition's tenant | Use constructor injection with per-partition config from StepExecutionContext |
| A singleton listener/service holds per-partition state | Configuration gets overwritten | Move state into the proper scope or pass data as parameters |
| Storing progress in processor fields | Crash loses progress; restart behaves incorrectly | Checkpoint via ItemStream/ExecutionContext or durable storage |
| Changing tenant list/hash/range on restart | Partition datasets shift | Keep mappings stable for the entire job instance |
| Processor invokes an API with side effects | Retries can invoke the API twice | Decouple side effects or add idempotency/transaction boundaries |
| Two partitions read the same record | Duplicate writes even with separate processor instances | Prove datasets are disjoint and reconcile outputs |
| Attaching every tenant's `tenantId` to all metric tags | Cardinality explodes with tenant count | Keep aggregate metrics stable; keep tenant/partition details in controlled logs |

### Note on Lifecycle Interfaces

If a processor also implements `ItemStream` or a listener like `StepExecutionListener`, verify that the Step actually **registers and invokes** the required lifecycle callbacks. With a scoped proxy or a return type declared solely as `ItemProcessor`, do not assume every extra interface is automatically detected by the Step. Depending on configuration, return a bean type exposing the right interfaces or register explicitly with `.stream(...)` / `.listener(...)` per the API in use.

Typical processors only need `ItemProcessor`; do not implement `ItemStream` just to persist temporary counters unless business requirements demand checkpointing.

## 10. Testing Step-Scoped Processors

Unit tests for `PartitionOrderProcessor` can call the constructor directly without Spring. The goal is to verify tenant logic, factors, and partition mismatch checks:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PartitionOrderProcessorTest {
    @Test
    void appliesTheFixedConfigurationAndRejectsOtherTenant() {
        var processor = new PartitionOrderProcessor(
                "shop-a", "batch-01", new BigDecimal("0.95"));

        OutputOrder result = processor.process(new OrderRow(
                7L, "shop-a", new BigDecimal("100.00")));

        assertEquals("batch-01", result.batchId());
        assertEquals("shop-a", result.tenantId());
        assertEquals(new BigDecimal("95.00"), result.amount());

        assertThrows(IllegalStateException.class, () ->
                processor.process(new OrderRow(
                        8L, "shop-b", new BigDecimal("100.00"))));
    }
}
```

The unit test above validates business logic, yet **does not prove Spring injects the right `tenantId` into each scoped bean**. You need integration tests or a Spring Batch test context running two or more `StepExecution` instances with different `ExecutionContext` values to verify each processor receives independent configuration. In projects using `spring-batch-test`, use the Step scope test utilities appropriate for your version, such as `StepScopeTestUtils`, or execute the Step via a job test.

### Recommended Test Matrix

| Scenario | Outcome to Prove |
| --- | --- |
| Single partition, single worker | Correct tenant reader; correct factor; accurate output |
| Two partitions running concurrently | No cross-contamination of `tenantId`/factor; per-tenant checksum matches baseline |
| Scaling up partition and worker counts | No lost/duplicate records; pool/API/DB not overloaded |
| Rerunning same input with a new job instance | Consistent output per configuration version |
| Restarting after mid-chunk failure | Accurate checkpoint; final output has no gaps or duplicates |
| External configuration mutated mid-job | Processing rules still use the locked snapshot/version |
| Processor throws exception on mismatched tenant | Error is observed and handled by retry/skip policy instead of silently writing bad data |
| Multi-threaded step sharing the same step-scoped processor | Scope is not mistaken for thread safety; concurrent calls remain safe if configured |

**Independent reconciliation:** compare input/output key counts, missing/duplicate records, checksums/totals per tenant, and completion status of every StepExecution. `BatchStatus.COMPLETED` is only an orchestration status, not a substitute for data verification.

### Production Observability Signals

Log worker configuration when a Step starts with `jobExecutionId`, `stepExecutionId`, partition name, `tenantId`, algorithm version, and assigned data range; be careful with sensitive data. Latency/throughput metrics broken down by `read/process/write` alongside CPU/DB utilization help pinpoint bottlenecks, though high-cardinality identifiers should not be used as tags on every time series.

There is no need to log every item to prove instance isolation; log once at worker startup and rely on reconciliation tests to verify behavior.

## 11. Pre-Production Checklist

- [ ] Every worker partition has a `StepExecution` and `ExecutionContext` matching an independent data slice.
- [ ] Keys such as `tenantId`, `bucketId`, `factor`, and `batchId` have clear names and validated data types.
- [ ] `@StepScope` is placed on beans needing late binding; proxies are injected through the Spring container.
- [ ] Verified that Step scope is not confused with thread scope; if a worker Step uses multiple threads, the processor remains thread-safe.
- [ ] Processor holds immutable partition configuration with no unprotected mutable singleton/static state.
- [ ] Dependencies such as services, clients, caches, and writers have been separately audited for thread safety.
- [ ] Configuration, snapshots, and partition mappings remain fixed across restarts.
- [ ] Reader checkpoints accurately; processor does not use temporary fields in place of durable state.
- [ ] Writer/side effects have an idempotency strategy for retries or worker re-runs.
- [ ] Tested parallel execution, intentional failures, restarts, and per-partition data reconciliation.
- [ ] Measured throughput, CPU, DB connection waits, queue waits, and error rates at expected concurrency.
- [ ] Logs and metrics are sufficient to trace back to the partition and configuration parameters during incidents.

## 12. Self-Check Questions

1. Why can a `@StepScope` processor still be **non-thread-safe** in a multi-threaded step?
2. In local partitioning, what enables two different workers to receive two distinct step-scoped processor instances?
3. When should `factor` come from `jobParameters`, and when should it come from `stepExecutionContext`?
4. A singleton `PricingService` with a mutable `currentTenant` field is injected into step-scoped processors. Does the bug still exist?
5. If a factor changes in the pricing system between the initial run and a restart, how do you guarantee reproducible output?
6. Why is matching record count insufficient to prove two partitions did not use the wrong factor? What else would you reconcile?
7. If a processor must update an external API, does scope prevent duplicate side effects on retry? What else is required?

**Remember:** `@StepScope` is a tool for **isolating beans per StepExecution and binding parameters when the Step runs**. With partitioning, it ensures each worker processor receives the proper metadata, yet it does not automatically guarantee thread safety within the same StepExecution, disjoint data slices, checkpointing, or idempotency. Lock configuration per job instance, keep processors simple, and validate via concurrent runs, retries/restarts, and output reconciliation.
