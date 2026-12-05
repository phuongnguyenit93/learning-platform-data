# RemoteStep in Spring Batch 6

## 1. Problem Statement and Learning Objectives

When a job processes large datasets, certain stages need to run on a different machine or cluster: a machine specialized for CPU-intensive report generation, a machine with access to a dedicated data store, or a node with more suitable memory and resources. Spring Batch 6 introduces **`RemoteStep`** so that a job running on a coordinator process can delegate **the entire execution of a step** to a remote worker via Spring Integration.

After this lesson, you will be able to:

- Explain accurately the execution flow of `RemoteStep` and the roles of `JobRepository`, the message broker, and `StepExecutionRequestHandler`.
- Configure a coordinator step and a worker execution step using the Spring Batch 6 API.
- Distinguish `RemoteStep` from multi-threaded steps, parallel steps, remote chunking, and remote partitioning.
- Identify limitations regarding performance, transactions, restartability, and operational risks when running distributed.
- Choose an architecture based on actual bottlenecks rather than assuming that adding workers automatically makes a job faster.

> **Version Scope:** `org.springframework.batch.integration.remote.RemoteStep` was introduced in **Spring Batch 6.0.0**. It is a distributed `Step` type, not the `RemotePartitioningWorkerStepBuilder` class or the remote chunking APIs from Spring Batch 5.

## 2. How Does `RemoteStep` Work?

Consider a `billingJob` job with an `invoiceRemoteStep` step. The job runs on the **manager**, while the actual invoice generation logic is declared in the `invoiceWorkerStep` bean on the **worker**. The manager does not run the business logic of `invoiceWorkerStep` in its own JVM.

```mermaid
sequenceDiagram
    autonumber
    participant J as Job on manager
    participant R as RemoteStep
    participant Q as Message broker
    participant H as StepExecutionRequestHandler
    participant W as Worker Step
    participant DB as Shared JobRepository

    J->>R: Execute invoiceRemoteStep
    R->>DB: Create/save StepExecution
    R->>Q: Send StepExecutionRequest
    Q->>H: Deliver request to worker
    H->>DB: Look up StepExecution and ExecutionContext
    H->>W: Locate step by name and execute(...)
    W->>DB: Write progress, status, ExecutionContext
    loop While step has not finished
        R->>DB: Poll StepExecution status
        DB-->>R: STARTED/COMPLETED/FAILED/...
    end
    R-->>J: Return step result to job
```

Key components:

| Component | Responsibility |
|---|---|
| `RemoteStep` | Represents the step in the manager's job; creates the remote execution request and monitors the result. |
| `remoteStepName` | Name of the **actual step** that the worker must find, e.g. `invoiceWorkerStep`. |
| `MessagingTemplate` and `MessageChannel` | Pushes requests from the manager to the Spring Integration flow; transport can be JMS or a suitable messaging mechanism. |
| `StepExecutionRequest` | Message identifying the execution instance to process; not a dataset of millions of records. |
| `StepExecutionRequestHandler` | Receives the request, fetches `StepExecution` from the shared repository, finds the step via `StepLocator`, and invokes execution. |
| `JobRepository` | Shared metadata store for manager and worker: `JobExecution`, `StepExecution`, `ExecutionContext`, status, and restart information. |

**Core point:** The manager creates the `StepExecution` record and sends a request to the worker. The worker updates the status and context in the **same metadata store**; the manager polls this store periodically to know when the step finishes. Completion does not rely on a result reply message like in remote chunking.

`invoiceRemoteStep` and `invoiceWorkerStep` are **two different names with two different roles**. One `RemoteStep` invocation represents **one remote step execution**. It does not automatically split 10 million data rows into 10 parts, nor does it automatically replicate a step across 10 workers.

## 3. When Should You Use It?

For example: an end-of-day billing system consists of the steps `validateInput → buildInvoices → publishReport`. The `buildInvoices` step requires a PDF generation library and may need a high-CPU machine or dedicated storage access. You place `buildInvoices` on a worker, while the overall job and step dependency orchestration stay on the manager.

`RemoteStep` makes sense when you need to **offload an entire business step** to another environment, for example:

- Offloading CPU/RAM load or data access privileges of one step away from the machine running the job.
- Keeping job orchestration centralized even when each type of work runs on a specialized cluster.
- Reusing a standard `Step` on a worker over a messaging protocol.

If the work needs to **increase throughput by having multiple workers process independent data slices concurrently**, consider **remote partitioning**; if the manager reads data and distributes chunks for workers to process/write, consider **remote chunking**. `RemoteStep` only changes **where execution happens**; performance may improve or degrade depending on target machine capacity and network overhead.

## 4. Architectural Prerequisites Before Writing Code

1. **Align versions and libraries.** Use Spring Batch 6 and the `spring-batch-integration` module; configure Spring Integration along with an adapter for the transport system, such as Spring Integration JMS and a JMS broker. The manager and worker need compatible payload/message conversion contracts.
2. **Share a persistent `JobRepository`.** Both applications must access the **same metadata store** and use a compatible Batch schema. An independent in-memory/resourceless repository per JVM does not meet this design.
3. **Declare the worker step with the exact name.** A bean named `invoiceWorkerStep` must exist in the worker's context and be discoverable by `StepLocator`. The manager must configure `remoteStepName` to match that name.
4. **Configure channels and broker.** The manager sends requests to the destination from which the worker consumes. Ensure queues, permissions, message conversion, persistence/acknowledgement, and redelivery handling are configured for the actual system.
5. **Grant the worker access to business data.** Sharing Batch metadata does not mean the worker automatically has access to the business DB, files, or services the step needs.
6. **Define ownership on deployment.** If running multiple worker instances, each request should be picked up by only one consumer; avoid delivering the same request concurrently to multiple instances. Limit the number of in-flight requests based on machine resources and database connection limits.

### Deployment Sketch

```text
Manager process:
    JobLauncher -> billingJob -> RemoteStep
                          |        |
                    JobRepository  v
                     (Shared DB) request channel -> durable queue

Worker process(es):
    durable queue -> inbound Spring Integration flow
                                  |
                    StepExecutionRequestHandler
                                  |
                       StepLocator("invoiceWorkerStep")
                                  |
                           invoiceWorkerStep
                                  |
                            Business DB/Storage

Both manager and worker read/write the shared Batch JobRepository.
```

For a single request, using a queue with multiple consumers distributes **execution placement**, but **does not automatically create multiple replicas of the work**.

## 5. Manager Configuration in Spring Batch 6

Below is the minimal Java configuration for the manager. The example intentionally separates the coordinator step name (`invoiceRemoteStep`) and the target step name (`invoiceWorkerStep`). Imports are omitted to focus on the API; broker/transport beans are wired in a later section.

```java
@Configuration
public class BillingManagerConfiguration {

    @Bean
    public Step invoiceRemoteStep(
            JobRepository jobRepository,
            MessagingTemplate messagingTemplate,
            @Qualifier("remoteStepRequests") MessageChannel requestChannel) {

        RemoteStep remoteStep = new RemoteStep(
                "invoiceRemoteStep",
                "invoiceWorkerStep",
                jobRepository,
                messagingTemplate
        );

        remoteStep.setMessageChannel(requestChannel);
        remoteStep.setPollInterval(5_000L);
        remoteStep.setTimeout(3_600_000L);
        return remoteStep;
    }

    @Bean
    public Job billingJob(
            JobRepository jobRepository,
            @Qualifier("invoiceRemoteStep") Step remoteStep) {

        return new JobBuilder("billingJob", jobRepository)
                .start(remoteStep)
                .build();
    }

    @Bean
    public DirectChannel remoteStepRequests() {
        return new DirectChannel();
    }
}
```

In the example, the values `5_000L` and `3_600_000L` represent the polling interval and expected wait timeout (5 seconds and 1 hour, respectively). These numbers are **configuration examples**, not recommended defaults for every system. Choose the poll interval and timeout based on actual execution duration, failure detection requirements, and metadata read load.

Regarding the API, the constructor requires four parameters:

```java
new RemoteStep(
    String name,
    String remoteStepName,
    JobRepository jobRepository,
    MessagingTemplate messagingTemplate
);
```

In addition to the constructor, the class provides `setMessageChannel(...)`, `setPollInterval(...)`, and `setTimeout(...)`. These method names belong to `RemoteStep` in Spring Batch 6; do not confuse them with remote partitioning builders.

### Wiring the Request Channel to JMS

The example below illustrates only the **manager outbound flow** via Spring Integration JMS:

```java
@Bean
public IntegrationFlow outboundRemoteRequests(
        @Qualifier("remoteStepRequests") MessageChannel requests,
        jakarta.jms.ConnectionFactory connectionFactory) {

    return IntegrationFlow.from(requests)
            .handle(Jms.outboundAdapter(connectionFactory)
                    .destination("batch.remote.steps"))
            .get();
}
```

The `batch.remote.steps` queue must exist or be created by the broker according to deployment policy. When using JMS, select a message converter that understands `StepExecutionRequest`, and configure persistence, redelivery, and a dead-letter queue per broker policy. Do not assume every broker is automatically compatible with Spring Batch Java payloads.

## 6. Configuring the Worker to Receive and Execute the Step

The worker has two independent responsibilities: **registering the business step** and **registering the request-handling endpoint**. The example below uses a tasklet for illustration; in a real project, the step can be a chunk-oriented step with appropriate reader/processor/writer beans.

```java
@Configuration
public class BillingWorkerConfiguration {

    @Bean("invoiceWorkerStep")
    public Step invoiceWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            InvoiceService invoiceService) {

        return new StepBuilder("invoiceWorkerStep", jobRepository)
                .tasklet((contribution, context) -> {
                    invoiceService.generateInvoicesForBusinessDate();
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    public StepLocator stepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    public StepExecutionRequestHandler stepExecutionRequestHandler(
            JobRepository jobRepository,
            StepLocator stepLocator) {

        StepExecutionRequestHandler handler = new StepExecutionRequestHandler();
        handler.setJobRepository(jobRepository);
        handler.setStepLocator(stepLocator);
        return handler;
    }

    @Bean
    public IntegrationFlow inboundRemoteRequests(
            jakarta.jms.ConnectionFactory connectionFactory,
            StepExecutionRequestHandler handler) {

        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination("batch.remote.steps"))
                .handle(handler, "handle")
                .get();
    }
}
```

The corresponding required API imports:

```java
import org.springframework.batch.core.job.Job;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.batch.integration.remote.RemoteStep;
import org.springframework.batch.infrastructure.repeat.RepeatStatus;
import org.springframework.integration.core.MessagingTemplate;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.messaging.MessageChannel;
```

`InvoiceService` is an **application-defined business service**, not a class provided by Spring Batch. Replace the sample `generateInvoicesForBusinessDate()` method with real logic, prioritizing processing by `JobParameters` and clear checkpoints so it can be restarted safely.

Notes on the sample:

- The Java snippet shows the key beans, **not a standalone runnable project**. The application still needs dependencies, JDBC `JobRepository` configuration, a JMS connection factory, `InvoiceService` registration, and batch metadata initialization.
- If using Spring Boot, control automatic job startup on the worker. The worker should **serve requests**, not launch `billingJob` itself like the manager.
- If the step stores state in `ExecutionContext`, the stored data classes must be compatible with the serializer and readable across deployed worker versions.
- With JMS, carefully verify payload conversion across the broker, especially Java serialization policies and class compatibility. End-to-end round-trip testing must be verified; merely declaring an `IntegrationFlow` is not enough to confirm the broker delivers the right request type.

## 7. State, Transactions, and Restartability

### 7.1. Repository Is the Source of Truth

A `StepExecution` is created on the manager and updated by the worker. The manager observes progress by polling the metadata store. Therefore, you need:

- A persistent repository, shared DB/schema, valid transaction configuration, and appropriate read/write permissions.
- Low DB connection latency and bounded connection counts; a large number of polling steps can increase pressure on the repository.
- Tracking of both `BatchStatus` and `ExitStatus`; errors on the worker must be recorded properly in the step execution so the job reflects the failure.

`JobRepository` stores metadata and context; it **does not provide automatic distributed transactions** across the message broker, business database, and metadata database. For example: the worker might write invoices to the DB but crash before updating the step result in the repository; on retry/restart, those invoices could be processed again.

### 7.2. Guaranteeing No Duplicate Processing

Design the business step with **idempotency**: use unique keys `(business_date, invoice_id)`, conditional UPSERTs, status checks before exporting files, or write to a staging area and publish atomically. If generating external files, store the job/version key so duplicates are not emitted when a message is redelivered.

Do not treat exactly-once queue delivery as proof that business side effects happen only once. When a consumer loses its connection, a message may be redelivered; when the manager times out, the worker may still be running. Thus, **a timeout does not mean all changes on the worker have been rolled back**.

### 7.3. Deliberate Incident Handling

| Scenario | Observable Signal | How to Respond |
|---|---|---|
| No worker or wrong destination | Queue builds up; manager keeps waiting/polling | Check consumer, destination, serialization, network; do not repeatedly launch identical job instances. |
| `remoteStepName` does not match worker bean | Handler cannot find target step | Align `Step` name, bean name, and manager config; inspect errors on the worker. |
| Controlled worker failure | Step is updated to `FAILED`/corresponding exit code | Inspect business error, fix root cause, then restart according to Batch policy. |
| Worker dies mid-chunk/transaction | Metadata may remain `STARTED`, data may be partially committed | Determine actual state and recover execution; requires checkpointing/idempotency. |
| Message redelivered | The same request may be received again | Prevent concurrent execution of the same execution instance; handle side effects safely on repetition. |
| Manager hits timeout | Coordinator step finishes because result was not received in time | Reconcile worker/repository progress before retrying; set timeout appropriate for the workload. |
| Repository bottlenecked | Slow polling, increased connections/locks and latency | Reduce poll frequency if possible; optimize DB, pool, and supported indexes/schema. |

When a job stops or restarts, specific behavior depends on the state stored in `JobRepository`, how the worker handles stop signals, how the framework detects stale requests, and the broker's retry policy. Do not design recovery procedures assuming that restarting the manager will automatically stop or roll back the old worker.

## 8. Comparison with Other Scaling Strategies

| Technique | Unit of Division | Execution Location | Best Suited When |
|---|---|---|---|
| Multi-threaded step | Items/processors or work within a step | Multiple threads in the same JVM | Wanting higher concurrency on a single node with controlled thread safety. |
| Parallel steps | Independent steps/flows | Multiple threads in the same JVM | Having independent job branches that run concurrently. |
| Remote chunking | Data chunks | Manager reads, workers process/write | Processor/writer are heavy; manager reading is not the bottleneck. |
| Remote partitioning | Independent data partitions | Multiple remote workers/steps | Data is split by ID range, file, or tenant; need parallel execution across parts. |
| **RemoteStep (6.x)** | **An entire step** | **Target step runs in another JVM** | Wanting to isolate location/resource specialization of a step while keeping job orchestration centralized. |

For example, if 8 million transactions need totals computed separately for 32 branches: if the branches are independent, **partitioning** by branch expresses the processing scope clearly and scales throughput better. If a single step requires an internal library installed only on a dedicated machine, **RemoteStep** is the cleaner choice.

They can be combined: a job can have multiple `RemoteStep`s configured in a parallel flow if steps are independent; or a worker receiving a `RemoteStep` can itself execute a step with its own parallel processing strategy. However, each concurrency layer increases orchestration overhead, observability complexity, and connection demand, so measure real performance.

## 9. Measure Performance Before Scaling

Identify bottlenecks using data rather than just looking at record counts. A practical workflow:

1. Run a representative input benchmark on a single node: read, process, write, and commit times, DB/I/O wait time, CPU, heap/GC.
2. Measure queue wait and worker startup time separately, actual runtime on the worker, repository update latency, and the time it takes the manager to detect completion.
3. Test configurations of worker counts and concurrent requests; measure throughput, p95/p99 completion time, and DB/broker resource usage.
4. Inject controlled faults (kill worker, drop broker connection, commit DB then kill process) to verify correctness after restart.

Illustrative hypothetical numbers:

| Option | Characteristics | Conclusion |
|---|---|---|
| Local step: 20 minutes | Manager machine has enough CPU and I/O | Remote execution may not be worthwhile. |
| RemoteStep: 12 minutes | Stronger worker; plus 15 seconds messaging and polling | Gains come from target machine resources, not automatic data sharding. |
| RemoteStep: 25 minutes | Worker hits remote DB, small connection pool, busy queue | Moving machines makes the job slower; fix the bottleneck first. |
| Remote partitioning: 6 minutes | 4 independent partitions, capable DB | Suitable when the goal is parallel processing across multiple data slices. |

These numbers only illustrate decision-making, not Spring Batch benchmarks.

### Metrics to Observe

- **Job/step:** `JobExecutionId`, `StepExecutionId`, step name, start/end time, `BatchStatus`, `ExitStatus`, read/write/skip/retry/commit/rollback counts (depending on step type).
- **Message broker:** queue depth, consumer count, time in queue, redelivered message count, dead-letter count.
- **Worker:** time from receiving request to completion, CPU, heap, GC, thread pool, DB connection pool, business errors.
- **Repository:** query latency, lock contention, poll count, connection saturation, status inconsistency between manager and worker.
- **Business correctness:** input record count, success count, error count, duplicate emission count, amount/quantity reconciliation.

Example query to inspect step execution on a JDBC JobRepository (adjust table prefix if the system uses a custom prefix):

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Also inspect worker logs by `JobExecutionId` and `StepExecutionId`; correlation IDs in logs help trace a request through the broker.

## 10. Testing an End-to-End Scenario

Before deploying to production, practice with a small lab:

1. Create two separate processes: manager and worker. Both connect to one Batch metadata database; the broker provides the `batch.remote.steps` queue.
2. On the worker, create `invoiceWorkerStep` processing 100 test records keyed by business key and updating reconcilable results.
3. Start the worker and verify it has subscribed to the queue, then start `billingJob` from the manager.
4. Verify the manager creates the execution, the worker receives the request, the step completes, and the manager sees `COMPLETED`.
5. Change `remoteStepName` to a nonexistent name; observe the step routing error, then fix it.
6. Stop the worker before it receives the request; verify queue behavior, timeout, and operational handling.
7. Kill the worker after writing partial data; follow the recovery procedure, restart the job when appropriate, and reconcile data to detect duplicate/lost records.
8. Re-run with different record counts, timeouts, and load levels; compare against a local step.

**Pass criteria:** you know exactly where each `StepExecution` is created/updated, business data has no duplicates after retry/restart, worker failures surface in the job, and you have metrics proving remote execution is worthwhile.

## 11. Common Misconceptions

- **"Adding 5 workers makes one `RemoteStep` 5x faster."** False: one request corresponds to one step execution; to split workload, use partitioning/chunking or multiple independent steps.
- **"With a broker, a shared repository is unnecessary."** False: the worker must query/update the `StepExecution` and `ExecutionContext` created by the manager.
- **"With message retries enabled, idempotency can be skipped."** False: broker redelivery and failures at commit boundaries can still cause duplicate side effects.
- **"Manager timeout means the worker has stopped."** There is no general guarantee of that; always inspect the worker and metadata before reprocessing.
- **"`StepExecutionRequestHandler` is business logic."** Incorrect: the handler decodes the request and dispatches to the `Step` found by `StepLocator`; business logic lives in the worker step.
- **"RemoteStep and remote partitioning are the same thing."** Incorrect: `RemoteStep` delegates one entire step; remote partitioning creates multiple executions corresponding to multiple partitions.

## 12. Self-Check Questions

1. Why must both the manager and worker access the same `JobRepository`?
2. When `RemoteStep("invoiceRemoteStep", "invoiceWorkerStep", ...)` runs, what do these two step names correspond to?
3. If 40 million records must be processed across 8 machines in parallel, why is a single `RemoteStep` insufficient?
4. After a worker writes to the business DB but dies before updating the repository, what is the biggest risk on restart? What idempotency key would you design?
5. When the queue still holds a request but the manager reports a timeout, what signals should you check before rerunning?
6. For a primarily DB-bound workload, can moving to a worker with more CPU help or hurt throughput? What metrics do you need to conclude?

## References

- [Spring Batch 6.0 — Scaling and Parallel Processing, Remote Step execution section](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch 6 API — `RemoteStep`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html).
- [Spring Batch 6 API — `StepExecutionRequestHandler`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html).
- [Spring Batch 6 — TaskletStep](https://docs.spring.io/spring-batch/reference/6.0/step/tasklet.html).
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html).

> Remember: `RemoteStep` is a tool to **delegate one step to a remote environment**. Judge architectural success by processing time, fault reliability, and data reconcilability, not merely by the number of deployed nodes.
