# StepExecutionRequestHandler on the Worker in Spring Batch

## 1. What Problem Does the Handler Solve?

When running batch jobs in a single JVM, the framework can call a `Step` directly. However, if a step needs to run on an independent **worker service**, the manager cannot simply invoke a Java method in another process. Instead, the manager sends an **execution request** over a message channel or broker. The worker needs a component that understands the request, finds the `StepExecution` already created, and executes the corresponding `Step`.

`StepExecutionRequestHandler` is that component. It is a Spring Batch Integration message endpoint with the method:

~~~java
StepExecution handle(StepExecutionRequest request);
~~~

The input `StepExecutionRequest` identifies the step to run; the returned `StepExecution` represents the outcome of that run. The handler bridges the **messaging layer** and the **Spring Batch lifecycle**—it is not a `JobLauncher`, `Partitioner`, or the business logic for reading/writing data.

This lesson belongs to the **Remote Step** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal of the module is to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed patterns; therefore, beyond the handler API, we need to understand thread safety, retry/restart, bottleneck measurement, and each service's responsibilities in real environments.

After this lesson, you will be able to:

- Explain the role of `StepExecutionRequestHandler` on the worker and the difference between `StepExecutionRequest` and `StepExecution`.
- Analyze how `StepLocator` finds the worker step and how the handler retrieves metadata from the shared store.
- Configure a Spring Integration inbound flow for Spring Batch 6.x and recognize key differences from 5.x.
- Separate message delivery errors from step execution errors; handle duplicates, retries, restarts, and replies safely.
- Build a test and monitoring plan to scale worker count based on actual resources.

> **Version Scope:** `RemoteStep` was introduced in **Spring Batch 6.0**. `StepExecutionRequestHandler` is also present in **remote partitioning** in 5.x versions. The handler API and request structure **differ between 5.x and 6.x**, so the examples below explicitly note the applicable version.

## 2. Seeing the Handler in the Full Remote Step Flow

~~~mermaid
flowchart LR
    A[Job manager / RemoteStep] -->|StepExecutionRequest| B[(Message broker)]
    B --> C[Inbound adapter]
    C --> D[StepExecutionRequestHandler]
    D --> E[StepLocator]
    E --> F[Worker Step]
    D <-->|Read metadata| G[(Shared JobRepository)]
    F <-->|Checkpoint / status| G
    F --> H[(Business data)]
    D --> I[Result StepExecution]
    I --> J[Reply flow if any]
    G -. Manager may poll .-> A
~~~

The path can be understood in seven steps:

1. **Manager creates metadata** for a `StepExecution` and sends a request referencing that execution.
2. **Message adapter** receives the message from RabbitMQ, JMS, or other middleware and converts it into a `StepExecutionRequest` payload.
3. **Handler receives the request** via `handle(...)` invoked by Spring Integration.
4. **Metadata is looked up** in the shared repository to find the existing `StepExecution` and its current state.
5. **StepLocator selects the right worker step** by `stepName` in the request; the worker step executes with that `StepExecution`.
6. **The worker step manages its own lifecycle** for reading/writing, transactions, checkpointing, and metadata updates according to the `Step` configuration.
7. **Handler returns `StepExecution`** to the messaging flow; depending on the architecture, the result may travel via a reply channel or the manager reads status by polling the repository.

Clear boundary of responsibility: the handler **does not create a new job**, does not split partitions, does not receive millions of items in a request, and does not replace readers/processors/writers. It reuses the standard `Step.execute(StepExecution)` mechanism in a separate process.

### Two Ways to Use the Same Handler

| Architecture | What Does the Manager Do? | What Does the Worker Do? | How Does the Manager Learn the Result? |
|---|---|---|---|
| **Remote partitioning** (available in 5.x/6.x) | A partitioned step creates multiple `StepExecution`s, each carrying its own data slice | Handler runs the same worker step with different `ExecutionContext`s | Aggregates replies or polls metadata, depending on config |
| **Remote Step** (since 6.0) | A `RemoteStep` in the job delegates one logical step to another machine | Handler receives the request and runs the matching `Step` | `RemoteStep` polls `JobRepository` to detect when the step finishes |

With remote partitioning, there can be 32 requests for 32 partitions. With a single `RemoteStep`, there is typically **one step execution** delegated remotely; to parallelize across multiple partitions, a separate partitioning architecture is needed. `Remote Step` does not split data or spawn additional workers automatically.

## 3. Three Objects Not to Confuse

### `StepExecutionRequest`: Lightweight Command Identifying the Execution

This is the data traveling over the message channel. It contains **identifiers**, not a full copy of `StepExecution` or the records to process.

### `StepExecution`: Progress State Stored in the Repository

`StepExecution` holds the step name, ID, status such as `STARTED`/`COMPLETED`/`FAILED`, `ExitStatus`, `readCount`/`writeCount`, rollbacks, and `ExecutionContext` for checkpointing/restarts. The manager creates the execution within the job lifecycle; the worker uses that execution to update progress rather than generating a new execution every time the same message is redelivered.

### `StepLocator`: Finds Registered Step Code

`StepLocator` locates a `Step` bean in the worker application. With `BeanFactoryStepLocator`, lookup is based on steps registered in `BeanFactory`. The worker step name in the request must be known to the worker; **never** use untrusted message content to arbitrarily invoke arbitrary methods or beans.

| Component | Answers the Question | Example |
|---|---|---|
| `StepExecutionRequest` | "Which step to run, with which execution ID?" | `ordersWorker` + execution ID |
| `JobRepository` / `JobExplorer` | "Was that execution created, and what is its status?" | Execution metadata record |
| `StepLocator` | "Which `Step` code runs on the worker?" | Bean `ordersWorker` |
| `StepExecutionRequestHandler` | "How to bind the request to metadata and run the step?" | `handle(request)` |
| `Step` | "How to read, process, write, and handle business transactions?" | Chunk step or tasklet |

## 4. API Differences Between Spring Batch 5.x and 6.x

This detail directly affects code. Do not copy handler configuration across major versions.

| Component | Spring Batch 5.2.x | Spring Batch 6.0+ |
|---|---|---|
| Request constructor | `new StepExecutionRequest(stepName, jobExecutionId, stepExecutionId)` | `new StepExecutionRequest(stepName, stepExecutionId)` |
| Identifiers in request | `stepName`, `jobExecutionId`, `stepExecutionId` | `stepName`, `stepExecutionId` |
| Metadata source configured directly on handler | `setJobExplorer(jobExplorer)` | `setJobRepository(jobRepository)` |
| Selecting step | `setStepLocator(stepLocator)` | `setStepLocator(stepLocator)` |
| Return value of `handle(...)` | `StepExecution` | `StepExecution` |
| Typical use case | Primarily remote partitioning | Remote partitioning and `RemoteStep` |

Example request structure (illustrative values, **not the default JSON wire format**):

~~~text
Spring Batch 5.x:
  stepName:       ordersWorker
  jobExecutionId: 230
  stepExecutionId: 901

Spring Batch 6.x:
  stepName:       ordersWorker
  stepExecutionId: 901
~~~

In 6.x, `stepExecutionId` is sufficient to look up the execution in the repository. Consequently, trying to call `setJobExplorer` on a 6.x handler or constructing the request with three arguments like 5.x will cause compilation errors. In addition, the model and packages of several domain objects changed across major versions; verify imports and dependency BOMs match the exact version.

**Do not send Java-serialized message objects between a 5.x worker and a 6.x manager.** Signature, class model, and serializer changes can prevent deserialization or misinterpret metadata. When upgrading, plan schema/queue/consumer compatibility, drain pending messages, and verify restarts of in-flight jobs.

## 5. Manual Handler Configuration on a Spring Batch 6.x Worker

This example focuses on **the handler and IntegrationFlow**, assuming the application already has a shared `JobRepository`, a worker `Step` bean named `ordersWorker`, and an inbound message source. This is the core worker wiring, not a complete broker-connected application.

~~~java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
public class RemoteWorkerHandlerConfiguration {

    @Bean
    public StepLocator stepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    public StepExecutionRequestHandler requestHandler(
            JobRepository jobRepository, StepLocator stepLocator) {
        StepExecutionRequestHandler handler =
                new StepExecutionRequestHandler();
        handler.setJobRepository(jobRepository); // Spring Batch 6.x
        handler.setStepLocator(stepLocator);
        return handler;
    }

    @Bean
    public MessageChannel workerRequests() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow workerRequestsFlow(
            MessageChannel workerRequests,
            StepExecutionRequestHandler requestHandler) {
        return IntegrationFlow.from(workerRequests)
                .handle(requestHandler, "handle")
                .get();
    }
}
~~~

Here, `workerRequests` is an **in-JVM** Spring Integration channel. An inbound adapter from the broker must send to this channel. For example: a JMS/AMQP adapter receives the request and converts the deserialized payload into a `StepExecutionRequest`.

`DirectChannel` invokes the handler synchronously on the thread sending the message to the channel; if the adapter uses a listener thread, each listener may hold that thread until the step finishes. To run multiple requests concurrently, limit consumer concurrency and know whether the adapter/flow uses an executor. Do not try to raise `DirectChannel` concurrency using a nonexistent property.

### If Using Spring Batch 5.x

Replace **only the handler configuration** with the corresponding API; the worker `Step` still needs `JobRepository` to save transactions and checkpoints:

~~~java
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;

@Bean
public StepExecutionRequestHandler requestHandler(
        JobExplorer jobExplorer, StepLocator stepLocator) {
    StepExecutionRequestHandler handler =
            new StepExecutionRequestHandler();
    handler.setJobExplorer(jobExplorer); // Spring Batch 5.x
    handler.setStepLocator(stepLocator);
    return handler;
}
~~~

`JobExplorer` reads metadata so the handler can resolve the execution; the worker `Step`'s `JobRepository` still performs status updates during execution. In both versions, manager and worker must observe **the same execution metadata** through compatibly configured repositories.

### Registering the Worker Step

The handler contains no business logic. The worker must register a `Step` bean with a name discoverable by `StepLocator`. The tasklet example below uses an idempotent SQL update; this illustrates a small operation, not the optimal approach for a million-row partition:

~~~java
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.infrastructure.repeat.RepeatStatus;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;

@Bean("ordersWorker")
public Step ordersWorker(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        JdbcTemplate jdbc) {
    return new StepBuilder("ordersWorker", repository)
            .tasklet((contribution, chunkContext) -> {
                Object raw = chunkContext.getStepContext()
                        .getStepExecutionContext().get("orderId");
                long orderId = ((Number) raw).longValue();
                jdbc.update(
                        "UPDATE orders SET processed = TRUE WHERE id = ?",
                        orderId
                );
                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
}
~~~

This example only works if **`StepExecution`'s `ExecutionContext` already contains `orderId`**, prepared in advance by the manager or partitioner. If the key is missing, it fails and the worker step must be marked failed per the lifecycle. In large systems, replace this with a chunk-oriented step or a tasklet handling a clearly bounded unit of work. To process files, ID ranges, or tenants, read info from `stepExecutionContext` using `@StepScope` and create a reader with isolated state per execution.

The SQL `SET processed = TRUE` illustrates *idempotency*: running it again with the same ID still reaches the same final state. If a writer transfers money, sends emails, or emits events, add business keys, an outbox, or a deduplication table; a simple idempotent SQL update cannot substitute for that.

## 6. Wiring the Message Broker into the Handler

A practical worker architecture has two parts:

~~~text
Broker request queue
    |
    v
Inbound adapter (JMS/AMQP)
    |
    v
Deserializer / message converter
    |
    v
MessageChannel workerRequests
    |
    v
StepExecutionRequestHandler.handle(request)
    |
    +--> JobRepository + worker Step
    |
    +--> StepExecution result
             |
             +--> Reply adapter (if manager needs to aggregate replies)
             +--> Or manager polls JobRepository
~~~

For Spring Batch 6.x, the official documentation illustrates a JMS inbound flow using `Jms.messageDrivenChannelAdapter(...)`:

~~~java
// Spring Batch 6.x / Spring Integration JMS, illustrating the transport portion.
// Requires JMS ConnectionFactory, converter, and matching broker/queue.
@Bean
public IntegrationFlow workerJmsInbound(
        jakarta.jms.ConnectionFactory connectionFactory,
        StepExecutionRequestHandler handler) {
    return IntegrationFlow
            .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                    .destination("batch.remote.step.requests"))
            .handle(handler, "handle")
            .get();
}
~~~

Within the same application, **choose one actual inbound path**: either the adapter sends to `workerRequests` and `workerRequestsFlow` invokes the handler, *or* a direct flow like `workerJmsInbound` above. Do not enable both and consume the same message twice. For the direct example, import `org.springframework.integration.jms.dsl.Jms` and `IntegrationFlow`, and define a serialization/deserialization mechanism capable of producing `StepExecutionRequest`.

### When Is a Reply Back to the Manager Needed?

- **Remote partitioning + reply aggregation:** the handler returns `StepExecution`; the flow routes the result to a reply queue/channel so the manager aggregates multiple partitions. Replies require correlation matching the exact job/step execution.
- **Remote partitioning + repository polling:** the manager reads status in the metadata DB; no reply config from the worker is needed if polling is chosen properly.
- **`RemoteStep` in Spring Batch 6.x:** `RemoteStep` uses repository polling to wait for the worker step to finish; the official inbound flow example simply calls the handler and requires no separate reply channel.

Never assume a message ACK or an object returned by the handler means **the job is complete**. Metadata and the manager's wait logic determine the state of the whole job. With asynchronous replies, verify that the output adapter actually publishes replies successfully.

## 7. How the Manager Calls a Remote Step in 6.x

To see where requests originate, look at the corresponding manager configuration skeleton. `RemoteStep` is a `Step` placed in the job on the manager, while the actual logic is delegated remotely to `ordersWorker`.

~~~java
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.remote.RemoteStep;
import org.springframework.integration.core.MessagingTemplate;

@Bean
public Step remoteOrdersStep(
        JobRepository jobRepository,
        MessagingTemplate messagingTemplate) {
    return new RemoteStep(
            "remoteOrdersStep", // Logical step name in manager job
            "ordersWorker",     // Worker Step name for StepLocator lookup
            jobRepository,
            messagingTemplate
    );
}
~~~

This is a **configuration outline**: `MessagingTemplate` must be wired to the broker request channel, either via `RemoteStep.setMessageChannel(...)` or a template configured with the appropriate destination. `RemoteStep` supports polling interval and timeout, which should be tuned to actual processing times.

Do not confuse the logical step name on the manager (`remoteOrdersStep`) with the worker bean name (`ordersWorker`). The message must request a step name that the worker's `StepLocator` can actually resolve.

**Specifically:** `RemoteStep` is an API from Spring Batch 6.0; do not apply this snippet verbatim to a Spring Batch 5.x project. On 5.x, learners can practice the handler via **remote partitioning** using `RemotePartitioningManagerStepBuilder` and `RemotePartitioningWorkerStepBuilder`.

## 8. Thread Safety and Bean Lifecycle When the Handler Runs Across Multiple Worker Threads

The handler can be used as a singleton bean in the worker service. That **does not mean** every bean invoked by the step is thread-safe. When the adapter receives multiple messages concurrently, multiple `StepExecution`s can run on different threads. **The Spring Batch 6 `Step` API warns that reusing the same `Step` instance to handle multiple concurrent executions is unsafe.** Therefore, for a single `Step` bean returned by the locator, default to limiting one active execution per worker process, and scale out using multiple independent instances. Only allow higher concurrency when the specific architecture and framework guarantee instance/lifecycle isolation and are verified through testing.

| Object Type | Typically Suitable Organization | Risks to Check |
|---|---|---|
| `StepExecutionRequestHandler`, `StepLocator` | Shared beans for dispatching | Immutable configuration after startup; never mutate the step registry mid-run |
| `JobRepository` / `DataSource` | Shared infrastructure with bounded pool | Metadata contention, connection exhaustion, transaction timeouts |
| `JdbcCursorItemReader`, `FlatFileItemReader` | Created per `StepExecution` via `@StepScope` | Shared read cursor/state causing duplicate or missing records |
| `ItemProcessor` / `ItemWriter` | Singleton if stateless and safe, otherwise isolated per step | Mutable counters, buffers, formatters, or unsafe clients |
| JMS `Session`, RabbitMQ raw `Channel` | Used per provider lifecycle and contract | Do not hold one session/channel and share it across threads |

For a step-scoped reader, example expression:

~~~java
@Bean
@StepScope
public ItemReader<Order> reader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {
    return createRangeReader(minId, maxId);
}
~~~

`createRangeReader(...)` is an application-implemented method. This example applies when the manager/partitioner has locked in the ranges. For a non-partitioned `RemoteStep`, the context might hold `businessDate`, `fileKey`, or another business value; choose keys that actually exist in that execution.

### Concurrency Limit Formulas

If there are `N` worker instances, each configured with `L` concurrent execution listener threads, the upper bound on concurrently running remote steps is approximately:

\[
C_{\max} \le N \times L
\]

For remote partitioning with `P` partitions, the number of concurrently active partitions is further bounded:

\[
C_{\text{active}} \le \min(P, N \times L)
\]

For example, with 32 partitions, 4 pods, and 2 consumers/pod, **listeners can pick up to 8 requests concurrently**, but 8 `StepExecution`s should only run concurrently if `Step` instances are proven safely isolated. If each pod has only one shared `Step` instance, limiting to one execution/pod for baseline safety lowers the effective ceiling to 4. Account for total DB/broker connections, CPU/heap, and pools cluster-wide; raising listener concurrency too high can slow down or break jobs.

## 9. Retry, Restart, and Redelivered Messages

### Three Failure Timing Windows to Distinguish

| Timing Window | Risk | Proper Reasoning |
|---|---|---|
| **Before handler runs** | Broker accepted the message, but converter/`StepLocator` failed | Inspect payload, classpath, step name, error channel, and DLQ |
| **During `Step.execute(...)`** | Transaction rollback, reader/writer error, step failure | Inspect `StepExecution`, checkpoints, and error logs; apply step retry/skip policies |
| **After step commits but before ACK/reply** | Broker may redeliver the same request | Check repository status and enforce idempotency before re-running |

A message redelivered by the broker does not automatically create a new execution. The handler has mechanisms to look up `StepExecution` status, yet metadata updates and broker ACKs are usually **not in the same transaction**. If an old worker disconnects while still alive and another worker picks up the redelivered message, a race condition can occur. Do not treat a `COMPLETED` check as an absolute distributed lock.

### Preserving the Job Instance on Restart

Spring Batch identifies a `JobInstance` by job name and identifying `JobParameters`. When a worker fails, operators should restart the exact job instance from metadata and keep established processing boundaries stable; do not arbitrarily change `run.id` to create a brand-new job instance. For restartable readers, checkpoints belong in the `ExecutionContext` of that exact `StepExecution`, and `ItemStream` names must remain stable.

If a worker performs side effects outside a transaction (sending emails, HTTP calls, publishing to Kafka/RabbitMQ), the side effect may already have completed before the step fails. Business-level solutions include:

- Deterministic business/idempotency keys across retries.
- Unique constraints or compare-and-set at the destination.
- Transactional outbox and consumer deduplication for events.
- Bounded retries with backoff and jitter so workers do not create a retry storm.
- Reconciling item counts and external outcomes after job recovery.

### ACK, Redelivery, and DLQ

A rule of thumb is **do not ACK early before obtaining an execution outcome aligned with the broker contract**. However, exact ACK timing depends on the inbound adapter, broker transactions, and recovery strategy; not every default configuration uses manual ACK. Ignoring ACKs or sending infinite NACKs lets poison messages loop and clog the queue. Define retry limits, a DLQ, alerting, and manual remediation procedures for invalid requests.

For redelivered requests, safe handling must combine **metadata checks, duplicate-execution guards, and destination idempotency**. Neither the message broker alone nor `JobRepository` alone replaces all three layers.

## 10. Operating and Diagnosing `StepExecutionRequestHandler`

When debugging, trace both the **request path** and the **batch execution path**:

| Component | Metrics / Logs to Collect | Questions to Ask |
|---|---|---|
| Inbound adapter | Requests received, converter errors, enqueue-to-consume delay, redeliveries | Is the message reaching the right worker? |
| Handler | `stepName`, `stepExecutionId`, `handle` duration, exceptions | Were the step and execution found? |
| StepLocator | Step-not-found error count, list of runnable steps | Do manager and worker share the same step-name contract? |
| Worker step | `BatchStatus`, `ExitStatus`, `readCount`, `writeCount`, retry/skip/rollback | Is the failure in routing or business logic? |
| `JobRepository` | Query/commit latency, connection wait, lock contention | Is metadata becoming a bottleneck as workers scale? |
| Broker | Queue depth, oldest-message age, unacked, DLQ, consumer count | Too few consumers, stuck messages, or saturated broker? |
| JVM / Kubernetes | CPU, heap, GC, thread pool, pod restarts and shutdowns | Is the worker bottlenecked on CPU, DB, network, or restarting? |

At minimum, attach `stepName`, `stepExecutionId`, `jobExecutionId` (retrieved from metadata in 6.x), `workerInstanceId`, and processing duration to logs/traces. **Do not log the entire `ExecutionContext` if it contains sensitive data.**

### Common Troubleshooting Table

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| `handle` is not called | Adapter not running, wrong queue, converter failure | Inspect inbound listener/error channel, broker permissions, and payload type |
| Worker step not found | Wrong `stepName` or `Step` bean not registered | Check `BeanFactoryStepLocator`, bean name, and worker profile |
| `StepExecution` not found | Wrong ID or repository points to another environment | Cross-check ID and metadata DB used by manager and worker |
| Worker reruns an already processed step | Duplicate request, new job instance created, weak idempotency | Reconcile metadata and business keys; inspect ACK/redelivery |
| Worker finishes but manager times out | Lost reply, misconfigured polling/timeout, or slow repository | Check step status in DB before re-dispatching |
| `ClassCastException` / deserialization error | Wrong message converter or manager–worker major version mismatch | Align contract, versions, serializers, and handle queued backlog |
| Scaling workers does not increase throughput | DB pool, broker, SQL locks, or business API saturated | Compare active workers, connection wait, and per-step throughput |
| Pod shutdown leaves hanging requests | Listener not drained, short shutdown grace period | Stop accepting new requests, finish current chunk, or perform controlled restart |

### Runbook When a Request Stalls

1. Trace `stepExecutionId` from the message or logs. Verify the execution's existence and status in the repository.
2. Check which worker received the request and whether the message is pending/unacked or moved to the DLQ.
3. If metadata says `STARTED`, verify whether the worker is genuinely still processing or dead before allowing redelivery.
4. If `COMPLETED` but the manager has not observed the result, check reply/polling and DB latency; avoid re-dispatching work before reconciling.
5. If `FAILED`, determine whether it is a data or infrastructure error, then apply retry/restart on the exact job instance and boundaries.
6. Reconcile data and side effects after recovery, and record root cause across broker, handler, and step.

## 11. Scenario-Based Testing Rather Than Only Testing Handler Code

Tests to include before production:

1. **Happy path:** pre-create a valid `StepExecution` in the repository, send a request for the target worker step, verify the worker runs and metadata transitions to the expected terminal state.
2. **Nonexistent step name:** request points to an unregistered `stepName`. Verify error channel/DLQ routing and identifiable logs, and that the worker does not substitute another step.
3. **Nonexistent execution ID:** syntactically valid request whose metadata cannot be found. Verify no new job or step is created automatically.
4. **Duplicate request:** resend the same request after the step is `COMPLETED`; verify side effects are not duplicated.
5. **Crash after commit before ACK:** stop the worker right after commit and let the broker redeliver; verify target data remains accurate and recovery can reconcile it.
6. **Concurrency:** send multiple distinct requests, measure CPU, JDBC pool, broker channels, and reader/processor/writer state; detect beans with improperly shared state.
7. **Transient failures:** simulate DB/broker disconnects; test timeouts, backoff, retry limits, restarts, and shutdowns.
8. **Version upgrade:** verify request format, handler setters, metadata schema, serialization, and queued messages when migrating from 5.x to 6.x.

A unit test calling `handler.handle(request)` directly is useful for verifying `Step`/`StepExecution` lookup. However, critical bugs such as redeliveries, lost ACKs, missing replies, and terminated workers only surface in integration tests with a real broker, database, and worker process.

## 12. Pre-Deployment Design Checklist

- [ ] Identified whether using Spring Batch **5.x or 6.x**; handler setters and request schema match the version.
- [ ] Manager creates executions before sending requests; worker never creates a job instance per message.
- [ ] `StepLocator` resolves only registered and authorized worker steps.
- [ ] Manager and worker access metadata from **the same `JobRepository`** with compatible schemas.
- [ ] Inbound adapter deserializes `StepExecutionRequest` accurately; ACK, retry, and DLQ policies are defined.
- [ ] **Reply aggregation** or **repository polling** is explicitly chosen on the manager; timeouts suit the workload.
- [ ] Stateful readers use `@StepScope`; shared processors/writers and clients are verified thread-safe.
- [ ] Source data is stable per job instance; writers/side effects are idempotent.
- [ ] Concurrency, connection pools, prefetch, and retries are bounded by cluster-wide budgets.
- [ ] Logs/metrics include execution IDs, status lookup capability, and a recovery runbook.

## 13. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Assembling the Handler

Create a worker service with a `Step` bean named `ordersWorker`, a `StepLocator`, and `StepExecutionRequestHandler`. Use a Spring Integration channel to receive `StepExecutionRequest`. Prepare execution metadata before sending the message, and observe the returned `StepExecution` and changes in `JobRepository`.

### Exercise 2 — Comparing 5.x and 6.x

Write two `requestHandler` configurations: one using `setJobExplorer`, one using `setJobRepository`. Explain why 5.x requests require `jobExecutionId` while 6.x requests use `stepExecutionId`, and why client/worker across two different major versions cannot be mixed arbitrarily.

### Exercise 3 — Lost ACK and Duplicates

Have a worker update a record and deliberately stop right before ACKing the message. When the broker redelivers the same request, inspect step metadata and business changes. Add an idempotency constraint so the final result does not change on retry. Compare this with a writer that also emits an event to a second broker.

### Exercise 4 — Measuring Worker Limits

Create 24 partitions and a worker deployment with 3 pods, 2 consumers per pod. Try scaling from 3 to 6 pods against the same data snapshot; measure actually active partitions, job duration, CPU, JDBC pool wait, broker unacked messages, and per-partition duration distribution. Identify the bottleneck before deciding to scale.

**Self-check:** Does the handler get business data from the request or from the worker step's reader? Why does `StepLocator` need stable step names? Why does `RemoteStep` 6.x not necessarily need a reply queue? When the manager times out, why must you inspect `JobRepository` before rerunning? Why does `StepExecutionRequestHandler` alone not guarantee exactly-once?

## 14. Technical References

- [Spring Batch 6.x — Scaling and Parallel Processing, Remote Step execution](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch 6.x — StepExecutionRequestHandler API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html).
- [Spring Batch 5.x — StepExecutionRequestHandler API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html).
- [Spring Batch 5.x — Remote Partitioning Worker Step Builder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningWorkerStepBuilder.html).

`StepExecutionRequestHandler` is the link that brings requests from middleware into the Spring Batch lifecycle on the worker: **receive an execution identifier, find the step, execute it, and return status**. When paired with the right version-specific API, a consistent repository, transport with clear failure policies, and idempotent business logic, the handler makes step execution in a worker process an observable and recoverable part of a distributed job.
