# Role of the spring-batch-integration Module

**Chapter:** Spring Batch Integration  
**Learning module:** SPRING_BATCH_SCALING_OPERATIONS

In a Spring Batch system, sequential processing in a single JVM is usually sufficient when the data volume is moderate and the completion window is generous. When millions of records need to be processed within a short batch window, or when work needs to be distributed across multiple processes, the problem is no longer just setting the number of threads. The system must have a way to **assign work, exchange messages, track state, receive results, and recover when a worker fails**.

The **spring-batch-integration** module bridges **Spring Batch**'s batch model with **Spring Integration**'s message-driven orchestration capabilities. The module's primary role in scaling systems is supporting **remote chunking**, **remote partitioning**, and **message-driven job launching**. It allows components to exchange work over message channels using a protocol understood by Spring Batch, while still using familiar Batch concepts such as Job, Step, ItemReader, ItemProcessor, ItemWriter, ExecutionContext, and JobRepository.

This lesson explains what problems the module solves, where it fits in the architecture, the differences between the two distributed models, operational costs, and selection criteria. The focus is on **scaling Spring Batch for high-volume workloads** while maintaining control over thread safety, retry/restart, correctness, and real-world resources.

## 1. Where does spring-batch-integration fit?

In the Spring ecosystem, three components have distinct responsibilities:

| Component | Primary responsibility | Example capabilities |
| --- | --- | --- |
| **Spring Batch** | Defining and executing batch jobs; managing jobs/steps, chunk transactions, metadata, restart | Job, Step, Reader, Processor, Writer, JobRepository |
| **Spring Integration** | Organizing message exchange flows and connecting to external systems using Enterprise Integration Patterns | MessageChannel, IntegrationFlow, gateway, adapter, router, transformer |
| **spring-batch-integration** | Providing the bridge between Batch execution and Spring Integration message flows | JobLaunchingMessageHandler, remote chunking, remote partitioning |

**spring-batch-integration is not a message broker.** The module provides integration components, whereas message durability, queue storage, delivery to workers, transport-level retries, and channel security depend on your Spring Integration configuration and the actual transport such as JMS, AMQP, or another suitable messaging mechanism.

**spring-batch-integration also does not replace JobRepository.** JobRepository manages batch execution metadata; the broker manages message transport. These two state stores serve different purposes and must be designed to coordinate when failures occur.

### Why is a bridge module needed?

Suppose a job must bill 18 million accounts before 6:00 AM. A sequentially running step achieves 1,000 accounts/second, which takes about **5 hours** for 18 million items alone. If the processing window is 2 hours, the system needs an average throughput of at least **2,500 items/second**, ideally with headroom.

Increasing concurrency within a single JVM can help if resources are still available; however, if CPU, RAM, or process limits are exhausted, you may have to distribute work across multiple workers on different machines. At that point, several questions must be answered:

- How does the manager describe and send units of work to workers?
- How do workers know where to read data, which range to process, and how to report results?
- When a worker fails or a message is redelivered, what must be re-executed?
- Where are JobRepository and chunk/partition states updated?
- Does adding more workers actually increase throughput, or does it overload the database, broker, or target API?

spring-batch-integration provides the building blocks for these orchestration questions. However, it **does not automatically resolve** infrastructure bottlenecks or guarantee non-duplicate outcomes when business operations are not idempotent.

## 2. When is this module needed, and when is it not?

Several Spring Batch scaling techniques can be implemented within the same application without inter-process communication.

| Need | Common implementation approach | Is spring-batch-integration needed? |
| --- | --- | --- |
| Multiple chunks of a step run on local threads | Multi-threaded step with TaskExecutor | Not required |
| Multiple independent steps/flows run concurrently in a job | Parallel steps/split flows | Not required |
| One step splits data ranges for processing in the same JVM | Local partitioning | Not required |
| Manager sends chunks to workers running in other processes | Remote chunking | Directly useful; the module provides Batch/Integration infrastructure |
| Manager distributes partitions to workers across different processes/machines | Remote partitioning | Directly useful; the module provides builders and messaging components |
| Another service sends a command to start a batch job | Message-driven job launching | The module provides JobLaunchingMessageHandler |

Key takeaway: **distinguish “concurrency” from “distributed processing.”** Multiple threads in one process share a single memory space; multiple distributed workers require messages, a result-collection protocol, independent deployment, and handling for network failures.

Just because distributed execution is possible does not mean you should always use it. If optimizing queries, batch writes, or local partitioning already meets the batch window, adding a broker and workers can increase operational cost without much benefit.

## 3. First role: launching batch jobs via messages

In many systems, batch jobs do not only run on a fixed schedule. An event such as “daily figures finalized”, “partner file received”, or “orders eligible for reconciliation” can act as the trigger to start a job.

Spring Batch can be launched from application code through **JobLauncher**. The spring-batch-integration module adds **JobLaunchingMessageHandler** and **JobLaunchRequest** to connect job launching to a message flow.

~~~mermaid
flowchart LR
    A["Event from scheduler / API / other system"] --> B["Message channel"]
    B --> C["JobLaunchingMessageHandler"]
    C --> D["JobLauncher"]
    D --> E["Job / Steps"]
    E --> F[("JobRepository")]
~~~

**Conceptual flow:**

1. The system receives a valid event and converts it into a launch request containing the target job and appropriate JobParameters.
2. The message arrives at the channel connected to JobLaunchingMessageHandler.
3. The handler invokes JobLauncher to create/start a JobExecution according to Spring Batch rules.
4. The job's steps execute and record execution metadata in JobRepository.
5. The caller can receive information about the execution attempt, then track actual status via JobRepository or a custom status-notification mechanism.

### Minimal Java code example

The following example illustrates creating the handler and flow in an application that already has Spring Batch, Spring Integration, and Job/JobLauncher beans configured:

~~~java
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.integration.launch.JobLaunchingMessageHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;

@Configuration
public class BatchLaunchIntegrationConfig {

    @Bean
    public JobLaunchingMessageHandler jobLaunchingMessageHandler(
            JobLauncher jobLauncher) {
        return new JobLaunchingMessageHandler(jobLauncher);
    }

    @Bean
    public IntegrationFlow batchLaunchFlow(
            JobLaunchingMessageHandler handler) {
        return IntegrationFlow
                .from("batchLaunchRequests")
                .handle(handler)
                .get();
    }
}
~~~

The **batchLaunchRequests** channel here is the entry point of the flow. How requests are received from HTTP, a queue, or a scheduler is a separate configuration; this example does not yet implement security, event validation, or error routing.

To construct the command, the system can use a **JobLaunchRequest** object carrying the Job and JobParameters. Do not use a random timestamp as an identifying parameter on every redelivery of a message: if the same event is delivered twice with different identifying JobParameters, Spring Batch may treat them as two distinct JobInstances and execute duplicate business work.

**Note on asynchronicity:** JobLaunchingMessageHandler uses JobLauncher; whether the handler returns before or after the job finishes depends on how JobLauncher is configured. Receiving a “launched” response does not mean the job has completed successfully. The orchestrating system must observe JobExecution status appropriately.

## 4. Second role: remote chunking

**Remote chunking** splits a chunk-oriented step into two parts: the manager handles **reading data, creating chunks, and sending requests**, while workers handle **processing and writing chunks** and sending results back.

~~~mermaid
flowchart TB
    SRC[("Data source")] --> READER["Manager: ItemReader"]
    READER --> CHUNK["Package ChunkRequest"]
    CHUNK --> REQ[("Request channel / broker")]
    REQ --> W1["Worker A: Processor → Writer"]
    REQ --> W2["Worker B: Processor → Writer"]
    REQ --> W3["Worker C: Processor → Writer"]
    W1 --> REP[("Reply channel / broker")]
    W2 --> REP
    W3 --> REP
    REP --> MGR["Manager receives ChunkResponse"]
    MGR --> META[("Track step state")]
~~~

### How it executes

1. The **Manager** uses ItemReader to read items and group them according to the configured chunk size.
2. Chunks are converted into messages following the remote chunking protocol and sent to a **request channel**.
3. One of the **workers** receives the chunk, runs ItemProcessor/ItemWriter, and handles the write transaction appropriately.
4. The worker sends a **response** so the manager knows the processing result.
5. The manager tracks sent chunks, pending replies, and step state to determine when the step completes or fails.

Commonly seen configuration components are **RemoteChunkingManagerStepBuilder** and **RemoteChunkingWorkerBuilder**. Exact factory method names, transaction manager requirements, and wiring depend on the Spring Batch version; use the API corresponding to your project's version.

### Why can remote chunking speed things up?

Remote chunking is useful when reading from the source is relatively fast and can be centralized, while **processing/writing** is time-consuming or needs to be distributed across multiple machines.

For example: the manager reads 50,000 records/second from a staging table, but each item requires CPU-intensive computation. If independent chunks can be distributed to multiple workers, total processing throughput can increase as long as the broker and target system can keep up.

Conversely, **the manager is still the place that reads and creates chunks**. If ItemReader can only fetch 800 items/second, then even 20 workers cannot push end-to-end throughput far beyond that data-supply limit.

### What is actually sent over messages?

In remote chunking, messages carry the **chunk's item data** or their protocol representation. Therefore:

- Items must be serialized/deserialized compatibly between manager and workers.
- Large payloads put pressure on the broker, network, memory, and message storage costs.
- Sensitive data must be handled according to security and message access policies.
- Requests and replies must be routed and correlated properly with the chunk/step; do not arbitrarily strip metadata required by the protocol.
- When a worker or broker fails, messages may be reprocessed; the writer must tolerate replay according to the system design.

**Do not assume “remote” automatically means exactly-once.** Committing a transaction in the target database and acknowledging a message in the broker usually do not belong to a single atomic transaction. If a worker commits a write but loses the reply, the system needs clear rules for recovery and preventing duplicate business effects.

## 5. Third role: remote partitioning

**Remote partitioning** divides a logical step into **partitions**, each executed as its own StepExecution. The manager determines the data ranges; workers are assigned a data range and execute the full **read → process → write** cycle themselves.

~~~mermaid
flowchart TB
    M["Manager: Partitioner"] --> P1["Partition A: ID 1–250000"]
    M --> P2["Partition B: ID 250001–500000"]
    M --> P3["Partition C: ID 500001–750000"]
    M --> P4["Partition D: ID 750001–1000000"]
    P1 --> Q[("Partition request channel")]
    P2 --> Q
    P3 --> Q
    P4 --> Q
    Q --> W1["Worker 1: Reader → Processor → Writer"]
    Q --> W2["Worker 2: Reader → Processor → Writer"]
    Q --> W3["Worker 3: Reader → Processor → Writer"]
    W1 --> JR[("Shared JobRepository")]
    W2 --> JR
    W3 --> JR
    JR --> M
~~~

In the diagram, multiple partitions may be processed by workers sequentially or concurrently depending on the number of workers and configured concurrency. The diagram does not imply that a partition is permanently pinned to a single machine.

### How does it differ from remote chunking?

The manager in remote partitioning **sends work descriptions**, such as an ID range, transaction date, or file to process. Workers use information in the partition's **ExecutionContext** to create their own reader, read their assigned data slice directly, process it, and write the results. Typically, remote partitioning workers need access to the Spring Batch system's **shared JobRepository** and the required source/target resources.

Because individual items do not have to be sent through the manager, remote partitioning is usually a better fit when input data can be split independently and workers can access the data source. Messaging overhead can be significantly lower than transferring entire chunks.

Configuration support components are named **RemotePartitioningManagerStepBuilder** and **RemotePartitioningWorkerStepBuilder**. They connect Spring Batch's partitioning mechanism to message channels and worker result collection. How the manager receives results may depend on the messaging mechanism or metadata repository depending on the API and version used.

### Designing safe partitions

Example of partitioning by ID range on a transactions table:

| Partition | minId | maxId | Read condition |
| --- | ---: | ---: | --- |
| p0 | 1 | 250.000 | ID from 1 to 250,000 |
| p1 | 250.001 | 500.000 | ID from 250,001 to 500,000 |
| p2 | 500.001 | 750.000 | ID from 500,001 to 750,000 |
| p3 | 750.001 | 1.000.000 | ID from 750,001 to 1,000,000 |

The manager sets the bounds in ExecutionContext, and each worker reads only its own range. If the ranges are non-overlapping and fully cover the fixed input, the system avoids two workers reading the same record due to overlapping partition bounds.

Example class for creating partitions by ID range (for illustrating the algorithm only; excludes data querying or remote messaging configuration):

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public class IdRangePartitioner implements Partitioner {

    private final long maxId;

    public IdRangePartitioner(long maxId) {
        this.maxId = maxId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        if (maxId <= 0) {
            return partitions;
        }

        int count = Math.max(1, gridSize);
        long blockSize = maxId / count + (maxId % count == 0 ? 0 : 1);

        for (int i = 0; i < count; i++) {
            long minId = 1L + i * blockSize;
            if (minId > maxId) {
                break;
            }
            long maxPartitionId = Math.min(maxId, minId + blockSize - 1);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", minId);
            context.putLong("maxId", maxPartitionId);
            partitions.put("partition-" + i, context);
        }
        return partitions;
    }
}
~~~

The worker's reader needs to be scoped by **stepExecutionContext**, such as minId/maxId, and must bound both ends of the read condition. This partitioning example assumes positive IDs from 1 to maxId and that the target dataset is already fixed; in reality with large ID gaps, mutating data, or uneven processing cost, a different partitioning strategy is required.

**Very important point for restart:** do not recompute partition boundaries from continuously changing data if doing so causes a restarted JobInstance to partition differently from its initial run. Partition names, input snapshots, or filter watermarks must remain stable according to the job's restart policy.

## 6. Comparing remote chunking and remote partitioning

| Criterion | Remote chunking | Remote partitioning |
| --- | --- | --- |
| What does the manager do? | Reads items, creates/sends chunks, receives replies | Splits data into partitions, assigns work, and aggregates state |
| What does the worker do? | Processes and writes the items sent to it | Reads, processes, and writes its assigned data slice independently |
| Payload sent over messages | Typically contains items/chunks | Typically contains partition descriptions and orchestration metadata |
| Does the worker need to read the data source? | Not required, since items are sent from the manager | Usually yes, since the worker runs its own ItemReader |
| Typical bottlenecks | Reader/manager, message throughput, and payload size | Data source/target, partition skew, JobRepository, worker limits |
| Primary state model | Manager tracks chunks and replies; workers process from messages | Each partition has its own StepExecution/ExecutionContext |
| Work-splitting suitability | Fits when the read source is hard to split, but chunks can be distributed | Fits when input can be split into independent, stable regions |
| Recovery | Must handle chunk redelivery and output idempotency | Must check StepExecution state and partition re-runnability |
| Messaging cost | Can be high because many chunks and items are sent | Usually lower when each partition processes many items |

### Selection examples

**Scenario A – analyzing data from a centralized read source:** A streaming data source only supports sequential reading, while per-item computation is independent and CPU-heavy. Remote chunking can offload processing to workers without having to split the read source.

**Scenario B – importing data from separate files:** There are 400 independent CSV files in a storage repository accessible by all workers. Each partition receives a list of files or a specific file, reads it directly, and writes the data. Remote partitioning is usually clearer and avoids sending entire file contents over messages.

**Scenario C – updating a DB table experiencing lock contention:** If the database is already saturated with writes, either model can make things worse. You need to optimize SQL, locking strategy, batch writes, indexes, commit frequency, or lower concurrency before scaling out more workers.

## 7. Configuration blocks that must work together

A system using spring-batch-integration typically includes the following blocks:

~~~mermaid
flowchart TB
    subgraph CTRL["Orchestration / Manager"]
       JOB["Job / Manager Step"]
       CHANNELS["Request & Reply Channels"]
    end
    subgraph TRANS["Spring Integration + Transport"]
       ADAPTER["Gateway / Adapter / Serialization"]
       BROKER[("Message broker")]
    end
    subgraph WORK["Worker instances"]
       WA["Worker A"]
       WB["Worker B"]
    end
    subgraph PERSIST["State and data"]
       JR[("JobRepository")]
       DB[("Data source / Data sink")]
    end

    JOB <--> CHANNELS
    CHANNELS <--> ADAPTER
    ADAPTER <--> BROKER
    BROKER <--> WA
    BROKER <--> WB
    JOB <--> JR
    WA <--> JR
    WB <--> JR
    WA <--> DB
    WB <--> DB
~~~

This diagram shows a general architecture leaning toward remote partitioning. In remote chunking, the manager also reads directly from the data source, and workers do not necessarily interact with JobRepository in the same way as in remote partitioning. Exact bean wiring and topology depend on library versions and transport design.

### 7.1. Dependencies

If using Gradle Kotlin DSL and the project has consistent Spring dependency version management, dependencies can be declared as follows:

~~~kotlin
dependencies {
    implementation("org.springframework.batch:spring-batch-integration")
    implementation("org.springframework.integration:spring-integration-core")

    // Only add the adapter actually used, for example:
    // implementation("org.springframework.integration:spring-integration-amqp")
}
~~~

Transport libraries, broker clients, and serialization configuration must be added according to the deployment environment. Do not arbitrarily pin separate versions for Batch and Integration if you are using Spring Boot/BOM dependency management; verify their compatibility in the project.

### 7.2. Message channels and adapters

**MessageChannel** is the abstraction for sending and receiving messages within the application. An in-memory channel does not automatically guarantee durability across restarts. **Spring Integration adapters** connect message flows to a broker or external system.

In production environments, clearly define:

- **Request channel**: where the manager sends requests to workers.
- **Reply channel**: where processing results are sent back for the manager to track.
- **Delivery semantics**: when a message is acknowledged as received/processed; whether redelivery can occur.
- **Correlation**: which JobExecution, StepExecution, chunk, or partition a message belongs to.
- **Serialization**: whether the manager and workers can read the same payload/context when deployed on different versions.
- **Backpressure**: when workers are slow, whether the manager limits in-flight requests and queue depth.
- **Security**: broker authentication, channel authorization, transport encryption, and avoiding unnecessary secrets in payloads.

Do not arbitrarily modify headers or correlation identifiers required by remote chunking or partitioning components; if an adapter defines a custom envelope, preserve the protocol metadata.

### 7.3. JobRepository and ExecutionContext

**JobRepository** stores JobInstance, JobExecution, and StepExecution information. **ExecutionContext** stores state needed for a step/partition to recover under Spring Batch's restart mechanism.

In remote partitioning, the manager and workers are usually configured to connect to the same Batch metadata store, though the exact topology must be determined for your version and deployment model. Sharing a metadata store **does not mean** workers share a Java object or JVM memory.

ExecutionContext should hold **short, stable, serializable** work descriptions, such as ID bounds or file names. Do not stuff millions of items, open DB connections, or non-serializable objects into the context.

## 8. Thread safety: what changes with multiple workers?

Separating workers into multiple processes avoids certain race conditions caused by multiple threads mutating **a single** Reader/Writer instance in one JVM. However, risks remain when multiple workers access **external resources** concurrently.

For example, two partitions updating the same summary account can still suffer lost updates or lock contention even though each worker has completely separate memory. Partition boundaries must be based on business keys, not merely on splitting item counts evenly.

Key principles:

1. **Input independence:** each partition processes its exact scope, with no missed or duplicated items caused by overlapping bounds.
2. **Output safety:** unique keys, upserts, transactions, versioning, or duplicate-write prevention mechanisms according to business requirements.
3. **No global ordering assumptions:** different chunks/partitions may complete in different orders.
4. **Limit shared resources:** worker count, DB connection pools, API quotas, disk/network bandwidth, and the load capacity of the metadata database.
5. **Proper StepScope configuration:** create state bound to the corresponding StepExecution/partition; avoid holding mutable state in uncontrolled shared singletons.

Remote chunking in particular requires inspecting every side effect produced by the Processor or Writer. A request replayed after a broker failure can invoke an API or write to the DB again if not controlled.

## 9. Retry, restart, and error handling

A distributed batch system has at least **two categories of failures**: business or data errors inside a step, and communication/deployment errors between the manager, broker, and workers. A single retry policy cannot solve both.

| Failure scenario | Risk | What to design/test |
| --- | --- | --- |
| Worker dies before writing results | Partition/chunk incomplete | Timeout detection, redelivery, state recovery |
| Worker commits DB then loses reply | Manager does not know the outcome and may re-dispatch | Idempotent writes, business keys, result reconciliation |
| Manager restarts with in-flight requests | Lost tracking or duplicate requests sent | Durable metadata store, broker state, restart rules |
| Broker temporarily disconnects | Delayed or lost requests/replies if channels are not durable | Bounded transport retries, queue durability, monitoring |
| One partition has bad data | StepExecution fails or skips many items | Error-specific skip/retry policies, bad-record reporting |
| Two workers write to the same summary record | Lock contention or corrupted totals | Key-based partitioning, transaction and locking control |
| Worker processes too slowly | Queue backlog, missing the batch window | In-flight limits, rebalancing, reducing batch size when appropriate |
| Payload version mismatch between worker/manager | Message deserialization failure | Data versioning, compatible rollout procedures |

### Three retry layers to distinguish

- **In-step retry** for item processing or transient write errors, such as recoverable deadlocks. Bound retry counts and apply appropriate backoff.
- **Transport redelivery** for message receipt/acknowledgement failures. A redelivered message does not mean business logic has not already run.
- **Spring Batch restart** for failed JobExecution/StepExecution runs. Restarting from metadata, checkpoints, and JobParameters may re-execute part of the work.

These three layers can interact. If each layer retries three times without coordination, a single failure can trigger many unexpected downstream calls. You must define who owns retries for each error type, cap total impact, and track replays.

**Checkpoints only cover work within transactions and state controlled by Spring Batch.** If a worker calls an external service and then the database rolls back, that external call may already have succeeded. For side effects outside a shared transaction, use idempotency keys, transactional outbox/inbox, or an appropriate reconciliation mechanism.

### What role does a Dead-letter queue (DLQ) play?

A message that cannot be processed after a finite number of attempts can be routed to a DLQ according to broker/adapter policy. This helps operations teams investigate data and transport errors. However, a DLQ **does not automatically mark a StepExecution as COMPLETED**, nor does it fix business data. You need a procedure to decide whether to replay, fix data, restart the job, or fail/cancel the job.

## 10. Performance measurement and end-to-end observability

When distributing work via messages, job duration is no longer just Reader/Processor/Writer time. You must measure **end-to-end**, from when the manager creates a request until the worker commits and the manager records completion.

| Metric | Question it helps answer |
| --- | --- |
| Job/step elapsed time, read/write/skip/rollback counts | Does the job meet the batch window and process all data? |
| End-to-end throughput (items/sec) | Does adding workers actually improve real performance? |
| Request queue depth and message age | Is the broker accumulating a backlog? |
| Active/idle workers, items/sec per worker | Is load distributed evenly across workers? |
| In-flight requests, reply wait time | Is the manager dispatching faster than workers can finish? |
| Per-partition duration and item/partition distribution | Is any partition skewed or causing a “long tail”? |
| Retries, redeliveries, timeouts, DLQ count | Are errors hidden behind seemingly high throughput? |
| CPU, heap, GC, DB connections, lock waits, IOPS | Which resource has hit its ceiling? |
| Reconciliation discrepancies and duplicate business keys | Is speed coming at the cost of correctness? |

Do not look solely at the total number of messages moved by the broker. **Message throughput is different from item throughput and different from successfully committed items.** A single message may represent a large chunk, a partition, or a retry command; meanwhile, the target system may have rolled back part of the work.

### Experimental evaluation example

Suppose a step needs to process 6 million items. The team tests remote partitioning with different worker counts:

| Worker count | Completion time | Approximate throughput | Interpretation |
| ---: | ---: | ---: | --- |
| 1 | 150 minutes | 667 items/sec | Hypothetical baseline |
| 2 | 82 minutes | 1,220 items/sec | Clear improvement |
| 4 | 48 minutes | 2,083 items/sec | Beneficial, though sub-linear |
| 8 | 45 minutes | 2,222 items/sec | Sharply diminishing returns; check DB/queue |

These numbers are **illustrative examples, not Spring Batch benchmarks**. If at eight workers the DB connection pool is nearly exhausted and rollbacks increase, choosing four workers may yield more stable operations and lower cost. The optimization goal is **stable throughput with accurate results**, not the highest possible worker count.

## 11. Workflow for choosing the right architecture

~~~mermaid
flowchart TD
    A["Define batch window and measure baseline"] --> B{"Where is the bottleneck?"}
    B -->|"SQL, writes, or target API"| C["Optimize source/target and re-measure"]
    B -->|"Multiple independent steps"| D["Parallel steps"]
    B -->|"Single heavy step"| E{"Can the source be split into stable regions?"}
    E -->|Yes| F{"Are one JVM's resources enough?"}
    F -->|Yes| G["Local partitioning"]
    F -->|No| H["Remote partitioning"]
    E -->|"Not easily splittable"| I{"Does manager read fast enough and can items travel via messages?"}
    I -->|Yes| J["Evaluate remote chunking"]
    I -->|No| K["Optimize/change reading or processing strategy"]
    A --> L{"Only need event-driven launching?"}
    L -->|Yes| M["Message-driven job launching"]
~~~

### Before choosing remote chunking

Verify that the centralized reader has enough throughput, payloads fit within broker message size limits, the process/write time ratio is large enough to justify messaging overhead, and the writer has a strategy to handle replays.

### Before choosing remote partitioning

Verify independent data boundaries, that every worker can access the read source, that the JobRepository metadata store can be used reliably, that partitions do not overlap, and that the restart strategy preserves the same logical dataset.

### Before going to production

Test normal job execution, stopping the manager, killing a worker mid-chunk, temporary broker disconnects, DB write failures after an external non-transactional side effect, message replays, and job restarts. After each scenario, reconcile data and verify no partitions or chunks remain stuck.

## 12. Common misconceptions

| Misconception | Reality |
| --- | --- |
| “Adding spring-batch-integration automatically makes a job run across multiple machines.” | You must configure manager/workers, transport, channels, deployment environment, and error policies. |
| “Spring Integration is a broker.” | It provides messaging abstractions, flows, and adapters; a durable broker is a separate component if required by the architecture. |
| “Remote chunking and remote partitioning only differ in name.” | Remote chunking sends items/chunks; remote partitioning sends range descriptions and workers read the data themselves. |
| “More workers always means faster.” | Manager, DB, broker, network, locks, and target APIs can all become bottlenecks. |
| “Having JobRepository guarantees side effects are exactly-once.” | Transactions and checkpoints do not guarantee atomicity across every broker or external service. |
| “Each partition is a thread sharing the same Reader.” | In remote partitioning, each partition has its own StepExecution and may run in another JVM with separate Reader state. |
| “Broker receiving the message means the job is done.” | You must monitor worker outcomes and actual JobExecution/StepExecution statuses. |
| “Retrying many times is safe.” | You must account for duplicate effects, retry limits, DLQs, backoff, and idempotency. |

## 13. Conclusion and self-check questions

The role of **spring-batch-integration** in the **Spring Batch Integration** chapter is to help Batch coordinate with messaging mechanisms for **event-driven job launching** and **distributing work between manager and workers**. The two key models to distinguish are:

- **Remote chunking:** manager reads and sends chunks; workers process/write. Suitable when reading is centralized but processing or writing can be offloaded to multiple workers.
- **Remote partitioning:** manager divides data ranges; each worker performs its own read/process/write within its partition. Suitable when data can be partitioned stably and workers can access the input directly.

When choosing, start with metrics on throughput, batch window, and bottlenecks, then evaluate data independence, partitionability, message transfer cost, and CPU/DB/network limits. Finally, assess **thread safety, idempotency, retry/restart, JobRepository, monitoring, and reconciliation** as mandatory production requirements.

To check your understanding, try answering: **(1)** How do remote chunking workers and remote partitioning workers differ at the data-reading step? **(2)** Why can a redelivered message create duplicate records? **(3)** When the manager has plenty of CPU but database writes are slow, does adding more workers help? **(4)** In partitioning, why must data boundaries remain stable across restarts?

Being able to answer these questions solidly forms the foundation for deploying Spring Batch scaling operations with an architecture that can be operated and recovered reliably.
