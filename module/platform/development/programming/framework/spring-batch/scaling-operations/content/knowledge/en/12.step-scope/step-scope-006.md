# Late Binding with ExecutionContext in Spring Batch

## 1. Why Does a Batch Bean Need Late Configuration?

Suppose a job processes 10 million orders using partitioning. The manager splits data into multiple ID ranges, assigning each partition to a worker. If all readers were created at Spring Boot startup, at that moment the application **would not yet know** which ID range a reader should process, which `StepExecution` it belongs to, or whether it needs to resume from a prior checkpoint.

**Late binding** solves this problem: the bean is declared at application startup, yet certain configuration values are resolved only when the job or step actually runs. In Spring Batch, the common approach is combining **`@StepScope`** or **`@JobScope`** with Spring Expression Language (**SpEL**) to retrieve data from `JobParameters`, `JobExecutionContext`, or `StepExecutionContext`.

This lesson belongs to the **Step scope** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, which focuses on scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing. Late binding ensures each worker receives the proper inputs, prevents sharing state mistakenly across executions, and supports checkpointing, retry/restart, and operation as worker counts grow.

After this lesson, you will be able to:

- Distinguish the three value sources: `jobParameters`, `jobExecutionContext`, and `stepExecutionContext`.
- Explain the `@StepScope` bean proxy and when SpEL expressions are evaluated.
- Write readers that dynamically retrieve parameters from `ExecutionContext` without creating shared mutable beans.
- Design partitions with independent boundaries and restartable readers.
- Know when promotion from step context to job context is required, and when to use `@JobScope`.
- Diagnose scope errors, missing keys, type mismatches, input mutation between restarts, and data contention.

The examples below target **Spring Batch 5.x, Java 17+**, with Spring Boot and JDBC. APIs and signatures may vary across major versions; test against the exact version pinned in your application.

## 2. Three Data Sources Available for Late Binding

| Source | Where is it created or updated? | Scope and lifetime | Usage examples |
|---|---|---|---|
| **`JobParameters`** | User/scheduler launching the job; treated as immutable input for an execution | Launch values used to identify the `JobInstance` (for identifying parameters) | `businessDate`, `inputFile`, `tenantId` |
| **`JobExecutionContext`** | Job/step logic, listeners, or promotion; persisted via `JobRepository` | Tied to one `JobExecution`, shareable across steps in the same run | `snapshotKey`, generated manifest file path |
| **`StepExecutionContext`** | Framework, partitioner, reader, or listener; persisted via `JobRepository` | Tied to a specific `StepExecution`, checkpointable per step/partition | `minId`, `maxId`, reader offset/position |

Make a clear distinction: `JobParameters` is **not** a place to store a read position that changes mid-run; `ExecutionContext` is **not** a mechanism for creating a new job instance. Contexts store values supporting execution and restart alongside Spring Batch metadata.

Example of the same job processing 1,000 IDs:

~~~text
JobParameters (whole job):
  businessDate = "2026-11-26"
  sourceSystem = "ERP"

JobExecutionContext (whole execution):
  snapshotKey = "orders-2026-11-26-v1"

StepExecutionContext of ordersWorker:partition0:
  minId = 1
  maxId = 250
  ordersRangeReader.read.count = ...

StepExecutionContext of ordersWorker:partition1:
  minId = 251
  maxId = 500
  ordersRangeReader.read.count = ...
~~~

In each partition, `minId` and `maxId` differ. The second partition's reader must never use the first partition's cursor or checkpoint, even though both execute the same `Step` configuration and share a single `DataSource`.

### Common SpEL Syntax

| Expression in `@Value` | Retrieved Data Source |
|---|---|
| `#{jobParameters['businessDate']}` | Job parameter named `businessDate` |
| `#{jobExecutionContext['snapshotKey']}` | Key in the job execution context |
| `#{stepExecutionContext['minId']}` | Key in the current step execution context |
| `#{stepExecutionContext['maxId']}` | The other partition boundary key |

Example method parameter:

~~~java
@Value("#{stepExecutionContext['minId']}") Long minId
~~~

This performs **late binding when the scoped bean is instantiated**. A value already injected via `@Value` **does not continuously auto-update** if something modifies the context later. If you need to track read state mutating during processing, use the `ItemStream` lifecycle and update `ExecutionContext` through the proper checkpointing mechanism.

## 3. When Does `@StepScope` Activate?

A standard `@Bean` creates a singleton when the Spring container starts, before knowing which `StepExecution` will run. `@StepScope` turns the bean into a proxied scoped bean: the configuration phase receives a proxy, while **the real instance** is created only when an active step context exists.

~~~mermaid
flowchart TD
    A[Spring application starts] --> B[Register Step, Job, and scoped proxy]
    B --> C[JobLauncher launches JobExecution]
    C --> D[StepExecution starts]
    D --> E[StepScope activates]
    E --> F[Proxy creates target bean]
    F --> G[SpEL retrieves keys from ExecutionContext]
    G --> H[ItemStream.open / read / process / write]
    H --> I[Commit chunk and update checkpoint]
    I --> J[Close stream, end StepExecution]
~~~

Declaration example:

~~~java
@Bean
@StepScope
public MyItemReader myReader(
        @Value("#{stepExecutionContext['minId']}") Long minId) {
    return new MyItemReader(minId);
}
~~~

When Spring wires the worker step, it does not yet need the `minId` value. Each activated `StepExecution` receives its own target reader and evaluates SpEL inside its corresponding context.

**Do not confuse `@StepScope` with spawning a new thread.** Scope defines bean lifecycle per `StepExecution`, whereas concurrency comes from a `TaskExecutor`, partition handler, listener container, or worker process. Scope also does not guarantee thread safety for singleton dependencies referenced by the scoped bean.

### Why Should `@Bean` Declarations Return Concrete Types?

If a reader bean implements `ItemStream` (such as `JdbcCursorItemReader`), the `@Bean` method should declare a return type that exposes `ItemStream` so Spring Batch detects and invokes `open/update/close` properly:

~~~java
@Bean
@StepScope
public JdbcCursorItemReader<Long> ordersReader(...) {
    // ...
}
~~~

Returning too narrow an interface, such as only `ItemReader<Long>`, can prevent `ItemStream` methods from being exposed through the scoped proxy or registered in the lifecycle as expected. This bug is especially dangerous when **restarting from a checkpoint**: the first run may succeed while resumption fails.

## 4. Complete Example: Late Binding for an ID-Range Reader

Suppose the input table has a unique primary key:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    processed BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

We want to split IDs into non-overlapping ranges. Each worker reads IDs within its range, writes `processed = TRUE`, and can restart if a partition fails.

### 4.1. Manager Creating `ExecutionContext` per Partition

The `Partitioner` does not need to create readers or open DB connections. It only supplies partition names and input parameters. Illustrative example with a fixed ID domain `1..1000`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class FixedOrderRangePartitioner implements Partitioner {
    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long firstId = 1L;
        long lastId = 1000L;
        int count = (int) Math.min((long) gridSize, lastId - firstId + 1);
        long base = (lastId - firstId + 1) / count;
        long remainder = (lastId - firstId + 1) % count;

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        long start = firstId;
        for (int i = 0; i < count; i++) {
            long size = base + (i < remainder ? 1 : 0);
            long end = start + size - 1;

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", start);
            context.putLong("maxId", end);
            partitions.put("partition" + i, context);
            start = end + 1;
        }
        return partitions;
    }
}
~~~

With `gridSize=4`, the manager produces `partition0: 1..250`, `partition1: 251..500`, `partition2: 501..750`, and `partition3: 751..1000`. Each context holds only that partition's info; Spring Batch attaches them to each worker `StepExecution`.

For production use, **do not hardcode boundaries** as in this example. Freeze the data domain via job parameters/manifests tied to the job instance and preserve the exact same algorithm, partition names, and cutoffs on restart. If the data source is skewed, use histograms or manifests to produce roughly equal-cost slices; equal ID widths do not inherently yield equal processing durations.

### 4.2. Worker Creating Its Own Reader via `@StepScope`

This is the core of late binding: `minId`/`maxId` do not exist at application startup, but become available in the context when the worker step runs.

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersReaderConfiguration {

    @Bean
    @StepScope
    public JdbcCursorItemReader<Long> ordersReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        if (minId == null || maxId == null || minId > maxId) {
            throw new IllegalArgumentException("Invalid partition ID range");
        }

        return new JdbcCursorItemReaderBuilder<Long>()
                .name("ordersRangeReader")
                .dataSource(dataSource)
                .sql("SELECT id FROM orders "
                   + "WHERE id >= ? AND id <= ? ORDER BY id")
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxId);
                })
                .rowMapper((rs, rowNum) -> rs.getLong("id"))
                .build();
    }
}
~~~

Explanation:

1. `@StepScope` defers reader creation until an active `StepExecution` exists.
2. SpEL `stepExecutionContext['minId']` and `['maxId']` retrieve the exact slice assigned to the worker.
3. Each execution receives its own `JdbcCursorItemReader` instance and dedicated cursor/state.
4. `.name("ordersRangeReader")` keeps the `ItemStream` name stable for saving and reading checkpoints. **Sharing the same reader name across partitions is normal**, because each partition owns an independent `StepExecutionContext`.
5. SQL `ORDER BY id` on a unique key guarantees deterministic read ordering, essential for reliable restarts.
6. The read predicate intentionally **omits filtering `processed = FALSE`** because the writer updates that column; filtering on a column being mutated can shift the result set across checkpoints.

Within one JVM, multiple partitions can share the same singleton `DataSource` while maintaining separate reader instances and `StepExecution` contexts. With remote partitioning, each worker service must also have access to the business data and the appropriate `JobRepository`.

### 4.3. Worker Step Using the Reader Proxy

Sample worker step with an idempotent status-updating writer:

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public JdbcBatchItemWriter<Long> ordersWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<Long>()
            .dataSource(dataSource)
            .sql("UPDATE orders SET processed = TRUE WHERE id = :id")
            .itemSqlParameterSourceProvider(
                    id -> new MapSqlParameterSource("id", id))
            .build();
}

@Bean
public Step ordersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<Long> ordersReader,
        JdbcBatchItemWriter<Long> ordersWriter) {

    return new StepBuilder("ordersWorkerStep", jobRepository)
            .<Long, Long>chunk(250, transactionManager)
            .reader(ordersReader)
            .writer(ordersWriter)
            .build();
}
~~~

These two `@Bean` methods belong inside a `@Configuration` class or equivalent bean configuration; for brevity, the class declaration and `@Configuration` import are omitted. When Spring wires the step, the `ordersReader` parameter is the scoped bean's proxy; the real reader is instantiated only at runtime.

In local partitioning, the manager step can use `.partitioner("ordersWorkerStep", partitioner).step(ordersWorkerStep).gridSize(4).taskExecutor(executor)`. In remote partitioning, the manager sends a `StepExecutionRequest` to the worker service and the reader still pulls context from the corresponding `StepExecution`. **Late binding works identically in principle**; only where the step executes changes.

### 4.4. Why Is the Example Update Safely Repeatable?

`UPDATE orders SET processed = TRUE WHERE id = :id` produces the same final state if the same item is retried. However, this is **not an exactly-once guarantee** for every business action. If the writer sends emails, calls payment APIs, or publishes messages, you may need idempotency keys, unique constraints, transactional outboxes, or downstream deduplication.

## 5. Late Binding From `JobParameters`

Not every value belongs to a single partition. File paths, processing dates, or tenants passed at job launch should be read from `jobParameters`.

Example of a reader reading a CSV file specified at launch:

~~~java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;

@Configuration
public class CustomerCsvConfiguration {
    public record CustomerRow(long id, String email) {}

    @Bean
    @StepScope
    public FlatFileItemReader<CustomerRow> customerCsvReader(
            @Value("#{jobParameters['inputFile']}") String inputFile) {

        if (inputFile == null || inputFile.isBlank()) {
            throw new IllegalArgumentException("Missing inputFile job parameter");
        }

        return new FlatFileItemReaderBuilder<CustomerRow>()
                .name("customerCsvReader")
                .resource(new FileSystemResource(inputFile))
                .delimited()
                .names("id", "email")
                .fieldSetMapper(fs -> new CustomerRow(
                        fs.readLong("id"), fs.readString("email")))
                .build();
    }
}
~~~

For example, launch the job with string job parameter `inputFile=/data/in/customers-2026-11-26.csv`. Production applications must validate file permissions, encoding, header/record separators, and parse-error policies. In remote workers, `/data/in/...` must resolve on **the worker machine**, not solely on the manager machine; prefer shared storage or object storage with explicit versions/keys.

**Never modify input files across restarts.** File-based readers checkpoint by position; if file contents change between two runs of the same job instance, resumption can read the wrong records. A filename alone does not make input immutable if the data behind that name can still be replaced.

## 6. Late Binding From `JobExecutionContext`

Suppose a job has two steps:

1. `prepareSnapshotStep` determines a fixed data snapshot and writes `snapshotKey` into its context.
2. `processSnapshotStep` reads that key to select the exact snapshot for processing.

By default, the two steps have **different StepExecutionContexts**. A subsequent step cannot automatically read the prior step's private context via `stepExecutionContext[...]`. If data must be shared across steps, you can **promote** keys from step context up to job context using `ExecutionContextPromotionListener`.

### 6.1. Writing the Key Into the Preparation Step's Context

Inside `prepareSnapshotStep` logic, after creating the manifest/snapshot:

~~~java
// Code placed in a step/tasklet with access to StepExecution:
stepExecution.getExecutionContext()
        .putString("snapshotKey", "orders-2026-11-26-v1");
~~~

Select the actual snapshot based on job inputs and store an immutable key; the string above is illustrative only.

### 6.2. Promoting After the Step Succeeds

~~~java
import org.springframework.batch.core.listener.ExecutionContextPromotionListener;
import org.springframework.context.annotation.Bean;

@Bean
public ExecutionContextPromotionListener promoteSnapshotKey() {
    ExecutionContextPromotionListener listener =
            new ExecutionContextPromotionListener();
    listener.setKeys(new String[] { "snapshotKey" });
    return listener;
}
~~~

Attach the listener with `.listener(promoteSnapshotKey)` on **the preparation step**; do not merely declare the bean and forget to register it. By default, this listener promotes selected keys when the step finishes with a matching success status; inspect its `statuses` policy if using custom exit statuses. The value is copied into `JobExecutionContext` for subsequent steps in the same `JobExecution`.

### 6.3. Downstream Step Late Binding the Promoted Key

~~~java
@Bean
@StepScope
public SnapshotReader snapshotReader(
        @Value("#{jobExecutionContext['snapshotKey']}") String snapshotKey) {
    if (snapshotKey == null || snapshotKey.isBlank()) {
        throw new IllegalStateException("snapshotKey not prepared");
    }
    return new SnapshotReader(snapshotKey);
}
~~~

`SnapshotReader` is an illustrative application class to implement; return a concrete type exposing the proper lifecycle interfaces if the reader also implements `ItemStream`. The key idea is that **the downstream step pulls the key from job context**, while each partition still pulls its specific boundaries via `stepExecutionContext`.

For parallel flows, **do not assume concurrent steps automatically synchronize on a shared JobExecutionContext map**. If step B needs a key produced by step A, enforce explicit ordering dependencies or use a durable manifest. When multiple steps write to the same key concurrently, results can be ambiguous and unsafe for restarts.

## 7. How Does `@JobScope` Differ From `@StepScope`?

`@JobScope` creates beans per **JobExecution**; `@StepScope` creates beans per **StepExecution**. Both support late binding, yet the choice should stem from the data domain and concurrency model:

| Property | `@JobScope` | `@StepScope` |
|---|---|---|
| Lifecycle owner | One `JobExecution` | One `StepExecution` |
| Target creation frequency | One target for the corresponding job execution | One target per step execution/partition |
| Values typically bound | Job parameters, job execution context | Job parameters, job context, step context |
| Per-partition mutable state | **Unsuitable** | Suitable when the bean holds step-local state |
| Parallel/partitioned steps | Requires extra caution with job scope | Standard choice for stateful readers/processors |

Some parallel, partitioned, or remote worker setups execute multiple executions across multiple threads/processes; `JobScope` is not safe by default in those scenarios because job context is not always bound on user-spawned threads. For partitioned readers, **prefer `@StepScope`** and pass whatever workers need via `JobParameters`/durable `ExecutionContext`, rather than accessing an in-memory job-scoped mutable object.

A `@StepScope` bean does not make an `ItemReader` thread-safe if **multiple threads share the same `StepExecution`** (such as a multi-threaded step sharing one reader). When processing multiple chunks concurrently inside one step, you must still evaluate reading, checkpointing, and ordering behavior. Partitioning with separate `StepExecution` instances usually isolates state much more cleanly.

## 8. Checkpoints, Dirty State, and Restarts

`ExecutionContext` is a key-value structure tied to Spring Batch metadata. When an `ItemStream` opens, it can read progress from the context; when a chunk commits, the framework invokes lifecycle callbacks to update and persist the checkpoint.

~~~mermaid
sequenceDiagram
    participant L as Step lifecycle
    participant R as ItemStream Reader
    participant C as StepExecutionContext
    participant DB as JobRepository
    L->>R: open(context)
    R->>C: Read saved position
    loop Each chunk
        L->>R: read() multiple times
        L->>R: update(context)
        R->>C: Write processed position
        L->>DB: Persist context/metadata on commit
    end
    L->>R: close()
~~~

**Distinguish two groups of keys:**

- **Coordination keys** such as `minId`/`maxId`, `snapshotKey`, or `fileKey` are usually created **before the step starts** and stay fixed throughout execution.
- **Checkpoint keys** such as item/line/cursor positions managed by the reader/stream update after each chunk.

Never overwrite internal reader keys like `ordersRangeReader.read.count` from business code. Never turn `minId`/`maxId` into running chunk counters: those bounds are the partitioning contract, not progress counters.

### What Conditions Are Required for Safe Restarts?

1. Restart **the same JobInstance** using identical identifying `JobParameters`; changing `run.id` creates a new instance and causes steps to run from scratch.
2. Keep step names, partition names, partitioning algorithms, cutoffs, and inputs stable. Specifically, never regenerate different ranges for the same partition on restart.
3. Readers must have fixed `ItemStream` names and support checkpointing; `saveState` must not be disabled if relying on restarts.
4. Inputs must not mutate in order or content in ways that invalidate saved positions; JDBC paging needs a unique sort key, and files should lock versions/checksums.
5. Writers and external side effects must be idempotent; chunk transactions do not guarantee exactly-once delivery across databases, HTTP, and message brokers.
6. Track `StepExecution` statuses in `JobRepository`; `COMPLETED` partitions normally do not re-execute on standard restarts according to step policy.

**`ExecutionContext` guarantees a reliable checkpoint baseline only once persisted successfully.** If the process crashes after an external side effect but before metadata updates, the job may reprocess part of the work. Hence, late binding and restarts must be paired with proper side-effect controls.

### What Data Belongs in ExecutionContext?

Store scalars, simple types, and durable identifiers: Strings, longs/ints, business dates, and snapshot or manifest URIs/keys. Avoid storing large objects, `DataSource` instances, open connections, Spring beans, callbacks, or complex object graphs; serialization can break across versions and bloat the metadata database. For a list of millions of IDs, store a **manifest path/key** instead of placing the entire list inside the context.

Never place passwords, tokens, or sensitive data into the context without strict access controls and encryption: batch metadata is often retained long-term and exposed in admin tools and logs.

## 9. Common Late Binding Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `IllegalStateException: No context holder available for step scope` | Accessing `@StepScope` bean outside execution, calling directly at startup, or test missing active scope | Let the framework execute the step, or use `StepScopeTestUtils`/appropriate test listeners |
| Expression `stepExecutionContext[...]` evaluates to `null` | Typo in key name or partitioner did not populate the key | Check YAML/SpEL spelling and actual `StepExecution` context |
| `ClassCastException` or conversion error | `putString` used when constructor parameter expects `Long`; serializer/type mismatch | Use `putLong`/`Long` consistently and add explicit validation |
| Two partitions share a cursor and read duplicates | Reader declared as singleton or target retrieved improperly | Annotate reader with `@StepScope` and avoid sharing state outside step scope |
| Restart reads from the beginning or wrong position | Reader not registered as `ItemStream`, `saveState=false`, reader renamed, or input mutated | Return concrete bean type, keep names and inputs stable, test restarts |
| Downstream step cannot see upstream step's key | Key sits in step context without promotion to job context | Attach `ExecutionContextPromotionListener` and verify step ordering |
| `@JobScope` fails inside a worker thread | No job context bound on custom-spawned thread | Prefer `@StepScope` and pass data via proper context |
| Records missing after writer updates filtered column | Input query is unstable across chunks | Freeze dataset/cutoff; avoid filtering on columns being updated |
| Adding threads does not speed up execution | DB pool, locks, I/O, or partition skew is the bottleneck | Measure throughput, wait times, and per-partition durations before increasing concurrency |

### Unit Testing Scoped Beans

In unit tests calling factory methods directly or fetching beans from `ApplicationContext`, do not assume a `StepExecution` exists automatically. Use utilities from `spring-batch-test` to activate the scope:

~~~java
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.test.MetaDataInstanceFactory;
import org.springframework.batch.test.scope.StepScopeTestUtils;

StepExecution execution = MetaDataInstanceFactory.createStepExecution();
execution.getExecutionContext().putLong("minId", 1L);
execution.getExecutionContext().putLong("maxId", 100L);

StepScopeTestUtils.doInStepScope(execution, () -> {
    // Retrieve the scoped bean from ApplicationContext and verify reader config.
    // Do not call reader.open(...) if only verifying SpEL/injection.
    return null;
});
~~~

This snippet illustrates **how to construct a mock step context**, not a complete test. Meaningful tests must verify actual DB queries, non-overlapping ranges, checkpoints, and restart failures using an appropriate `JobRepository`. When using test libraries across different major versions, adjust imports and setup to match your version.

## 10. Observing Late Binding When Scaling Spring Batch

In multi-worker systems, bugs often surface only on a partition with edge-case boundaries. Log **IDs and bound parameters after validation**, while avoiding logging sensitive data.

| Observation Area | What to Monitor | Purpose |
|---|---|---|
| Job | `jobName`, `jobExecutionId`, identifying parameters, status | Identify exact runs and proper restarts |
| Partition/Step | `stepExecutionId`, `partitionName`, `minId/maxId`, reader name | Prove workers receive distinct slices |
| Spring Batch metadata | `readCount`/`writeCount`, commits, rollbacks, skip/retry, checkpoint age | Spot slow partitions or where restarts resume |
| Executor / worker | Active threads, queue depth, worker pods, CPU, heap/GC | Distinguish worker shortage from resource contention |
| Database / middleware | Pending connections in pool, SQL latency, lock waits, IOPS, broker lag | Identify bottlenecks before scaling concurrency |
| Business | Expected vs. processed record totals, duplicates or gaps | Verify correctness, not just runtime |

With local partitioning, partitions can run in the same process yet use distinct `@StepScope` target beans. With remote partitioning, worker processes need access to the same `JobRepository` metadata and load `ExecutionContext` by `stepExecutionId`; you cannot expect manager-side beans to be serialized intact to another JVM.

**Benchmark parallelism fairly:** test 1, 2, 4, and 8 workers on the same data snapshot, comparing total job duration, throughput, slowest partition duration, and connection wait times. If the DB pool is already saturated, adding `@StepScope` readers will only add connection contention rather than improving throughput.

## 11. Selection Rules and Pre-Production Checklist

| Requirement | Recommended Storage / Delivery Mechanism |
|---|---|
| Value provided by scheduler at launch and fixed for the job | `JobParameters` |
| Result of one step needed by a later step in the same run | Step context promoted to `JobExecutionContext`, or durable manifest |
| Dedicated boundaries per partition/worker | `StepExecutionContext` + `@StepScope` reader |
| `ItemStream` read position, checkpoint, and resume state | `StepExecutionContext` managed by stream/framework |
| Large business datasets | Database/object storage; context holds only keys or URIs |
| Shared variable continuously updated across multiple threads | Proper synchronization/transaction mechanism; never treat `ExecutionContext` as a shared concurrent map |

Checklist:

- [ ] Clearly separated launch parameters, job context, and step context.
- [ ] Stateful per-execution beans use `@StepScope`, with method return types exposing `ItemStream` lifecycle.
- [ ] All SpEL keys are populated **before** the real scoped bean is instantiated.
- [ ] Context values have consistent types, validate required keys, and contain no secrets.
- [ ] Partitions do not overlap; names, ranges, and cutoffs stay fixed across restarts.
- [ ] Readers use deterministic ordering and checkpointing; input data does not mutate in ways that invalidate read positions.
- [ ] Writers and side effects are idempotent; retries cause no unintended duplicate effects.
- [ ] Alerts and metrics include `jobExecutionId`, `stepExecutionId`, and partition info.
- [ ] Tested failing a partition mid-chunk, restarting, and reconciling all output results.

## 12. Practice Exercises

**Exercise 1 — Distinguishing Scopes.** A job receives `businessDate` from the scheduler; step A produces `snapshotKey`; step B splits into 6 partitions, each with `minId/maxId`. Assign each value to `JobParameters`, `JobExecutionContext`, or `StepExecutionContext`, and explain how beans in step B perform late binding.

**Exercise 2 — Range Verification.** Run `FixedOrderRangePartitioner.partition(6)` on `1..1000`. List the exact bounds of all six partitions, verify the union covers all 1,000 IDs with zero overlap, and use a `@StepScope` reader to log each worker's assigned range.

**Exercise 3 — Key Mismatch.** Rename the context key from `minId` to `startId` while keeping the reader's SpEL unchanged. Observe the error/`null`, add validation, and write a test proving misconfiguration is caught before processing data.

**Exercise 4 — Restart.** Launch the job with a reader using `.name("ordersRangeReader")`, and fail one partition after a few chunks. Restart the same job instance and compare checkpoints and written rows. Try renaming the reader or mutating input between runs to see why results can break.

**Exercise 5 — Promotion.** Create a preparation step that puts `snapshotKey` into its step context and registers `ExecutionContextPromotionListener`. Have the next step retrieve `#{jobExecutionContext['snapshotKey']}` via `@StepScope`. Verify behavior if promotion has not run or the preparation step fails.

**Self-Check Questions:** Why is `@StepScope` required to read `stepExecutionContext` when a bean is created? Why is `@JobScope` not the default solution for partitioned steps? How does `ExecutionContext` differ from `JobParameters` regarding restarts? Why can you use a stable reader name without colliding checkpoints across partitions? When scaling to more workers, which metrics prove late binding succeeded even if throughput has not improved?

## 13. Summary

Late binding with `ExecutionContext` allows Spring Batch to configure **exact values at execution time**. `JobParameters` carries launch inputs; `JobExecutionContext` shares progress/results across steps in the same execution; `StepExecutionContext` holds per-step/per-partition data and checkpoints. For readers and writers holding per-execution state, `@StepScope` is the primary tool to instantiate target beans at the right time, inject parameters via SpEL, and isolate state.

Under heavy workloads, late binding proves its value when paired with **stable partition plans, restartable readers, idempotency, resource limits, and per-partition observability**. Scope establishes object boundaries; correctness and performance still must be proven through transactions, restart tests, and live system measurement.
