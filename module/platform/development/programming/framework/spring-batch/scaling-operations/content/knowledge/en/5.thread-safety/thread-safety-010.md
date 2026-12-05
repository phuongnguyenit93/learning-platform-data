# Bean Scopes Under Multi-Threaded Execution in Spring Batch

## Lesson Objectives

A Spring Batch application can work properly in sequential mode yet read duplicate records, write to the wrong partition, or corrupt checkpoints once a `TaskExecutor` is enabled. Often the root cause is not the business algorithm, but how beans **are created, shared, and invoked concurrently**. Placing `@StepScope` on an `ItemReader` can give each partition its own data slice, yet **does not** mean each chunk-processing thread automatically receives its own reader.

This lesson belongs to the **Thread Safety** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its focus is **bean scopes when multiple threads run concurrently**, tied to choosing among multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking. The ultimate goal is not merely higher throughput, but also guaranteeing thread safety, data correctness, retry/restart reliability, and operational cost aligned with actual system capacity.

After this lesson, you will be able to:

- Distinguish `singleton`, `prototype`, `@JobScope`, `@StepScope`, and thread-level boundaries.
- Identify which beans are actually shared per `JobExecution`, `StepExecution`, chunk thread, partition, or JVM.
- Explain why a scoped proxy does not turn a mutable bean into a thread-safe one.
- Use late binding from `JobParameters` and `StepExecutionContext` at the right scope.
- Design readers/processors/writers under local partitioning with isolated state.
- Avoid misusing `@JobScope` and thread-bound contexts in parallel steps.
- Test concurrency, fault tolerance, checkpoints, and restarts instead of checking only job completion.
- Evaluate trade-offs among instantiating more beans, synchronization, and throughput.

## 1. Scope Is a Lifecycle Boundary, Not a Thread-Safety Certificate

In Spring, **scope** answers: *how many times is a target bean created, within what lifecycle does it live, and when is it resolved?* **Thread safety** answers a different question: *if multiple threads call the same object concurrently, are data invariants preserved?*

The two questions are related, yet neither replaces the other.

For example:

~~~java
public final class CountingProcessor
        implements ItemProcessor<InputRow, OutputRow> {

    private long processed;

    @Override
    public OutputRow process(InputRow row) {
        processed++; // non-atomic read-modify-write operation
        return new OutputRow(row.id(), row.amountCents());
    }

    public long processedCount() {
        return processed;
    }
}
~~~

If one `CountingProcessor` instance runs on a single thread, `processed` faces little race risk. Yet if the same instance is used by four chunk threads, `processed++` increments can overwrite one another. Adding `@StepScope` **does not solve** the issue if all four threads belong to **the same `StepExecution`**.

Conversely, an immutable and stateless processor can safely run as a singleton bean:

~~~java
@Component
public final class AmountProcessor
        implements ItemProcessor<InputRow, OutputRow> {

    @Override
    public OutputRow process(InputRow row) {
        return new OutputRow(row.id(), row.amountCents());
    }
}
~~~

`InputRow` and `OutputRow` in this example are hypothetical application DTOs/records. The safety of the second processor also depends on referencing no unsafe SDKs or mutable singletons.

**Foundational rule:** evaluate **scope + actual state + concurrent threads/`StepExecution`s + transactions and external side effects**.

## 2. Map of Spring Batch Execution Scopes

Before choosing annotations, visualize the execution hierarchy:

~~~mermaid
flowchart TB
    J["JobExecution 501"]
    J --> S1["StepExecution A"]
    J --> S2["StepExecution B"]
    S1 --> C1["Chunk thread 1"]
    S1 --> C2["Chunk thread 2"]
    S2 --> C3["Chunk thread 3"]
    S2 --> C4["Chunk thread 4"]
    C1 --> R1["Reader/Processor/Writer accessed"]
    C2 --> R1
    C3 --> R2["Different target bean if @StepScope"]
    C4 --> R2
~~~

This diagram illustrates two `StepExecution`s, each with two chunk threads. In practice, configurations often avoid enabling multi-threading inside a worker step; the diagram separates both concurrency levels to highlight the difference.

- **`JobInstance`:** logical identity of a batch job with its identifying `JobParameters`.
- **`JobExecution`:** a single execution attempt of a `JobInstance`; restarts create new `JobExecution`s.
- **`StepExecution`:** a single step run within a `JobExecution`; in partitioning, each partition usually has its own `StepExecution`.
- **Chunk thread:** a thread processing a chunk; multiple threads may exist within one `StepExecution` when the step uses a `TaskExecutor`.
- **JVM/process:** heap boundary. Separate JVMs do not share Java objects, even when sharing a database, broker, or API.

These concepts yield the practical question: **which executions and threads share a mutable instance?**

## 3. Common Spring Scopes

| Scope | Target bean boundary | Thread-safe by default? | Notes in Spring Batch |
| --- | --- | --- | --- |
| **Singleton** (default) | One target bean per Spring application context | **No** | May serve multiple steps, threads, or partitions in the same JVM |
| **Prototype** | A new target each time the container is asked for the bean | **No** | Injecting directly into a singleton usually creates only one instance at injection time |
| **Step scope** (`@StepScope`) | One target per accessing `StepExecution` | **No** | Can still be shared across chunk threads of the same `StepExecution` |
| **Job scope** (`@JobScope`) | One target per `JobExecution` | **No** | Avoid casual use in multi-threaded/partitioned steps; context is thread-bound |
| **Thread scope** (`SimpleThreadScope`) | Per Java thread when registered and used | **No** | Not registered by default; thread pools reuse threads and leak state easily |
| **Request/session scope** | Per web request/session | **No** | Typically unsuitable for background batch jobs |

**Critical note on `@JobScope`:** Spring Batch documentation points out practical limitations of job-scoped beans in multi-threaded or partitioned steps because the framework does not control every spawned thread to set up job context properly. Therefore, do not rely on `@JobScope` to share state across worker threads.

**Note on `@StepScope`:** its boundary is **`StepExecution`**, not a thread. It is useful for a reader reading a partition's `stepExecutionContext`, yet does not replace thread-safe design when that `StepExecution` itself processes multiple chunks concurrently.

## 4. Singleton: Simple, Yet Shared Across the Entire `ApplicationContext`

By default, beans created with `@Component`, `@Service`, or `@Bean` in Spring are singletons. That means one bean **per Spring `ApplicationContext`**, not one global instance across all JVMs.

Unsafe example:

~~~java
@Service
public class UnsafeNormalizationService {
    private final StringBuilder buffer = new StringBuilder();

    public String normalize(String input) {
        buffer.setLength(0);
        buffer.append(input.trim().toLowerCase());
        return buffer.toString();
    }
}
~~~

If a singleton `ItemProcessor` or multiple scoped processors inject this service, all use **the exact same `StringBuilder` in the JVM**. Making the processor `@StepScope` is insufficient if `UnsafeNormalizationService` remains a mutable singleton.

A simpler improvement:

~~~java
@Service
public class StatelessNormalizationService {
    public String normalize(String input) {
        return input.trim().toLowerCase(java.util.Locale.ROOT);
    }
}
~~~

Do not store mutable buffers across calls. When code relies on third-party libraries, inspect **the entire dependency graph**, including caches, formatters, parsers, callbacks, SDK clients, and request builders.

### Which Singletons Are Safe to Share?

A stateless/immutable bean or a client with a **clear thread-safe contract** usually works well as a singleton. Still, verify:

1. Any mutable fields have proper concurrency controls or are never mutated after configuration.
2. Parameters and return values remain request-specific and are not shared outside their scope.
3. `close()`, `reset()`, `refreshToken()`, or reconfiguration do not run concurrently outside the contract.
4. DB/API side effects still enforce appropriate atomicity and idempotency rules.

**Singleton does not mean wrong**; it simply puts the burden of verifying concurrent access front and center.

## 5. Prototype: A New Target per Bean Lookup, Not per Thread

`@Scope("prototype")` is frequently misunderstood as "each worker thread gets an instance." In reality, a prototype bean is instantiated whenever the container **resolves/retrieves the bean**, not each time a method is called.

Example:

~~~java
@Configuration
class ParserConfiguration {

    @Bean
    @Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
    LegacyParser legacyParser() {
        return new LegacyParser();
    }
}

@Service
class UnsafeAdapter {
    private final LegacyParser parser;

    UnsafeAdapter(LegacyParser parser) {
        this.parser = parser;
    }

    // Singleton adapter holds the same parser injected initially.
    String parse(String line) {
        return parser.parse(line);
    }
}
~~~

`LegacyParser` is a hypothetical non-thread-safe dependency. Even though the parser bean is declared prototype, when **injected once into singleton `UnsafeAdapter`**, that single instance is retained and shared across calls. The scope annotation does not re-create the parser on each `parse()` call.

### Obtaining a Prototype per Use

Use `ObjectProvider` when creating a new instance each time is the intended design:

~~~java
@Service
class PerCallAdapter {
    private final ObjectProvider<LegacyParser> parsers;

    PerCallAdapter(ObjectProvider<LegacyParser> parsers) {
        this.parsers = parsers;
    }

    String parse(String line) {
        LegacyParser parser = parsers.getObject();
        return parser.parse(line);
    }
}
~~~

Here, `getObject()` asks the container to resolve a fresh prototype **on every parse**. That isolates mutable parser state provided the parser does not inject another unsafe singleton internally.

**Trade-off:** instantiating a parser per item can be costly in CPU and allocation/GC. If each item is a lightweight line, millions of parser allocations can reduce throughput. Measure before putting this on a *hot path*.

**Lifecycle:** Spring does not automatically manage full destruction of each prototype after handing it to callers; if the parser holds file handles, sessions, native buffers, or connections, the application must close/release resources per library contracts.

## 6. How `@StepScope` and Scoped Proxies Actually Work

`@StepScope` provides a bean bound to the execution context of the **active `StepExecution`**. Spring Batch typically creates a proxy so a higher-level singleton bean can receive a reference to the scoped bean before the step actually runs.

~~~mermaid
flowchart LR
    A["Singleton step configuration"] --> P["Scoped proxy"]
    P --> S["Current StepExecution"]
    S --> T["Step's target reader/processor"]
~~~

Common points of confusion:

- **The proxy may be injected once** and shared as a reference object.
- **The target behind the proxy** is resolved according to the active `StepExecution`.
- **Within the same `StepExecution`**, chunk threads can hit **the same target**.
- **Across different `StepExecution`s**, such as two partitions, `@StepScope` targets are distinct.
- The proxy **does not lock**, does not copy objects per item, and does not magically turn an unsafe object thread-safe.

### Late Binding

A scoped reader learns its data range only when the job executes. You can inject:

~~~java
@Value("#{stepExecutionContext['minIdInclusive']}")
Long minId;

@Value("#{stepExecutionContext['maxIdExclusive']}")
Long maxExclusive;

@Value("#{jobParameters['businessDate']}")
String businessDate;
~~~

This retrieves values from step execution context rather than at application startup. For `JobParameters`, data types and parsing must align with your Spring Batch version.

Input keys must be populated by the manager/partitioner and stay stable across restarts. If a key is missing, the bean should **fail fast with a clear error**, rather than silently defaulting to a range that risks duplicate writes.

## 7. `@StepScope` in a Multi-threaded Step: The Most Common Trap

Consider a multi-threaded step with a `TaskExecutor`: four chunks run concurrently on separate threads, yet under **a single `StepExecution`**.

~~~mermaid
flowchart TB
    S["StepExecution: importStep #204"]
    S --> P["Single scoped proxy"]
    P --> T["Single @StepScope ItemReader target"]
    A["Thread 1"] --> P
    B["Thread 2"] --> P
    C["Thread 3"] --> P
    D["Thread 4"] --> P
~~~

If the target `ItemReader` holds a mutable cursor, file position, or buffer, all four threads can still contend on that state.

Misleading example:

~~~java
@Bean
@StepScope
public ItemReader<Order> statefulReader(...) {
    return new SomeStatefulReader(...);
}
~~~

Merely adding `@StepScope` does not give four threads four separate `SomeStatefulReader`s. Likewise, putting `@StepScope` on a processor wrapping a mutable SDK does not eliminate races across chunk threads of the same step.

### Ordering and Checkpoints

A multi-threaded step can process and commit chunks out of initial read order. A reader guarded by `synchronized read()` avoids concurrent cursor mutations, yet **does not prove** checkpoints stay accurate when a later chunk finishes before an earlier one.

If a reader only supports sequential position recovery, verify documentation and test restarts directly; sometimes you must pick a different architecture or intentionally disable state saving with explicit trade-offs. Never turn off checkpointing just to silence a concurrency exception without designing safe replay handling.

**Conclusion:** if a reader tracks a mutable read position and requires strict restartability, **partitioning with independent range-bound readers** is usually far easier to reason about than sharing one reader across chunk threads.

## 8. `@StepScope` in Local Partitioning: One Target per Partition

In local partitioning, the manager splits data into multiple partitions, each typically represented by a dedicated `StepExecution`. When the worker step declares a `@StepScope` reader, partitions receive separate reader targets with their own inputs.

~~~mermaid
flowchart TB
    M["Manager Step"]
    M --> A["Partition A: StepExecution A"]
    M --> B["Partition B: StepExecution B"]
    M --> C["Partition C: StepExecution C"]
    A --> RA["Reader @StepScope A"]
    B --> RB["Reader @StepScope B"]
    C --> RC["Reader @StepScope C"]
    RA --> DB[("Data source")]
    RB --> DB
    RC --> DB
~~~

This is a major advantage: each reader gets its own cursor, SQL range, and checkpoint. Several conditions remain mandatory:

- `Partitioner` assigns **non-overlapping data domains**.
- Partition names and high-watermarks remain stable when restarting the same `JobInstance`.
- Worker steps do not quietly turn on multi-threading inside each partition when the reader is unsafe.
- Any singletons injected by reader/processor/writer must still be thread-safe.
- The `DataSource`/DB can handle total concurrent connections and queries.
- Two partitions never write the same business key unless atomic/idempotent handling is in place.

**Grid size is not the actual thread count.** You can create 16 partitions while the `TaskExecutor` has only four threads. This aids load balancing while increasing `StepExecution` count and metadata overhead.

## 9. Complete Example: Local Partitioning with `@StepScope` Reader

Problem: read the `orders` table by ID and write summaries into `order_summary`. Each partition owns a dedicated reader, processing chunks **sequentially inside the worker step**; only **partitions** run in parallel. The example illustrates Java 17, Spring Batch 5.x, PostgreSQL, and a preconfigured `JobRepository`/transaction manager.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class PartitionedOrdersConfiguration {

    public record Order(long id, long amountCents) {}

    @Bean
    public Partitioner ordersPartitioner() {
        return gridSize -> {
            long firstId = 1L;
            long maxExclusive = 1_000_001L;
            int count = Math.max(1, gridSize);
            long width = (maxExclusive - firstId + count - 1L) / count;

            Map<String, ExecutionContext> partitions =
                    new LinkedHashMap<>();

            for (int index = 0; index < count; index++) {
                long from = firstId + index * width;
                if (from >= maxExclusive) {
                    break;
                }
                long to = Math.min(from + width, maxExclusive);

                ExecutionContext input = new ExecutionContext();
                input.putLong("minIdInclusive", from);
                input.putLong("maxIdExclusive", to);

                partitions.put("orders-part-" + index, input);
            }
            return partitions;
        };
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<Order> partitionOrderReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minIdInclusive']}")
                    Long minId,
            @Value("#{stepExecutionContext['maxIdExclusive']}")
                    Long maxExclusive) {

        if (minId == null || maxExclusive == null
                || minId >= maxExclusive) {
            throw new IllegalArgumentException(
                    "Partition ID range must be valid");
        }

        return new JdbcCursorItemReaderBuilder<Order>()
                .name("partitionOrderReader")
                .dataSource(dataSource)
                .sql("""
                     SELECT id, amount_cents
                     FROM orders
                     WHERE id >= ? AND id < ?
                     ORDER BY id
                     """)
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxExclusive);
                })
                .rowMapper((rs, rowNum) -> new Order(
                        rs.getLong("id"),
                        rs.getLong("amount_cents")))
                .saveState(true)
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<Order> orderWriter(
            DataSource dataSource) {

        return new JdbcBatchItemWriterBuilder<Order>()
                .dataSource(dataSource)
                .sql("""
                     INSERT INTO order_summary (order_id, amount_cents)
                     VALUES (?, ?)
                     ON CONFLICT (order_id)
                     DO UPDATE SET
                         amount_cents = EXCLUDED.amount_cents
                     """)
                .itemPreparedStatementSetter((item, ps) -> {
                    ps.setLong(1, item.id());
                    ps.setLong(2, item.amountCents());
                })
                .build();
    }

    @Bean
    public Step partitionWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<Order> partitionOrderReader,
            JdbcBatchItemWriter<Order> orderWriter) {

        return new StepBuilder("partitionWorkerStep", jobRepository)
                .<Order, Order>chunk(250, transactionManager)
                .reader(partitionOrderReader)
                .writer(orderWriter)
                .build();
    }

    @Bean
    public TaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("partition-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step ordersManagerStep(
            JobRepository jobRepository,
            Partitioner ordersPartitioner,
            @Qualifier("partitionWorkerStep")
                    Step partitionWorkerStep,
            @Qualifier("partitionExecutor")
                    TaskExecutor partitionExecutor) {

        return new StepBuilder("ordersManagerStep", jobRepository)
                .partitioner("partitionWorkerStep", ordersPartitioner)
                .step(partitionWorkerStep)
                .gridSize(8)
                .taskExecutor(partitionExecutor)
                .build();
    }
}
~~~

### Reading the Code by Scope

1. `ordersManagerStep` orchestrates up to eight partitions via `gridSize(8)` hint to the `Partitioner`, while the executor runs four worker threads.
2. `ordersPartitioner` creates eight ID ranges and places the key pairs in `ExecutionContext`.
3. Each partition gets its own `StepExecution` and reuses `partitionWorkerStep` as the step definition.
4. `partitionOrderReader` is a **dedicated `@StepScope` target per `StepExecution`**, receiving its ID range at execution time.
5. `orderWriter` is configured as a singleton; verify the writer and infrastructure support concurrent use per contract. A JDBC batch writer keeping no undocumented mutable per-partition state can be shared when properly configured; otherwise use a separate instance/step scope or a safe adapter.
6. The worker step does not call `.taskExecutor(...)`, meaning this example does not enable multiple chunk threads inside **the same** `StepExecution`.

**Scope of the example:** the code omits `Job` definition, `DataSource`/`JobRepository` infrastructure, and schema migrations; `ON CONFLICT` is PostgreSQL syntax requiring a `UNIQUE`/primary key on `order_id`. Input `1..1,000,000` is fixed for explanation; in production, establish a valid business cutoff/snapshot and keep it stable on restart. Reader cursor opening, transaction resources, and driver behavior must be verified in a real environment.

### Why Does the `@Bean` Method Return `JdbcCursorItemReader`?

When using Java config for a step-scoped `ItemStream`, **declare a concrete return type or at least a type exposing the `ItemStream` contract** so Spring Batch detects `open/update/close` callbacks. Returning an overly generic type that hides `ItemStream` can prevent the framework from registering lifecycle hooks properly.

The problem does not end at `@StepScope`: still test crash/restart scenarios and verify the writer is idempotent to avoid duplicating records.

## 10. Bean Scopes When Using Parallel Steps

In a job with multiple flows running concurrently, each flow typically owns distinct `StepExecution`s. **Singleton Spring beans** shared by those flows still have only one target per `ApplicationContext`.

Example:

~~~mermaid
flowchart TB
    J["Shared JobExecution"]
    J --> S["Split flow"]
    S --> A["Flow A: StepExecution A"]
    S --> B["Flow B: StepExecution B"]
    A --> P1["Processor @StepScope A"]
    B --> P2["Processor @StepScope B"]
    P1 --> SDK["Singleton external SDK"]
    P2 --> SDK
~~~

`@StepScope` separates the two processor targets, yet **the underlying singleton SDK remains one instance**. If the SDK keeps a mutable request builder or parser, Flows A and B can race on its state.

If two flows must update the same summary row, scope does not solve database atomicity either. Use appropriate transactions, data ownership boundaries, optimistic locking, or controlled merges.

**When using `@JobScope`:** both steps within the same `JobExecution` point to the same job-scoped target. Given thread-bound context issues and multi-threaded/partitioned step restrictions, **do not use `@JobScope` as a shared mutable state container across parallel flows**.

## 11. Remote Partitioning: Each JVM Has Its Own Scope Container

In remote partitioning, manager and workers run in separate JVMs/processes. Spring scopes live inside **each JVM's `ApplicationContext`**; a manager singleton is not the same Java object as a worker singleton.

~~~mermaid
flowchart TB
    M["Manager JVM"]
    M --> Q[["Partition request via message"]]
    Q --> W1["Worker JVM 1"]
    Q --> W2["Worker JVM 2"]
    W1 --> A["Singleton SDK in JVM 1"]
    W2 --> B["Singleton SDK in JVM 2"]
    W1 --> S1["StepExecution A → Reader A"]
    W2 --> S2["StepExecution B → Reader B"]
    S1 --> DB[("Shared DB")]
    S2 --> DB
~~~

Although heaps are not shared across JVMs, workers can still:

- Write to the same table/index or business key.
- Compete for database connections and API quotas.
- Share a filesystem/network mount with external state.
- Run multiple partitions concurrently **inside the same worker JVM**, causing that worker's singletons to be shared across `StepExecution`s.

Therefore, **never equate "multi-process" with "no concurrency issues."**

### Scope and Distributed Inputs

In remote partitioning, the manager creates `StepExecution`s and `ExecutionContext`s for each partition. Workers use `JobExplorer`/`JobRepository` and appropriate handlers to locate their work, and `@StepScope` beans resolve inputs on the worker.

For clean restarts, partition names, context keys, and snapshots/high-watermarks must stay deterministic. Never rely on pod names, message arrival order, or replica counts to guess data ranges.

## 12. Remote Chunking: Is Scope Evaluated on Manager or Worker?

Remote chunking differs from remote partitioning: the manager typically reads and creates chunks, while workers receive chunks over messaging to process/write. Scopes are still determined by the actual Spring Batch lifecycle on **each side**.

Points to check:

- The manager's reader may run within one `StepExecution`; read concurrency follows the manager's setup.
- A worker handling multiple messages can reuse the same singleton processor/writer.
- A worker JVM may process multiple chunks/requests concurrently depending on listener/container concurrency.
- Objects arriving from messages are freshly deserialized; coming from a broker does not make every recreated object thread-safe.
- Message reply/ack, DB commits, retries, and checkpoints do not automatically share one transaction.

**`@StepScope` on a worker bean only makes sense when the framework actually establishes a `StepExecution` context on that calling thread.** Do not assume remote chunking provides per-partition worker `StepExecution`s and inputs identically to remote partitioning.

## 13. `@JobScope`: Right for Job-Wide State, Not a Cross-Thread Lock

A job-scoped bean normally serves one target per `JobExecution`, such as configuration, parameters, or a resource created for the whole run.

~~~java
@Bean
@JobScope
public JobInputDescriptor jobInputDescriptor(
        @Value("#{jobParameters['businessDate']}")
        String businessDate) {

    return new JobInputDescriptor(businessDate);
}
~~~

This example assumes `JobInputDescriptor` is immutable and the framework supports job scope as configured. Yet in multi-threaded/partitioned steps:

- Job context is typically bound to the executing thread by framework hooks.
- The framework cannot always prepare that context on threads spawned by application code or partitioning.
- Accessing a job-scoped target from a thread lacking active job context can fail or behave unexpectedly.
- Even when access succeeds, having one target per `JobExecution` does **not** make mutable state thread-safe.

**Recommendation:** do not use `@JobScope` to pass mutable state across worker threads/partitions. Place needed inputs in `JobParameters`, pass specific parameters into `StepExecutionContext` at the manager, or configure `@StepScope` readers per execution. When durable shared state is required, design explicit storage/transactions with correctness and restartability.

## 14. Thread Scope and `ThreadLocal`: Why Neither Is the Default Solution

Spring provides `SimpleThreadScope`, yet it is **not** automatically registered in every Spring Batch application. Registering it manually to create one bean per Java thread often sounds appealing, until you factor in thread pools.

~~~mermaid
flowchart LR
    P["Executor thread #7"] --> A["Partition A / Today's job"]
    A --> B["Leftover thread-local SDK state"]
    P --> C["Partition B / Tomorrow's job"]
    B --> C
~~~

Executors routinely **reuse threads**. Consequently:

- A thread running a later partition can retain state from an earlier partition.
- `ThreadLocal` is not automatically cleared when a chunk, `StepExecution`, or `JobExecution` ends.
- Resources held in `ThreadLocal` can outlive their intended lifecycle and leak heap or connections.
- Async callbacks can hop threads, losing `ThreadLocal` or carrying stale state.
- There is no automatic checkpoint/restart for thread-bound state.

If `ThreadLocal` is unavoidable, enforce `try/finally` `remove()`, document ownership, and test thread reuse. However, if a resource carries per-partition business parameters, **`StepExecutionContext` + `@StepScope`** is usually the cleaner expression.

`SimpleThreadScope` also does not automatically invoke destruction callbacks like some other scopes; do not treat it as a complete lifecycle manager for closeable connections/sessions.

## 15. Self-Spawned Threads and Async Callbacks Can Lose Step Context

`@StepScope` relies on an active `StepExecution` context. Spring Batch's built-in step execution differs from spawning arbitrary threads inside a processor.

Example that should not be assumed safe:

~~~java
public OutputRow process(InputRow item) {
    CompletableFuture.supplyAsync(() -> {
        // No StepExecution context by default in the new thread.
        // Do not blindly access a @StepScope proxy here.
        return scopedService.enrich(item);
    });
    return new OutputRow(item.id(), item.amountCents());
}
~~~

Beyond context loss, this snippet has a design flaw: **it does not wait for the `CompletableFuture` to finish before returning output**; the chunk can commit before the side task finishes. If that task calls external APIs, retries/restarts and idempotency become much harder to control.

### How to Handle It

- Prefer Spring Batch-managed parallelism models when applicable.
- Never invoke scoped proxies from arbitrary threads without verifying valid context propagation.
- Never manually bind `StepExecution` context solely to bypass scope errors unless you fully understand its lifecycle, transactions, and cleanup.
- When async work is truly necessary, pass **minimal immutable data** into the task, enforce completion before commit, and handle errors and side effects explicitly.
- To give work its own checkpoint, model it as a separate step/partition rather than an ad-hoc background thread.

**Propagating one context to a thread does not automatically propagate DB transactions, JDBC `Connection`s, MDC, security contexts, or every `ThreadLocal`.** Each context has its own mechanism; never assume one wrapper covers them all.

## 16. Choosing Scopes for Readers, Processors, and Writers

A solid configuration **varies by component type**, rather than slapping `@StepScope` onto every batch bean.

| Component | When is singleton reasonable? | When is `@StepScope`/per-call reasonable? |
| --- | --- | --- |
| **`ItemReader`** | Only if stateless or explicitly safe for concurrent sharing and restarts | Partitioned readers with cursors/ranges usually need `@StepScope` |
| **`ItemProcessor`** | Stateless mapping, immutable input/output, thread-safe dependencies | Per-`StepExecution` config/state; mutable SDKs must be isolated to match actual concurrency |
| **`ItemWriter`** | Writers with proper concurrency contracts and no unsafe shared mutable buffers | Writers tracking per-partition state, separate output files, separate sessions, or bound context |
| **`StepExecutionListener`** | Stateless logic keeping no shared timestamps across executions | If holding per-`StepExecution` state, isolate state or use appropriate scope |
| **SDK client** | Official API allows concurrent reuse with centralized lifecycle | Unsafe clients, mutable requests/sessions, or per-context credentials |
| **Configuration descriptor** | Immutable and execution-independent | Values from `JobParameters`/`StepExecutionContext` late-bound at the right scope |

**For restartable readers**, even with isolated scoped targets, ensure the framework recognizes `ItemStream` to invoke `open/update/close` and save checkpoints. Declaring overly broad bean return types can hide `ItemStream` callback registration. Use a concrete return type or an interface extending `ItemStream` as shown in the JDBC example above.

**For singleton writers**, check thread safety of both the writer and every resource it calls. Some writers hold no fields themselves yet share a mutable request builder or formatter internally; the writer's own scope does not tell the whole story.

## 17. Do Not Change Bean Scope to Fix Broken Transaction Boundaries

Some bugs look like thread-safety issues when the true root cause is business atomicity.

Suppose two partitions read different orders yet both increment the same `daily_total` row via read–modify–write:

~~~mermaid
sequenceDiagram
    participant A as Partition A
    participant DB as Database
    participant B as Partition B
    A->>DB: SELECT total = 1000
    B->>DB: SELECT total = 1000
    A->>DB: UPDATE total = 1100
    B->>DB: UPDATE total = 1100
    Note over A,B: Expected result is 1200
~~~

Creating separate `@StepScope` readers and writers will not fix a **lost update** in the DB. You need:

- Atomic SQL updates with proper semantics.
- Isolation levels and optimistic or pessimistic locking where required.
- Partition ownership by business key to avoid overlap.
- Writing per-partition intermediate results and aggregating in a final step.
- Idempotent writers and explicit transaction boundaries.

Bean scope governs **Java object lifecycles**; data correctness across multiple workers or JVMs must be enforced by **the business data model and shared resource concurrency controls**.

## 18. Lifecycle Checklist: Creation, Open, Update, Close, and Restart

A stateful bean used by a reader or writer does more than just initialize. Check the full chain:

~~~mermaid
flowchart LR
    A["Target bean resolved"] --> B["ItemStream.open"]
    B --> C["read/process/write chunk"]
    C --> D["ItemStream.update / checkpoint"]
    D --> E["commit"]
    E -. "next chunks" .-> C
    E --> F["ItemStream.close"]
~~~

This diagram illustrates logical flow; exact callback/transaction ordering depends on Spring Batch and configuration. `ItemStream.update` is a framework callback to sync checkpoint state and should not be assumed to run only after DB commit.

### Questions to Verify

1. **Along which boundary** is the stateful bean created once?
2. Who calls `open()`, and how many times is it called on the same target?
3. If two chunk threads share a reader, are `read`/`update` calls compatible?
4. On rollback, does reader state still match committed data?
5. On restart, is `ExecutionContext` restored for the right `StepExecution`?
6. Can `close()` disrupt another thread still using the target?
7. Do external resources require closing/cleanup independently of the scoped bean?
8. If the bean is prototype-scoped, who handles destruction callbacks?

**Never set `saveState(false)` merely to silence a checkpoint exception** without explicitly accepting the loss of state-based restartability; depending on the reader and pipeline, that can cause re-reading or missing data after failures.

## 19. Testing Scope with Evidence, Not Annotations

A unit test running a processor on one thread **does not** verify Spring container scoping. To test real behavior, run the actual topology.

### 19.1. Verifying How Many Targets Are Created per `StepExecution`

You can use a hypothetical diagnostic class capturing `instanceId` at construction:

~~~java
public final class TaggedProcessor
        implements ItemProcessor<InputRow, OutputRow> {

    private final String instanceId =
            java.util.UUID.randomUUID().toString();

    @Override
    public OutputRow process(InputRow input) {
        // In tests: log stepExecutionId, thread name, instanceId.
        return new OutputRow(input.id(), input.amountCents());
    }

    public String instanceId() {
        return instanceId;
    }
}
~~~

Register `TaggedProcessor` with `@StepScope` and observe:

- **Multi-threaded step:** multiple chunk threads in one `StepExecution` can observe **the same target `instanceId`**.
- **Local partitioning:** independent partition `StepExecution`s observe **distinct `instanceId`s**.
- **Remote partitioning:** targets reside inside worker JVMs; still check how many concurrent `StepExecution`s run inside that JVM.

Do not merely log `System.identityHashCode` of the **scoped proxy** to count targets: the proxy can be one shared reference object while underlying targets differ per context.

### 19.2. Stress-Testing the Actual Shared Object

If a target holds mutable state, use `ExecutorService`/JUnit or a Spring Batch integration test to drive concurrent access and reconcile every business key.

Example testing a stateless mapper:

~~~java
@Test
void parallelMappingKeepsEveryBusinessKey() throws Exception {
    int tasks = 2_000;
    ExecutorService executor = Executors.newFixedThreadPool(8);
    StatelessOrderMapper mapper = new StatelessOrderMapper();

    try {
        List<Future<OutputRow>> results = new ArrayList<>();
        for (int i = 0; i < tasks; i++) {
            final long id = i;
            results.add(executor.submit(() ->
                    mapper.map(new InputRow(id, id * 100L))));
        }

        for (int i = 0; i < tasks; i++) {
            OutputRow row = results.get(i).get(20, TimeUnit.SECONDS);
            assertEquals(i, row.id());
            assertEquals(i * 100L, row.amountCents());
        }
    } finally {
        executor.shutdownNow();
    }
}
~~~

Assume JUnit 5, imports, and mapper/DTO types are present; the code uses a single mapper instance deliberately to exercise **concurrent use**. This test does not cover scoped proxies, DB transactions, or restarts; supplement it with integration tests running real jobs/partitions.

### 19.3. Testing Scopes Inside the Container

A valuable integration test should:

1. Launch two `StepExecution`s with two distinct `ExecutionContext`s.
2. Record the `instanceId` on the **target** reader/processor for each `StepExecution`.
3. Verify targets do not share cursors/ranges unintentionally.
4. Run a separate multi-threaded step test proving `@StepScope` does **not** create one target per thread.
5. Inject mid-chunk failures and restart, checking for zero missing/duplicate business keys.
6. Monitor resource closing and connection pools for zero leaks on completion or failure.

A passing test provides evidence for the tested configuration, **not proof of thread safety across every interleaving or dependency version**.

## 20. Choosing a Scaling Model Instead of Hacking State with Scopes

Each scaling model brings its own state-sharing trade-offs:

| Need | Model to consider | Scope/thread-safety proof needed |
| --- | --- | --- |
| Spare CPU, stateless processor, concurrency-safe reader | Multi-threaded step | Stateless singletons work well; `@StepScope` does not split by chunk thread |
| Independent flows with separate inputs/outputs | Parallel steps | Separate `@StepScope` per `StepExecution`; singleton dependencies may be shared |
| Stateful reader, data splittable by ID/file/tenant | Local partitioning | `@StepScope` reader per partition, separate `StepExecution` |
| Single JVM lacks CPU/RAM, partitions have stable inputs | Remote partitioning | `@StepScope` per `StepExecution` in worker JVM; durable inputs/contexts and restarts |
| Manager reads fast, processing/writing is heavy | Remote chunking | Worker may handle concurrent messages; check in-JVM component concurrency |
| Unsafe SDK, too expensive to instantiate per call | Adapter/pool or swap library | Bounded locks/pools; measure throughput |
| Target resource already saturated | Optimize SQL/writer/quotas first | Scopes do not remove DB locks or rate limits |

**Simple principle:** whenever possible, prefer **stateless/immutable beans**. When partition-isolated state is required, use the corresponding scope. When an exclusive instance per invocation is needed, use a factory/prototype with explicit lifecycle control. Never use scope to mask an unverified concurrency contract.

## 21. Measuring Throughput After Changing Scopes

Moving from a singleton SDK to per-call or per-`StepExecution` instances can fix races, yet carries costs:

- **CPU:** instantiating new parsers/SDKs/connections.
- **Heap and GC:** more objects or large buffers.
- **Connection pools:** each instance may open dedicated resources.
- **Metadata:** many partitions create many `StepExecution`/`ExecutionContext` rows.
- **Lock contention:** synchronized wrappers can force threads to queue behind one object.
- **Startup latency:** scoped targets initialize when `StepExecution` runs rather than at app boot.

An intuitive throughput model:

\[
R_{\mathrm{end-to-end}}
\leq \min(R_{\mathrm{read}},R_{\mathrm{process}},R_{\mathrm{write}})
\]

Throughputs must be expressed in equivalent input/output units; if the processor filters items, account for the conversion ratio before comparing. Adding processor instances helps only when processing is the bottleneck and source/target DBs still have headroom.

### Illustrative Hypothetical Benchmark

| Configuration | Throughput | Data accuracy | Notes |
| --- | ---: | --- | --- |
| Sequential step, stateful singleton | 3,500 items/s | PASS | Baseline |
| 8 chunk threads, stateful singleton | 10,800 items/s | **FAIL** | Races, mixed outputs |
| 8 chunk threads, synchronized adapter | 4,200 items/s | PASS | Lock bottleneck |
| 4 local partitions, `@StepScope` reader, stateless processor | 8,100 items/s | PASS | Isolated `StepExecution`s |
| 8 local partitions, per-partition SDK processor | 9,000 items/s | PASS | Approaching DB ceiling |

All figures are **hypothetical for analytical practice**, not Spring Batch benchmarks. Never pick the 10,800 items/s option when outputs are wrong. Once throughput satisfies the SLA, choose the simpler or lower-resource model instead of always adding more workers.

### What to Observe

Log `JobExecution` ID, `StepExecution` ID, partition name, thread name, and target `instanceId` during test runs; avoid turning high-cardinality IDs into metric labels. Track `readCount`, `writeCount`, `rollbackCount`, chunk latency, heap/GC, connection waits, DB locks, and exact business-key counts.

## 22. Real-World Scenario: 6 Million Invoices, Two Levels of Concurrency

A system must process **6 million invoices** and persist normalized statuses within **20 minutes**. Minimum ideal input throughput:

\[
R_{\mathrm{required}}=
\frac{6,000,000}{20\times60}
=5,000\ \mathrm{items/s}
\]

The processor normalizes product codes using a legacy SDK containing a mutable buffer, while the reader uses a checkpointed JDBC cursor. Initially, the sequential job is accurate yet misses the SLA.

### Experiment A — Adding `TaskExecutor`

The team switches the step to eight chunk threads while still injecting a singleton reader and legacy SDK. Throughput rises, yet duplicate IDs and normalized values from other items occasionally appear; the job can still report `COMPLETED`. Adding `@StepScope` to the reader **does not fix the root cause** because all chunk threads share the same `StepExecution`.

### Experiment B — Using `synchronized`

The team guards all calls to the SDK and reader with locks. Outputs improve in tests, yet threads stall on hot locks; throughput stays low, and out-of-order checkpoints remain unproven for restarts.

### Experiment C — Local Partitioning

Data is snapshotted, split into 16 ID partitions, and run on four worker threads. Each worker `StepExecution` has:

- A `@StepScope` `JdbcCursorItemReader` reading its own ID range.
- A `@StepScope` processor creating a separate mutable SDK per partition.
- A worker step processing chunks sequentially inside each `StepExecution`.
- A writer idempotent by business key, committing per chunk transaction.

This setup achieves roughly 6,800 items/s in **hypothetical** measurements, clearing the 5,000 items/s minimum. Increasing to eight workers reaches only 7,100 items/s while DB lock waits climb; the team keeps four workers for operational headroom.

### Experiment D — Failure/Restart

The team kills a worker mid-chunk and restarts the same `JobInstance`. Reconciliation verifies:

1. All 6 million valid inputs are covered exactly once by business key.
2. Partitions do not overlap; snapshots and partition names stay identical.
3. Uncommitted chunks reprocess safely.
4. No duplicates or mismatched normalization codes appear after restart.
5. No SDK resources, cursors, or connections leak when `StepExecution` finishes.

**Lesson:** changing scope helps only when it matches **execution boundaries**. Choosing local partitioning not only boosted throughput, but also gave reader and SDK state clear owners.

## 23. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "`@StepScope` means one bean per thread." | **False**: the target binds to `StepExecution`; multiple chunk threads can hit the same target. |
| "`prototype` means one instance per method call." | Only when code explicitly resolves the bean each time; injecting into a singleton keeps one instance. |
| "Spring singleton beans are always thread-safe." | Singleton governs lifecycle only, not concurrency contracts. |
| "Putting `@StepScope` on the processor fixes the singleton SDK inside it." | The singleton SDK can still be shared across scoped targets. |
| "`@JobScope` is great for holding mutable state across worker partitions." | Prone to thread-bound context issues and state races; not recommended for multi-threaded/partitioned steps. |
| "`ThreadLocal` guarantees per-partition state isolation." | Thread pools reuse threads; `ThreadLocal` is not `StepExecution`. |
| "Remote partitioning cannot have races." | Heaps are separate across JVMs, yet multiple threads in one JVM and shared DBs/APIs can still race. |
| "Giving each partition its own reader prevents duplicate data." | You also need non-overlapping splits, accurate checkpoints, and idempotent writers. |
| "A scoped proxy is a fresh copy of the object on every call." | The proxy routes to the active scope's target; it does not clone per method call. |
| "Java object thread safety guarantees DB correctness." | Lost updates, locks, transactions, and idempotency are shared-resource concerns. |
| "Passing tests prove restarts are safe." | You must explicitly test crashes/rollbacks and reconcile output data. |
| "More scoped beans always mean faster execution." | Instantiation, heap/GC, and connections can actually reduce throughput. |

## 24. Scope Design Checklist Before Scaling

- [ ] Know exactly how many `StepExecution`s and chunk threads exist per `JobExecution`.
- [ ] Identify `singleton`, `prototype`, `@JobScope`, and `@StepScope` across all hot-path components.
- [ ] Understand scoped proxies versus targets, and distinguish `StepExecution` from Java threads.
- [ ] List all mutable beans and dependencies invoked by readers, processors, and writers.
- [ ] Never assume `singleton`, `prototype`, or `@StepScope` automatically guarantees thread safety.
- [ ] Avoid arbitrary use of `@JobScope` in multi-threaded or partitioned steps.
- [ ] Isolate cursor/range-based readers per `StepExecution` when partitioning.
- [ ] Isolate mutable SDKs in processors to match concurrency boundaries or guard them safely.
- [ ] Ensure writers satisfy concurrency contracts and transaction/idempotency rules.
- [ ] Inject `@StepScope` inputs from `StepExecutionContext` and validate keys/ranges.
- [ ] Ensure `ItemStream` beans properly register `open/update/close`.
- [ ] Never access scoped proxies from arbitrary async threads without valid context.
- [ ] Where `prototype`/`ThreadLocal` is used, enforce explicit cleanup and lifecycle management.
- [ ] Keep partition bounds non-overlapping, complete, and stable across restarts of the same `JobInstance`.
- [ ] Include integration tests spanning multiple `StepExecution`s plus a dedicated multi-threaded step test.
- [ ] Test killing workers mid-chunk, retries/restarts, and reconcile business keys and output contents.
- [ ] Measure throughput, rollbacks, heap/GC, connection waits, and locks after changing scopes.
- [ ] Size thread/partition counts to actual DB/API capacity, not just CPU core count.

## 25. Self-Check Questions

**1. An `ItemReader` annotated with `@StepScope` runs in a multi-threaded step with eight chunk threads. Are there eight reader targets?**

Not by default. If all eight chunk threads belong to **one `StepExecution`**, they can access **the same `@StepScope` target**. You must verify whether the reader implementation permits concurrent calls and checkpoints properly.

**2. Why can a prototype parser injected directly into a singleton service still be non-thread-safe?**

Because prototype scope creates a new instance only when the container resolves the bean. A singleton service is normally injected **once**, retaining a reference to that same parser across every call. Use a factory/`ObjectProvider` or redesign if a fresh instance per invocation is required.

**3. Local partitioning uses 10 partitions and four worker threads: how many `@StepScope` readers exist?**

Typically up to **one scoped target reader per partition `StepExecution` that accesses the bean**—possibly 10 targets across the job's lifetime, with roughly four partitions executing concurrently per executor settings. Exact live counts also depend on lazy creation and restarts, not always strictly four or 10 at every instant.

**4. Should `@JobScope` be used to share a mutable `Map` across partitions?**

No. Partitions/threads can hit job-context binding limits and contend on the `Map`; moreover, shared mutable memory does not yield durable checkpoints. Use `StepExecutionContext` for per-partition inputs or a properly transactional store if cross-partition aggregation is needed.

**5. Why can two separate scoped processors still race?**

Because both may inject the same singleton SDK or mutable cache. Audit the entire reachable object graph, not just annotations on the processor.

**6. Is `ThreadLocal` a valid way to pass `ExecutionContext` between worker threads?**

No. `ThreadLocal` is tied to threads and can persist across partitions due to thread-pool reuse. `ExecutionContext` is bound to `JobExecution`/`StepExecution` and managed by the framework for checkpoints/restarts.

**7. Can a processor use `CompletableFuture` to call a `@StepScope` proxy on a new thread and return immediately?**

No. The new thread may lack an active step context, and the async task may not finish before the chunk commits. Design proper lifecycle/transactions/awaiting or move the work into a managed step/partition.

**8. Per-partition readers are isolated. Why can restarts still write duplicates?**

Because partition bounds may shift, snapshots may be unstable, or the writer may not be idempotent when a chunk committed before the failure. Scope manages Java objects only, not exactly-once external side effects.

**9. When is a singleton processor a good choice?**

When the processor is stateless/immutable, its dependencies have safe concurrent contracts, and it holds no per-item/per-step state. This avoids instantiation overhead while supporting concurrency.

**10. Scaling from four to eight partitions raises throughput by 2% while heap and DB locks jump sharply. Should you keep scaling?**

No, do not scale solely by worker count. Weigh SLA targets, correctness, rollbacks, restart duration, and resource costs; keep the simpler configuration if it already meets goals.

---

**Takeaway:** In Spring Batch, **bean scope must match state-ownership boundaries**. `singleton` creates one target per `ApplicationContext`; `prototype` creates a new instance per resolution; `@JobScope` binds to `JobExecution`; `@StepScope` binds to `StepExecution`—**not to chunk threads**. A multi-threaded step can share one target across many threads, whereas partitioning generally gives each partition its own reader target. Choose scopes only after understanding concurrency topology, `ItemStream` lifecycles, shared dependencies, transactions, restarts, and real resource load.
