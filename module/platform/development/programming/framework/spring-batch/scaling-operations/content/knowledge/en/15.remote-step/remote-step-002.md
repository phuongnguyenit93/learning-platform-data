# MessagingTemplate Sending StepExecution Requests in Remote Step

When a Spring Batch job runs on a coordinator node but a step needs the CPU, memory, or data connections of another machine, **Remote Step** allows coordinating that step via messaging. In Spring Batch **6.0 and later**, the `RemoteStep` class takes a `MessagingTemplate` to send a **step execution request** (`StepExecutionRequest`) to a worker. The worker receives the request, executes the actual `Step`, and updates the status in a shared `JobRepository`; the coordinator observes the result through the repository.

This is a scaling approach in the `SPRING_BATCH_SCALING_OPERATIONS` module. Operating it properly requires understanding the request path, distinguishing **successfully sending a message** from **successfully executing the step**, and coordinating timeouts, retry/restart, thread safety, metrics, and resource limits.

> **Version Scope:** The `org.springframework.batch.integration.remote.RemoteStep` API was introduced in **Spring Batch 6.0**. In Spring Batch 5.x, offloading work to workers typically used *remote partitioning* (`MessageChannelPartitionHandler`, `RemotePartitioningManagerStepBuilder`) or remote chunking. Those two mechanisms share similarities in messaging, but they are **not** the same API as `RemoteStep` 6.x.

## 1. Participating Components

| Component | Responsibility | Where Does It Run? |
| --- | --- | --- |
| `Job` and `RemoteStep` | Defines the job flow, requests worker step execution, and tracks results | Coordinator node (manager) |
| `MessagingTemplate` | Sends messages to a `MessageChannel`; provides channel and send timeout configuration | Manager |
| `MessageChannel`, `IntegrationFlow` | Moves messages from the application to the messaging system and from the messaging system into the application | Both sides |
| Broker/transport, e.g., JMS | Transports requests between processes/machines | Messaging infrastructure |
| `StepExecutionRequest` | DTO carrying the worker step name and the `StepExecution` ID | Sent over messaging |
| `StepExecutionRequestHandler` | Handles the request; locates the step by name and coordinates execution for the requested ID | Worker |
| `StepLocator` | Looks up the actual `Step` bean the worker needs to run | Worker |
| `JobRepository` | Stores `JobExecution`, `StepExecution`, `ExecutionContext`, status, and checkpoints | **Shared** between manager and worker |
| `Tasklet` or chunk-oriented worker step | Performs the actual business work | Worker |

Flow diagram of a remote step:

```mermaid
sequenceDiagram
    autonumber
    participant J as Job / RemoteStep
    participant M as MessagingTemplate
    participant Q as MessageChannel + Broker
    participant H as StepExecutionRequestHandler
    participant R as Shared JobRepository
    participant W as workerImportStep

    J->>R: Create/save StepExecution for the run
    J->>M: Send remote step execution request
    M->>Q: Message(StepExecutionRequest)
    Q-->>H: Deliver request to worker
    H->>R: Look up StepExecution by ID
    H->>W: Locate step via StepLocator and execute
    W->>R: Write status, context, counters, checkpoint
    loop Periodic polling
        J->>R: Check StepExecution status
        R-->>J: Current status
    end
    J-->>J: Continue job or report error based on result
```

**Core point:** The message leaving the manager does not carry all the data to process. The manager sends a **command referencing a `StepExecution`**, while the worker uses stored metadata and configured data sources to process the work. This reduces request size and supports recovery, but introduces a strict requirement: the worker must access the exact **shared repository** and locate the step by name.

## 2. What Does `StepExecutionRequest` Contain?

The DTO `org.springframework.batch.integration.partition.StepExecutionRequest` provides two main pieces of information:

```java
// Simulated payload to illustrate meaning; RemoteStep creates/sends the request internally.
StepExecutionRequest request =
        new StepExecutionRequest("workerImportStep", 42017L);
```

| Field | Example | Purpose |
| --- | --- | --- |
| `stepName` | `workerImportStep` | Step name so `StepLocator` finds the right bean on the worker |
| `stepExecutionId` | `42017` | Key of the `StepExecution` already created and saved in `JobRepository` |

Do not confuse `stepName` in the request with the step name on the manager side. For example, in `RemoteStep("remoteImportStep", "workerImportStep", ...)`: `remoteImportStep` is the step invoked by the job on the manager, whereas `workerImportStep` is the step name to run on the worker. Both names must be configured for their exact roles; renaming the worker bean without updating the manager config will prevent requests from finding the step.

Distinguish **request accepted** from **business logic finished**: `MessagingTemplate.send(...)` reports the result of sending to the channel per the messaging contract; it does not confirm that the worker has committed all chunks or completed the step. With `RemoteStep`, execution completion is confirmed by updates to `StepExecution` in `JobRepository`.

## 3. Manager-Side Configuration to Send Requests

The following example is for Spring Batch 6.x with Spring Integration JMS. There are two separate applications/processes: the manager defines `RemoteStep`, while the worker defines `workerImportStep`. Assume the application already has a `JobRepository`, a JMS `ConnectionFactory`, and connectivity to the same broker.

### 3.1. Creating the Channel and `MessagingTemplate`

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.repository.JobRepository;
import org.springframework.batch.integration.remote.RemoteStep;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.core.MessagingTemplate;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
import org.springframework.messaging.MessageChannel;

@Configuration
public class RemoteStepManagerConfiguration {

    @Bean
    public MessageChannel remoteStepRequests() {
        return new DirectChannel();
    }

    @Bean
    public MessagingTemplate remoteStepMessagingTemplate(
            @Qualifier("remoteStepRequests") MessageChannel requests) {
        MessagingTemplate template = new MessagingTemplate();
        template.setDefaultChannel(requests);
        template.setSendTimeout(5_000L);
        return template;
    }

    @Bean
    public IntegrationFlow remoteStepOutboundFlow(
            @Qualifier("remoteStepRequests") MessageChannel requests,
            ConnectionFactory connectionFactory) {
        return IntegrationFlow.from(requests)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination("batch.remote-step.requests"))
                .get();
    }

    @Bean
    public Step remoteImportStep(
            JobRepository jobRepository,
            @Qualifier("remoteStepMessagingTemplate")
                    MessagingTemplate messagingTemplate) {
        RemoteStep step = new RemoteStep(
                "remoteImportStep",
                "workerImportStep",
                jobRepository,
                messagingTemplate
        );
        step.setPollInterval(2_000L);
        step.setTimeout(30 * 60 * 1_000L);
        return step;
    }
}
```

This is a **manager configuration sample**, not a complete runnable application: you still need a JMS provider configuration, a database for `JobRepository`, compatible dependencies, and a `Job` referencing `remoteImportStep` in its flow. Example job calling this step:

```java
@Bean
public Job importJob(JobRepository jobRepository, Step remoteImportStep) {
    return new JobBuilder("importJob", jobRepository)
            .start(remoteImportStep)
            .build();
}
```

Why is each part needed?

1. `DirectChannel` is an in-process Spring Integration dispatch point. It is **not** a cross-machine queue; `remoteStepOutboundFlow` is what forwards the message to JMS.
2. `MessagingTemplate.setDefaultChannel(requests)` allows `RemoteStep` to send requests to the right channel. You can also configure the channel via `RemoteStep.setMessageChannel(...)` per the API; avoid unintentionally configuring two different send paths.
3. `sendTimeout` limits the channel send/wait operation depending on transport characteristics. It is **not** a timeout for the entire worker runtime.
4. `remoteStepOutboundFlow` connects the channel to the `batch.remote-step.requests` queue. The same destination name must be used on the worker.
5. `setPollInterval(...)` controls the `JobRepository` polling cadence; `setTimeout(...)` is the wait limit for the remote step mechanism. Both are in **milliseconds**. The values 2 seconds and 30 minutes are purely illustrative: choose them based on workload and SLA.
6. `remoteStepName` is `workerImportStep`, matching the step name registered on the worker.

**Do not write your own `for` loop to resend requests** after a successful `send`. `RemoteStep` already manages communication at the step level; blindly resending can cause the same `StepExecution` to run multiple times or overlap. If retries are needed for connection/broker failures, coordinate transport-level retry policies with duplicate request protection and business idempotency.

### 3.2. Dependencies and Environment

An application using `RemoteStep` requires the Spring Batch Integration module and the corresponding Spring Integration transport module. For Gradle, versions should be managed consistently via Spring Boot dependency management or the system BOM:

```groovy
dependencies {
    implementation 'org.springframework.batch:spring-batch-integration'
    implementation 'org.springframework.integration:spring-integration-jms'
    // Add the JMS provider and JDBC driver matching your deployment infrastructure.
}
```

Do not let producers and consumers use incompatible message serialization versions; when upgrading versions, check payload formats and the JMS provider's converter/deserialization configuration. Secure broker connections with authentication, TLS, and dedicated queue read/write permissions.

## 4. How Does the Worker Receive Requests and Run the `Step`?

In the worker application, `StepExecutionRequestHandler` receives the request from Spring Integration, looks up the `StepExecution` via `JobRepository`, and locates the `Step` by `stepName` using `StepLocator`. The `Step` executes the business logic and updates metadata.

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class RemoteStepWorkerConfiguration {

    @Bean
    public Step workerImportStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager) {
        return new StepBuilder("workerImportStep", jobRepository)
                .tasklet((contribution, chunkContext) -> {
                    // Replace with actual data import processing.
                    System.out.println("Worker is processing import");
                    return RepeatStatus.FINISHED;
                })
                .transactionManager(transactionManager)
                .build();
    }

    @Bean
    public StepLocator stepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    public IntegrationFlow remoteStepInboundFlow(
            ConnectionFactory connectionFactory,
            JobRepository jobRepository,
            StepLocator stepLocator) {

        StepExecutionRequestHandler handler = new StepExecutionRequestHandler();
        handler.setJobRepository(jobRepository);
        handler.setStepLocator(stepLocator);

        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination("batch.remote-step.requests"))
                .handle(handler, "handle")
                .get();
    }
}
```

**Explaining the boundaries:**

- `remoteStepInboundFlow` listens on the same JMS destination that the manager sends to. `StepExecutionRequestHandler.handle(...)` is invoked by Spring Integration with a `StepExecutionRequest` payload.
- `BeanFactoryStepLocator` looks up `workerImportStep` in the worker's container. If the step is not registered or the name differs, the request cannot execute successfully.
- `JobRepository` on the worker must point to the **same logical metadata store** as the manager. Identical table names in two separate databases do **not** constitute a shared repository.
- The `Tasklet` in the example finishes immediately to keep the communication path clear; in production, replace it with actual business operations or a chunk step with reader/processor/writer, transactions, and checkpoints.
- The worker does not need to return the entire business result in a response message to `RemoteStep`. Step completion is observed by the manager via the status written to `JobRepository`.

With JMS, configure an appropriate adapter/converter for `StepExecutionRequest`, including an allowlist of deserializable classes if the provider enforces restrictions. If using headers for correlation or building a custom reply flow, ensure the header mapper does not drop required headers; **this Remote Step example uses repository polling**, so you do not need to write a custom reply aggregator like in reply-based remote partitioning flows.

## 5. Execution Scenario: From Request to Result

Suppose a nightly report job has a `remoteImportStep` step. The execution unfolds as follows:

1. A scheduler launches `importJob` on the manager. `RemoteStep` is invoked in the job's step sequence.
2. Spring Batch creates and persists the corresponding `StepExecution`, for example with ID `42017`.
3. `RemoteStep` uses `MessagingTemplate` to send a request equivalent to `{stepName: "workerImportStep", stepExecutionId: 42017}` to the channel.
4. The outbound flow puts the request onto the JMS queue; a worker consumes the message.
5. The handler on the worker locates `workerImportStep`, loads the saved `StepExecution`, runs the business logic, and updates status/counters/context in `JobRepository`.
6. The manager periodically checks `StepExecution`. Once execution ends, the job can advance to the next step if status/exit status permits.
7. If the worker fails, times out, or metadata does not transition to a terminal state as expected, the system must handle failure/restart instead of assuming the request finished.

Observable states:

| Point in Time | Message/Broker | State to Monitor |
| --- | --- | --- |
| Not yet sent | Connection error or send timeout | Catch exception and log manager failure; do not assume worker received it |
| Accepted by broker | Message may still wait for a consumer | Does not prove the worker has started |
| Worker running | Message has been consumed | `StepExecution` is in an active execution state |
| Worker completed | There may be no separate reply message | Repository reports completion and records checkpoints |
| Worker failed or disconnected | Possible redelivery/timeout | Repository, broker, and logs must be cross-checked |

**Key milestone:** `MessagingTemplate.send(...)` completing only confirms the **send** operation according to the channel/adapter contract. To determine whether the step **completed**, inspect the execution status via `JobRepository`.

## 6. Retry, Restart, and Redelivered Requests

Remote execution has at least three distinct sources of failure:

| Failure Source | Examples | Mitigation |
| --- | --- | --- |
| **Sending message** | Broker disconnect, send failure, send timeout | Bounded transport retries, logging, and alerting; never create infinite send loops |
| **Transport/delivery** | Queue backlog, consumer crash, message redelivery | Measure queue latency, configure acknowledgements, redelivery, and dead-letter queue |
| **Step execution** | Database deadlock, writer timeout, invalid data | Retry/skip in worker chunks by exception type; roll back and restart using metadata |

Do not infer that using `JobRepository` automatically provides **exactly-once side effects** across all systems. A worker may call an external API and then lose connectivity before confirming success. When a message is redelivered or a job is restarted, side effects such as charging payments, sending emails, or creating orders can happen again unless guarded.

Mandatory implementation principles:

- **Idempotency:** use unique keys, appropriate upserts, idempotency keys, or reconciliation checks on the target system. Keys must remain deterministic per business operation across retries.
- **Checkpointing/restart:** readers/writers must save and restore progress accurately; share `JobRepository` and design bounded input data scopes. Never rely on worker in-memory variables to resume a run.
- **Prevent concurrent execution of the same execution:** when the broker has redelivery or multiple consumers, consider duplicate-request/concurrent-execution guards at both infrastructure and application layers; test crashes between send, receive, and commit.
- **Failure classification:** transient infrastructure failures can be retried; fixed schema/config errors should fail fast. Do not let retries across too many layers (JMS, API, Spring Batch) multiply attempts uncontrollably.
- **Sensible timeouts:** the manager wait duration must exceed realistic worker processing time under real load, accounting for queue delay, retry/backoff, and commit time. A timeout only reports that the result did not arrive on time; it **does not prove** the worker has stopped.

If a `JobExecution` fails and is restarted for the same `JobInstance`, the stored `StepExecution` statuses help Spring Batch decide how to rerun according to restart configuration. Explicitly test the case where the worker commits successfully but the manager is interrupted before seeing the final status.

## 7. Practical Resource Orchestration

Sending `workerImportStep` over the network leverages another machine's resources, but **a single `RemoteStep` does not automatically split millions of records into multiple partitions**. To run the same business step across multiple data ranges, consider remote partitioning; to send multiple chunks from manager to workers, consider remote chunking.

| Pattern | What Is Sent | Typical Parallel Unit |
| --- | --- | --- |
| **Remote Step (6.x)** | Request to run a specific step, referencing a `StepExecution` | One logical step placed on another machine |
| **Remote partitioning** | One request per partition and its corresponding `ExecutionContext` in the repository | Multiple worker steps processing independent data ranges |
| **Remote chunking** | Item chunks prepared by the manager | Multiple workers concurrently processing items/chunks |
| **Parallel steps** | Messaging not strictly required | Multiple independent steps in a job running concurrently |

Do not use **the number of queue consumers** as the sole measure of performance. One remote step may produce only a single execution request for that invocation; scaling consumers to eight does not split the internals of the step. Look at the nature of the work, parallelizability, connection pool limits, database locks, I/O, network, CPU, and memory.

For a report-building step that needs 16 GB of RAM when the manager only allocates 4 GB, Remote Step is useful for offloading to a dedicated node. For 100 million orders divisible by key ranges that need concurrent processing, remote partitioning may fit better. Choose the architecture after **measuring bottlenecks**, not based solely on total record counts.

## 8. Observability and Operations

Every remote step should carry enough information to trace from manager through broker to worker:

| Metric/Log | Question Answered |
| --- | --- |
| `jobExecutionId`, `stepExecutionId`, step name | Which request corresponds to which execution? |
| Send timestamp, worker receive timestamp | How long did the message sit in the queue? |
| Send timeouts, publish failures, queue depth | Is the broker or transport congested? |
| Worker step start/end time | How long did actual processing take? |
| `BatchStatus`, `ExitStatus`, final error | Did the step complete, fail, or stop? |
| Read/write/commit/rollback counts | Was the error in business processing or transactions? |
| Retry/redelivery/DLQ count | Was the request redelivered, delayed too long, or routed to a dead-letter queue? |
| Poll interval, timeout count | Is the manager waiting too long or polling too aggressively? |

**Distinguish time intervals:** `request latency` (from message publish to worker receipt), `worker step duration` (processing time), and `manager remote step duration` (including sending, queue wait, worker execution, and polling) are not always equal. In distributed environments, use timezone-normalized timestamps and synchronize clocks across nodes; do not use `stepExecutionId` as a high-cardinality metric label/tag. Put that ID in structured logs and traces instead.

When setting up alerts, combine queue depth, timeouts, and actual processing time. If a worker takes 25 minutes but the manager timeout is 10 minutes, you can trigger false alerts and improper restarts while the worker is still running; choose timeouts based on production measurements and actual cancellation behavior.

## 9. Testing the `StepExecutionRequest` Flow

A useful integration test should start **manager + worker + broker + one shared `JobRepository`** and prove state transitions with data. Scenarios to include:

1. **Happy path:** manager sends a request, worker locates `workerImportStep`, executes, and updates `COMPLETED`; manager observes the final status and advances to the next step.
2. **Wrong step name:** send a request referencing a nonexistent name; verify a clear error on the worker and a way to detect that the job did not complete.
3. **Worker stopped before receiving:** message waits or is lost depending on broker config; verify timeouts and recovery without treating a successful send as job success.
4. **Worker crashes mid-transaction:** check rollback/checkpoint, `StepExecution` status, redelivery behavior, and restart on the same `JobInstance`.
5. **Duplicate message delivery:** verify no duplicate business side effects occur; controls on the same `StepExecution` prevent overlapping runs.
6. **Manager timeout:** verify timeout makes the job reflect failure per configuration and check whether the worker continues running; do not assume it is automatically cancelled.
7. **Load scaling:** measure job/step duration, queue wait, database connection pool, throughput, and active consumers actually processing work.

An illustrative log (IDs and timestamps are examples only):

```text
manager: jobExecutionId=920 step=remoteImportStep
manager: publish request stepName=workerImportStep stepExecutionId=421
worker : consume request stepName=workerImportStep stepExecutionId=421
worker : stepExecutionId=421 status=COMPLETED read=50000 write=50000
manager: stepExecutionId=421 observed status=COMPLETED via JobRepository
```

When configuring the system, do not confuse the broker queue name (`batch.remote-step.requests`) with the channel bean name (`remoteStepRequests`) or the worker step name (`workerImportStep`). These are **three separate naming layers** and each must match at its respective boundary.

## 10. Implementation Checklist

- The project uses **Spring Batch 6.x** for `RemoteStep`; if using 5.x, select the corresponding remote partitioning/chunking API.
- `MessagingTemplate` has a default request channel; the outbound flow connects that channel to the right JMS destination.
- `StepExecutionRequest` carries the right worker step name and execution ID; request creation/sending is handled by `RemoteStep`.
- The worker has `StepExecutionRequestHandler`, `StepLocator`, and a `Step` bean with the matching name.
- Manager and all workers access **the same `JobRepository`**; nodes have permissions to required business data.
- Send timeouts, polling timeouts, JMS redelivery, and worker transactions are configured per SLA, tested for worker shutdown and broker disconnect cases.
- Writers have an idempotency strategy, and checkpoints are verified across restarts and redeliveries.
- Logs/metrics correlate manager, broker, worker, and `StepExecution`; measure queue wait and worker duration before adding nodes.

> **Remember:** `MessagingTemplate` is the vehicle for sending an **execution command** to the worker; `StepExecutionRequest` is the reference address to the step to run; **`JobRepository` is where the manager tracks the execution outcome** of `RemoteStep`. A successful send does not mean successful processing. To scale Spring Batch safely, combine remote communication with restarts, transactions, idempotency, and resource observability.

## References

- [Spring Batch 6.x — Scaling and Parallel Processing, Remote Step execution](https://docs.spring.io/spring-batch/reference/scalability.html).
- [`RemoteStep` API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html).
- [`StepExecutionRequest` API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequest.html).
- [`StepExecutionRequestHandler` API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html).
