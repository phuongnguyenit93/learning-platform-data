# `StepExecutionRequest` Message in Spring Batch Remote Partitioning

In **SPRING_BATCH_SCALING_OPERATIONS**, processing large data workloads can be scaled using multi-threaded steps, parallel steps, partitioning, or distribution across multiple JVMs. When using **remote partitioning**, the manager divides the dataset into partitions, while each worker executes a complete Spring Batch step with its own reader, processor, and writer. The topic of this **Distributed Messaging** chapter is how components exchange messages to trigger and track that work.

**`StepExecutionRequest` is the message requesting a worker to execute a `StepExecution` that has already been created and stored in Spring Batch metadata.** It acts as a reference to the work, not a package containing the entire input dataset or a chunk of items. Understanding this boundary properly helps design reliable queues, result reconciliation, error handling, and restarts.

## 1. Where Does `StepExecutionRequest` Fit in the Architecture?

In remote partitioning, the manager uses a `Partitioner` to create `ExecutionContext` instances per partition, and then Spring Batch creates the corresponding `StepExecution` records. `MessageChannelPartitionHandler` or the remote partitioning builder sends requests to workers via Spring Integration. The worker receives the request, identifies the worker step to run, and uses the shared metadata to load the partition information.

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager / PartitionStep
    participant R as Shared JobRepository
    participant Q as Message broker / Channel
    participant H as Worker / RequestHandler
    participant W as Worker Step

    M->>R: Save partition StepExecution and ExecutionContext
    M->>Q: StepExecutionRequest(stepName, stepExecutionId, ...)
    Q->>H: Deliver request
    H->>R: Load StepExecution by ID
    H->>H: Look up Step by stepName
    H->>W: Execute Step with ExecutionContext
    W->>R: Update status, checkpoint, metrics
    W-->>H: StepExecution result
    opt Manager receives reply via message
        H-->>Q: Reply with StepExecution and correlation headers
        Q-->>M: Return partition result
    end
    opt Manager uses repository polling
        M->>R: Check partition statuses
    end
```

The general sequence is:

1. The manager creates data ranges for each partition, for example IDs from 1 to 100,000 and 100,001 to 200,000.
2. `JobRepository` stores each `StepExecution` along with its `ExecutionContext` containing the boundaries. Each partition has its own `StepExecution`.
3. The manager sends a request containing the step and step execution identifiers over messaging middleware (for example JMS/AMQP).
4. The worker receives the request, loads the partition metadata, invokes the worker step, and saves progress/checkpoints through Spring Batch.
5. The manager collects results via reply aggregation or repository status polling, depending on configuration.

This is **step execution orchestration**. It differs from **remote chunking**, where the manager sends individual chunks of items to workers. In remote partitioning, workers typically read, process, and write their own slice of data independently.

## 2. Message Structure and API Differences Between Versions

The class belongs to package:

```java
org.springframework.batch.integration.partition.StepExecutionRequest
```

`StepExecutionRequest` implements `Serializable`, but the actual byte format on the wire depends on the configured message converter, adapter, and broker. Do not assume a Java object is JSON or guarantee serialization compatibility across versions by default.

**Spring Batch 5.2.x:**

```java
StepExecutionRequest request = new StepExecutionRequest(
        "workerStep", 42L, 101L);

String stepName = request.getStepName();        // workerStep
Long jobExecutionId = request.getJobExecutionId();  // 42
Long stepExecutionId = request.getStepExecutionId(); // 101
```

**Spring Batch 6.x:**

```java
StepExecutionRequest request = new StepExecutionRequest(
        "workerStep", 101L);

String stepName = request.getStepName();         // workerStep
Long stepExecutionId = request.getStepExecutionId(); // 101
```

This difference makes **version checking mandatory**: the 5.2 API has `jobExecutionId` in the constructor/request; the 6.x API only requires `stepName` and `stepExecutionId`. Do not copy constructor or serializer code verbatim from one version to the other. With 6.x, the repository has an API to look up a `StepExecution` by ID, so the message no longer needs to carry `jobExecutionId` as before.

| Component | Meaning | What Not to Infer |
| --- | --- | --- |
| `stepName` | Logical name of the worker `Step` that `StepLocator` must resolve | Not the queue name or necessarily equal to the full partition execution name |
| `stepExecutionId` | ID of the `StepExecution` record to run in the repository | Not an item ID, data range, or reply correlation key |
| `jobExecutionId` (5.2.x) | Enclosing `JobExecution` ID for the request | Does not replace `StepExecution` and `ExecutionContext` |
| Message headers | Metadata attached by the messaging layer, including correlation/sequence when using aggregation | Not fields of the `StepExecutionRequest` class |

**Conceptual representation to illustrate the content (not a JSON schema or wire format enforced by Spring Batch by default):**

```json
{
  "type": "StepExecutionRequest",
  "stepName": "workerStep",
  "stepExecutionId": 101
}
```

Suppose the repository has `StepExecution #101` named partition `workerStep:partition0`, with `ExecutionContext`:

```text
startId = 1
endId   = 100000
```

The request only needs to point to ID `101` and the step bean name `workerStep`. The boundaries `startId` and `endId` are read by the worker through metadata/`StepExecutionContext`; **they are not inside the request payload**. This keeps messages small and gives the work metadata for tracking and restart.

## 3. What Does `StepExecutionRequestHandler` Do?

The request entry point on the worker is:

```java
org.springframework.batch.integration.partition.StepExecutionRequestHandler
```

It has a `handle(StepExecutionRequest request)` method that returns a `StepExecution` and uses a `StepLocator` to find the `Step` instance matching `stepName`. The worker must access **the same Spring Batch metadata store** as the manager. If the worker reads a different `JobRepository`, the `stepExecutionId` from the manager will not point to the right record to execute.

Example handler configuration with **Spring Batch 5.2.x**:

```java
@Bean
public StepExecutionRequestHandler requestHandler(
        JobExplorer jobExplorer,
        StepLocator stepLocator) {

    StepExecutionRequestHandler handler = new StepExecutionRequestHandler();
    handler.setJobExplorer(jobExplorer);
    handler.setStepLocator(stepLocator);
    return handler;
}
```

With **Spring Batch 6.x**, the API switches to using `JobRepository`:

```java
@Bean
public StepExecutionRequestHandler requestHandler(
        JobRepository jobRepository,
        StepLocator stepLocator) {

    StepExecutionRequestHandler handler = new StepExecutionRequestHandler();
    handler.setJobRepository(jobRepository);
    handler.setStepLocator(stepLocator);
    return handler;
}
```

Example `StepLocator` using beans in the Spring context:

```java
@Bean
public StepLocator stepLocator(BeanFactory beanFactory) {
    BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
    locator.setBeanFactory(beanFactory);
    return locator;
}
```

The Java snippets above are **version-specific configuration fragments**, requiring the corresponding imports along with the `workerStep` bean, repository, transaction manager, and channel/broker before running. Do not define both `requestHandler` beans with the same name in a single application. When using `RemotePartitioningWorkerStepBuilder`, the handler and `IntegrationFlow` setup can be created by the builder automatically; you do not always need to register the handler manually.

### Request Receiving and Reply Sending Flow

At the Spring Integration level, the worker flow corresponds conceptually to the following:

```java
// Flow illustration; channels must connect to actual broker adapters.
@Bean
public IntegrationFlow workerRequestFlow(
        @Qualifier("incomingRequests") MessageChannel incomingRequests,
        @Qualifier("outgoingReplies") MessageChannel outgoingReplies,
        StepExecutionRequestHandler requestHandler) {

    return IntegrationFlow.from(incomingRequests)
            .handle(requestHandler, "handle")
            .channel(outgoingReplies)
            .get();
}
```

`incomingRequests` is connected from the worker's inbound message adapter; `outgoingReplies` connects to the outbound reply adapter. If the manager uses **JobRepository polling** to retrieve status, this reply channel does not need to be configured in the same way; the choice depends on the manager/worker design.

## 4. How Does the Manager Create and Dispatch Requests?

Main components:

| Component | Role |
| --- | --- |
| `Partitioner` | Returns a `partitionName -> ExecutionContext` map for each slice of work |
| `PartitionStep` and `StepExecutionSplitter` | Creates/splits partition executions and manages lifecycle |
| `MessageChannelPartitionHandler` | Sends `StepExecutionRequest` over a channel and awaits/collects status |
| `MessagingTemplate` and adapters | Connects channels to middleware such as JMS or AMQP |
| `JobRepository` | Persists metadata that can be queried again upon failure/restart |

Example **manager configuration fragment** using the built-in builder in Spring Batch 5.2.x/6.x:

```java
@Bean
public Step managerStep(
        JobRepository jobRepository,
        Partitioner partitioner,
        @Qualifier("outgoingRequests") MessageChannel requests,
        @Qualifier("incomingReplies") MessageChannel replies) {

    return new RemotePartitioningManagerStepBuilder("managerStep", jobRepository)
            .partitioner("workerStep", partitioner)
            .gridSize(8)
            .outputChannel(requests)
            .inputChannel(replies)
            .build();
}
```

This builder configures `MessageChannelPartitionHandler` to create and send requests. `gridSize` is a hint for the number of partitions to create, not identical to the number of worker JVMs or actual running threads. The `Partitioner` can decide the partition count and data ranges based on actual resources.

In a real application, you also need the `Partitioner`, Spring Batch beans, worker step, and **broker adapters**. The two channels on the manager correspond to outbound requests and inbound replies; on the worker, they are inbound requests and outbound replies. Channels between two JVMs must be bridged via middleware—merely giving them the same bean names in two Spring contexts will not make them communicate.

### Request Payload vs. Message Envelope

When the manager waits for enough replies to aggregate, Spring Integration can use message headers such as `correlationId`, `sequenceNumber`, and `sequenceSize` to group the parts properly. These are **properties of the message envelope**, not replacements for `stepExecutionId` in the payload.

```text
Manager                                Worker
StepExecutionRequest + headers  --->  StepExecutionRequestHandler
                                  ->  StepExecution + reply headers
StepExecution aggregator        <---  Reply channel
```

**JMS Note:** if using an inbound JMS reply adapter, headers used for correlation/aggregation must be preserved. According to Spring Batch 6.x documentation, `DefaultJmsHeaderMapper` in newer Spring Integration versions may not automatically carry custom headers needed; you can configure an allowlist containing `correlationId`, `sequenceNumber`, `sequenceSize` (or a wildcard when aligned with your trust policy). If `correlationId` is lost, the aggregator may fail to match replies and the manager will wait until timeout. Verify header mapping in both outbound and inbound directions whenever changing brokers or serializers.

## 5. Example: Processing 3 Partitions of a Database Table

A job needs to transform 300,000 transaction records. The manager splits the data into three independent ID ranges; the reader on the worker queries using the bounds in `StepExecutionContext`.

| Partition | `StepExecution` (example) | Context Stored in Repository | Request Sent via Queue |
| --- | --- | --- | --- |
| `partition0` | ID 101 | `startId=1`, `endId=100000` | `workerStep`, ID `101` |
| `partition1` | ID 102 | `startId=100001`, `endId=200000` | `workerStep`, ID `102` |
| `partition2` | ID 103 | `startId=200001`, `endId=300000` | `workerStep`, ID `103` |

Whichever worker receives request ID 102 loads metadata ID 102, retrieves `startId=100001` and `endId=200000`, and processes that exact range. If two workers compete on a single queue as competing consumers, the middleware dispatches each delivery to one consumer according to its delivery mechanism. Do not rely on pinning a fixed worker to a specific partition; workers can change after a restart.

With an appropriately scoped reader, parameters can be bound from the context:

```java
@Bean
@StepScope
public ItemReader<TransactionRow> partitionReader(
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId,
        DataSource dataSource) {

    // Create a reader querying WHERE id BETWEEN :startId AND :endId,
    // ordered by a stable key and configured for restart/checkpointing.
    return createRangeReader(dataSource, startId, endId);
}
```

`createRangeReader` is a **placeholder** method for an application-implemented reader; the example only illustrates how to receive values from `stepExecutionContext`, not a complete runnable configuration. Ensure ranges do not overlap or omit rows, source data follows consistency rules if modified while the job runs, and the reader saves checkpoints properly for restarts.

## 6. Late, Duplicate, or Lost Messages

Remote partitioning can rely on metadata in `JobRepository` to recover unfinished work when a worker fails and the job restarts. However, this should not be interpreted as an **exactly-once** guarantee for every external side effect.

| Incident | What Can Happen | Design / Verification Needed |
| --- | --- | --- |
| Duplicate request due to broker redelivery or send retry | Two message deliveries reference the same `StepExecution` | Inspect repository state; ensure worker/logic does not run concurrently causing duplicate writes; use idempotency for side effects |
| Worker crashes mid-processing | `StepExecution` is incomplete; chunks may roll back or be partially committed | Use restartable readers/writers, inspect status, and restart via Spring Batch |
| Request lost or never reaches worker | Manager does not receive enough valid results/statuses | Timeouts, alerts, inspect queues/adapters, and restart job; do not wait indefinitely |
| Worker cannot find `stepName` | Handler cannot locate the worker step bean | Align step names between manager and workers; check deployment/version |
| Worker points to wrong metadata database | `StepExecution` ID does not exist or belongs to another job | Manager and workers share the exact same logical `JobRepository`; verify permissions and environments |
| Reply sent but correlation header lost | Aggregator cannot group replies | Preserve `correlationId`, `sequenceNumber`, `sequenceSize` across transport |
| Target database write succeeded but reply failed | Manager may consider partition unfinished / miss replies | Reconcile repository status with committed output; design idempotent outputs |
| One partition runs abnormally long | Manager times out waiting for reply or polling | Measure per-partition duration, choose timeout/poll interval based on load distribution |

Repository status helps coordinate restarts **per partition**, but recovery quality also depends on the reader, writer, transactions, partition boundaries, and external services. For instance, if a worker calls a non-idempotent payment API, re-receiving the request can trigger duplicate transactions even though the message carries the same ID.

### Distinguish Three Types of Identifiers

1. **`stepExecutionId`:** identifies a specific metadata record and execution to process.
2. **`correlationId`:** belongs to messaging headers, matching/aggregating replies back to the manager's request flow. Must not be assumed equal to `stepExecutionId`.
3. **Business idempotency key:** a stable business key preventing duplicate writes in target systems (for example `transactionId` or a combination of `jobInstance` + business code), evaluated against rerun rules.

Never use consumer offset, random message ID, or thread ID alone as a business deduplication key. One logical operation may traverse multiple message deliveries and multiple chunk retries.

## 7. Two Ways the Manager Collects Status

`MessageChannelPartitionHandler` supports two design approaches, depending on version/configuration:

| Criterion | Reply channel + aggregation | Polling `JobRepository` |
| --- | --- | --- |
| Result source tracked by manager | Replies sent by workers after processing | `StepExecution` metadata updated by workers |
| Configuration to watch | Bidirectional channels, correlation/sequence headers, aggregation timeout | Shared repository, poll interval, total wait timeout |
| Failure-prone areas | Lost/misrouted replies, wrong header mapper, aggregator state | Polling too frequently loads DB or too sparsely delays completion detection |
| Best suited when | Request/reply messaging is already in place and worker responses are needed | You want less operational overhead for reply channels and metadata DB handles load |

For example, if the manager creates 8 partitions while there are only 4 workers and each worker processes sequentially, requests will wait in the queue. Increasing `gridSize` to 64 only adds coordination overhead if DB connections, I/O, or writer speed is the bottleneck. Measure **throughput, partition duration, queue depth, worker concurrency, DB connection count, locks/waits, CPU/heap, timeouts, and polling cost** before scaling out.

In production, the manager should not reuse a stateful aggregation handler across concurrent step executions unless the implementation guarantees result isolation. The `MessageChannelPartitionHandler` Javadoc recommends considering step/job scope when using reply channels to prevent replies from mixing across runs.

## 8. Compatibility and Operational Safety

**Version contract.** If the manager and workers package different Spring Batch versions, agree upfront on payload converter/schema and metadata repository compatibility. For example, the 3-argument constructor in 5.2 changed to 2 arguments in 6.x; a system transferring raw serialized objects directly can break during rolling upgrades. Test end-to-end across the broker for your actual versions.

**Securing message channels.** Only allow authorized services to publish requests to the queue; secure/authenticate connections to the broker and repository. Workers should only expose valid `Step` beans through `StepLocator`; never allow untrusted input to select arbitrary bean names or out-of-bounds query parameters.

**Shared metadata store.** Workers must access the same logical `JobRepository` as the manager using a compatible schema/migration. Consider connection pools and contention as partition counts or checkpoint frequencies grow; the repository enables recovery, yet can also become a performance bottleneck.

**Data partitioning and correctness.** If partitions write to the same table, ensure appropriate unique keys, transactions, and conflict strategies. ID ranges are disjoint only if filter predicates truly do not overlap; processing continuously updated data may require snapshots or stable time boundaries.

**Operational observability.** Emit structured logs with `jobExecutionId` (if resolvable from metadata), `stepExecutionId`, worker step name, and partition; measure queue lag, redelivered request counts, per-partition duration, broker errors, repository errors, item read/write/skip counts, and final status. Do not log raw sensitive data or equate received request counts with committed record counts.

## 9. Practical Testing Workflow

With a test dataset of 300,000 IDs and the three partitions described earlier:

1. **Happy path:** run the manager and at least two workers; verify three `StepExecution` records are persisted, matching the three ranges, with total committed records matching expected input and no duplicate IDs.
2. **Adding workers:** scale from one to three workers with the same `gridSize`; measure throughput and DB limits to confirm parallel efficiency.
3. **Broker redelivery:** trigger redelivery of a request just as a worker receives it; verify no extra business side effects occur and final metadata status remains consistent.
4. **Worker failure/restart:** stop a worker mid-chunk, then perform a valid job restart; verify the partition resumes from its checkpoint without omissions or duplicate writes.
5. **Reply/correlation:** when using aggregation, deliberately drop the `correlationId` header in a test environment to observe the failure mode; configure the full mapper and verify replies aggregate properly.
6. **Repository disconnection:** test how workers fail, time out, alert, and recover after a DB outage; do not rely on the queue to preserve checkpoints.
7. **Version mismatch:** test wire format, mapping, and APIs of both manager and worker before any rolling upgrade.

### Pre-Deployment Checklist

- [ ] `stepName` resolves to an actual worker `Step` via `StepLocator`.
- [ ] Manager and workers use the exact same logical `JobRepository` and compatible metadata schema.
- [ ] Each partition's `ExecutionContext` is fully persisted before workers execute.
- [ ] Message converter/serializer and API version have been verified across the broker.
- [ ] **Reply aggregation** or **repository polling** is explicitly chosen with appropriate timeouts configured.
- [ ] Correlation/sequence headers pass through intact if collecting replies via messaging.
- [ ] Reader, processor, and writer are restartable or have safe replay handling.
- [ ] Deduplication/idempotency and proper transactions protect side effects.
- [ ] Partitions have non-overlapping data; DB, broker, and worker pool sustain expected concurrency.
- [ ] Logging, metrics, and alerts cover `stepExecutionId`, queue lag, timeouts, and final outcomes.

## 10. Self-Diagnosing an Incident

Suppose the manager dispatches a request for partition #102. The worker finishes processing and commits, but the JMS adapter drops `correlationId` on the reply. The manager reports a timeout even though all target data is present. Why?

`StepExecutionRequest` carries the ID helping the worker locate the right execution; **completion detection on the manager** depends on the status collection mechanism. If the design uses aggregation, a reply missing its headers cannot be matched to the proper request batch. Diagnosis means checking `StepExecution` in the repository, inspecting the header mapper configuration and reply flow timeouts, and verifying restart/idempotency behavior; do not hastily send a new request just because a reply did not arrive.

**Key takeaway:** `StepExecutionRequest` is a command referencing a `StepExecution` in the shared repository. Remote partitioning succeeds through the coordination of **metadata**, **message delivery**, **properly scoped step processing**, **status collection**, and **safe restartability**. Measure the real bottleneck before increasing partition or worker counts.

## Official References

- [Spring Batch 5.2.x — `StepExecutionRequest` API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): three identifier fields in version 5.2.
- [Spring Batch 6.x — `StepExecutionRequest` API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): two-argument constructor and getters.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): remote partitioning, request/reply flow, and Spring Integration configuration.
- [Spring Batch — `MessageChannelPartitionHandler` API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/MessageChannelPartitionHandler.html): two approaches for collecting worker results.
- [Spring Batch — Scalability and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): distinguishing partitioning, remote chunking, and other scaling mechanisms.
