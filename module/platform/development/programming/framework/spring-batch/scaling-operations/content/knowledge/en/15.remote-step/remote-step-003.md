# Remote Step Name and Worker Step Name

## 1. Why Distinguish Between Two Names?

In a Spring Batch system processing large datasets, there are times when a job runs on a **manager**, while a CPU/I/O-intensive processing step needs to execute on a **worker** in another JVM or machine. Starting from **Spring Batch 6.0**, `org.springframework.batch.integration.remote.RemoteStep` supports the **remote step execution** pattern: the job holds a proxy step on the manager, sends an execution request to the worker via Spring Integration, and monitors status in `JobRepository`.

A `RemoteStep` declares **two names with different roles**:

```java
new RemoteStep("archiveInvoicesRemote", "archiveInvoicesWorker",
               jobRepository, messagingTemplate);
//              ^ step name in job     ^ step name to find on worker
```

- **First name (`name`)**: the name of the `RemoteStep` object on the manager; the job uses this name to identify its step.
- **Second name (`remoteStepName`)**: the name used to ask the worker to locate **the step that executes business logic**. With the common `BeanFactoryStepLocator`, this name must match the `Step` Spring bean name on the worker.

The two names **do not have to be identical**. They *should usually differ* so you can distinguish the orchestration side from the execution side when reading logs and designing jobs. However, all participating components must use each name consistently.

> **Version Limit:** The `RemoteStep` class covered here was introduced in Spring Batch **6.0**. If your project uses Spring Batch 5.x, do not copy this example verbatim; in that version, choose other mechanisms such as remote partitioning or remote chunking.

### Learning Outcomes

After this lesson, you will be able to read the `RemoteStep` constructor signature accurately, map step names between manager and worker, explain which name is tracked in batch metadata, diagnose name mismatch errors, and decide when Remote Step fits a real workload.

## 2. Three Types of Names Commonly Seen in a System

Suppose you need to move the entire invoice archiving step to a worker specialized for large files:

| Property | Example | Where Declared? | Role |
| --- | --- | --- | --- |
| **`RemoteStep` name (`name`)** | `archiveInvoicesRemote` | Argument 1 of `new RemoteStep(...)` on manager | Identifies the step in the job flow and the `StepExecution` managed by the job on the manager |
| **Worker name (`remoteStepName`)** | `archiveInvoicesWorker` | Argument 2 of `new RemoteStep(...)` on manager | Lookup key used to find the business step on the worker |
| **Worker bean and step name** | `archiveInvoicesWorker` | `@Bean("archiveInvoicesWorker")` and `new StepBuilder("archiveInvoicesWorker", ...)` on worker | Allows `StepLocator` to find the step and operators to identify the right execution logic |

The `@Bean` method name, such as `workerArchiveStep()`, is not always the bean name. When declaring `@Bean("archiveInvoicesWorker")`, the bean name is `archiveInvoicesWorker`, even if the method is named differently. `BeanFactoryStepLocator.getStep(stepName)` looks up the **`Step` bean by bean name**, so changing only the name in `StepBuilder` while forgetting the bean name can still cause a lookup error.

In practice, use a shared business name constant or a naming convention managed consistently across both applications. Never rely on a default bean name accidentally matching a method name.

## 3. How Do Names Flow Through Orchestration?

```mermaid
sequenceDiagram
    participant J as Job on manager
    participant R as RemoteStep<br/>archiveInvoicesRemote
    participant Q as Messaging / broker
    participant H as Handler + StepLocator<br/>on worker
    participant W as Step<br/>archiveInvoicesWorker
    participant DB as Shared JobRepository

    J->>R: Execute step in job
    R->>DB: Create / manage StepExecution
    R->>Q: StepExecutionRequest<br/>(remoteStepName, stepExecutionId)
    Q->>H: Deliver request
    H->>H: getStep("archiveInvoicesWorker")
    H->>W: execute(StepExecution)
    W->>DB: Update status and ExecutionContext
    R->>DB: Poll StepExecution status
    DB-->>R: COMPLETED or FAILED...
    R-->>J: Finish or fail step
```

1. **Manager** runs `RemoteStep` in the job; the system holds a `StepExecution` for that job run.
2. `RemoteStep` sends a request containing the target worker name and `StepExecution` identifier through `MessagingTemplate` to the channel connected to the middleware.
3. **Worker** receives the request; `StepExecutionRequestHandler` uses `StepLocator` to obtain the `Step` matching the sent name, then executes it with the existing `StepExecution`.
4. The worker updates the result and execution context in **the same metadata store**; the manager **polls `JobRepository`** to know when the step succeeds or fails. `RemoteStep` does not require the worker to send a separate reply flow like reply aggregation in remote partitioning.

Important consequence: **the name identifying the step in the job is `archiveInvoicesRemote`**, whereas **the name looked up to select code to run on the worker is `archiveInvoicesWorker`**. Seeing `archiveInvoicesRemote` in `BATCH_STEP_EXECUTION.STEP_NAME` is expected; do not look for `archiveInvoicesWorker` in that column for this `RemoteStep` execution.

## 4. Configuration Example with Spring Batch 6.x

The example below focuses on the naming contract, how requests are sent, and how the worker is registered. Assume a shared database for `JobRepository`, a broker, and Spring Integration adapters connecting `outboundRequests` on the manager with `inboundRequests` on the worker are already configured. This is a **focused configuration snippet**, not a standalone runnable application without middleware wiring.

### 4.1. Manager: Step Name in Job and Target Worker Name

```java
// ManagerConfig.java — imports omitted
@Configuration
class ManagerConfig {

    static final String JOB_STEP_NAME = "archiveInvoicesRemote";
    static final String WORKER_STEP_NAME = "archiveInvoicesWorker";

    @Bean
    MessagingTemplate remoteRequestsTemplate(
            @Qualifier("outboundRequests") MessageChannel outboundRequests) {
        MessagingTemplate template = new MessagingTemplate();
        template.setDefaultChannel(outboundRequests);
        return template;
    }

    @Bean
    Step remoteArchiveStep(JobRepository jobRepository,
            @Qualifier("remoteRequestsTemplate") MessagingTemplate template) {
        RemoteStep remoteStep = new RemoteStep(
                JOB_STEP_NAME,        // step belonging to the job on manager
                WORKER_STEP_NAME,     // name used to look up Step on worker
                jobRepository,
                template);

        remoteStep.setPollInterval(1_000L);   // check repository every 1 second
        remoteStep.setTimeout(30 * 60_000L); // wait up to 30 minutes for worker
        return remoteStep;
    }

    @Bean
    Job archiveJob(JobRepository jobRepository,
            @Qualifier("remoteArchiveStep") Step remoteArchiveStep) {
        return new JobBuilder("archiveJob", jobRepository)
                .start(remoteArchiveStep)
                .build();
    }
}
```

**Reading notes:** `remoteArchiveStep` is the bean name on the manager, whereas `JOB_STEP_NAME` is the Spring Batch step name in the job. `WORKER_STEP_NAME` **does not create a worker**; it only tells the remote execution infrastructure which name to look up on the receiving side. `MessagingTemplate` must have an outbound channel connected to middleware capable of transporting requests to the worker process; a plain in-JVM `DirectChannel` does not replace an inter-process transport.

### 4.2. Worker: Registering the Bean with the Exact Requested Name

```java
// WorkerConfig.java — imports omitted
@Configuration
class WorkerConfig {

    @Bean("archiveInvoicesWorker")
    Step workerArchiveStep(JobRepository jobRepository,
            PlatformTransactionManager transactionManager) {
        return new StepBuilder("archiveInvoicesWorker", jobRepository)
                .tasklet((contribution, chunkContext) -> {
                    // Process a unit of business work, e.g., write to invoice archive storage.
                    // Production: must support retry/restart and prevent duplicate writes.
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    StepLocator stepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    IntegrationFlow inboundStepRequests(
            @Qualifier("inboundRequests") MessageChannel inboundRequests,
            StepLocator stepLocator,
            JobRepository jobRepository) {
        StepExecutionRequestHandler handler = new StepExecutionRequestHandler();
        handler.setStepLocator(stepLocator);
        handler.setJobRepository(jobRepository);

        return IntegrationFlow.from(inboundRequests)
                .handle(handler, "handle")
                .get();
    }
}
```

In this snippet, the Java method is named `workerArchiveStep`, but `BeanFactoryStepLocator` receives a bean named **`archiveInvoicesWorker`**. At the same time, `StepBuilder` creates a step with the same name, keeping code, traces, and configuration consistent. `inboundRequests` on the worker must be fed by an adapter consuming broker messages; the worker needs a `JobRepository` connection shared with the manager.

Key components to understand:

| Component | Responsibility | Operational Notes |
| --- | --- | --- |
| `RemoteStep` | Represents the step on the manager and sends execution requests | Keep names stable; tune timeout/poll interval to workload |
| `MessagingTemplate` and channel | Sends requests to middleware | Check destination, message format, permissions, durability, and duplicate message handling |
| `StepExecutionRequestHandler` | Handles execution requests on the worker | Must be wired into the inbound flow with `JobRepository`/`StepLocator` configured |
| `BeanFactoryStepLocator` | Finds a `Step` bean by the requested name | Bean name must match `remoteStepName`, case-sensitively |
| `JobRepository` | Persists/queries `JobExecution`, `StepExecution`, status, and context | Manager and worker must share a compatible metadata store reachable from all nodes |

## 5. Correct and Incorrect Naming Examples

**Correct — names on both sides match the contract:**

```java
// Manager
new RemoteStep("dailyExportRemote", "dailyExportWorker", repository, template);

// Worker
@Bean("dailyExportWorker")
Step exportWorker(JobRepository repository, PlatformTransactionManager tx) {
    return new StepBuilder("dailyExportWorker", repository)
            .tasklet((c, ctx) -> RepeatStatus.FINISHED, tx)
            .build();
}
```

**Incorrect — the name requested by the manager does not exist on the worker:**

```java
// Manager sends a request for "dailyExportWorker"
new RemoteStep("dailyExportRemote", "dailyExportWorker", repository, template);

// Worker instead registers a bean named "exportWorkerV2"
@Bean("exportWorkerV2")
Step exportWorker(JobRepository repository, PlatformTransactionManager tx) {
    return new StepBuilder("exportWorkerV2", repository)
            .tasklet((c, ctx) -> RepeatStatus.FINISHED, tx)
            .build();
}
```

With the standard `BeanFactoryStepLocator`, a request for `dailyExportWorker` cannot look up the `exportWorkerV2` bean; having the right business `Step` logic is not enough. The fix is to align the name sent by the manager with the registered worker bean, and keep `Step.getName()` consistent as well. If you need to rename a step in a running system, evaluate the impact on restarts and incomplete runs first.

## 6. Distinguishing Remote Step from Remote Partitioning

Both mechanisms have a manager/worker split and can use a message broker, but **their naming semantics differ**:

| Criterion | `RemoteStep` (Spring Batch 6+) | Remote partitioning |
| --- | --- | --- |
| Unit sent | Request to execute **one logical step** on a worker | **Multiple partitions**, each with its own `StepExecution` and `ExecutionContext` |
| Typical API | `new RemoteStep(localName, remoteStepName, ...)` | `new RemotePartitioningManagerStepBuilder(managerName, repo).partitioner(workerName, partitioner)` |
| Names appearing in metadata | Job step name, e.g., `dailyExportRemote` | Manager name and executions such as `dailyExportWorker:partition0`, `:partition1`... |
| How it scales | Moves a resource-heavy step to a suitable node; requires another mechanism to split a step into pieces | Splits data into multiple slices so multiple workers run concurrently |
| Result orchestration | `RemoteStep` polls status in `JobRepository` | Manager aggregates partition results via repository polling or message replies depending on config |

**Architecture choice example:** If a PDF report generation step consumes high RAM and needs a dedicated machine, one `RemoteStep` can offload the entire step to a high-spec node. If 20 million independent records must be processed by ID range, remote partitioning usually fits better to distribute work across multiple workers; simply changing the `RemoteStep` name does not split data or create 20 partitions.

## 7. Impact on Restart, Retry, and Job Monitoring

**Step identifiers must remain stable over time.** Spring Batch uses step names to track history, completion status, and restart behavior across runs. Renaming a job step from `archiveInvoicesRemote` to `archiveV2` can cause the framework to treat it as a different step when restarting the same job instance; such changes must be intentional with a metadata plan. Changing `remoteStepName` on the manager before workers are deployed in sync easily causes requests to fail step lookup.

**A message is not a successful result.** After sending the request, the manager continues monitoring `StepExecution` in `JobRepository`. If the worker stops, the broker fails to deliver the message, or the step exceeds the wait limit, the manager may fail or time out without success. A timeout does not prove the worker's side effects were rolled back: inspect the repository, worker logs, and target system before retrying.

**Retry/restart does not replace idempotency.** In practice, duplicate requests, worker crashes after writing data but before updating status, or job restarts after infrastructure errors can occur. Use unique business keys, upserts, processing states, appropriate transaction/chunk boundaries, and safe reprocessing. `JobRepository` provides metadata for recovery, but it does not by itself guarantee "exactly once" for operations outside the database.

**Observability across both names:** When logging, include `jobName`, the local step name (`archiveInvoicesRemote`), the target worker name (`archiveInvoicesWorker`), `jobExecutionId`, and `stepExecutionId`. If multiple worker versions exist, include application version and message correlation ID. This helps distinguish dispatch failures, step lookup failures, and business errors inside the worker.

Metadata query example (table/column names per standard Spring Batch JDBC schema):

```sql
SELECT STEP_EXECUTION_ID, STEP_NAME, STATUS, START_TIME, END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?;
```

With the `RemoteStep` configuration in Section 4, the expected name in the corresponding row is `archiveInvoicesRemote`. Combine this result with worker message receipt logs for `archiveInvoicesWorker` to trace across the system.

## 8. Diagnosing Name-Related Issues

| Symptom | What to Check | How to Fix |
| --- | --- | --- |
| Worker reports step not found | `remoteStepName`, `@Bean` name, whether `StepLocator` points to the right `ApplicationContext` | Register the exact `Step` bean name; if using a custom locator, verify mapping rules |
| Manager waits too long despite creating `StepExecution` | Did the message reach broker and worker; is the worker reading the right destination; is it connected to the right repository | Check adapter, consumer, dead-letter queue, network, and metadata state; set sensible timeouts |
| Only `archiveInvoicesRemote` appears in metadata | This is the local `RemoteStep` name; the worker name is used for lookup | Check handler/worker logs; do not expect another `archiveInvoicesWorker` row in metadata for the same `RemoteStep` |
| Unexpected restart behavior after renaming | Was the job step name changed; did the old job instance already complete that step | Keep names stable; evaluate history/restart impact before deploying |
| Worker wrote data but manager has not confirmed completion | Repository update error, job interrupted, timeout, or lost connection | Inspect side effects, idempotency keys, transactions, logs, and `StepExecution` status before retrying |
| Code does not recognize `RemoteStep` | Is Spring Batch 5.x being used; was `spring-batch-integration` added | Use the right version and dependency; on 5.x use a model compatible with that version |

### Production Readiness Checklist

1. The `RemoteStep` name on the manager is **unique within the job flow** and remains stable across restarts.
2. `remoteStepName` matches the exact **`Step` bean name** used by `StepLocator` on the worker; verifiable via `stepLocator.getStep("archiveInvoicesWorker")`.
3. `Step.getName()` on the worker is meaningful and ideally matches the bean name to avoid configuration confusion.
4. Manager and worker access the same `JobRepository`/compatible schema; message channels point to the matching destinations.
5. Observability covers `jobExecutionId`, `stepExecutionId`, local step name, and worker name; tested against slow workers, dead workers, and duplicate messages.
6. Actual CPU, RAM, I/O, wait times, and throughput have been measured. A remote step shifts where execution runs; throughput improvements must be verified with benchmarks.

## 9. Self-Check Questions

**Question 1.** Given `new RemoteStep("settlementRemote", "settlementWorker", repository, template)`. Which name does the job invoke? Which bean must the worker have?

*Answer:* The job runs the step named `settlementRemote`. If using `BeanFactoryStepLocator`, the worker must provide a `Step` bean named `settlementWorker`.

**Question 2.** The worker declares `@Bean("settlementWorker")` but uses `new StepBuilder("internalStep", ...)`. Can it be looked up? Should this configuration be kept?

*Answer:* A bean-name-based locator can find `settlementWorker`, but the internal name `internalStep` makes logs harder to read and can create mismatched metadata expectations. Keep both names aligned unless there is a specific, tested design reason.

**Question 3.** To process 12 slices of the same database table in parallel, is changing `remoteStepName` to 12 different values enough?

*Answer:* No. `RemoteStep` does not automatically split data. You need an explicit splitting strategy, typically partitioning with a `Partitioner` where each partition has its own execution context.

## References

- [Spring Batch Reference — Scaling and Parallel Processing, Remote Step execution section](https://docs.spring.io/spring-batch/reference/scalability.html): manager/worker flow and Spring Batch 6 `RemoteStep` examples.
- [Spring Batch API — RemoteStep](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html): constructor signature, meaning of `name` and `remoteStepName`, repository polling.
- [Spring Batch API — BeanFactoryStepLocator](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/BeanFactoryStepLocator.html): mechanism to look up `Step` beans by name.
- [Spring Batch Integration — Externalizing execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): distinguishing remote partitioning architecture from delegating a whole step to a remote worker.
