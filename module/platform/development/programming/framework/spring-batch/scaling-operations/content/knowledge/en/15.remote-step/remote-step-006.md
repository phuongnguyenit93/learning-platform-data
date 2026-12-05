# Remote Step vs. Remote Chunking

## 1. Context: Both Run Remotely, but Delegate at Two Different Granularities

In the **Remote Step** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the requirement is to scale Spring Batch for large data volumes using multi-threaded steps, parallel steps, partitioning, and distributed patterns matched to real resources. Two commonly confused terms are **remote step execution** and **remote chunking**. Both can use messaging to offload work from a manager process to workers, yet **the unit of work transferred differs**:

- **Remote step execution:** the manager delegates **an entire step execution** to a remote worker. The real step's reader, processor, and writer all execute on the worker.
- **Remote chunking:** the manager **keeps the reader and forms chunks**, replacing the data-writing writer with a **message writer** to send each chunk to workers; workers process and write the business data.

This difference determines where data is read, where checkpoints live, which resources bottleneck, how retry/restart works, and how observability is implemented. **`RemoteStep` is a specific API introduced in Spring Batch 6.0**, whereas remote chunking already existed in earlier Spring Batch branches. Therefore, when reading examples online, check both the **architectural pattern** and the **API version**.

After this lesson, you will be able to:

1. Distinguish remote step execution, remote chunking, and remote partitioning.
2. Identify where `ItemReader`, `ItemProcessor`, and `ItemWriter` execute and how `StepExecution` is managed in each pattern.
3. Explain the relationship between `RemoteStep`, `StepExecutionRequestHandler`, `JobRepository`, and messaging channels.
4. Read a remote chunking configuration using `ChunkMessageChannelItemWriter`, request/reply channels, and a worker chunk processor.
5. Analyze transaction boundaries, network failures, redelivery, checkpoints, retry/restart, and idempotency.
6. Choose an architecture based on actual bottlenecks, worker capacity, database, broker, and operational requirements.

> **Key takeaway upfront:** Remote step transfers **an entire step execution**; remote chunking transfers **many item chunks** of one step. Remote step **does not automatically create multiple partitions**, and remote chunking **does not automatically turn each chunk into a separate `StepExecution`**.

## 2. Same Problem, Two Execution Diagrams

Suppose a job processes 5 million invoices. Each invoice must be read from a database, have fees calculated, and have results written. There is one manager application orchestrating the job and multiple worker applications with CPU, libraries, or target-system connectivity.

### 2.1. Remote Step: Worker Runs the Entire Step

```mermaid
flowchart LR
    J["Job on manager"] --> RS["RemoteStep<br/>proxy step"]
    RS --> MQ["Request channel / broker"]
    MQ --> SW["Worker: actual step"]
    subgraph W["Inside worker"]
        R["ItemReader"] --> P["ItemProcessor"]
        P --> I["ItemWriter"]
    end
    SW --> R
    I --> DB[("Target data")]
    SW --> JR[("Shared JobRepository")]
    RS -. "poll StepExecution" .-> JR
```

The manager creates/orchestrates the `StepExecution` of a step in the job and sends a request for the worker to execute the corresponding step. The worker locates the step by name, executes read/process/write logic, and updates metadata in the shared `JobRepository`. The manager monitors progress of the remote execution to know when the job can proceed.

**One `RemoteStep` does not equal "split the step across N workers".** It offloads one execution unit to a worker. If the goal is splitting 5 million records across 16 workers concurrently, you need another work-splitting strategy such as partitioning or multiple independent steps in a flow.

### 2.2. Remote Chunking: Manager Reads, Workers Process/Write

```mermaid
flowchart LR
    subgraph M["Manager"]
        R["ItemReader"] --> C["Assemble chunk"]
        C --> MW["ChunkMessageChannelItemWriter"]
        RE["Reply / chunk results"] --> A["Aggregate step progress"]
    end
    MW --> Q["Request broker"]
    Q --> W1["Worker 1:<br/>process + write"]
    Q --> W2["Worker 2:<br/>process + write"]
    Q --> W3["Worker 3:<br/>process + write"]
    W1 --> RP["Reply broker"]
    W2 --> RP
    W3 --> RP
    RP --> RE
```

The manager continuously reads items, groups them into chunks, and sends `ChunkRequest`s through a message writer. Workers receive chunks, process and write results, and emit `ChunkResponse`s. The manager tracks responses to aggregate step status. **The reader remains on the manager**, so read speed and request publishing can become the bottleneck even with many workers.

Both diagrams are logical models. Running across multiple JVMs requires real middleware/adapters, consistent message contracts, and failure handling.

## 3. Architectural Comparison Table

| Criterion | Remote step execution | Remote chunking |
| --- | --- | --- |
| **Unit of delegation** | One execution of **an entire step** | Individual **item chunks** |
| **Manager-side components** | `RemoteStep` proxy, sends request and polls status | Reader, chunk-oriented step, and `ChunkMessageChannelItemWriter` |
| **Where does the reader run?** | Inside the worker executing the actual step | **Inside the manager** |
| **Where does the processor run?** | Inside the worker | Typically inside the worker |
| **Where does the business writer run?** | Inside the worker | Inside the worker; manager uses a message writer |
| **Primary messages** | Step execution request, identifying execution/worker step | `ChunkRequest` carrying items and `ChunkResponse` |
| **Completion tracking** | Worker updates `StepExecution` in `JobRepository`; manager monitors status | Manager collects/aggregates chunk responses and step metadata |
| **Read source checkpoint** | Tied to the actual step on the worker | Tied to the reader/step on the manager |
| **Scaling worker count** | A single remote step does not automatically create parallelism | Multiple workers can consume chunks from the same manager step |
| **Likely bottlenecks** | Single worker, worker read/write sources, repository/polling | Manager reader, serialization, broker, workers, or write destination |
| **Retry/restart** | Recover step execution and worker reader/writer state | Recover manager reader, handle lost/duplicate requests/replies and worker side effects |
| **API version** | `RemoteStep` since Spring Batch **6.0** | Remote chunking already existed in **pre-6.0** releases, e.g. 5.2 |

In both patterns, how Spring Integration, the broker, database, transaction manager, and framework version are configured affects runtime behavior. The table describes **primary responsibilities**, not an "exactly-once" guarantee or fixed throughput.

## 4. How Does `RemoteStep` Work in Detail?

### 4.1. Execution Requests by `StepExecution`

In Spring Batch 6.x, `RemoteStep` represents a step in the manager's job. It sends an execution request to a worker via the configured messaging mechanism. The worker receives the request, uses `StepLocator` to find the real step, and runs it under the execution identifier. `StepExecutionRequestHandler` is the standard integration component for handling step execution requests.

```mermaid
sequenceDiagram
    participant J as Job on manager
    participant R as RemoteStep
    participant B as Request broker
    participant H as Worker request handler
    participant S as Worker Step
    participant JR as JobRepository
    J->>R: execute(stepExecution)
    R->>B: request to run workerStep
    B->>H: deliver request
    H->>JR: look up StepExecution/context
    H->>S: execute real step
    S->>S: read / process / write
    S->>JR: update status, counts, checkpoint
    loop Manager monitors
        R->>JR: query execution status
        JR-->>R: latest status
    end
    R-->>J: complete or fail based on outcome
```

In the diagram, **results are confirmed through `StepExecution` metadata**, so the main requirement is that manager and worker access the same logical metadata store and use compatible versions. Broker acceptance of a message does not prove the worker finished executing.

### 4.2. Minimal Components

| Component | Manager | Worker |
| --- | --- | --- |
| `Job` and flow to run | Yes | Typically only needs the actual step and request-handling infrastructure |
| `RemoteStep` proxy | Yes | Not required |
| Business `Step` bean with explicit worker name | May not exist | **Yes** |
| Request adapters and channels | Outbound | Inbound |
| `StepExecutionRequestHandler` and `StepLocator` | Not a primary component | Yes |
| Compatible `JobRepository`/schema | Reads/writes metadata | Reads/writes metadata |
| Business data read, process, write | Not inside proxy | **Inside the real worker step** |

If the worker runs on another machine, Spring Integration's `DirectChannel` on the manager **does not automatically cross the network** to the worker's `DirectChannel`. JMS, AMQP, or another transport supporting request delivery with appropriate adapters is needed.

### 4.3. Core `RemoteStep` 6.x Configuration Code Example

The following illustrative example focuses only on **manager-side configuration**. Assume `outboundStepRequests` is wired to a broker and `JobRepository` is prepared:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.remote.RemoteStep;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.core.MessagingTemplate;
import org.springframework.messaging.MessageChannel;

@Bean
MessagingTemplate remoteStepMessagingTemplate(
        MessageChannel outboundStepRequests) {
    MessagingTemplate template = new MessagingTemplate();
    template.setDefaultChannel(outboundStepRequests);
    return template;
}

@Bean
Step normalizeRemoteStep(
        JobRepository jobRepository,
        MessagingTemplate remoteStepMessagingTemplate) {
    return new RemoteStep(
        "normalizeRemoteStep", // step name in manager job
        "normalizeWorkerStep", // actual step name on worker
        jobRepository,
        remoteStepMessagingTemplate
    );
}
```

On the worker, you need a step bean named `normalizeWorkerStep` and an inbound `IntegrationFlow` forwarding requests to `StepExecutionRequestHandler`. Core example for registering the handler:

```java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.batch.integration.partition.StepLocator;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.context.annotation.Bean;

@Bean
StepLocator workerStepLocator(BeanFactory beanFactory) {
    BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
    locator.setBeanFactory(beanFactory);
    return locator;
}

@Bean
StepExecutionRequestHandler remoteStepRequestHandler(
        JobRepository jobRepository,
        StepLocator workerStepLocator) {
    StepExecutionRequestHandler handler =
        new StepExecutionRequestHandler();
    handler.setJobRepository(jobRepository);
    handler.setStepLocator(workerStepLocator);
    return handler;
}
```

**Scope of the example:** Omitted are the `normalizeWorkerStep` bean, broker adapters, worker inbound flow, duplicate request controls, and timeout policies. Check constructors/methods against the **exact Spring Batch 6.x version in use**; do not copy this API into Spring Batch 5.x. When the worker reads/writes data, manage `ItemStream`, transactions, and checkpoints just like a normal step.

## 5. Remote Chunking: Why Does the Manager Still Have an `ItemWriter`?

In a standard chunk-oriented step:

```text
reader -> processor -> writer writing to database
```

When using remote chunking:

```text
Manager: reader -> assemble chunk -> message writer -> request queue
Worker : request queue -> processor -> business writer -> database
                                |
                                +-> response queue -> manager
```

`ChunkMessageChannelItemWriter<T>` still implements the writer contract on the manager, but its job is to **package and send chunk processing requests** while coordinating receipt of results. **The business writer has not disappeared**: it lives on the worker.

Objects to distinguish:

- `ChunkRequest<T>`: carries chunk items and information needed for the worker to process the request.
- `ChunkResponse`: reflects chunk processing outcomes for manager reconciliation/aggregation.
- `RemoteChunkingManagerStepBuilder`: helps build the manager step and auto-configures the message writer according to the branch's API.
- `RemoteChunkingWorkerBuilder`: helps build the worker flow that receives requests, runs processor/writer, and sends replies.

### 5.1. Manager Example Using Spring Batch 5.2 API

Assume `invoiceReader` is configured on the manager. `managerRequests` and `managerReplies` are two channels wired to the broker via adapters; the snippet below **omits broker configuration**:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step invoiceManagerStep(
        JobRepository jobRepository,
        PlatformTransactionManager tx,
        ItemReader<Invoice> invoiceReader,
        MessageChannel managerRequests,
        PollableChannel managerReplies) {
    return new RemoteChunkingManagerStepBuilder<Invoice, Invoice>(
            "invoiceManagerStep", jobRepository)
        .chunk(200)
        .reader(invoiceReader)
        .outputChannel(managerRequests)
        .inputChannel(managerReplies)
        .transactionManager(tx)
        .build();
}
```

The decisive point is **there is no `.writer(businessWriter)` on the manager**: the remote chunking builder uses the message writer. In Spring Batch 5.2, trying to replace the builder's writer with a normal writer can throw `UnsupportedOperationException` because the builder controls the writer per the remote chunking protocol.

`<Invoice, Invoice>` describes the item types read and sent by the manager; the worker can transform `Invoice` into another output type. DTOs/payloads must serialize compatibly across processes.

### 5.2. Worker Example Using Spring Batch 5.2 API

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
IntegrationFlow invoiceWorkerFlow(
        MessageChannel workerRequests,
        MessageChannel workerReplies,
        ItemProcessor<Invoice, ProcessedInvoice> processor,
        ItemWriter<ProcessedInvoice> businessWriter) {
    return new RemoteChunkingWorkerBuilder<Invoice, ProcessedInvoice>()
        .inputChannel(workerRequests)
        .outputChannel(workerReplies)
        .itemProcessor(processor)
        .itemWriter(businessWriter)
        .build();
}
```

`businessWriter` is the writer that writes to the target database or service. `workerRequests` must receive messages from the request destination; `workerReplies` must connect to an outbound adapter to return `ChunkResponse` to the manager. In production, add transactions/acks, broker consumer configuration, serialization, error handling, and deduplication.

**Version note:** Spring Batch Integration builders change across API generations. For example, `RemoteChunkingManagerBuilder` appears in newer branch docs; do not assume it exists in 5.2. For production code, always check Javadocs for the exact version.

## 6. Differences in State and `JobRepository`

### 6.1. `RemoteStep`: Metadata for One Whole Step Execution

`RemoteStep` represents a named, identified step execution in the job; the worker executes the business step and updates `StepExecution`/`ExecutionContext` in `JobRepository`. The manager tracks status to decide whether the job can advance.

For example, a worker step reads from `orders` and writes `order_result` in chunks of 100. Each worker commit can update read position via `ItemStream`/`ExecutionContext`. If the job fails, restart must consider **this step's** metadata, source resources, and target data.

A remote step **does not create a separate `StepExecution` for each item or chunk**. From the flow perspective, it is one step.

### 6.2. Remote Chunking: Manager Holds Read Progress and Aggregates Chunk Results

In remote chunking, the manager owns the chunk-oriented step and the reader. Workers receive `ChunkRequest`s, process them, and return `ChunkResponse`s. Each chunk message **does not by default create a separate worker `StepExecution`** like partitioning does.

Suppose the manager has sent chunks 27 and 28:

| State | `RemoteStep` | Remote chunking |
| --- | --- | --- |
| Read up to item 2,800 | Checkpoint belongs to the reader running in the worker step | Reader checkpoint on the manager |
| Worker successfully writes a chunk | Actual step on worker manages commits and counts | Worker handles chunk request, sends response back to manager |
| Manager checks whether done | Polls `StepExecution` status via repository | Tracks/aggregates responses for outstanding chunks |
| A response is lost | Does not rely on per-chunk replies in the `RemoteStep` model | Can lead to timeout / uncertain chunk outcome state |
| Restart | Recover step execution on worker from metadata | Coordinate manager reader checkpoint with dispatch, replies, and idempotent worker writes |

**Do not deduce that all transactions committed just from publishing a message.** In both models, metadata must be reconciled with real business results whenever duplicate writes, lost data, or non-transactional side effects are possible.

## 7. Retries, Network Failures, and Transaction Boundaries

Distributing batch jobs does not automatically create an ACID transaction spanning manager, broker, workers, and business database. Each leg has distinct execution boundaries.

### 7.1. Remote Step: Manager Loses Connection While Worker Continues Running

Scenario:

1. Manager sends an execution request for `normalizeWorkerStep`.
2. Worker receives the request and begins processing; several chunks commit.
3. Manager times out or loses connectivity to `JobRepository`/broker.
4. The worker **may still be running**, or may have finished without the manager observing it.
5. If an operator resends the request or restarts too early, prevent two agents from concurrently processing the same scope and colliding on writes.

Note that **a timeout does not mean execution was cancelled cleanly**. During recovery, inspect `StepExecution` status, worker logs, target transactions, and the broker before replaying. If the worker wrote to services outside the transaction, use idempotency keys or reconciliation/compensation.

### 7.2. Remote Chunking: Worker Commits but Response Vanishes

Scenario:

1. Manager sends `ChunkRequest #42` to the broker.
2. Worker receives, processes, and commits target data.
3. Worker crashes or loses network before the manager receives `ChunkResponse #42`.
4. The broker/application may redeliver the request, or the manager may time out waiting for replies.
5. A worker may see chunk 42 **a second time**, even though the first run already wrote the data.

If the writer only runs `INSERT` without duplicate protection, replay can create duplicate rows or unique constraint errors. Guard using **business keys**, transactions, and where needed, a processed-request table keyed by stable IDs.

### 7.3. Failure Matrix to Test

| Failure | Remote step | Remote chunking |
| --- | --- | --- |
| Manager sends request but broker misses it | Worker step not triggered; verify status before re-sending | Chunk never reaches worker; affects queues and manager checkpoint |
| Worker crashes mid-transaction | Recover step/reader/writer on worker | Transport redelivery/chunk retry combined with business writer |
| Broker redelivers request | Prevent duplicate execution of same `StepExecution` | Handle repeated chunk safely |
| Manager loses transient state | Rely on `JobRepository` and worker logs for truth | Rely on requests/replies, manager metadata, broker, and target |
| Worker wrote DB but completion signal lost | Manager may keep waiting/time out | Manager may miss `ChunkResponse` |
| Restart only unfinished data | Reader/step checkpoint on worker | Manager checkpoint and worker chunk idempotency |

**General consequence:** Middleware guaranteeing delivery under some policy does not prove **exactly-once business effects**. Duplicate-write policies, transaction confirmation, retries, dead-letter queues, and reconciliation must still be designed explicitly.

## 8. Thread Safety and Scaling Scope

### 8.1. `RemoteStep` Does Not Parallelize a Step Automatically

If `normalizeWorkerStep` is a single-threaded chunk step on the worker, moving it to another machine **does not make read/process/write inside the step multi-threaded**. To actually speed up execution, you can:

- Optimize worker hardware resources and eliminate contention with the manager.
- Use a multi-threaded step **inside the worker** if reader/writer support concurrency and restarts are verified.
- Organize multiple independent steps into parallel flows, each potentially using its own remote step.
- Use **remote partitioning** to split data into multiple `StepExecution`s with dedicated readers/writers per partition.

No option is free: more workers can overload connection pools, storage, or external APIs.

### 8.2. Remote Chunking Can Leverage Multiple Consumers on One Chunk Stream

Remote chunking typically fits when:

- The manager reads source data relatively quickly.
- `process()` and `write()` are CPU/I/O-heavy and can run independently per chunk.
- Multiple workers consume from the request queue as competing consumers.
- The system tolerates chunks completing **out of send order** or has a separate ordering step.

However, if the manager reads at most 2,000 items/s, having 20 workers capable of 10,000 items/s total **cannot make the manager produce more than 2,000 items/s**. Additionally, the broker and target database must have remaining headroom.

### 8.3. Both Differ from Remote Partitioning

In remote partitioning, the manager splits a dataset into partitions by ID range, date, tenant, etc., and assigns **each partition as a worker `StepExecution`**. Each partition worker independently reads, processes, and writes its slice with its own `ExecutionContext`/checkpoint.

| Decision Question | `RemoteStep` | Remote chunking | Remote partitioning |
| --- | --- | --- | --- |
| Move **one intact step** to a specialized machine? | **Yes** | Not the primary goal | Possible, though splitting partitions is central |
| Have **one central reader** distribute items? | Not characteristic | **Yes** | Usually not |
| Have **each worker read its own data slice**? | Not provided automatically | No | **Yes** |
| Dedicated checkpoints per data slice? | Does not split slices | No separate `StepExecution` per chunk | **Yes** |
| Scale consumers across many chunks? | Not automatic | **Yes**, if broker and workers support it | Scale concurrency via partition/worker count |

## 9. Measure Bottlenecks Before Choosing

For large data workloads, measure at least:

| Metric Group | `RemoteStep` | Remote chunking |
| --- | --- | --- |
| Data reading | Reader latency and items/s on **worker** | Reader latency and items/s on **manager** |
| Processing/writing | CPU, process/write duration, DB wait of worker step | Process/write duration of worker chunk consumers |
| Messaging | Step request publish time, redelivered request count | Chunks/s sent, message size, request/reply latency, backlog |
| Repository | `StepExecution`, checkpoints, poll and completion time | Manager step, response aggregation, reader checkpoints |
| Concurrency | Actual active remote steps/worker steps | Active worker consumers, outstanding chunks, queue age |
| Data correctness | Business keys, idempotency, retry/restart on worker step | Business keys, chunk deduplication, response/replay |

An approximate upper-bound model for remote chunking is:

\[
R_{\text{chunking}} \lesssim
\min(R_{\text{read-manager}}, R_{\text{publish}}, R_{\text{workers}}, R_{\text{destination}})
\]

All rates are in the same items/s unit. This is only an idealized ceiling model, excluding serialization, queueing, retries, and startup/shutdown.

Hypothetical example:

| Processing Stage | Maximum Sustainable Throughput |
| --- | ---: |
| Manager reading source | 3,000 items/s |
| Broker transporting requests | 2,500 items/s |
| Six workers processing total | 6,000 items/s |
| Target database writing | 2,200 items/s |

Remote chunking has a **known-component ceiling around 2,200 items/s**. Adding workers in this example does not raise the ceiling if the database remains the limit. With one remote step running on one worker, throughput depends on **the full read/process/write cycle of that worker alone**; a single remote execution does not utilize all six workers automatically.

### Differences in Completion Latency

`RemoteStep` usually sends one request for the entire step, and the manager waits for the worker execution to finish. `Remote chunking` continuously dispatches many chunks, incurring per-chunk creation/sending/response-handling overhead. Too-small chunks inflate messaging overhead; too-large chunks create oversized messages and increase replay cost on failure.

Test multiple `chunkSize` values, consumer counts, and broker configurations on representative data. Do not compare CPU alone; observe end-to-end job duration, p95 latency, connection wait, queue depth, retry counts, and data correctness.

## 10. Concrete Pattern-Selection Scenarios

### Scenario A: Offloading a Step to a System with Special Resources

A job has three steps:

```text
downloadManifest -> normalizeWithSpecialLibrary -> publish
```

`normalizeWithSpecialLibrary` requires a library and configuration installed only on the worker, and must read/write data inside the worker's internal network. There is no need to split it into multiple slices. With Spring Batch 6.x, `RemoteStep` is a reasonable fit to **delegate the whole step**.

The reason is that execution placement and step manageability matter more than shipping chunks. The manager job still tracks the step via metadata.

### Scenario B: One Fast Reader, Very Heavy Per-Chunk Computation

The manager scans 5 million records from a centralized source and assembles chunks. Six independent workers have strong CPUs; each chunk takes 1–2 seconds of computation and writes a batch. **Remote chunking** can fit because the centralized reader is not the bottleneck and the workload distributes cleanly by chunk.

Plan for message durability, correlation, max outstanding chunks, retry/replay, and idempotent writes.

### Scenario C: Huge Table Partitioned Cleanly by ID Range

There are 100 million records in a sharded database; each worker can read an independent key range and needs per-range restarts. **Remote partitioning** usually fits better: each worker receives an `ExecutionContext` with an ID range, reads and writes independently, and checkpoints per partition. Remote chunking with a manager reader easily bottlenecks at a single central point.

These three scenarios show that architecture should be chosen by **resource placement and data decomposition**, not just by the word "remote".

## 11. Things to Verify Before Deployment

### 11.1. Versions and Dependencies

`RemoteStep` was introduced in **Spring Batch 6.0** and resides in the `spring-batch-integration` module under the class name:

```java
org.springframework.batch.integration.remote.RemoteStep
```

Remote chunking already existed in **Spring Batch 5.x**, though builder/constructor APIs may change across upgrades. Ensure `spring-batch-core`, `spring-batch-integration`, Spring Integration, and Spring Boot/BOM versions are compatible. **Never mix a 6.x artifact into a 5.x stack** just to import `RemoteStep`.

Dependency check examples:

```bash
# Maven
mvn dependency:tree -Dincludes=org.springframework.batch

# Gradle
./gradlew dependencyInsight --dependency spring-batch-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-batch-integration --configuration runtimeClasspath
```

On Windows, you can use `gradlew.bat`. Verifying **runtime** versions is as important as compile time: classes/methods present at compile time do not guarantee the runtime artifact ships the exact same dependency set.

### 11.2. Design Checklist

1. **Data source:** does the manager or worker need reader access? Is there a snapshot/watermark for stable restarts?
2. **Work unit:** entire step, chunk, or partition? Each has distinct metadata and retry semantics.
3. **Broker:** request destination, queue durability, payload serializer, worker concurrency, ack/requeue/DLQ, and tracing.
4. **Repository:** do all nodes access compatible metadata and the right schema version?
5. **Transaction:** how worker commits relate to acks/replies; what happens between commit and disconnect?
6. **Idempotency:** does target data have unique business keys, upserts, or deduplication?
7. **Restart:** which operations rerun, where do checkpoints live, and what states are ambiguous on timeout?
8. **Resources:** CPU, database pools, I/O limits, broker throughput, and truly active worker count.

### 11.3. Mistakes to Avoid

| Misconception | Correction |
| --- | --- |
| "`RemoteStep` is just remote chunking by another name." | One transfers **an entire step execution**; the other transfers **item chunks**. |
| "Adding `RemoteStep` automatically uses ten workers." | One remote step does not partition data or create parallelism automatically. |
| "Remote chunking eliminates `ItemWriter`." | The manager has a **message writer**; workers still use a **business writer**. |
| "The remote chunking manager also runs the processor like a normal step." | In the standard model, the manager keeps the reader and sends chunks; business processor/writer live on workers. |
| "Message sent successfully means DB committed." | It only confirms transport publish/receipt, not business side effects. |
| "One chunk equals one worker `StepExecution`." | Remote chunking sends `ChunkRequest`; partitioning assigns worker `StepExecution`s per partition. |
| "Timeout means the worker stopped." | The worker may still be running or already committed; verify actual state. |
| "With `JobRepository`, idempotency isn't needed." | Metadata does not replace transactions, unique keys, and target-data verification. |
| "`RemoteStep` 6.x code runs on Spring Batch 5.2." | Check API/version; `RemoteStep` starts in 6.0. |

## 12. Practice Lab and Self-Check Questions

**Problem:** A job ingests 8 million transactions from a source database. Reading can happen on either the manager or workers. Processing applies CPU-intensive anti-fraud rules, then writes results to a table with a unique constraint on transaction ID. The system has six workers and one broker.

Tasks:

1. Design two options on paper: (a) `RemoteStep` moving reader, processor, and writer to a worker; (b) remote chunking keeping the reader on the manager and moving processor/writer to six consumers.
2. Identify for each option: **who holds checkpoints**, where the source of truth for results resides, and which messages replay on failure.
3. Measure baseline items/s for reader, processor, writer, broker, and connection pools. Evaluate which pattern hits the throughput goal more easily.
4. For remote chunking, intentionally let a worker commit but suppress its reply; design unique keys/upserts and verify replayed chunks do not duplicate results.
5. For remote step, intentionally disconnect the manager while the worker runs; describe how to inspect `StepExecution`/worker before restarting so the same work is not triggered twice.
6. Change the source data into four independent shards. Explain why remote partitioning may suit better than both initial options.
7. Design separate dashboards for manager, broker, workers, and target data; define alerts for missing replies or an unusually slow worker.

**Self-check questions:**

1. In `RemoteStep`, in which process do the business `ItemReader` and `ItemWriter` run?
2. In remote chunking, why does the manager still need an `ItemReader` and a special `ItemWriter`?
3. Why is `RemoteStep` not equivalent to remote partitioning?
4. When a worker commits to the DB but the manager misses the response, how do the risks differ between the two patterns?
5. In which Spring Batch version was `RemoteStep` introduced? What happens if you try to use that class with 5.x?
6. If the manager reader reaches only 1,000 items/s, does increasing chunking workers to 20 break past that read limit?
7. If you want separate checkpoints per ID range and multiple workers reading the source directly, which pattern fits?
8. Why must you check `BatchStatus`, `ExitStatus`, metadata, and business keys at the destination before announcing results?

## 13. Versioned References

- [Spring Batch 6.0 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch 6.0 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/6.0/spring-batch-integration/externalizing-execution.html).
- [Spring Batch — RemoteStep Java API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch — Remote Chunking](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).

**Remember:** Remote step uses `RemoteStep` from Spring Batch 6.0 to **delegate an entire step execution** to a worker; remote chunking lets **the manager read and send chunks** via `ChunkMessageChannelItemWriter`, while workers process/write and reply. Both require clearly designed transport, transactions, checkpoints, retry/restart, and idempotency. If data must be split into multiple ranges for workers to read and manage independently, consider remote partitioning. Choose the architecture based on measured bottlenecks and resources rather than just the number of available machines.
