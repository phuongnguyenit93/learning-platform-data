# StepExecution Reply Message in Spring Batch Remote Partitioning

In the **remote partitioning** model, a Spring Batch job splits data into multiple partitions, sends execution requests to workers, and aggregates results to determine the status of the manager step. A **StepExecution reply message** is the message a worker sends back to the manager after processing a partition, with a payload representing the execution result of that partition. It belongs to the **batch orchestration** flow, not messages carrying individual business records.

This topic is part of the **Distributed Messaging** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large datasets using multi-threaded steps, parallel steps, partitioning, and distributed processing. Understanding reply messages helps design result-waiting mechanisms, measure bottlenecks across brokers/workers/repositories, avoid state synchronization bugs, and choose retry/restart strategies suited to actual resources.

## 1. Context: Where Does the Reply Message Appear?

Suppose a job imports 12 million transactions. The manager partitions the data into eight ID ranges; each range corresponds to a `StepExecution`. Workers can run on different processes or machines, each executing a regular Spring Batch step with its own partition reader, processor, and writer.

Key components:

| Component | Role |
| --- | --- |
| `PartitionStep` / manager step | Creates partitions, dispatches work, and aggregates execution status. |
| `Partitioner` and `StepExecutionSplitter` | Defines each partition's range via `ExecutionContext` and corresponding `StepExecution` records. |
| `StepExecutionRequest` | Request sent by the manager, carrying the worker step name to run and the ID of the created `StepExecution`. |
| `StepExecutionRequestHandler` | Receives requests on the worker, locates the step to execute, retrieves partition metadata, and returns the resulting `StepExecution`. |
| **StepExecution reply message** | Message carrying the `StepExecution` returned from the handler, traveling on the worker's reply flow. |
| `MessageChannelPartitionHandler` | Sends requests; waits for and collects replies or queries status from the repository. |
| Shared `JobRepository` | Persists durable metadata about `JobExecution`, `StepExecution`, and `ExecutionContext`; supports tracking and restart. |
| Broker and Spring Integration adapters | Transports messages between processes: for example JMS, AMQP/RabbitMQ, or an equivalent system-appropriate mechanism. |

**Important distinction:** Remote partitioning sends a request to **run a step for a partition** and receives a `StepExecution`. In *remote chunking*, the manager sends data chunks to workers; the reply protocol belongs to chunk processing (for example `ChunkResponse`), not remote partitioning StepExecution replies. The two models target different scaling goals.

## 2. Sequence: Request → Execution → Reply → Aggregation

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager / PartitionStep
    participant R as Shared JobRepository
    participant Q as Request broker
    participant W as Worker / RequestHandler
    participant P as Reply broker
    M->>R: Create StepExecution + ExecutionContext for partition
    M->>Q: StepExecutionRequest(stepName, stepExecutionId)
    Q-->>W: Deliver request to a worker
    W->>R: Find matching StepExecution
    W->>W: Run worker step with partition range
    W->>R: Update status, counters, context
    W->>P: Return message containing StepExecution
    P-->>M: Route reply with matching flow/correlation
    M->>M: Collect partition results
    M->>R: Update manager step/job status
```

Explanation:

1. The manager calls the partitioner to create independent slices, for example `minId` and `maxId`. Each slice maps to a `StepExecution` in the shared repository.
2. The manager sends a `StepExecutionRequest` (typically containing the worker step name and the `StepExecution` ID), without sending the full dataset or a complete copy of metadata.
3. The worker receives the request, locates the step and associated metadata via `StepExecutionRequestHandler`, and executes that exact partition.
4. When the step finishes, the worker updates status in the repository and the handler returns a `StepExecution` object. When the reply flow is enabled, this object is packaged into a message heading back to the manager.
5. The manager collects replies belonging to **the same run**, combines partition results, and finishes the manager step according to the aggregated status. Do not conclude a job succeeded merely because the broker acknowledged the request.

Reply arrival order can differ from request dispatch order: smaller partitions often finish sooner. Therefore, aggregation logic must rely on **identifiers and correlation**, without assuming FIFO ordering across independent workers.

## 3. What Does a Reply Message Contain?

In standard Spring Batch integration, `StepExecutionRequestHandler.handle(StepExecutionRequest)` returns a **`StepExecution`**. When transported via Spring Integration, that is the logical payload of the reply; its wire representation (Java serialization, JSON, or custom converter) depends on the broker and message converter configuration.

| Information Group | Examples from `StepExecution` | Meaning |
| --- | --- | --- |
| Identifiers | `id`, `stepName`, `jobExecutionId` (via job association) | Identifies which partition completed and which job execution it belongs to. |
| Batch status | `BatchStatus.COMPLETED`, `FAILED`, `STOPPED` | Lifecycle status of the partition; must be evaluated during aggregation. |
| Control outcome | `ExitStatus` and `exitDescription` | Interprets the outcome and guides job flow decisions; not mechanically identical to `BatchStatus`. |
| Processing metrics | `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount` | Measures partition quality and performance. |
| Timing | Start/end timestamps, last updated time if available | Identifies slow partitions and processing latency. |
| Context | `ExecutionContext` | Technical values such as ID ranges and checkpoints used for restarting. |

The following example is a **projection for observability/logging**, not a default JSON schema that Spring Batch mandates on the broker:

```json
{
  "headers": {
    "correlationId": "job-901:managerStep",
    "sequenceNumber": 3,
    "sequenceSize": 4
  },
  "payloadProjection": {
    "stepExecutionId": 4103,
    "stepName": "workerStep:partition2",
    "batchStatus": "COMPLETED",
    "exitCode": "COMPLETED",
    "readCount": 250000,
    "writeCount": 249800,
    "filterCount": 200,
    "skipCount": 0,
    "commitCount": 500
  }
}
```

Notes:

- `correlationId` and sequence fields are **message headers** assigned/coordinated by the integration flow to match replies; exact header names, mapping behavior, and values depend on the Spring Batch/Spring Integration version and configuration. Do not invent an arbitrary string and assume the framework will understand it.
- `stepExecutionId` reconciles accurately with the partition created by the manager; the execution record's `stepName` may include a partition suffix, differing from the worker step bean name used to route requests.
- `StepExecution` itself can hold references to extensive metadata. Avoid dumping the entire payload/`ExecutionContext` into centralized logs, as this easily bloats logs or exposes sensitive data.
- **Replies do not replace `JobRepository`.** They serve as completion signals over the orchestration channel; the shared repository remains the durable source of truth for inspection and restarts.

## 4. Correlation and Aggregation: How Does the Manager Know All Results Are In?

For a manager step, suppose four partitions are created: `p0`, `p1`, `p2`, and `p3`. A sound way to track them is keeping the expected set of IDs and comparing against received replies:

```text
Expected StepExecution IDs: {4101, 4102, 4103, 4104}
Received #1: 4103 COMPLETED  -> remaining {4101, 4102, 4104}
Received #2: 4101 COMPLETED  -> remaining {4102, 4104}
Received #3: 4104 FAILED     -> remaining {4102}
Received #4: 4102 COMPLETED  -> all 4 received; manager must account for FAILED
```

In Spring Batch, `MessageChannelPartitionHandler` along with integration flows handles collecting/aggregating replies. When multiple jobs run concurrently, maintain proper correlation per **job execution + manager step** to avoid mixing replies from other jobs. Correlation and sequence headers must be preserved across outbound/inbound adapters; if a broker converter drops headers, the manager may never assemble enough replies even after workers finish.

Collecting **the expected count** still does not equal **success**:

- Every reply must belong to the expected execution/partition run; duplicate replies must not count as new partitions.
- Both `BatchStatus` and `ExitStatus` of each `StepExecution` must be examined, then aggregated using `StepExecutionAggregator` / `PartitionStep` rules.
- Late replies arriving after the manager timed out or after a restart must be handled according to the run's lifecycle context. Never blindly mutate job state based on stale messages.

If customizing an aggregator, inspect the actual received partitions and each partition's status; never use a naive `receivedCount == gridSize` check to infer that all partitions succeeded. `gridSize` is only a hint to the splitter; the actual partition count depends on the partitioner and split logic.

## 5. Two Mechanisms for Retrieving Results: Reply Channel and Repository Polling

Spring Batch supports two ways to monitor remote partitioning:

| Criterion | Receiving **StepExecution reply messages** | **Polling JobRepository** |
| --- | --- | --- |
| How manager gets results | Workers send replies over a reply channel; manager waits/aggregates. | Manager periodically reads the status of created `StepExecution` records from the repository. |
| Completion detection latency | Usually low when broker and adapters operate smoothly. | Depends on poll interval and DB query time. |
| Infrastructure | Requires request path **and** reply path, plus proper routing/correlation. | Requires request path; workers can omit the reply channel. |
| Key risks | Lost, late, or duplicate replies, broken correlation, timeouts. | Increased DB load with many partitions and aggressive polling. |
| Best suited when | Prompt feedback is needed and broker/messaging monitoring is already solid. | Fewer message paths are desired and the repository handles the read load. |

In polling mode, `RemotePartitioningWorkerStepBuilder` can use a `NullChannel` when no output channel is declared; the manager still waits for `StepExecution` updates in the repository. In reply-driven mode, a reply path from workers back to the manager must be configured.

**Never mix both configurations and assume both participate in completion decisions.** Explicitly identify the active mode of `MessageChannelPartitionHandler`, how the builder sets it up, and how completion is awaited. APIs/configuration details can differ between Spring Batch 5.x and 6.x; follow your exact target version when implementing.

## 6. Illustrative Java Configuration

The condensed example below uses the **Spring Batch 5.x** builder style with `spring-batch-integration`. Beans for `partitioner`, `reader`, `processor`, `writer`, adapters, and the broker must be declared in a real application. The code focuses on showing exact **channel directions** and where replies are enabled—it is not a complete standalone runnable application.

### 6.1. Manager: Send Requests, Receive Replies

```java
@Bean
Step managerStep(
        JobRepository jobRepository,
        Partitioner partitioner,
        @Qualifier("managerRequestsOut") MessageChannel requestsOut,
        @Qualifier("managerRepliesIn") MessageChannel repliesIn) {

    return new RemotePartitioningManagerStepBuilder(
            "managerStep", jobRepository)
        .partitioner("workerStep", partitioner)
        .gridSize(8)
        .outputChannel(requestsOut) // Manager -> broker -> worker
        .inputChannel(repliesIn)    // Worker -> broker -> manager
        .build();
}
```

### 6.2. Worker: Process Partition, Emit Reply

```java
@Bean
Step workerStep(
        JobRepository jobRepository,
        JobExplorer jobExplorer,
        BeanFactory beanFactory,
        PlatformTransactionManager transactionManager,
        @Qualifier("workerRequestsIn") MessageChannel requestsIn,
        @Qualifier("workerRepliesOut") MessageChannel repliesOut,
        ItemReader<Order> reader,
        ItemProcessor<Order, OrderResult> processor,
        ItemWriter<OrderResult> writer) {

    return new RemotePartitioningWorkerStepBuilder(
            "workerStep", jobRepository)
        .jobExplorer(jobExplorer)
        .beanFactory(beanFactory)
        .inputChannel(requestsIn)  // Broker -> worker
        .outputChannel(repliesOut)  // Worker -> broker -> manager
        .<Order, OrderResult>chunk(500, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
}
```

In Spring Batch 5.x, the worker builder constructs the flow that receives `StepExecutionRequest`, invokes `StepExecutionRequestHandler`, and forwards the returned `StepExecution` to the output channel. Thus, the example **does not manually call** `StepExecutionRequestHandler.handle(...)` inside the writer or processor. Workers must point to the same metadata database used by the manager; each partition must read the exact range specified in `ExecutionContext`.

### 6.3. Connecting Through Middleware

```text
Manager application                         Worker application
managerRequestsOut                          workerRequestsIn
       |                                           ^
       v                                           |
 outbound adapter -> broker.requests -> inbound adapter

managerRepliesIn                            workerRepliesOut
       ^                                           |
       |                                           v
 inbound adapter <- broker.replies  <- outbound adapter
```

`MessageChannel` is an **in-process** abstraction, so two processes do not automatically share the same channel bean. Adapters and the broker are what actually connect the distributed transport. Correlation/sequence headers must be preserved, compatible converters must be chosen, and consumers must be organized so each request is delivered to one worker at a time. Replies must also be routed back to the right waiting manager, especially with multiple manager instances.

To use **repository polling**, configure polling on the manager builder/handler (such as `pollInterval(...)` and `timeout(...)` per your version's API), and workers do not need a reply-publishing channel. Do not switch to polling merely by removing `inputChannel` without verifying the handler is genuinely configured in that mode.

## 7. During Failures: How Do Replies, Metadata, and Retry/Restart Interact?

Three distinct states must be separated: **whether the worker ran**, **whether metadata updated**, and **whether the manager received the reply**.

| Scenario | Observable State | Handling |
| --- | --- | --- |
| Worker completes, reply reaches manager | Both repository and reply report `COMPLETED`. | Accept and aggregate normally; cross-check IDs to detect missing partitions. |
| Worker fails processing but still sends reply | Reply contains a `StepExecution` with a failure status. | Mark aggregate failed per job rules; investigate exception and restart unfinished parts. |
| Worker crashes before sending reply | Manager waits/times out; repository may still show `STARTED` or another state. | Inspect broker, worker logs, and repository; apply controlled recovery and restart. |
| Worker commits successfully but reply is lost | Metadata may be `COMPLETED` while manager has not received it. | Do not assume business step never ran; verify repository before manual retries. |
| Broker redelivers request | A partition may be picked up again. | Rely on `StepExecution`/repository lifecycle controls; make writes idempotent to avoid duplicate side effects. |
| Duplicate reply or reply arrives after timeout | Manager may see extra replies or no longer have an active waiter. | Do not double-count; track correlation, IDs, arrival times, and manager lifecycle. |
| Reply has broken correlation/dropped headers | Worker may have finished, yet manager cannot match the reply. | Inspect header mapper, converter, inbound adapter, and reply topology. |
| One partition is very slow | Other partitions finish while manager waits on the straggler. | Measure time distribution, detect data skew, adjust partitioning strategy and resources. |

A broker-acknowledged request **does not mean** the partition is `COMPLETED`. Conversely, a manager timeout **does not automatically cancel** transactions a worker is currently running. During investigation, repository state and target resources must be examined together.

### Safe Retry/Restart

1. **In-step retry** (for example transient network errors per item) must have limits, backoff, and clear separation between retryable errors and permanent data errors.
2. **Broker-level retry** only addresses message delivery; it is not safe by default if data writes already committed. Appropriate idempotency or business keys are required.
3. **Job restart** must rely on the same `JobInstance`/identifying parameters and metadata repository; Spring Batch uses partition statuses to avoid reprocessing completed slices when properly configured. Never launch a new job instance with altered parameters expecting restart mechanics to recognize previous partitions.
4. **Target-data exactly-once** cannot be inferred merely from receiving a reply or broker send confirmation. For external systems (HTTP, storage, separate DBs), use unique keys, upserts, transactional outbox, or compensation patterns as required by the business domain.

Configure retry limits and dead-letter queue (DLQ) policies for anomalous messages; alert when a request reaches no terminal outcome past thresholds. A DLQ is an investigation tool—it does not automatically update `BatchStatus` in the repository.

## 8. Thread Safety and Per-Partition Data

Having a dedicated `StepExecution` per partition does not automatically make application beans thread-safe.

- For workers running concurrently inside the same JVM, stateful readers/writers must be instantiated per step/partition (commonly using `@StepScope`) or explicitly designed to be thread-safe.
- Read partition slices using parameters in `stepExecutionContext` (such as `minId`/`maxId`); guarantee non-overlapping ranges when each record must be processed only once.
- Never write counters or `StepExecution` state for partition A from partition B's worker. `ExecutionContext` should hold small checkpoint state suitable for serialization and repository persistence.
- If using multiple threads inside the worker step itself, carefully review thread safety of `ItemReader`, `ItemProcessor`, and `ItemWriter`. Remote partitioning and multi-threaded steps are two separate concurrency levels; combining them increases pressure on connection pools and target data stores.

A successful reply does not prove data is duplicate-free; correctness also depends on input partitioning, transaction boundaries, idempotency, and reader/writer restartability.

## 9. Operational Metrics: Locating Bottlenecks in Workers, Brokers, or Repositories

For large workloads, record metrics tagged by `jobExecutionId`, `managerStep`, and `stepExecutionId` or a sufficiently stable correlation key. Avoid pushing high-cardinality partition IDs into every aggregated time-series metric; use tracing/structured logs for per-partition details.

| Metric | Question Answered |
| --- | --- |
| Time a request spends in the broker before a worker picks it up | Are workers under-provisioned or is the broker backlogged? |
| Execution time per partition | Is there data skew or slow queries/I/O in specific partitions? |
| Time from worker completion to manager receiving the reply | Are reply channels, converters, or consumers congested? |
| Requests sent / valid replies / completed partitions | Are messages lost, duplicated, or missing correlation? |
| `JobRepository` query/write latency and DB connection usage | Is the metadata database becoming the bottleneck when adding workers? |
| `readCount`, `writeCount`, skip/rollback per partition | Are data anomalies or errors concentrated in a specific partition? |
| Message retries, DLQ counts, late replies, and timeouts | Is the recovery path operating stably? |

Example: the manager creates 16 partitions; 15 finish in 40 seconds, while the last takes 7 minutes. Adding 16 more workers will hardly improve total job duration if the last partition is bound by a single DB query or holds several times more data than the others. Measure per-partition data distribution before increasing concurrency.

**Sizing principle:** total concurrent threads/workers must stay within the capacity of the DB, target APIs, connection pools, and broker. Increasing `gridSize` only increases the suggested number of partitions; it does not guarantee linear throughput gains.

## 10. Status Reasoning Practice

Suppose a manager creates four ID-range partitions:

| Partition | `StepExecution` ID | Range | Worker Result |
| --- | ---: | --- | --- |
| `p0` | 4101 | 1–250,000 | `COMPLETED` |
| `p1` | 4102 | 250,001–500,000 | `COMPLETED` |
| `p2` | 4103 | 500,001–750,000 | `FAILED` due to invalid data |
| `p3` | 4104 | 750,001–1,000,000 | `COMPLETED` |

Workers may return replies in the order `4104, 4101, 4103, 4102`. The manager must correlate them with the four expected `StepExecution`s; the aggregated result must reflect that partition `4103` failed. After fixing the data and restarting the right job instance, inspect metadata so only eligible/unfinished work re-runs via restart mechanics rather than manually re-dispatching all four requests.

Try answering on your own:

1. If all four `StepExecution` records in the repository show `COMPLETED` yet the manager only received three replies, what should you inspect before rerunning?
2. If the same reply ID appears twice, why can't you simply sum reply counts to conclude all four partitions finished?
3. If you remove the reply channel in favor of polling, which metrics increase on the metadata database and what determines the poll interval?
4. If a partition still shows `STARTED` after a worker crashes, what must be verified before allowing a restart?

**Hint:** Cross-check the `StepExecution` ID list, statuses and checkpoints in the repository, worker logs, broker headers/correlation, and writer idempotency rules. A failure in the reply path may be an orchestration issue rather than a business processing failure.

## 11. Common Design Pitfalls

- **Confusing StepExecution replies with business data:** causes huge messages, complex converters, and hard-to-control restarts.
- **Relying solely on broker ACKs:** provides no visibility into whether the partition committed data and updated the repository.
- **Aggregating replies by order or simple message counts:** breaks easily under distribution, retries, duplicate deliveries, or concurrent jobs.
- **Not sharing the same JobRepository:** leaves manager and workers with inconsistent views of `StepExecution`; restarts cannot be trusted.
- **Timeouts set too short:** manager fails while workers are still running; can lead to unsafe reruns.
- **Non-idempotent retries:** duplicates updates in target systems when a worker already processed data but the reply was lost.
- **Scaling workers without measuring:** shifts bottlenecks from CPU to metadata DB, business DB, APIs, or the broker.

## 12. References

- [Spring Batch – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning architecture and contrast with remote chunking.
- [StepExecutionRequestHandler API (Spring Batch 5.2)](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): handler receiving requests and returning `StepExecution`.
- [RemotePartitioningManagerStepBuilder API (Spring Batch 5.2)](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html): request/reply channels, polling, and timeouts.
- [RemotePartitioningWorkerStepBuilder API (Spring Batch 5.2)](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/integration/partition/RemotePartitioningWorkerStepBuilder.html): receiving requests, running workers, and emitting replies.
- [MessageChannelPartitionHandler API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/MessageChannelPartitionHandler.html): two ways to collect worker results via reply channels or repository polling.

> **Key takeaway:** A StepExecution reply message is **a partition's execution result** sent back to the manager. It synchronizes the orchestration flow, yet correctness at scale still depends on shared metadata, accurate correlation, transactions, idempotency, and consistently designed retry/restart mechanics.
