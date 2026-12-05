# Scaling API Changes Across Spring Batch Versions

**Chapter:** Version Compatibility  
**Module:** SPRING_BATCH_SCALING_OPERATIONS  
**Reference baseline:** 26/11/2026. Examples explicitly specify version lines; always verify against the documentation and Javadoc for the exact version deployed when upgrading.

Spring Batch provides several ways to increase throughput: **multi-threaded step**, **parallel steps**, **partitioning**, **remote chunking**, **remote partitioning**, and several forms of splitting work within or outside the JVM. These processing models all serve the same need: completing large volumes of data within the batch window, but **configuration APIs and concurrency semantics can change between versions**.

Code that runs on Spring Batch 5 does not automatically have the same behavior when compiled against Spring Batch 6. Some changes are simply package or builder renames, while others directly affect **transaction boundaries, thread safety, retry/restart, JobRepository**, and how performance is measured.

This article helps you read scaling examples accurately across **Spring Batch 4.x, 5.x, 6.0, and 6.1**, identify what needs to be modified during migration, and choose an architecture suited to actual resources. The focus is on **scaling API changes across Spring Batch versions**, rather than an arbitrary upgrade guide for every library in an application.

## 1. Always Lock Down the Version Before Copying Examples

An example that looks reasonable can be wrong because the author was using a different version. Before applying it, you need to know at minimum:

- The version of **Spring Batch Core**, and **spring-batch-integration** if using remote processing.
- The versions of **Spring Boot**, **Spring Framework**, **Spring Integration**, and the Java runtime/compiler.
- How the application configures **JobRepository**, **DataSource**, transaction manager, and executor.
- The model in use: multi-threaded step, parallel flows, local chunking, local partitioning, or remote worker.
- Whether the example comes from **versioned documentation** or an unversioned post.

### 1.1. Common Generation Map

| Batch Generation | Core Platform | Key Points to Remember When Learning Scaling |
| --- | --- | --- |
| **4.x** | Spring Framework 5 generation; commonly seen in Boot 2.x apps | Many examples use \`StepBuilderFactory\`, \`JobBuilderFactory\`, \`chunk(size)\`; legacy multi-threaded step mechanism |
| **5.x** | Spring Framework 6, **Java 17+**, Spring Integration 6, and Jakarta EE 9 | Uses \`new StepBuilder(name, jobRepository)\`, \`chunk(size, transactionManager)\`; changes metrics/counter data types and some metadata configuration |
| **6.0.x** | Spring Framework 7, **Java 17+**, Spring Integration 7 | \`chunk(size).transactionManager(tx)\` uses the new chunk engine; concurrency model changes; adds local chunking, splits JDBC repository configuration |
| **6.1.x** | Spring Framework 7.1, Spring Integration 7.2 | Adds \`RemoteChunkingManagerBuilder\`; async/local chunking APIs move to \`spring-batch-core\`; additional builder and metadata changes |

The table above provides **product-line orientation**. Patch/minor releases may add or remove specific APIs. As of the update date of this article (26/11/2026), **Spring Batch 6.1.0 was released GA on 19/11/2026**; read the [6.1 documentation](https://docs.spring.io/spring-batch/reference/) when using 6.1 and read the [5.2 documentation](https://docs.spring.io/spring-batch/reference/5.2/) when maintaining the 5.2 branch.

**Spring Boot also manages the dependency version set.** For example, Spring Boot 4.2.x belongs to the generation compatible with Spring Batch 6.1.x; Boot 3.x releases typically use Batch 5.x. Do not force Batch 6 into a Boot 3 application just because Gradle/Maven allows declaring a version: you must verify the entire Spring Framework, Integration, transaction, and runtime stack. Refer to the [Spring project generations](https://spring.io/projects/generations/) table.

### 1.2. Do Not Use One “latest” Document to Upgrade Every Project

A `/reference/scalability.html` page without an explicit version number usually redirects to the latest stable release documentation. Therefore:

- **Batch 5.2 projects:** use \`/reference/5.2/scalability.html\` to see the exact step semantics of 5.2.
- **Batch 6.0 projects:** use \`/reference/6.0/scalability.html\` and cross-check the 6.0 migration guide.
- **Batch 6.1 projects:** use \`/reference/scalability.html\` when the page displays 6.1, along with the same-version Javadoc for specialized builders.

In internal documentation, explicitly state **“Spring Batch 5.2.x example”** or **“Spring Batch 6.1.x example”**, especially for snippets configuring steps, retry policies, transactions, and messaging.

## 2. Why Compatibility Matters More Than Successful Compilation

**Source compatibility** is the ability to compile source code against a new API. **Binary compatibility** is the ability of already-compiled code to work with an updated library. **Behavioral compatibility** means the program still produces the same results, transactions, checkpoints, and observable execution order.

For scaling, behavioral compatibility is especially critical. For example:

- With the same \`.taskExecutor(executor)\` call, the **read/process/write** flow participates in concurrency under a different model between 5.2 and 6.x.
- Listener code may still compile after conversion, but callback timing and transaction boundaries have changed.
- The remote chunking library may change builders, dependency types, or message protocols.
- Metadata may change; an older worker cannot be assumed compatible with a newer manager even if both start up cleanly.

~~~mermaid
flowchart TD
    A["Upgrade Spring Batch"] --> B["Does source code compile?"]
    B --> C["Do beans/application start?"]
    C --> D["Are concurrency and transactions still correct?"]
    D --> E["Are retry, checkpoint, and restart still correct?"]
    E --> F["Do throughput, latency, DB/broker meet targets?"]
    F --> G["Full reconciliation and safe deployment"]
~~~

Passing only the first two steps does not mean a scaling migration is complete.

## 3. Job/Step Builder API Changes: 4 → 5 → 6

### 3.1. From Auto-Injected Factories to Builders Taking JobRepository

In Batch 4.x applications, a common example is:

~~~java
// Legacy style, typical for Spring Batch 4.x
@Autowired
private StepBuilderFactory stepBuilderFactory;

@Bean
public Step importStep() {
    return stepBuilderFactory.get("importStep")
            .<Input, Output>chunk(100)
            .reader(reader())
            .processor(processor())
            .writer(writer())
            .build();
}
~~~

In Batch 5.x, \`JobBuilderFactory\` and \`StepBuilderFactory\` are no longer automatically provided as beans as before; they are deprecated in favor of constructing builders directly with JobRepository. The new approach is:

~~~java
// Spring Batch 5.x — illustrative Step configuration snippet
@Bean
public Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Input> reader,
        ItemProcessor<Input, Output> processor,
        ItemWriter<Output> writer) {

    return new StepBuilder("importStep", jobRepository)
            .<Input, Output>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

With **Batch 6.0+**, the new chunk engine is declared as:

~~~java
// Spring Batch 6.0/6.1 — using the new chunk engine
@Bean
public Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Input> reader,
        ItemProcessor<Input, Output> processor,
        ItemWriter<Output> writer) {

    return new StepBuilder("importStep", jobRepository)
            .<Input, Output>chunk(100)
            .transactionManager(transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

**The snippets above are version-specific configuration examples**, where \`Input\`, \`Output\`, and the Reader/Processor/Writer beans are defined by the application. When copying into a real project, use the imports for the exact version; in particular, Batch 6 moved many interfaces to \`org.springframework.batch.infrastructure.*\`.

### 3.2. Chunk Signature Is a Meaningful Change

| Common Code | Generation | Meaning |
| --- | --- | --- |
| \`stepBuilderFactory.get("s").chunk(100)\` | 4.x | Legacy configuration style |
| \`new StepBuilder("s", repo).chunk(100, tx)\` | 5.x | Creates a chunk-oriented tasklet step on the legacy engine |
| \`new StepBuilder("s", repo).chunk(100).transactionManager(tx)\` | 6.x | Creates a chunk-oriented step on the new engine |
| \`new ChunkOrientedStepBuilder<I,O>("s", repo, 100)\` | 6.x | Direct builder for \`ChunkOrientedStep\` |

According to the Spring Batch 6 migration guide, the legacy \`chunk(size, tx)\` form still has a compatibility path **deprecated in the 6.x generation**, but it is not the choice for developing new features. Do not conclude that “compiling on 6” means “identical semantics to the new engine”.

### 3.3. Transaction Manager: What Is Optional?

Spring Batch 5 requires passing a transaction manager when configuring a **tasklet/chunk-oriented step using the legacy API**. In Batch 6, when no transaction manager is passed, some new builders may default to **ResourcelessTransactionManager**.

This **does not mean** you can omit the JDBC transaction manager for a step that reads/writes a database.

For example, a reconciliation job writing to a DB must preserve transactions to guarantee chunk rollback on failure. Using a transaction manager that does not manage the DB can break the writer's atomicity assumption. During migration, identify **which resource is being protected** and pass the appropriate manager, even when the API does not enforce it at compile time.

## 4. The Biggest Change: Multi-Threaded Step in 5.x vs. 6.x

This is the easiest point to overlook in the scaling chapter.

### 4.1. Spring Batch 5.2: Each Chunk Can Run on a Worker Thread

The Spring Batch 5.2 documentation states that when attaching a \`TaskExecutor\` to a chunk-oriented step, **reading, processing, and writing each chunk** occur on different execution threads. Item order and chunk boundaries may differ from sequential execution.

~~~mermaid
flowchart LR
    S["Batch 5.2 Step"] --> X["TaskExecutor"]
    X --> T1["Thread A: read → process → write chunk A"]
    X --> T2["Thread B: read → process → write chunk B"]
    X --> T3["Thread C: read → process → write chunk C"]
    T1 --> D[("DataSource")]
    T2 --> D
    T3 --> D
~~~

Batch 5.2 example:

~~~java
// Step configuration snippet for Spring Batch 5.2
return new StepBuilder("multiThreadStep", jobRepository)
        .<Trade, Trade>chunk(100, transactionManager)
        .reader(tradeReader)
        .processor(tradeProcessor)
        .writer(tradeWriter)
        .taskExecutor(taskExecutor)
        .build();
~~~

**Consequence:** the ItemReader, ItemProcessor, and ItemWriter instances used in a multi-threaded step must be evaluated for shared state. If a reader maintains a cursor or file position, duplicate or missed reads can occur when called by multiple threads. Depending on the implementation, you may use synchronization, design a stateless reader, or choose partitioning. Synchronizing the reader with a lock can become a bottleneck.

In Batch 5.x, older documentation also mentioned the default **throttle limit** and the \`.throttleLimit(...)\` method. This API has been **deprecated since 5.0**, so it should not be placed into new examples as default advice; concurrency control should be designed with an appropriate executor/task queue for the specific version.

### 4.2. Spring Batch 6.x: The New Producer–Consumer Model

Spring Batch 6.0 introduces the stabilized \`ChunkOrientedStep\` engine with a **producer–consumer** concurrency model using a bounded queue. For a multi-threaded step on the new engine:

- The **main thread** handles **reading and writing** items/chunks.
- **Worker threads** execute **ItemProcessor** concurrently.
- The system coordinates results to write chunks; when reaching the write boundary, the main thread may have to wait for processing to finish.
- **Spring transactions are bound to threads**. A processor running on a worker thread does not automatically participate in the main thread's chunk transaction.

~~~mermaid
flowchart TB
    R["Main thread: ItemReader"] --> Q["Bounded queue"]
    Q --> P1["Worker A: ItemProcessor"]
    Q --> P2["Worker B: ItemProcessor"]
    Q --> P3["Worker C: ItemProcessor"]
    P1 --> M["Collect chunk results"]
    P2 --> M
    P3 --> M
    M --> W["Main thread: ItemWriter / chunk transaction"]
~~~

Batch 6.1 example:

~~~java
// Step configuration snippet for Spring Batch 6.1, new engine
return new StepBuilder("multiThreadStep", jobRepository)
        .<Trade, Trade>chunk(100)
        .transactionManager(transactionManager)
        .reader(tradeReader)
        .processor(tradeProcessor)
        .writer(tradeWriter)
        .taskExecutor(taskExecutor)
        .build();
~~~

**Very different semantics:** ItemReader and ItemWriter in the configuration above are not called concurrently by the processor threads under this model, but **ItemProcessor must be safe for concurrent calls**. If the processor performs DB writes, uses a transaction annotation with propagation like \`MANDATORY\`, or reads data requiring the chunk transaction, you must test it and may need to open an appropriate transaction on the worker thread.

Do not assume that just because Reader/Writer are invoked sequentially by the main thread, the application is automatically thread-safe: they may still share resources with other steps, or the writer may be writing to the DB alongside other workers/partitions.

### 4.3. What If You Want to Run **Entire Chunks** in Parallel in Batch 6?

Spring Batch 6.0 introduces **local chunking**. This model uses \`ChunkTaskExecutorItemWriter\` to dispatch chunks to worker threads within the same JVM; each worker has a \`ChunkProcessor\` that processes the chunk.

~~~mermaid
flowchart LR
    M["Manager step / reader"] --> C["ChunkTaskExecutorItemWriter"]
    C --> A["Chunk processor A: process + write"]
    C --> B["Chunk processor B: process + write"]
    C --> D["Chunk processor C: process + write"]
~~~

Local chunking differs from the new engine's multi-threaded step in the **unit of work dispatched**: one dispatches chunks, while the other parallelizes item processing inside a centralized read/write cycle. With local chunking, \`ChunkTaskExecutorItemWriter\` **does not automatically manage transactions or all retry/skip behavior for the chunk processor**; the delegate processor and transaction configuration must explicitly define those responsibilities.

### 4.4. Semantic Comparison Table

| Question | Batch 5.2 multi-threaded step | Batch 6.x multi-threaded step (new engine) | Batch 6.x local chunking |
| --- | --- | --- | --- |
| Parallel execution unit | Entire chunk | Processor invocations | Chunks dispatched to workers |
| Where is Reader called? | Inside workers executing chunks | Main thread | Manager/reader thread |
| Where is Writer called? | Inside workers executing chunks | Main thread | Inside worker's chunk processor |
| Primary thread-safety concern | Reader/Processor/Writer and shared state | Processor, shared state, transactions on workers | ChunkProcessor, writer, per-chunk transaction |
| Interchangeable just by changing version? | No | No | No |
| Required testing | Duplicate/missed reads, ordering, rollback | Transactions in processor, write results, throughput | Transactions, retry/skip, chunk results, shutdown |

## 5. Parallel Steps: Model Preserved, But APIs and Limits Must Be Checked

**Parallel steps** execute independent flows or steps concurrently. The concept remains across Spring Batch 4/5/6; the common APIs are \`FlowBuilder\`, \`.split(taskExecutor)\`, and \`.add(flow1, flow2)\`.

~~~java
// General concept; must use imports for the exact version
Flow parallel = new FlowBuilder<SimpleFlow>("parallel")
        .split(taskExecutor)
        .add(flowOfOrders, flowOfInvoices)
        .build();
~~~

Independence between flows is a business-logic condition, not a guarantee enforced by the compiler. Two flows writing to the same table or the same file can contend on locks or overwrite output. When moving from Batch 5 to 6, check the packages of \`Step\`, \`Job\`, listeners, and related beans; also calculate the DataSource connections needed for **all concurrently running flows**, not just a single flow.

**A familiar migration bug:** the code compiles, but the actual executor is synchronous or the bean is not wired into the split flow, causing the steps to run sequentially again. Verify using StepExecution timestamps rather than just reading configuration.

## 6. Partitioning: API and Package Changes in Batch 6

Partitioning preserves the idea of splitting one step into multiple **StepExecution** instances with separate **ExecutionContext**s; the manager partitions the data ranges and workers process their assigned share. Whether splitting in a single JVM or across multiple JVMs, you must ensure data boundaries do not overlap and restarts process incomplete partitions properly.

### 6.1. Interface Package Changes in Spring Batch 6

Several classes in the partition SPI changed packages:

| Name | In Spring Batch 5.x | In Spring Batch 6.x |
| --- | --- | --- |
| \`Partitioner\` | \`org.springframework.batch.core.partition.support.Partitioner\` | \`org.springframework.batch.core.partition.Partitioner\` |
| \`PartitionNameProvider\` | \`org.springframework.batch.core.partition.support.PartitionNameProvider\` | \`org.springframework.batch.core.partition.PartitionNameProvider\` |
| \`PartitionStep\` | \`org.springframework.batch.core.partition.support.PartitionStep\` | \`org.springframework.batch.core.partition.PartitionStep\` |
| \`StepExecutionAggregator\` | \`org.springframework.batch.core.partition.support.StepExecutionAggregator\` | \`org.springframework.batch.core.partition.StepExecutionAggregator\` |

At the same time, \`Step\`, \`StepExecution\`, and \`StepContribution\` moved from \`org.springframework.batch.core\` to \`org.springframework.batch.core.step\`; some metadata classes moved to \`...job\` or \`...job.parameters\`.

When the IDE reports \`cannot find symbol\` after upgrading to Batch 6, **check the migration guide before replacing a class with another seemingly similar implementation**. Many errors are simply outdated imports.

### 6.2. Local Partitioning

Common declaration style:

~~~java
// Conceptual partitioning example for Spring Batch 6.x
return new StepBuilder("partition.manager", jobRepository)
        .partitioner("partition.worker", partitioner)
        .step(workerStep)
        .gridSize(8)
        .taskExecutor(taskExecutor)
        .build();
~~~

\`gridSize(8)\` affects the number of work slices created, **not** a guarantee that eight threads run concurrently: actual concurrency also depends on the executor and partition handler. If there are not enough workers or DB connections, slices may be queued.

### 6.3. Restartability Does Not Come From the Builder API

For example, an ID-range Partitioner must preserve stable semantics:

~~~text
partition0 → id >= 1       AND id < 250001
partition1 → id >= 250001  AND id < 500001
partition2 → id >= 500001  AND id < 750001
partition3 → id >= 750001  AND id < 1000001
~~~

During migration, do not opportunistically change partitioning logic from IDs to offsets, rename partitions, or change ExecutionContext serialization and assume restarting old jobs remains safe. If underlying data is mutating, offsets can cause an item to land in a different partition on restart.

## 7. spring-batch-integration: Remote APIs May Change Signatures

**Remote chunking** and **remote partitioning** use Spring Integration so manager and workers communicate via messages. Both sides must agree on contracts for payload, metadata, serialization, and result acknowledgment mechanisms.

### 7.1. Do Not Pick an Arbitrary spring-batch-integration Version

With Batch 5.x, integration components are built on the Spring Integration 6 ecosystem; with Batch 6.0, the foundation moves to Spring Integration 7, and 6.1 aligns with Spring Integration 7.2. You must pick a mutually supported version set and keep it consistent through dependency management.

~~~kotlin
// Gradle Kotlin DSL, when using Spring Boot dependency management/BOM
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-batch")
    implementation("org.springframework.batch:spring-batch-integration")
    // Broker adapter: only add the module matching the actual transport
}
~~~

The snippet above intentionally does not hardcode versions: let the appropriate Spring Boot dependency management decide. In standalone builds without a BOM, you must pin all versions in a tested compatibility matrix.

### 7.2. Specific Changes When Moving 5 → 6

| Remote Processing API | Change in Batch 6 | How to Handle |
| --- | --- | --- |
| \`ChunkHandler\` | Renamed to \`ChunkRequestHandler\` | Update types/imports and check adapters using this interface |
| \`JobLaunchingMessageHandler(JobLauncher)\` | Constructor takes \`JobOperator\` | Inject \`JobOperator\` per Batch 6 configuration |
| \`JobLaunchingGateway(JobLauncher)\` | Constructor takes \`JobOperator\` | Update bean and job launching contract |
| \`RemoteChunkingManagerStepBuilder(String)\` | Old constructor removed | Use builder/constructor supporting JobRepository in your version |
| \`RemotePartitioningManagerStepBuilder(String)\` | Old constructor removed | Configure with 6.x builder API, providing repository |
| \`RemotePartitioningWorkerStepBuilder(String)\` | Old constructor removed | Update builder to new signature |
| \`RemotePartitioningWorkerStepBuilder#repository(...) \` | An old configuration path removed | Use constructor/bean appropriate for version |
| \`RemotePartitioningWorkerStepBuilder#tasklet(tasklet)\` and \`#chunk(completionPolicy)\` | Old signatures removed | Check 6.x API before creating worker step |

**Example error:** after upgrading, the IDE reports that constructor \`RemotePartitioningWorkerStepBuilder(String)\` cannot be found. The issue is a builder signature change, not that remote partitioning was removed from Spring Batch.

### 7.3. Spring Batch 6.1 Adds RemoteChunkingManagerBuilder

In Spring Batch **6.1**, \`RemoteChunkingManagerBuilder\` is introduced to configure the manager based on the new \`ChunkOrientedStep\`. \`RemoteChunkingManagerStepBuilder\` and its corresponding factory are deprecated in favor of the new builder.

~~~java
// Spring Batch 6.1 example — requests/replies/reader/tx variables are already configured
Step managerStep = new RemoteChunkingManagerBuilder("remote.manager", jobRepository)
        .outputChannel(requests)
        .inputChannel(replies)
        .<Trade, Trade>chunk(100)
        .reader(reader)
        .transactionManager(transactionManager)
        .build();
~~~

Special notes:

- You must configure **request/reply channels before calling \`chunk(int)\`**.
- The builder already sets a dedicated writer that sends chunks; do not replace it with a regular business writer.
- If the Reader requires a JDBC transaction, provide an appropriate transaction manager; the new engine defaults to resourceless.
- All remote workers must be compatible in payload, serializer, message headers, and processing logic.

When running Batch 6.0, do not copy the 6.1 \`RemoteChunkingManagerBuilder\` example if that API is not yet on the classpath.

### 7.4. Async Item APIs and Local Chunking Move Modules in 6.1

The classes:

- \`AsyncItemProcessor\`
- \`AsyncItemWriter\`
- \`ChunkTaskExecutorItemWriter\`

were moved from \`spring-batch-integration\` to **\`org.springframework.batch.core.step.item\` in \`spring-batch-core\`** in Batch 6.1. The old classes in \`spring-batch-integration\` are retained as deprecated subclasses for compatibility.

Implication: if an application only performs **async item processing** or **local chunking** without message channels/remoting, you do not need \`spring-batch-integration\` just to use these APIs on 6.1. During migration, update imports to the target module before removing the old dependency.

## 8. JobRepository and Batch Infrastructure Configuration Change by Version

### 8.1. Spring Batch 5: JDBC Infrastructure and Legacy Configuration

Example when using manual configuration with Batch 5:

~~~java
// Batch 5 — illustrating configuration with a JDBC repository
@EnableBatchProcessing(
        dataSourceRef = "batchDataSource",
        transactionManagerRef = "batchTransactionManager"
)
class BatchInfrastructureConfig {
}
~~~

### 8.2. Spring Batch 6: Separating Metadata Store Selection

Batch 6 adds the **\`@EnableJdbcJobRepository\`** and **\`@EnableMongoJobRepository\`** annotations. \`@EnableBatchProcessing\` is responsible for general attributes; JDBC/Mongo-specific configuration lives in the corresponding annotation.

~~~java
// Batch 6 — example when explicitly configuring a JDBC repository
@EnableBatchProcessing
@EnableJdbcJobRepository(
        dataSourceRef = "batchDataSource",
        transactionManagerRef = "batchTransactionManager"
)
class BatchInfrastructureConfig {
}
~~~

This example is for applications **manually configuring Batch infrastructure**. When using Spring Boot auto-configuration, follow Boot's mechanism before adding manual annotations; adding \`@EnableBatchProcessing\` can alter the expected auto-configuration path.

In Batch 6, \`DefaultBatchConfiguration\` defaults to **resourceless batch infrastructure**. If a job needs **persistent StepExecution/ExecutionContext storage for restart**, especially in remote partitioning or with multiple workers, you must choose a **JobRepository with appropriate persistence**. ResourcelessJobRepository is not an automatic replacement for a shared JDBC repository in a distributed job requiring restart.

For programmatic configuration, \`JdbcDefaultBatchConfiguration\` and \`MongoDefaultBatchConfiguration\` are two new options for dedicated stores.

## 9. Changes Directly Affecting Retry/Restart

### 9.1. ChunkListener in the New Batch 6 Engine

Spring Batch 6 changes listener callbacks in the \`ChunkOrientedStep\` engine:

| Aspect | Legacy Batch 5 Engine | New Batch 6 Engine |
| --- | --- | --- |
| \`afterChunk\` | Called after the chunk transaction has committed | Called **inside the transaction**, before commit |
| \`afterChunkError\` | After rollback under the old transaction context | Replaced by \`onChunkError(Exception, Chunk)\` when processing fails, before rollback |
| Exceptions thrown by item/step listeners | In some paths could be handled like item errors for retry/skip | In the new engine, listener exceptions are treated as fatal errors, failing the step without following item retry/skip policy |

**Real-world scenario:** v5 code publishes a “chunk committed” event inside \`afterChunk\`. When moving to the new v6 engine, that callback can run **before the actual commit**. Downstream systems receive the event, but the DB subsequently rolls back: inconsistent data. When upgrading, move event publishing to a **true post-commit** mechanism, or design an appropriate transactional outbox.

### 9.2. Retry and Skip in the New Chunk Engine

In Batch 6, the new chunk engine uses retry support from Spring Framework 7; retry/skip APIs may differ from Batch 5's legacy fault-tolerance configuration. Do not just copy \`.retry(...)\`, \`.retryLimit(...)\` from old code and assume they have the exact same effect on the new builder.

Before switching engines, check each failure category:

1. Transient read errors.
2. Business errors inside the Processor.
3. Database write errors and transaction rollback.
4. Errors inside listeners.
5. Messaging errors between manager/workers.
6. Failures occurring after DB commit but before the manager receives the result.

Enabling retry does not provide an **exactly-once** guarantee for all side effects; you still need unique keys, idempotent writers, checkpoints, and replay policies.

### 9.3. JobParameters, ExecutionContext, and Schema

Spring Batch 5 changed the JobParameters model compared to 4 and updated metadata/serializer formats for the new ecosystem. Batch 6 further changes the parameter model, where \`JobParameter\` contains its name and becomes immutable; several domain classes, repository APIs, and packages changed.

For restartable jobs and remote workers, pay special attention to:

- Whether the database **metadata schema** has been upgraded with the appropriate migration script/DDL.
- Whether old JobParameters/ExecutionContext entries can be deserialized by the new version.
- Whether job, step, partition names, and identifying parameters changed unintentionally.
- Whether reader state (cursor, offset, ID range, file name) still has equivalent meaning.
- Whether running workers can write metadata according to the new schema.
- Whether a job that failed on the old version is allowed to restart directly on the new version or must complete on the old version first.

Do not treat the ability to *migrate metadata* as a guarantee that every in-flight job can restart safely after application semantic changes.

## 10. Package Changes Can Also Break the Observability Layer

In Batch 5, counters such as \`readCount\`, \`writeCount\` in \`StepExecution\` and \`StepContribution\` changed from \`int\` to \`long\`. If the system uses DTOs, mappers, SQL, or Prometheus rules with smaller numeric types, check casting and overflow.

Spring Batch Micrometer metric tags were renamed between 4.x and 5.x (for example, tag names prefixed with the metric name). An older dashboard can **lose charts** after an upgrade even though jobs still succeed.

Batch 6 adds observability via **Java Flight Recorder** and continues changing some APIs/metrics. When upgrading versions:

- Verify actual metric/tag names emitted in the running version.
- Ensure dashboards measure **successfully written items**, elapsed time, retry/rollback, and queue depth.
- Measure **executor threads, DataSource connection pool, broker, and database lock waits** alongside Batch metrics.
- Identify the true bottleneck before comparing performance across versions.

**Example:** after upgrading, a dashboard shows 0 items/sec because the query uses an old label. That is completely different from the job actually processing 0 items.

## 11. Distributed System Compatibility Is Not Just Library Versions

A production remote partitioning or remote chunking system typically has a manager, multiple workers, a broker, and a shared JobRepository. During an upgrade, **wire protocol**, **schema**, and **libraries** all matter.

~~~mermaid
flowchart TB
    M["Manager: Batch 5.2 / 6.1?"] --> Q["Broker / request-reply channels"]
    Q --> WA["Worker A: which version?"]
    Q --> WB["Worker B: which version?"]
    M --> JR[("JobRepository schema")]
    WA --> JR
    WB --> JR
    WA --> DB[("Business data")]
    WB --> DB
~~~

Do not assume a **Batch 6.1 manager** can safely communicate directly with a **Batch 5.2 worker** just because both use the same message broker. You must verify whether messages, type serialization, response payloads, correlation IDs, JobRepository schema, and chunk/partition behavior support mixed-version operation.

**Lower-risk rollout approach when breaking changes exist:**

1. Pause accepting new jobs/partitions or deploy a separate independent processing pipeline.
2. Let old requests finish, monitoring in-flight work and queue backlog.
3. Ensure jobs requiring restart have a dedicated handling plan; back up required metadata and data.
4. Upgrade components first in a test environment using the same contract/version.
5. Verify schema, serializers, and metadata for both manager/workers.
6. Test worker/manager failures and restarts.
7. Cut over one validated deployment unit at a time; observe results before increasing concurrency.

If mixed-version rolling deployment is required, you must have **concrete compatibility evidence**, versioned message contracts, and a clear rollback/cutover plan. Never guess compatibility across major versions.

## 12. Migration Example: 5.2 → 6.1 for an Invoice Processing Step

Suppose a job reads invoices from a DB, calculates fees, and posts results. On Batch 5.2, the operations team uses:

~~~java
// Batch 5.2
return new StepBuilder("invoiceStep", repo)
        .<Invoice, Result>chunk(200, tx)
        .reader(invoiceReader)
        .processor(feeCalculator)
        .writer(resultWriter)
        .taskExecutor(workerExecutor)
        .build();
~~~

On Batch 6.1, the syntactic migration to the new engine is:

~~~java
// Batch 6.1
return new StepBuilder("invoiceStep", repo)
        .<Invoice, Result>chunk(200)
        .transactionManager(tx)
        .reader(invoiceReader)
        .processor(feeCalculator)
        .writer(resultWriter)
        .taskExecutor(workerExecutor)
        .build();
~~~

Even though the two configurations look very similar, you need to evaluate:

| Component | Post-Upgrade Question |
| --- | --- |
| Reader | Previously called concurrently per chunk; now reads on the main thread. Does Reader become a new bottleneck? |
| Processor | Is it thread-safe? Does it rely on a transaction bound to the main thread or ThreadLocal? |
| Writer | Writes on the main thread in the new engine; do write operations slow down the whole pipeline? |
| Transaction | Does \`tx\` manage the target DB properly? Does Processor need its own transaction? |
| Retry/skip | Are the old policies still attached to the right exception types and callbacks? |
| JobRepository | Are JDBC metadata/serializers/schema suitable for 6.1 and restart requirements? |
| Executor | Are queue size, thread count, task rejection, and shutdown configured properly? |
| Performance | Do throughput and job duration improve given the actual bottleneck? |

If the new **writer** becomes a bottleneck because it runs sequentially, consider **local chunking** or **partitioning** instead of just increasing \`workerExecutor\`. If the **reader** is the bottleneck, optimize queries, pagination, or split input with stable boundaries so workers read independently.

### When to Keep the Legacy Engine During a Transition?

Batch 6 still provides the deprecated legacy chunk engine path to support step-by-step migration. One option is to upgrade builds and dependencies first, verify restarts, and then switch to the new engine in a separately tested change. However, you should not continue building new features on the legacy API just because the old code still runs.

## 13. Distinguishing Compile Errors from Operational Errors

| Symptom After Upgrade | Common Root Cause | How to Verify |
| --- | --- | --- |
| \`StepBuilderFactory\` cannot be injected | Factory is no longer exposed as before | Switch to builders taking JobRepository |
| \`chunk(100, tx)\` emits deprecated warning on Batch 6 | Legacy engine API | Switch to \`chunk(100).transactionManager(tx)\` after checking behavior |
| Cannot import old \`Partitioner\` | Package moved in 6 | Use \`core.partition\` package per Javadoc |
| \`JobLaunchingMessageHandler\` constructor mismatch | Needs \`JobOperator\` in 6 | Update collaborator and test launch |
| Missing \`RemoteChunkingManagerBuilder\` | Project is still on 6.0 or lower | Check artifact/version; new builder arrives in 6.1 |
| \`AsyncItemWriter\` shows deprecated warning in integration 6.1 | Class moved to core | Use class from \`core.step.item\` |
| Processor loses transaction on upgrade to 6 | New engine runs processor on worker threads | Verify transaction propagation/ThreadLocal |
| Step is fast but writes duplicates after restart | Checkpoint, idempotency, or semantics changed | Force mid-chunk failure, reconcile by business key |
| Dashboard disappears | Tags/metrics changed | Inspect actual metrics emitted by that version |
| Remote worker does not receive messages | Incompatible payload, serializer, or contract | End-to-end test with locked manager/worker versions |

## 14. Scaling Migration Testing Process

A version upgrade is an architectural change that can cause data corruption. A proper test suite consists of four layers:

### Layer A — Build and Dependency Verification

- Confirm resolved versions via Gradle/Maven and dependency management.
- Ensure no two different versions of \`spring-batch-core\`, \`spring-batch-infrastructure\`, or Spring Integration jars coexist on the classpath.
- Verify JDK, Spring Framework, Spring Boot, and broker adapter compatibility.
- Compile and run unit tests for Partitioner, Reader/Processor/Writer, handlers, and listeners.

### Layer B — Correctness Verification

- Use a dataset with known counts, business keys, and expected aggregate totals.
- Run sequentially first and save a reconciliation snapshot.
- Run with concurrency enabled, comparing output by key; **do not compare counts alone**.
- Verify ordering if the business logic genuinely requires order.
- Test one slow partition, one failing worker, and one connection timeout.

### Layer C — Restart/Transaction Verification

- Force job failure **before commit**, **after commit**, inside listeners, during broker redelivery, and during manager shutdown.
- Restart with the same JobParameters per JobInstance mechanics; do not create different parameters to mask replay bugs.
- Confirm already-committed items cause no duplicate side effects; uncommitted items can still be reprocessed.
- Inspect StepExecution/ExecutionContext, retry count, rollback count, and final exit status.

### Layer D — Performance Verification

Keep dataset, hardware, and background load comparable between versions. Compare:

| Metric | Meaning |
| --- | --- |
| Total elapsed time | Does it meet the batch window? |
| Read/processed/written items/sec | Did the bottleneck shift from Reader to Processor/Writer? |
| CPU, heap, GC, active threads | Are workers genuinely running concurrently? |
| DataSource active/pending and DB waits | Does scaling exceed DB resource capacity? |
| Broker backlog, in-flight requests | Is remote chunking/partitioning congested? |
| Retry/rollback, listener errors, and duplicate keys | Does the new version preserve reliability? |
| Per-partition duration | Is there skew or an overly slow tail partition? |

A faster run that loses items or cannot restart safely **fails migration requirements**.

## 15. Minimum Test Matrix for Scaling Models

| Model | What to Check on Version Change | Failures to Inject Intentionally |
| --- | --- | --- |
| Multi-threaded step | Which thread and transaction invoke Reader/Processor/Writer | Processor exception; DB timeout; item ordering |
| Parallel steps | Whether split flows still run concurrently, transition statuses are right | One flow fails while other flows are running |
| Local partitioning | Partitioner imports/APIs, StepExecution, and ExecutionContext | One partition fails and restarts |
| Remote partitioning | Message contract, JobRepository, serializer, and worker version | Worker disconnects, delayed message arrival |
| Remote chunking | Builder/handler, request-reply, idempotency | DB commit succeeds but reply is lost |
| Local chunking (6.x) | ChunkProcessor handles transactions, retry/skip | Chunk fails mid-processing |
| Async item processing (6.1) | \`AsyncItemProcessor/Writer\` imports and Future/asynchronous result handling | Asynchronous processor failure, executor shutdown |

## 16. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “I fixed the imports; migration is done.” | You still must verify behavior, transactions, restarts, and performance. |
| “\`taskExecutor\` always parallelizes the same unit of work.” | Batch 5.2 and the new Batch 6 engine have different concurrency models. |
| “Deprecated APIs will be maintained and optimized forever.” | Deprecation is a transition path; check removal timelines and plan upgrades. |
| “Omit the transaction manager because the constructor allows it.” | The resourceless default does not guarantee JDBC rollback for business logic. |
| “Spring Boot 3 can arbitrarily use Batch 6.” | Use a supported dependency set and test thoroughly; do not force a single version. |
| “Manager and worker on different major versions still connect via the broker.” | Messaging and metadata compatibility must be verified; there is no default guarantee. |
| “The old JobRepository schema definitely works after upgrade.” | You must run/check schema migrations, serializers, and historical data. |
| “The old worker count on Batch 6 will have identical throughput.” | A different engine can shift bottlenecks to Reader/Writer or the DB. |
| “\`afterChunk\` is still only called after commit.” | On the new Batch 6 engine, this callback runs inside the transaction, before commit. |
| “Passing the build means no restart testing is needed.” | Retry/restart is an essential part of Spring Batch scaling operations. |

## 17. Checklist Before Putting a New Version into Production

- [ ] Recorded the exact **Spring Boot – Spring Batch – Spring Framework – Spring Integration – JDK** combination in use.
- [ ] Used **version-matched reference/Javadoc**, without copying “latest” examples into older branches.
- [ ] Replaced factories, builders, imports, and constructors that changed or were removed.
- [ ] Identified which chunk engine is active: **legacy** or **new**.
- [ ] Evaluated thread safety/transactions according to **that specific engine's concurrency semantics**.
- [ ] Verified \`@EnableJdbcJobRepository\` or corresponding Boot config and persistent metadata DB.
- [ ] Checked listener and retry/skip migration, especially post-commit side effects.
- [ ] Ensured JobParameters, ExecutionContext, partition naming, and schema are migrated with a plan.
- [ ] Tested manager/workers, message contracts, redelivery, and in-flight state if distributed processing is used.
- [ ] Checked DB pool/connections, executor threads, and broker limits for the **new replica count**.
- [ ] Measured elapsed time, throughput, rollbacks, and reconciled before/after data.
- [ ] Prepared a rollback/cutover plan, noting migrated metadata may not be backward-compatible with the old version.

## 18. Official Documentation for Cross-Checking

The pages below help verify API signatures and changes by version line:

1. [Spring Batch 5.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-5.0-Migration-Guide) — JDK 17, builder factories, transaction manager, counters, metrics.
2. [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — legacy multi-threaded chunk behavior.
3. [Spring Batch 6.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide) — package changes, JobRepository, chunk engine, listeners, remote handlers/builders.
4. [Spring Batch 6.0 — What's New](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html) — new chunk engine, concurrency model, local chunking.
5. [Spring Batch 6.1 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html) — multi-threaded steps and local/remote models in the stable 6.1 release at the time of writing.
6. [Spring Batch 6.1 — What's New](https://docs.spring.io/spring-batch/reference/whatsnew.html) — changes in the new minor release.
7. [RemoteChunkingManagerBuilder Javadoc 6.1](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerBuilder.html) — new builder, channel configuration, and transactions.
8. [Spring Batch 6.1 GA Announcement on 19/11/2026](https://spring.io/blog/2026/11/19/spring-batch-6-1-0-available-now/) — changes and compatibility requirements of 6.1.
9. [Spring project generations](https://spring.io/projects/generations/) — compatibility matrix across Spring Boot and Spring project generations.

**When reading documentation for versions other than 6.1**, prefer the corresponding versioned page and the Javadoc for the exact artifact rather than mechanically applying conclusions about new API signatures.

## 19. Key Takeaways

When scaling Spring Batch for large datasets, you must consider **both the processing model and the version providing the API**. Moving from 4.x to 5.x brings major changes to builders and the Java baseline; moving from 5.x to 6.x also changes **chunk engine, concurrency semantics, transaction/listener behavior, packages, and infrastructure**; and 6.1 adds a new remote chunking builder and moves async/local chunking APIs into core.

The practical rule is: **lock down the version → read APIs for that exact version → determine the parallel execution unit and transactions → test failures/restarts → measure real throughput and resources**. A migration is only complete when data results are accurate, jobs can recover as required, and processing capacity still meets the batch window within infrastructure limits.
