# Stateful Beans per StepExecution with Spring Batch Step Scope

An `ItemReader` typically maintains the current read position; an `ItemWriter` may hold an open buffer, output file name, or open resource state. If you register these components as Spring singletons and share them across multiple Job runs, one run can mutate the state of another. **`@StepScope` creates a dedicated target bean instance for each `StepExecution`**, while also supporting late retrieval of JobParameters, Job ExecutionContext, and Step ExecutionContext right when the Step actually executes.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, this mechanism is critical when a Job processes large volumes of data via parallel steps and partitioning: StepExecutions need isolated state, clear recovery boundaries, and must never accidentally share read cursors or output paths. However, remember from the start: **a dedicated bean per StepExecution does not mean a dedicated bean per thread**, and **Java field state on the bean is not automatically persisted for restart**.

This lesson walks through the Step Scope lifecycle, Java configuration, checkpointing, partitioning, thread safety, and testing.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the scope of `@StepScope` and distinguish it from singleton, prototype, and `@JobScope`.
2. Distinguish between `Step` (configuration), `StepExecution` (a single execution), and the runtime state of a bean.
3. Create a stateful `ItemReader` per StepExecution that retrieves runtime parameters using `@Value` and Spring Expression Language (SpEL).
4. Explain how Step Scope proxies and `ItemStream.open/update/close` work together with `ExecutionContext` during checkpointing and restarts.
5. Use Step Scope in partitioning or parallel Flows without misconceptions regarding thread safety.
6. Identify bugs caused by context naming, resource scoping, bean sharing, and testing lifecycles.

## 2. Why Singletons Are Unsuitable for Many Stateful Components

Suppose `readOrdersStep` needs to read a CSV file and holds the current offset. If mutable state is declared as a default singleton:

```java
public static class MutableCursorState {
    private long offset;

    public long nextOffset() {
        return offset++;
    }
}

@Bean
public MutableCursorState sharedCursorState() {
    return new MutableCursorState(); // Singleton by default.
}
```

The example above illustrates a bean holding a cursor without scope isolation; the `nextOffset()` method is also not thread-safe. When the bean is declared as a singleton, a single instance can be accessed simultaneously by multiple executions of the same Step. This is especially risky if multiple JobExecutions, multiple partitions, or different Flows reuse a similarly stateful reader.

Unwanted scenarios include:

- **Running two JobExecutions concurrently:** a single reader stores the cursor, current file, or open resource for both runs.
- **Running partitions:** each partition needs its own data range, yet one instance receives configuration for one partition and ends up shared by another.
- **Restart:** a new StepExecution might use a bean that still holds in-memory state from a previous run; there is no guarantee the object has been properly reset.
- **Late binding:** reading Job parameters when Spring constructs singletons may happen before any JobExecution/StepExecution exists.

The standard solution is to declare stateful readers or writers with `@StepScope`, and then design checkpointing via `ItemStream` and Step ExecutionContext.

## 3. Step, StepExecution, and Step Scope

The following three concepts are not interchangeable:

| Concept | Role | Example |
| --- | --- | --- |
| `Step` | Work definition, typically a reused configuration bean | `importOrdersStep` |
| `StepExecution` | A concrete Step execution inside a `JobExecution`; has its own status, counters, and context | First run of `importOrdersStep` fails; restart gets a new StepExecution |
| **Step-scoped target bean** | Bean instance created for the scope of **an active StepExecution** | Reader handling the specific file or range of that StepExecution |

With `@StepScope`, Spring registers a **scoped proxy** for the bean. Steps and Jobs configured at application startup can hold a reference to the proxy, while the **target** bean is instantiated only when the Step actually runs and Step Scope is active.

```mermaid
flowchart TB
    APP["Application startup"] --> PROXY["Scoped proxy for customerReader"]
    PROXY --> A["StepExecution A"]
    PROXY --> B["StepExecution B"]
    A --> RA["Reader target A: dedicated offset"]
    B --> RB["Reader target B: dedicated offset"]
    RA --> EA["Step ExecutionContext A"]
    RB --> EB["Step ExecutionContext B"]
```

**Key point:** the proxy is a configured reference point that can be reused; when invoking the bean within an active Step Scope, the proxy resolves the target corresponding to the **current StepExecution**. Therefore, through injection you appear to see one proxy, yet different Step executions operate on separate target instances.

### 3.1. Comparing Scopes

| Scope | Target lifetime / boundary | Best suited for | Limitations to remember |
| --- | --- | --- | --- |
| Singleton (default) | One instance in ApplicationContext | Stateless services, mappers safe to share | Mutable state can be shared across multiple executions |
| Prototype | Typically creates a new instance each time the bean is requested from the container | Short-lived objects with explicitly managed lifecycles | Does not automatically carry Step context or switch targets per StepExecution when injected once into a singleton |
| **`@StepScope`** | One target per active StepExecution | Stateful readers/writers, tasklets needing JobParameters and Step context | Not automatically thread-safe; in-memory state does not auto-checkpoint |
| `@JobScope` | One target per JobExecution | Job-level state, components late-bound at the Job level | Unsuitable for arbitrary use across worker threads not managed by the framework |

**Scope is determined per execution, not by Step name.** The same `importOrdersStep` name across two different JobExecutions produces two distinct StepExecutions, and thus distinct Step Scope targets. When restarting the same JobInstance, the re-executed Step normally receives a new StepExecution.

### 3.2. Should Every Bean in a Step Use `@StepScope`?

No. A pure `ItemProcessor`, a properly managed `DataSource`, or a stateless service can remain a singleton for reuse. Only add Step Scope when you genuinely need **state isolated per StepExecution** or **late binding** to Step parameters/context.

Overusing the scope increases testing complexity and makes lifecycle tracking harder; annotating a stateless service with `@StepScope` does not make a Job run any faster.

## 4. Configuring a Stateful Reader per StepExecution

The following example illustrates a Job that reads a customer CSV file and writes to a staging table. `FlatFileItemReader` holds the read position and file resource, so it is configured with `@StepScope`; the writer writes to the DB per chunk. The example uses Spring Batch 5.x, Java 17+, and assumes Spring Batch/transactions/database are already configured.

Sample input file:

```csv
id,email
101,alice@example.test
102,bob@example.test
```

Sample target table:

```sql
CREATE TABLE customer_staging (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
```

### 4.1. Java Configuration

```java
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class ScopedCustomerImportConfig {

    public record Customer(long id, String email) {}

    @Bean
    @StepScope
    public FlatFileItemReader<Customer> customerReader(
            @Value("#{jobParameters['inputFile']}") String inputFile) {

        if (inputFile == null || inputFile.isBlank()) {
            throw new IllegalArgumentException(
                    "JobParameter inputFile is required");
        }

        return new FlatFileItemReaderBuilder<Customer>()
                .name("customerCsvReader")
                .resource(new FileSystemResource(inputFile))
                .linesToSkip(1)
                .delimited()
                .names("id", "email")
                .fieldSetMapper(fields -> new Customer(
                        fields.readLong("id"),
                        fields.readString("email")))
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<Customer> customerWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Customer>()
                .dataSource(dataSource)
                .sql("INSERT INTO customer_staging " +
                     "(customer_id, email) VALUES (:id, :email)")
                .itemSqlParameterSourceProvider(customer ->
                        new MapSqlParameterSource()
                                .addValue("id", customer.id())
                                .addValue("email", customer.email()))
                .build();
    }

    @Bean
    public Step importCustomersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("customerReader")
            FlatFileItemReader<Customer> reader,
            @Qualifier("customerWriter")
            JdbcBatchItemWriter<Customer> writer) {

        return new StepBuilder("importCustomersStep", jobRepository)
                .<Customer, Customer>chunk(500, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean
    public Job importCustomersJob(
            JobRepository jobRepository,
            @Qualifier("importCustomersStep") Step step) {
        return new JobBuilder("importCustomersJob", jobRepository)
                .start(step)
                .build();
    }
}
```

**Key points:**

1. `customerReader` is declared with `@StepScope`; each StepExecution gets a target reader with its own cursor.
2. The expression `@Value("#{jobParameters['inputFile']}")` is evaluated **when the target is instantiated in Step Scope**, ensuring it reads the parameter of the corresponding execution.
3. The `Step` bean holds the reader proxy; configuring the Job/Step at application startup does not require opening the file.
4. The reader specifies `.name("customerCsvReader")` to identify `ItemStream` state in Step ExecutionContext. The name must remain stable across restarts and avoid colliding with other streams in the same Step.
5. `FlatFileItemReader` supports checkpointing via `ItemStream`; when the Step registers the reader properly and `saveState` is enabled (the default), the framework can save the read position on each chunk cycle.
6. The writer in this example uses only fixed configuration state and can be a singleton if it satisfies thread-safety contracts. If the writer needs a file path, buffer, or parameter specific to each StepExecution, consider `@StepScope` for the writer.

**Limitations of the example:** the `customer_staging` table and deduplication policy are not fully hardened for production. If records may be reprocessed or written to a system outside the checkpoint transaction, use unique business keys, upsert/idempotency, and data reconciliation; Step Scope does not guarantee exactly-once delivery on its own.

## 5. Late Binding: Values Known Only When the Step Runs

Spring Batch supports reading three common data sources via SpEL in step-scoped beans:

| Expression | Where it reads from | Usage example |
| --- | --- | --- |
| `#{jobParameters['businessDate']}` | JobParameters of the current run | Input business date |
| `#{jobExecutionContext['snapshotPath']}` | Job-level Context | Artifact prepared by a prior Step |
| `#{stepExecutionContext['minId']}` | Context of the running StepExecution | Data boundary of a partition |

You can bind multiple parameters on the same bean:

```java
@Bean
@StepScope
public SomeStatefulReader reader(
        @Value("#{jobParameters['businessDate']}") String businessDate,
        @Value("#{stepExecutionContext['partitionId']}")
        String partitionId) {
    return new SomeStatefulReader(businessDate, partitionId);
}
```

`SomeStatefulReader` here is a **hypothetical class to illustrate injection**, and must be replaced with a real reader in a project. Never call the `reader(...)` method directly to construct an object outside Spring; doing so bypasses the proxy and Step Scope mechanism.

**If a key does not exist:** the value can be `null` and break configuration when used. Validate inputs and throw contextual errors. Never let a reader silently process the entire dataset when `minId/maxId` or a file path is missing, as one partition could accidentally re-read every record.

### 5.1. How Is Step Scope Enabled?

In a Spring Batch application configured with `@EnableBatchProcessing` or the appropriate Spring Boot auto-configuration, the scope is usually registered automatically by the batch configuration. Do not declare duplicate `StepScope` beans if the framework has already registered one. When writing plain Spring applications, check how your specific version enables the scope before creating step-scoped beans.

Step Scope is a **special scope**, distinct from regular singleton constructor injection. It requires an active `StepExecution` managed by the framework when the target is accessed. Attempting to retrieve the target at application startup or inside a manually spawned thread without a Step context will result in an error indicating no active scope.

### 5.2. Why Return the Concrete ItemStream Implementation Type?

When using `@Bean @StepScope` on a reader or writer that implements `ItemStream`, **the bean method signature must expose the ItemStream capability**. Returning `FlatFileItemReader<Customer>` as shown in the example is safe. Returning the generic `ItemReader<Customer>` interface can prevent the scoped proxy from exposing the `ItemStream` interface when Spring Batch registers `open/update/close` callbacks.

If the Step does not recognize the reader as an ItemStream, checkpoint positions may not be saved or restored properly. You can return either the concrete implementation type or the `ItemStreamReader<T>` interface; also ensure auxiliary streams are registered with the Step.

## 6. Stateful per StepExecution Does Not Mean Auto-Checkpointing

A step-scoped bean can hold Java fields like this:

```java
@Component
@StepScope
public class SimpleCounter {
    private long seen;

    public void increment() {
        seen++;
    }

    public long value() {
        return seen;
    }
}
```

The `seen` variable is **in-memory state of one Step Scope target**. When the StepExecution finishes or the JVM dies, Spring Batch does not automatically persist that state to `JobRepository` merely because the class is annotated with `@StepScope`.

To support recovery in a chunk-oriented Step, the component must adhere to the checkpoint contract:

```mermaid
flowchart LR
    A["Step starts"] --> B["ItemStream.open(context)"]
    B --> C["read / process / write chunk"]
    C --> D["ItemStream.update(context)"]
    D --> E["Persist Step ExecutionContext<br/>and commit chunk"]
    E --> F{"More data?"}
    F -- Yes --> C
    F -- No --> G["ItemStream.close()"]
```

In practice, exact callback ordering and frequency depend on the Step type and transaction manager; the diagram depicts core responsibilities rather than every internal framework statement.

- `open(ExecutionContext)`: opens resources and restores position from a previously saved checkpoint.
- `update(ExecutionContext)`: writes **recoverable state** into the Step context at appropriate update points.
- `close()`: releases resources after processing completes.
- `JobRepository` persists metadata so the Step can resume from the proper state on restart.

**Core principle:** `@StepScope` determines **who owns the instance**; `ItemStream` and `ExecutionContext` determine **which state is saved and restored**. The two mechanisms solve two distinct problems.

### 6.1. What Is Required When Writing a Custom ItemStream?

A custom component can implement `ItemStream` and store an offset or page number in `ExecutionContext`:

```java
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStream;

public class PageCheckpoint implements ItemStream {
    private static final String KEY = "pageCheckpoint.nextPage";
    private long nextPage;

    @Override
    public void open(ExecutionContext context) {
        nextPage = context.getLong(KEY, 0L);
    }

    @Override
    public void update(ExecutionContext context) {
        context.putLong(KEY, nextPage);
    }

    @Override
    public void close() {
        // Close resources if the component opened any.
    }

    public long nextPage() {
        return nextPage++;
    }
}
```

This is an **illustration of checkpoint responsibilities**, not a production pagination algorithm. You must invoke `nextPage()` at a point aligned with transactions, handle rollbacks, and update the checkpoint only after successful processing. Incrementing the in-memory offset before the writer commits when a chunk later fails can cause the offset and committed data to drift out of sync. For a custom `ItemStream` that is not directly the Step's reader or writer, you must register it via `.stream(pageCheckpoint)` so the framework invokes its lifecycle methods.

If the component is already auto-registered by the Step as an `ItemStream`-implementing reader or writer, you normally do not need an extra `.stream(...)` call. Avoid duplicate registration, as it can cause callbacks to execute twice.

### 6.2. Restart Creates a New Instance That Reads the Old Checkpoint

Suppose:

1. `StepExecution #100` reads and commits data up to the page 30 checkpoint.
2. The Step continues reading page 31 but fails before committing that chunk.
3. Restarting **the same JobInstance** creates a new `StepExecution #101` for the Step being retried.
4. The scoped proxy resolves a brand-new target for `StepExecution #101`; `ItemStream.open(...)` reads the persisted checkpoint and resumes according to the reader's contract.

The new Java target **does not copy fields** from the old target; recoverable values come from Step ExecutionContext. Writes to external systems outside the checkpoint transaction still require idempotency.

## 7. Applying Step Scope in Partitioning

Partitioning typically uses a manager Step that assigns multiple worker `StepExecution` instances. Each worker owns a slice of data placed in its Step ExecutionContext, such as `minId` and `maxIdExclusive`.

```mermaid
flowchart TB
    M["Manager Step"] --> P1["Worker StepExecution partition0<br/>minId=0, max=1000"]
    M --> P2["Worker StepExecution partition1<br/>minId=1000, max=2000"]
    M --> P3["Worker StepExecution partition2<br/>minId=2000, max=3000"]
    P1 --> R1["Step-scoped reader 0"]
    P2 --> R2["Step-scoped reader 1"]
    P3 --> R3["Step-scoped reader 2"]
    R1 --> X1["Checkpoint partition0"]
    R2 --> X2["Checkpoint partition1"]
    R3 --> X3["Checkpoint partition2"]
```

Example of a reader querying an ID range using parameters supplied by a `Partitioner`:

```java
@Bean
@StepScope
public JdbcCursorItemReader<Customer> partitionCustomerReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}")
        Long maxIdExclusive) {

    if (minId == null || maxIdExclusive == null
            || minId >= maxIdExclusive) {
        throw new IllegalArgumentException(
                "Invalid partition ID range");
    }

    return new JdbcCursorItemReaderBuilder<Customer>()
            .name("partitionCustomerReader")
            .dataSource(dataSource)
            .sql("SELECT customer_id, email FROM customers " +
                 "WHERE customer_id >= ? " +
                 "AND customer_id < ? ORDER BY customer_id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minId);
                ps.setLong(2, maxIdExclusive);
            })
            .rowMapper((rs, rowNum) -> new Customer(
                    rs.getLong("customer_id"),
                    rs.getString("email")))
            .build();
}
```

This code **builds upon** the `Customer` and Java Configuration example in Section 4; you must add the corresponding `JdbcCursorItemReader` and `JdbcCursorItemReaderBuilder` imports and define the `Partitioner` and manager/worker Steps in the project. It focuses on how each StepExecution gets injected with a distinct ID range.

For correct partitioning and reliable reruns:

- Split ranges **without overlap** using inclusive lower bounds and exclusive upper bounds, such as `[0, 1000)`, `[1000, 2000)`.
- Ensure every record belongs to **exactly one range**, including ID gaps and boundary values.
- Workers have **separate** Step ExecutionContexts, so one worker's checkpoint will not overwrite another's simply because they share the same reader name.
- The dataset should remain stable throughout processing or follow snapshot rules; mutating source data between restarts can lead to missed or duplicate records.
- Do not assume all partitions take the same amount of time: hot keys and skewed data can cause one partition to lag dramatically behind others.

**Remote partitioning:** Step Scope also belongs to the StepExecution context **inside the worker process**. Never treat beans or in-memory variables on the manager as shared state across different JVMs; use metadata, messaging, and durable storage as designed for your architecture.

## 8. Crucial Warning: A Multi-threaded Step Still Shares a Single Target

A single **StepExecution** can process chunks across multiple threads when a Step is configured for concurrent execution. In that situation, if those threads access a step-scoped reader belonging to that same StepExecution, they **will share the same target bean**.

| Scenario | Number of StepExecutions | Number of step-scoped targets per bean | Consequence |
| --- | ---: | ---: | --- |
| One sequential Step | 1 | 1 | Reader keeps a dedicated cursor for that Step |
| Two Flows with two independent StepExecutions | 2 | 2 | Targets are separated by StepExecution |
| Two partition/worker StepExecutions | 2 | 2 | Each partition gets its own reader |
| One multi-threaded Step using 4 threads | **1** | **1** | Threads can contend over the state of the same reader |

Therefore, annotating `FlatFileItemReader` with `@StepScope` **does not make it thread-safe**. Using the same non-thread-safe reader in a multi-threaded Step can result in corrupted cursors, duplicate/skipped reads, or inconsistent checkpoints.

When parallel processing is needed:

1. Prefer partitioning if the data can be split into independent ranges, giving each worker its own StepExecution and reader.
2. If you choose a multi-threaded Step, verify the specific thread-safety guarantees of your reader, processor, writer, and how your Spring Batch version coordinates chunks.
3. Synchronizing a reader may prevent races in some cases, but can turn the reader into a bottleneck; synchronization **does not automatically solve** restart correctness if processing order differs from checkpoint order.
4. Do not spawn custom threads that invoke step-scoped beans outside the Step context. The framework must set up and propagate the proper execution context; depending on the model, new threads lack context or proper scope support.

A stateless singleton processor can be safer to share than a cursor-holding reader. **Scope** and **thread safety** are two independent properties.

## 9. When Using Parallel Steps and Flows

With split flows, Spring Batch orchestrates **independent Flows**. If each Flow contains its own Steps, separate StepExecutions receive separate step-scoped targets; running Flows in parallel does not mean all Step Scope targets are shared.

However, shared resources outside the scope still exist:

- Two readers with different targets querying **the same DB rows** can encounter locks or inconsistent reads.
- Two writers with different targets writing to **the same file path** can overwrite each other's output.
- A singleton service called by both readers may hold non-thread-safe mutable state.
- Flows may concurrently modify **Job ExecutionContext**; read-modify-write on the same key is not an atomic operation.
- Connection pools, memory, file handles, CPU, and API quotas remain shared constraints.

For example, if two StepExecutions have separate step-scoped `reportWriter` targets but both inject `outputPath=/tmp/report.csv`, they **still write to the same file**. Assign distinct paths per partition/run or merge outputs in a Step after the join point.

## 10. Testing Stateful Beans Scoped to StepExecution

Testing scope involves more than just starting the Spring context. You need to run within a simulated or real `StepExecution` to verify that the bean resolves parameters and saves checkpoints.

### 10.1. Testing Late Binding

Spring Batch Test provides utilities such as `@SpringBatchTest`, `StepScopeTestExecutionListener`, and `MetaDataInstanceFactory` to assist in testing step-scoped beans. A typical test scenario:

1. Create `StepExecution A` with JobParameters `inputFile=A.csv`.
2. Activate Step Scope via the test harness; obtain the `customerReader` target and verify it reads A.
3. Create `StepExecution B` with `inputFile=B.csv`; verify the target receives value B without retaining A's cursor or file.
4. Inside each StepExecution, invoke lifecycle methods through the Step or proper test fixture; avoid calling the target outside an active scope.

### 10.2. Testing Checkpoints and Restarts

- Prepare 1,000 rows with a chunk size of 100, and intentionally throw an error after several chunks commit.
- Verify that StepExecution metadata and Step ExecutionContext contain a valid checkpoint.
- Restart **the same JobInstance**; the new StepExecution must use a new reader target and restore the saved state.
- Verify total destination records and business keys, not just `readCount`.
- With partitioning, fail only one worker and verify the restart policy behavior for workers that already reached `COMPLETED`.

To observe target lifecycles in a test environment, you can log reader creation/destruction along with `stepExecutionId` where an execution context is active. **Do not** treat `System.identityHashCode(...)` as a business identifier or sole proof of object identity because hash codes can collide; use it at most as a supplemental debugging signal.

### 10.3. High Load and Resources

With 100 partitions, Step Scope can instantiate many concurrent reader/writer targets. Measure open connections, file handles, heap usage, `ItemStream.open/close` times, and commit throughput. Proper scoping isolates state, but **does not automatically limit** the number of workers or the resources they consume.

A passing test must simultaneously achieve: accurate data processing, SLA compliance, correct restarts, and staying within DB/heap/API limits under multi-worker load.

## 11. Common Errors and How to Fix Them

| Symptom | Possible Cause | Troubleshooting / Fix |
| --- | --- | --- |
| `jobParameters['inputFile']` is `null` at startup | Bean created eagerly or missing Step Scope | Check `@StepScope`, scope configuration, and Job parameters |
| Error saying no active Step Scope | Target accessed outside a StepExecution | Let Spring Batch invoke it inside the Step, or use Batch Test fixtures in tests |
| Partitions all read the entire table | `minId/maxIdExclusive` not bound per StepExecution | Check Partitioner, Step context, and query parameters |
| Restart reads from the beginning again | Reader does not implement/register `ItemStream`, wrong name, or `saveState=false` | Check proxy return type, `open/update` callbacks, and repository state |
| Restart produces duplicate output | Non-idempotent side effects or source/destination not in the same transaction | Design unique business keys, upserts, staging, and reconciliation |
| Using `@StepScope` yet multi-threaded Step still fails | Same StepExecution shares target across multiple threads | Review thread safety and consider partitioning |
| Two Flows write to the same file | Scope isolates instances, not external resources | Parameterize path per run/partition, merge after join |
| Errors after upgrading reader version | Serialized context changed or checkpoint keys changed | Keep stream names stable, verify compatibility before deploying |
| Custom stateful bean loses counts on restart | State kept only in Java fields without checkpointing | Use `ItemStream`/Step ExecutionContext aligned with transactions |

## 12. Hands-on Exercise

Build a customer CSV import Job based on the example in Section 4. The goal is to observe **how Step Scope isolates state**, rather than merely seeing a successful run.

**Part A — Single StepExecution:**

1. Prepare two files `customers-A.csv` and `customers-B.csv` with different contents.
2. Run the Job the first time with `inputFile=A.csv`; record the JobExecution ID, StepExecution ID, read/write counts, and output.
3. Run a different JobInstance with `inputFile=B.csv`; verify the reader uses B rather than holding onto A's cursor or file.
4. Observe the proxy bean and target across runs (via execution logs inside the Step), and explain why the proxy remains injected into the same Step definition.

**Part B — Restart:**

1. Configure the reader to read 1,000 rows with a chunk size of 100; inject an intentional failure after several chunks succeed.
2. Restart **the same JobInstance** and verify the checkpoint is restored for the new StepExecution.
3. Reconcile the destination table by business key. If duplicates appear, identify the transaction boundaries and idempotency strategy needed.

**Part C — Partitioning:**

1. Define three partitions: `[0,1000)`, `[1000,2000)`, `[2000,3000)`.
2. Provide `minId` and `maxIdExclusive` via Step ExecutionContext, using the reader in Section 7.
3. Verify each partition gets its own StepExecution/context, total output is accurate, and boundaries do not overlap.
4. Experiment with increasing workers and measure duration and connection pool usage. Evaluate performance alongside correctness and restart behavior.

### Self-Check Questions

1. Why can two JobExecutions sharing the same `Step` bean still use two distinct `@StepScope` targets?
2. If a multi-threaded Step runs with 8 threads, does `@StepScope` create 8 reader targets?
3. Why is a `private long offset` field in a stateful bean insufficient for restarts?
4. When should you use `#{stepExecutionContext['minId']}` instead of `#{jobParameters['minId']}`?
5. What can happen if a `@Bean @StepScope` method returns `ItemReader<T>` when the concrete bean implements `ItemStream`?
6. If two separate writer targets both write to `result.csv`, does Step Scope automatically prevent contention?
7. A partition worker fails after writing data outside the DB: beyond Step Scope, what conditions are required to rerun safely?

## References

- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html).
- [Spring Batch Reference — ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html).
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html).
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html).
- [Spring Batch Reference — Testing](https://docs.spring.io/spring-batch/reference/testing.html).
