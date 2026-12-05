# Deploying Manager and Worker in the Same Spring Batch Application

When a batch job must read, transform, and write millions of records, splitting the work into multiple **partitions** helps leverage CPU threads, I/O wait time, and database resources. The easiest deployment pattern to start with is placing both the **manager step** and **worker step** inside the same Spring Batch application. The manager defines the partitions; the workers process each partition on threads managed by the application.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, deployment choices must align with core goals: measuring the actual bottleneck, preserving thread safety, protecting retry/restart capability, running jobs reliably, and choosing a scaling model based on CPU, RAM, DB connection limits, and real infrastructure constraints. This lesson dives into configuring and deploying **manager and worker in the same application**, from Java to containers, operations, monitoring, and recovery.

> **Reference versions:** Java 17, Spring Batch 5.x, Spring Boot 3.x, PostgreSQL. The examples demonstrate usable architecture; production environments require security hardening, schema migrations, tracing, and load testing. For other Spring Batch/Boot versions, cross-check the corresponding APIs.

## 1. What does "in the same application" mean?

In Spring Batch, **manager** and **worker** are step roles, not two independent services by default:

- **Manager step** selects the scope and creates child `StepExecution` instances from a `Partitioner`; it coordinates execution and aggregates status.
- **Worker step** runs the `ItemReader → ItemProcessor → ItemWriter` logic for the data in one partition's `ExecutionContext`.
- **`TaskExecutorPartitionHandler`** dispatches worker `StepExecution` tasks to a `TaskExecutor`, usually a thread pool inside the **same JVM process**.
- **`JobRepository`** persists job, manager, and worker state; the metadata database must be configured persistently if restart is required.

**Two meanings of the phrase "same application" need to be distinguished:**

| Organization | Where manager/worker run | Middleware needed? | Scalability |
| --- | --- | --- | --- |
| **Local partitioning**: one running application, one Spring context | Manager and worker in the **same JVM**, on different threads | No | Scale-up within one JVM/pod and the data system's limits |
| **Same codebase/image but run as separate processes** | May have 1 manager pod and multiple worker pods | Yes, if using **remote partitioning** | Scale-out across multiple JVMs/nodes |

This lesson implements the first row. Packaging into a single JAR file or a single Docker image **does not automatically turn local partitioning into remote partitioning**. To run workers on other pods, you need a remote partitioning mechanism (such as request/reply messaging and a worker step receiving execution context), along with dedicated network error handling and state coordination.

### Architecture running within a single JVM

```mermaid
flowchart TD
    K["One Pod / JVM: batch application"] --> JL[JobLauncher]
    JL --> J["ordersJob"]
    J --> M["managerStep (PartitionStep)"]
    M --> P["RangePartitioner: ID ranges"]
    M --> H[TaskExecutorPartitionHandler]
    P --> H
    H --> T["ThreadPoolTaskExecutor: 4 threads"]
    T --> W1["workerStep: part0"]
    T --> W2["workerStep: part1"]
    T --> W3["workerStep: part2"]
    T --> W4["workerStep: part3"]
    W1 --> DB[(orders / processed_orders)]
    W2 --> DB
    W3 --> DB
    W4 --> DB
    M --> JR[(JobRepository metadata)]
    W1 --> JR
    W2 --> JR
    W3 --> JR
    W4 --> JR
```

The diagram shows at most four workers active concurrently; if the manager creates eight partitions, the remaining four wait in the queue. Each partition has its own `StepExecution`/`ExecutionContext`, even though all components share the same `ApplicationContext`.

**Difference from multi-threaded steps:** a multi-threaded step runs multiple chunks of a single step concurrently, which can make shared reader/writer state hard to manage. Local partitioning isolates data boundaries and metadata per worker `StepExecution`, which is typically easier to isolate on failure and restart when the data source splits cleanly. It also differs from parallel flows, where different steps run in parallel rather than multiple partitions handling the same type of work.

## 2. When should manager and worker be placed in the same application?

This model fits when data can be split independently by ID range, date, tenant, file, or a key set; a single JVM has sufficient RAM/CPU headroom; and the main bottleneck is I/O wait or query/write concurrency. It lowers operational cost compared to remote partitioning because no message broker, separate worker service, or partition transport protocol management is needed.

Do not assume adding more threads automatically increases throughput. If PostgreSQL is already saturated on CPU, IOPS, or write locks, extra workers only increase wait time. If you need to run across multiple machines due to CPU/RAM limits or worker isolation requirements, consider remote partitioning.

| Question to answer | Favors same application | Sign to reconsider architecture |
| --- | --- | --- |
| Can the dataset be split into independent parts? | Clear partition boundaries | Contention on the same records, global ordering required |
| Does one JVM have enough memory and CPU? | Headroom confirmed after load testing | Long GC pauses, OOM, or saturated CPU |
| Can the DB handle multiple workers? | Good queries/indexes, sufficient connection pool | Lock contention, timeouts, saturated DB I/O |
| Are additional processing nodes needed? | Not yet, one pod meets SLA | Need distribution across multiple JVMs or resource zones |
| Operational capability? | Prefer fewer components, easier debugging | Messaging, autoscaling, and distributed monitoring already in place |

## 3. Deployment problem example

A job receives an order ID range for **a finalized snapshot** from `JobParameters`, reads the `orders` table, and writes to `processed_orders`. Each partition is assigned a closed, non-overlapping ID range `[fromId, toId]`.

For example, with IDs from `1` to `100_000`, configured with `gridSize=8` and `poolSize=4`:

- `Partitioner` creates about 8 partitions, each covering up to 12,500 IDs.
- Four workers run concurrently while the other four wait; the actual partition count depends on range width.
- Workers read data in their assigned range using a `@StepScope` reader and write using SQL with a unique key.
- `JobRepository` stores checkpoints and results separately per worker; when the job restarts, metadata is used to determine which parts need to run again.

Example PostgreSQL tables:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE processed_orders (
    order_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);
```

In practice, you must define the input snapshot by batch window, cutoff timestamp, or staging table. Locking only `fromId/toId` does not guarantee immutable data if rows inside the range can still be updated or deleted; business processes must control this so a restart does not read a different dataset.

## 4. Configuring manager and worker in the same Spring Boot application

The Java code below demonstrates the core components. The application must include compatible dependencies such as `spring-boot-starter-batch`, the PostgreSQL JDBC driver, and a Spring Boot-configured `DataSource`/`JobRepository`. Do not add `@EnableBatchProcessing` if you are using Spring Boot's Spring Batch auto-configuration.

### 4.1. Defining partitioner, reader, writer, worker, and manager

```java
package example.batch;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.PartitionHandler;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrdersBatchConfig {

    record OrderRow(long id, BigDecimal amount) {}

    // Custom Partitioner generating stable partition keys within a batch window.
    // Class is non-final so Spring can create a scoped proxy.
    public static class RangePartitioner implements Partitioner {
        private final long fromId;
        private final long toId;

        public RangePartitioner(Long fromId, Long toId) {
            if (fromId == null || toId == null || fromId > toId) {
                throw new IllegalArgumentException("Invalid job ID range");
            }
            this.fromId = fromId;
            this.toId = toId;
        }

        @Override
        public Map<String, ExecutionContext> partition(int gridSize) {
            if (gridSize < 1) {
                throw new IllegalArgumentException("gridSize must be positive");
            }

            long length = Math.addExact(Math.subtractExact(toId, fromId), 1);
            long width = 1 + (length - 1) / gridSize;
            long start = fromId;
            int index = 0;
            Map<String, ExecutionContext> result = new LinkedHashMap<>();

            while (start <= toId) {
                // Avoid long overflow when computing boundaries.
                long end = start + Math.min(width - 1, toId - start);
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", start);
                context.putLong("toId", end);
                result.put("part" + index++, context);
                if (end == toId) {
                    break;
                }
                start = end + 1;
            }
            return result;
        }
    }

    // Values fixed in JobParameters so restarts use the same range.
    @Bean("ordersPartitioner")
    @StepScope
    public RangePartitioner ordersPartitioner(
            @Value("#{jobParameters['fromId']}") Long fromId,
            @Value("#{jobParameters['toId']}") Long toId) {
        return new RangePartitioner(fromId, toId);
    }

    // Local thread pool: at most four workers running concurrently.
    @Bean("partitionExecutor")
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("orders-part-");
        return executor;
    }

    // Each worker StepExecution gets its own reader and checkpoint.
    @Bean("ordersReader")
    @StepScope
    public JdbcCursorItemReader<OrderRow> ordersReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {
        return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("ordersReader")
            .dataSource(dataSource)
            .sql("SELECT id, amount FROM orders "
               + "WHERE id BETWEEN ? AND ? ORDER BY id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) ->
                new OrderRow(rs.getLong("id"), rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
    }

    @Bean("ordersWriter")
    public JdbcBatchItemWriter<OrderRow> ordersWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OrderRow>()
            .dataSource(dataSource)
            .sql("INSERT INTO processed_orders (order_id, amount) "
               + "VALUES (?, ?) "
               + "ON CONFLICT (order_id) DO UPDATE "
               + "SET amount = EXCLUDED.amount")
            .itemPreparedStatementSetter((order, ps) -> {
                ps.setLong(1, order.id());
                ps.setBigDecimal(2, order.amount());
            })
            .build();
    }

    @Bean("ordersWorkerStep")
    public Step ordersWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("ordersReader")
                JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("ordersWriter")
                JdbcBatchItemWriter<OrderRow> writer) {
        return new StepBuilder("ordersWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
    }

    @Bean("ordersPartitionHandler")
    public TaskExecutorPartitionHandler ordersPartitionHandler(
            @Qualifier("ordersWorkerStep") Step worker,
            @Qualifier("partitionExecutor") TaskExecutor executor) {
        TaskExecutorPartitionHandler handler = new TaskExecutorPartitionHandler();
        handler.setStep(worker);
        handler.setTaskExecutor(executor);
        handler.setGridSize(8);
        return handler;
    }

    @Bean("ordersManagerStep")
    public Step ordersManagerStep(
            JobRepository jobRepository,
            @Qualifier("ordersPartitioner") Partitioner partitioner,
            @Qualifier("ordersPartitionHandler") PartitionHandler handler) {
        return new StepBuilder("ordersManagerStep", jobRepository)
            .partitioner("ordersWorkerStep", partitioner)
            .partitionHandler(handler)
            .build();
    }

    @Bean("ordersJob")
    public Job ordersJob(
            JobRepository jobRepository,
            @Qualifier("ordersManagerStep") Step manager) {
        return new JobBuilder("ordersJob", jobRepository)
            .start(manager)
            .build();
    }
}
```

**Key highlights of the configuration:**

1. `ordersManagerStep` holds the coordination logic; `ordersWorkerStep` holds the read/write logic. Both are beans in the same application.
2. `ordersPartitioner` reads the **manager step's** `JobParameters`, creating partitions with deterministic names and ID ranges; `@StepScope` allows resolving parameter values when the step executes.
3. `ordersReader` uses `@StepScope` so a stateful `JdbcCursorItemReader` is not shared across worker threads. Each worker gets its own `fromId/toId` and its own checkpoint.
4. `TaskExecutorPartitionHandler` runs workers in a four-thread pool; `gridSize=8` hints at the number of partitions, **not** the number of threads.
5. `JdbcBatchItemWriter` in this example has no per-item mutable state after initialization and writes within a transaction; PostgreSQL's `ON CONFLICT` clause makes results safer when reprocessing an ID. Custom stateful writers must be evaluated separately.
6. The SQL query uses `BETWEEN` with **inclusive** endpoints; the `Partitioner` starts the next partition at `end+1` to avoid overlapping boundaries.

This is a local partitioning deployment example, not a remote communication system. Spring Batch components share the `DataSource`, transaction manager, and `JobRepository`; an uncaught exception in one worker can fail the step/job, and an abrupt JVM termination impacts all running partitions.

### 4.2. Launching exactly one job on container startup

You can let Spring Boot auto-launch `Job` on startup in simple apps. However, when you need to control the **batch window**, restart parameters, and container exit code, choose an explicit launch strategy. The following example **disables job auto-run** and invokes `JobLauncher` once with stable parameters:

```java
package example.batch;

import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class OrdersBatchApplication {

    public static void main(String[] args) {
        ConfigurableApplicationContext context =
            SpringApplication.run(OrdersBatchApplication.class, args);
        System.exit(SpringApplication.exit(context));
    }

    @Bean
    ApplicationRunner launchOrders(
            JobLauncher jobLauncher,
            @Qualifier("ordersJob") Job job,
            @Value("${batch.window-id}") String windowId,
            @Value("${batch.from-id}") long fromId,
            @Value("${batch.to-id}") long toId) {
        return (ApplicationArguments args) -> {
            JobParameters params = new JobParametersBuilder()
                .addString("windowId", windowId)
                .addLong("fromId", fromId)
                .addLong("toId", toId)
                .toJobParameters();

            // Example assumes a synchronous JobLauncher that returns only after completion.
            JobExecution result = jobLauncher.run(job, params);
            if (result.getStatus() != BatchStatus.COMPLETED) {
                throw new IllegalStateException(
                    "ordersJob ended with " + result.getStatus());
            }
        };
    }
}
```

With the default synchronous `JobLauncher`, `ApplicationRunner` waits for the job to finish. Then `main` closes the application context and returns the process exit code to Docker/Kubernetes. If you customize `JobLauncher` to be asynchronous, you cannot use this runner as-is: you must wait for `JobExecution` to reach a terminal status and determine the exit code from the final outcome. Web applications serving APIs should also not call `System.exit` this way.

### 4.3. Deployment properties

Example `application.yml` (actual values injected from environment variables at container runtime):

```yaml
spring:
  main:
    web-application-type: none
  batch:
    job:
      enabled: false  # ApplicationRunner is responsible for launching the job.
    jdbc:
      initialize-schema: never  # Manage schema via separate migrations.
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}
    hikari:
      maximum-pool-size: 12
      connection-timeout: 30000

batch:
  window-id: ${BATCH_WINDOW_ID}
  from-id: ${BATCH_FROM_ID}
  to-id: ${BATCH_TO_ID}
```

Create the Spring Batch metadata schema matching your version and database type **before running the job**, using the appropriate migration/admin tool. `initialize-schema: never` fits environments with managed schemas; if the DB lacks metadata tables while using this setting, startup or job execution will fail.

`maximum-pool-size: 12` is only a starting value for measurement. A pool of four workers using `JdbcCursorItemReader` may hold read connections throughout processing, while write transactions and `JobRepository` also need connections. Actual connection usage depends on the reader, transaction manager, driver, and runtime configuration, so measure active/idle/pending connections instead of applying a fixed formula.

## 5. Packaging and running as a batch container

For single-JVM deployment, package as **one Spring Boot application containing both the manager step and worker step**. Each run spawns a process where one `JobLauncher` starts the job and the thread pool processes the partitions.

Example Dockerfile once `app.jar` has been built:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /opt/batch
COPY app.jar app.jar
ENTRYPOINT ["java", "-jar", "/opt/batch/app.jar"]
```

In real builds, pin base image versions, scan dependencies, consider running as a non-root UID, size the heap according to memory limits, and use a managed registry. Only copy the built JAR in the pipeline; the example above omits build steps.

### 5.1. One Kubernetes Job per batch window

Example Kubernetes **Job** manifest (not an always-on web Deployment). Each new data run needs a Job name and `BATCH_WINDOW_ID` matching the snapshot. Restart attempts for the **same** window must keep all job-identifying parameters unchanged:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-batch-20261126
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 7200
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      terminationGracePeriodSeconds: 180
      containers:
        - name: orders-batch
          image: registry.example.com/orders-batch:1.0.0
          resources:
            requests:
              cpu: "1000m"
              memory: "1Gi"
            limits:
              cpu: "2000m"
              memory: "2Gi"
          env:
            - name: BATCH_WINDOW_ID
              value: "orders-2026-11-26"
            - name: BATCH_FROM_ID
              value: "1"
            - name: BATCH_TO_ID
              value: "100000"
            - name: SPRING_DATASOURCE_URL
              valueFrom:
                secretKeyRef:
                  name: orders-batch-db
                  key: jdbc-url
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-batch-db
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-batch-db
                  key: password
```

**What to understand about the manifest:**

- `Job` creates a pod that runs to completion. After the app exits, Kubernetes checks the **process exit code** to determine success/failure. `BatchStatus.FAILED` must result in a non-zero exit code (the example runner throws an exception if not completed).
- `backoffLimit: 0` prevents Kubernetes from automatically starting a new pod before batch metadata is verified after a failure. This fits a cautious demo; production can use controlled retries once safety is guaranteed by design.
- `terminationGracePeriodSeconds` gives the app time to close resources, though it does not guarantee every in-flight chunk finishes. Once the grace period expires, the pod may be forcefully killed.
- `activeDeadlineSeconds` terminates overly long jobs at the Kubernetes level; set it higher than valid batch duration and understand the impact of interrupting transactions mid-flight.
- Do not hard-code DB passwords or tokens in YAML; reference secrets and apply appropriate access permissions.
- The manifest illustrates a **fixed batch window**. If placed into a daily `CronJob`, you must generate the window/snapshot and corresponding parameters for **each scheduled run**; do not use a fixed window ID, because a `COMPLETED` job instance cannot be re-run with the exact same identifying parameters.

**Do not increase `replicas` on a Deployment expecting to add local workers.** Each replica is a separate JVM and may launch its own manager/job; replicas do not automatically share thread-pool partitions with each other. To truly scale out, implement remote partitioning or coordinate independent job instances on non-overlapping datasets.

## 6. Resource sizing: threads, connections, heap, and chunks

With local partitioning, throughput can be constrained by any of several resources:

| Resource | Bottleneck symptoms | Tuning direction |
| --- | --- | --- |
| Thread pool | Long partition queue, CPU/DB still idle | Moderately increase worker count or reduce per-partition overhead |
| JDBC connection pool | Waiting for connections, timeouts, slow metadata | Measure connections/worker, increase pool within DB limits, or reduce threads |
| CPU | CPU near 100%, item processing time increases | Optimize processor, reduce contention, or increase CPU limit |
| Heap/GC | Increasing GC pauses, OOM in chunk/reader | Reduce chunk size, trim caches, measure live set, size heap properly |
| DB I/O or locks | Queries stay slow despite adding workers, deadlocks | Index on partition key, batch writes, lower concurrency |
| Skewed partitions | One partition runs much longer; others finish early | Partition by actual record/key distribution, not just ID range |
| JobRepository | Slow metadata writes/checkpoints | Ensure DB capacity and reasonable step/commit frequency |

Start benchmarking with 1, 2, 4, then 8 threads on the same dataset; keep DB and CPU configurations comparable. For example, with 2 vCPUs and 4 workers, efficiency depends on the CPU/I/O ratio. If a partition mostly waits on queries, four threads may work well; if every worker performs continuous CPU computation, going to eight rarely helps.

### `gridSize` and `poolSize` are not synonymous

- `gridSize = 8`: the level of work splitting requested by the manager; `Partitioner` may produce fewer if the input is small.
- `poolSize = 4`: at most four workers executed concurrently by this executor.
- `queueCapacity = 8`: number of tasks that can wait in the executor queue before being rejected per the rejection policy.
- `chunkSize = 200`: maximum items processed per chunk transaction (excluding filters, end of input, and error scenarios).

Setting `gridSize` too high increases `StepExecution` count, metadata writes, and scheduling overhead. Setting chunk size too high increases transaction duration and reprocessing cost on failure. Tune parameters based on **completion time, throughput, DB wait, rollback/retry rate, and partition skew**, not thread count alone.

## 7. Thread safety when manager and worker share a Spring context

A Spring application typically has many singleton beans; when moving from single-threaded to multi-threaded execution, not every bean is automatically thread-safe.

**Core principles:**

1. Stateful cursor/offset readers and `ItemStream` instances must be **separate instances per worker `StepExecution`**. In the example, `@StepScope` on `JdbcCursorItemReader` handles this; sharing a singleton reader across workers can drop or duplicate records.
2. Stateless processors without mutable state can generally be shared. If they hold counters, buffers, or mutable caches, audit thread safety or move them to step scope.
3. Singleton writers are only suitable if the writer itself supports concurrent invocation. A transactional DB writer like the example can be suitable once configured; a writer managing a shared output file or shared buffer requires dedicated design.
4. Do not use `static` fields to hold current partition info, job parameters, or chunk state.
5. In `ExecutionContext`, store only serializable/supported formats that are actually needed; avoid stuffing entire record lists or large JPA entity graphs into metadata.

**Transaction warning:** Partitions commit in separate transactions—there is no single transaction spanning the entire job. If three partitions complete and the fourth fails, committed data from the first three remains. That is standard batch behavior; the system must have a resume/idempotency strategy to continue safely.

## 8. Job identity, retry, restart, and recovery after pod death

### 8.1. Relationship between `JobParameters` and `JobInstance`

Spring Batch uses **job name + identifying `JobParameters`** to identify a `JobInstance`. For the example:

```text
Job name  = ordersJob
windowId  = orders-2026-11-26
fromId    = 1
toId      = 100000

=> Same identifying parameter set: same JobInstance.
=> Changing windowId or fromId/toId: different JobInstance.
```

If a job is already `COMPLETED`, invoking it again with the same identifying parameters typically throws `JobInstanceAlreadyCompleteException`. This is a safeguard against re-running the same instance, not an error to bypass by randomizing `run.id`. If the job is `FAILED`/`STOPPED` and restartable, launching with the **exact same identifying parameters** creates a new `JobExecution` for the same instance based on prior metadata.

Keep step names and partition names stable across restarts; if the partition map changes, previous worker state and checkpoints may no longer match.

### 8.2. How failures inside one JVM behave

| Scenario | Expected outcome | Recovery approach |
| --- | --- | --- |
| A worker throws a non-retryable business error | Worker `FAILED`; manager/job may fail | Fix root cause, restart same JobInstance |
| Transient DB timeout | Worker may retry if fault tolerance is configured | Bounded retries; do not bulk-skip DB errors |
| JVM OOM or pod receives `SIGKILL` | All running workers vanish; some metadata may stay `STARTED` | Verify process stopped, reconcile transactions/metadata, perform controlled recovery |
| Pod restarted with different JobParameters | Spring Batch treats it as a new JobInstance | Reuse identifying parameters if the goal is restart |
| Two managers run concurrently for the same window | May collide on launch or overlap data | Use a single coordinated launcher; enforce job instances and scheduling controls |
| Writer causes side effects outside the DB | Retry/restart may repeat side effects | Idempotency keys, outbox, or compensation mechanism |

Spring Batch cannot guarantee `FAILED` status is persisted to `JobRepository` when the entire process is killed abruptly. `StepExecution` or `JobExecution` rows can remain `STARTED` even when no process exists. **Do not blindly run SQL updates on BATCH_* tables to "unlock" jobs**; verify no job is still running, then use an operational procedure/`JobOperator` suited to your version and actual metadata to recover. In multi-operator environments, record decisions and evidence before modifying state.

### 8.3. Retry and idempotency

The example writer uses PostgreSQL `ON CONFLICT (order_id) DO UPDATE` so reprocessing the same ID does not create extra output rows. This makes reruns safer, though it does not cover every side effect:

- Sending emails, calling REST APIs, creating files, or publishing events requires dedicated idempotency keys/outbox patterns.
- If input changes between runs, an upsert can produce **different results**; a locked snapshot or versioning is required.
- If a writer partially succeeds outside the transaction and then throws an exception, the framework cannot roll back external systems.
- When a partition resumes from a checkpoint, verify no records are skipped or duplicated across boundaries.

Crucially, **checkpoint recoverability must be verified through testing**, not assumed merely from setting `saveState(true)`.

## 9. Operating and observing manager/worker in the same application

Running in one process simplifies deployment, not observability. Each worker's logs should enable minimal tracing:

```text
jobName=ordersJob
jobExecutionId=<id>
stepName=ordersWorkerStep:part3
stepExecutionId=<id>
partition=part3
range=37501..50000
readCount=...
writeCount=...
skipCount=...
rollbackCount=...
durationMs=...
```

`<id>` in the log example is a placeholder; values must come from runtime, never hard-coded. With many partitions, avoid per-item logging unless actively investigating and sensitive data is safeguarded.

| Observation layer | Metrics / events | Goal |
| --- | --- | --- |
| Job | `BatchStatus`, `ExitStatus`, elapsed time, SLA | Detect success, failure, SLA breach |
| Manager | Partition count, completed/failed/running counts | Track progress and work distribution |
| Worker | `readCount`, `writeCount`, `skipCount`, `rollbackCount`, runtime | Spot skewed partitions or poor data quality |
| Executor | Active threads, queue size, rejected tasks | Identify scheduling bottlenecks |
| JDBC pool | Active/idle/pending, acquisition time, timeouts | Detect connection exhaustion |
| DB | CPU, IOPS, lock waits, slow queries, deadlocks | Measure root bottlenecks |
| JVM/Pod | Heap usage, GC pauses, CPU throttling, OOM kills | Identify runtime limits |

Spring Batch can integrate with Micrometer/Actuator depending on dependencies and configuration; exact metric names vary by version. If using external scraping, pick a collection pattern suited to **short-lived batch pods** (such as pushing metrics to a backend upon completion) so data is not lost when the pod exits.

### Alerting conditions to include

- Job fails or breaches SLA; one partition runs abnormally long.
- `TaskRejectedException` from a full executor; connection pool timeouts.
- Sharp spike in `skipCount` or `rollbackCount` over baseline.
- `JobRepository` unreachable; commit/checkpoint errors.
- Multiple launchers running the same batch window concurrently.
- Pod OOMKilled, deadline exceeded, or terminated before completion.

## 10. Safe deployment workflow

Typical sequence to roll out local partitioning into a live environment:

1. **Lock input data:** define the batch window, immutable key list/range, and non-overlapping criteria; verify SQL uses indexes on the partition key.
2. **Prepare infrastructure:** create Spring Batch metadata tables for the exact version, input/output tables, least-privilege DB role; configure connection pool and secrets.
3. **Package one artifact:** build the JAR, create an image with both manager and worker; enforce one launcher per logical window and proper container exit codes.
4. **Set boundaries:** `gridSize`, thread pool, chunk size, CPU/memory, timeouts, and schedule from a measured baseline.
5. **Test on small data:** empty input, ID range smaller than `gridSize`, missing IDs, errors right at the boundary between two partitions.
6. **Test failures and restarts:** worker error mid-chunk, DB timeout, controlled pod termination; inspect metadata and output after recovery.
7. **Observe under increasing load:** track throughput, slowest partition, CPU/GC, JDBC connections, lock waits, and status logs per `StepExecution`.
8. **Increase concurrency only when beneficial:** measure speedup on representative data, reduce threads if DB/CPU saturates first.
9. **Establish operations:** assign ownership for restarts, reprocessing, reconciliation, and handling stuck jobs; never wipe metadata automatically to re-run.

## 11. Hands-on exercises

### Exercise 1 — Run multiple configurations in the same application

Load 100,000 orders and run one batch window in a test environment, comparing:

| Configuration | `gridSize` | Pool threads | Chunk size |
| --- | ---: | ---: | ---: |
| A — baseline | 1 | 1 | 200 |
| B — local partitioning | 8 | 4 | 200 |
| C — more smaller partitions | 16 | 4 | 200 |
| D — more threads | 16 | 8 | 200 |

Change the batch window ID between experiment runs or use isolated data/output copies; do not accidentally create new JobInstances writing into production tables. Measure runtime, throughput, p95 chunk duration if available, connection usage, DB CPU, and slowest partition. Explain why configuration D can be slower than B.

### Exercise 2 — Mid-run restart

Inject an intentional error in one worker after a few chunks. Inspect manager status, worker `StepExecution`, and the `processed_orders` table; then restart using the **exact same identifying `JobParameters`**. Verify completed partitions are skipped/reused per metadata, output rows are not duplicated, and checkpoints behave properly. Also test killing the pod to understand the difference between a normal exception and a process crash.

### Exercise 3 — From one pod to multiple pods

Sketch two designs:

- **Option A:** one batch pod with 4 worker threads, `TaskExecutorPartitionHandler`.
- **Option B:** one manager pod sending partitions over a message broker to 4 worker pods.

Compare behavior when the DB is the bottleneck, when one worker loses connectivity, retry requirements, infrastructure cost, and scale-out capability. Choose Option B only with evidence of single-JVM limits or clear distribution requirements.

## 12. Pre-operations checklist

- [ ] A single job launch mechanism exists and `JobParameters` clearly identify the batch window.
- [ ] Manager/worker share a persistent `JobRepository` configuration and version-matched metadata tables.
- [ ] Partition data is non-overlapping, with keys and boundaries stable across restarts.
- [ ] Stateful readers are instantiated per worker; shared processors/writers/listeners have been audited for thread safety.
- [ ] All write operations are rollback-safe or have appropriate idempotency mechanisms.
- [ ] Thread pool, connection pool, CPU, heap, and DB have been benchmarked on representative data.
- [ ] Container exits with a code reflecting job outcome, without staying alive indefinitely like a web service.
- [ ] Logs/metrics exist at job, manager, and individual worker levels; alerts fire on job failure or SLA breach.
- [ ] Restarts have been tested for worker errors, JVM termination, and skewed partitions.
- [ ] An intervention procedure exists when metadata remains in running state after a crash, alongside duplicate-run controls.

**Conclusion:** Placing manager and worker in the same application is a local partitioning model that increases processing capacity with minimal operational components. `TaskExecutorPartitionHandler` distributes partitions onto the JVM thread pool, while `JobRepository` retains recovery metadata. Deployment success depends on clean data boundaries, `StepExecution`-scoped state safety, measured resource limits, and tested retry/restart procedures. Only when a single JVM can no longer meet SLA and the bottleneck is confirmed do you have a sound basis to move to a distributed architecture.
