# Channel adapters for batch requests

## 1. Why do batch requests need channel adapters?

In the **Spring Batch Integration** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to scale Spring Batch for large datasets using multiple threads, parallel steps, partitioning, and distributed processing. A manager may need to instruct another application to launch a job, execute a worker step, or process a chunk. Yet Java objects inside the manager's JVM **cannot travel across the network by themselves** to a worker.

Spring Integration bridges this boundary using **messages**, **channels**, and **channel adapters**:

- `MessageChannel` is the message handoff point **inside an application context**.
- An **outbound channel adapter** takes a message from a Spring Integration channel and sends it to an external system, such as a JMS broker or AMQP exchange.
- An **inbound channel adapter** receives data/messages from an external system and emits a Spring Integration message onto an internal channel.
- A **gateway/service activator** handles the business request, such as launching a job, handling a `StepExecutionRequest`, or processing a `ChunkRequest`.

**A channel adapter does not understand all of Spring Batch by itself.** It transports messages across the system boundary; Batch Integration components decide whether a message means *launch a job*, *execute a step*, or *process a chunk*. Proper design requires coordinating both layers.

After this lesson, you will be able to:

1. Distinguish inbound/outbound adapters, channels, gateways, and message handlers.
2. Recognize `JobLaunchRequest`, `StepExecutionRequest`, and `ChunkRequest`, avoiding mixing payloads across flows.
3. Wire request/reply channels over JMS/AMQP for remote partitioning and remote chunking.
4. Understand where `JobLaunchingGateway`, `StepExecutionRequestHandler`, `RemoteChunkingManagerStepBuilder`, and worker flows fit.
5. Design correlation, serialization, transport durability, backpressure, timeouts, and dead-letter queues.
6. Measure bottlenecks, recover from failures, protect `JobRepository`, and implement retries/restarts without duplicate side effects.

> **Core idea:** An adapter only moves messages **into or out of an application**. Sending a request successfully to a broker **does not mean** the job, step, or chunk has been processed and committed. Knowing the outcome requires an appropriate reply/status protocol together with durably persisted data.

## 2. Four layers of responsibility to keep separate

```mermaid
flowchart LR
    subgraph Manager["Manager JVM"]
        B["Batch manager / gateway"] --> MC["MessageChannel"]
        MC --> OA["Outbound adapter"]
        RI["Reply inbound adapter"] --> RC["Reply MessageChannel"]
        RC --> B
    end
    OA --> BROKER[("JMS / AMQP broker")]
    BROKER --> IA["Worker inbound adapter"]
    IA --> WC["Worker MessageChannel"]
    WC --> H["Batch handler"]
    H --> WO["Worker reply outbound adapter"]
    WO --> BROKER
    BROKER --> RI
```

The diagram depicts a **two-way request/reply** model. Some models do not require a reply message per request: for example, `RemoteStep` in Spring Batch 6.x tracks `StepExecution` status via the repository. Therefore, do not copy remote chunking's reply path verbatim into remote step setups.

| Layer | Examples | What it must do | What it does not do on its own |
| --- | --- | --- | --- |
| Batch request | `JobLaunchRequest`, `StepExecutionRequest`, `ChunkRequest` | Describe the work and identifiers | Transport across the network |
| Internal channel | `DirectChannel`, `QueueChannel` | Connect Spring Integration endpoints | Cross JVMs by channel name alone |
| Channel adapter | JMS/AMQP inbound/outbound adapters | Exchange messages with broker/transport | Batch checkpointing and business idempotency |
| Batch handler/gateway | `JobLaunchingGateway`, `StepExecutionRequestHandler`, worker chunk processor | Execute requests per Batch API | Create transport, quotas, or distributed transactions |

### 2.1. Inbound/outbound direction is always relative to the application under consideration

From the manager's perspective, **sending a request** is outbound and **receiving a response** is inbound. From the worker's perspective, **receiving a request** is inbound and **sending a response** is outbound. Never define inbound/outbound generically as “requests are inbound.”

```text
                        REQUEST
  Manager OUTBOUND adapter ----------> Broker
                                          |
                           Worker INBOUND adapter
                                          |
                           Batch handler processes
                                          |
                           Worker OUTBOUND adapter
                                          |
  Manager INBOUND adapter <----------- Broker
                         RESPONSE
```

Two `DirectChannel` beans with the same name `batchRequests` in two JVMs **cannot talk to each other automatically**. They only connect when wired through adapters/transport sharing the same destination, payload, and header contract.

### 2.2. Channel adapters vs. gateways

Spring Integration has two easily confused concepts:

- A **channel adapter** typically connects a message flow to an external resource in one direction, such as receiving JMS messages into a channel or sending channel messages out to JMS.
- A **messaging gateway** represents a request/reply operation, capable of correlating a request with its response and returning the result to the caller.

`JobLaunchingGateway` is a Batch Integration component that accepts a job launch request and returns a result consistent with how `JobLauncher` is configured. It **does not replace** JMS inbound/outbound adapters when job launch requests must arrive over a broker from another system.

If a system only needs to receive a message to **start a job**, an inbound adapter + handler/gateway may suffice. If results must be returned to the caller, design the return channel, reply adapter, and waiting policy appropriately.

## 3. Three batch request types that must not be conflated

| Request type | When used | Characteristic payload | Receiving component |
| --- | --- | --- | --- |
| `JobLaunchRequest` | A system requests launching a **Job** | Job and `JobParameters` | `JobLaunchingGateway` / job-launching handler |
| `StepExecutionRequest` | Manager instructs worker to run a **StepExecution** | Worker step name, `JobExecution` ID, and `StepExecution` ID | `StepExecutionRequestHandler` |
| `ChunkRequest<T>` | Remote chunking manager sends a **chunk of items** | Item collection, identifiers/correlation needed for the chunk | Remote chunking worker flow/handler |

### 3.1. Launching a job from a message

This is a **job orchestration** scenario: an external system emits an event such as “run reconciliation for 2026-11-26.” The batch application receives the event, resolves the right `Job` bean, and builds `JobParameters`.

With Spring Batch Integration you have:

```java
import org.springframework.batch.integration.launch.JobLaunchRequest;
import org.springframework.batch.integration.launch.JobLaunchingGateway;
```

In-app, a `JobLaunchRequest` is typically constructed from a `Job` object and `JobParameters`. **Do not serialize an entire Spring `Job` Java bean onto a broker to run on another JVM.** For external messages, use a simple DTO/contract carrying `jobName`, validated parameters, and `requestId`; the receiving app **looks up the `Job` locally**, then converts it into a `JobLaunchRequest`.

### 3.2. Remote partitioning and remote step execution

`StepExecutionRequest` instructs a worker to execute a step already recorded in `JobRepository`; the worker locates the `Step` using `StepLocator` and uses the corresponding execution/context.

With **remote partitioning**, each worker execution represents a partition/data slice. The manager may send many requests and receive resulting `StepExecution`s via messages, depending on the handler.

With **remote step execution**, introduced via `RemoteStep` starting in **Spring Batch 6.0**, the manager delegates **an entire step** to a worker and monitors the repository. This model does not automatically split a step into multiple partitions.

### 3.3. Remote chunking

`ChunkRequest<T>` carries the actual items of a chunk; the manager reads the source, groups chunks, and uses `ChunkMessageChannelItemWriter` to send requests. Worker processors/writers process each chunk and send `ChunkResponse` back to the manager for aggregation.

**Each chunk is not by default a separate `StepExecution`**. Therefore, do not use `StepExecutionRequestHandler` to handle `ChunkRequest`, and do not send `StepExecutionRequest` to a queue meant for remote chunking workers.

```mermaid
flowchart TD
    Q{"Which kind of batch request is it?"}
    Q -->|"JobLaunchRequest / launch DTO"| JOB["Resolve Job + JobParameters<br/>JobLaunchingGateway"]
    Q -->|"StepExecutionRequest"| STEP["StepLocator + StepExecutionRequestHandler"]
    Q -->|"ChunkRequest"| CHUNK["Remote chunking worker<br/>ItemProcessor + ItemWriter"]
    JOB --> RESULT["JobExecution or launch status info"]
    STEP --> STEPRESULT["StepExecution / repository status"]
    CHUNK --> CHUNKRESULT["ChunkResponse"]
```

## 4. Job-launch request flow from another application

Suppose a scheduler service sends JSON:

```json
{
  "requestId": "finance-close-20261126-v1",
  "jobName": "dailySettlementJob",
  "parameters": {
    "businessDate": "2026-11-26"
  }
}
```

This is a **recommended contract**, not the official serialized form of `JobLaunchRequest`. The key principle is transmitting only simple data sufficient to identify a run, without granting callers power to execute arbitrary beans.

Flow:

1. Inbound adapter receives the message from the `batch.jobs.launch` queue.
2. Converter/validator checks that `jobName` is on the allowlist, parameters match the schema, `requestId` is within bounds, and the caller is authorized.
3. Application uses `JobRegistry` (or a configured internal job registry) to resolve the corresponding `Job`.
4. Constructs `JobParameters` with stable identifying parameters for `JobInstance`, then creates `JobLaunchRequest`.
5. `JobLaunchingGateway` invokes `JobLauncher`.
6. Records `JobExecutionId`/launch result, handles response, and monitors completion per business requirements.

```mermaid
sequenceDiagram
    participant C as Scheduler
    participant B as Broker
    participant IA as Inbound adapter
    participant V as Validation / JobRegistry
    participant G as JobLaunchingGateway
    participant JR as JobRepository
    C->>B: launch DTO (jobName, params, requestId)
    B->>IA: deliver message
    IA->>V: validate + resolve Job
    V->>G: JobLaunchRequest
    G->>JR: create/persist JobExecution
    G-->>IA: launch result
    Note over IA,C: Return ACK/response per custom contract
```

**Successful launch differs from successful completion.** If `JobLauncher` is asynchronous, the response returned to the caller may only reflect that the job was accepted/started; you must query `JobRepository` or listen for events to know whether the job ended `COMPLETED` or `FAILED`. With a synchronous launcher, the message endpoint may stay blocked for the job's duration, putting pressure on consumers and timeouts—choose the model that fits.

### 4.1. Internal gateway portion example

Using the Spring Batch Integration API matching Spring Batch **5.2.x**:

```java
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.integration.launch.JobLaunchingGateway;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
JobLaunchingGateway jobLaunchingGateway(JobLauncher jobLauncher) {
    return new JobLaunchingGateway(jobLauncher);
}

@Bean
IntegrationFlow launchJobsFlow(
        MessageChannel launchJobRequests,
        JobLaunchingGateway jobLaunchingGateway) {
    return IntegrationFlow.from(launchJobRequests)
        // This channel MUST receive a validated/resolved JobLaunchRequest.
        .handle(jobLaunchingGateway)
        .get();
}
```

This is the **in-JVM portion**. The inbound adapter, DTO-to-`JobLaunchRequest` transformer, error channel, and reply destination must be wired around it. In applications with multiple `MessageChannel` beans, use `@Qualifier` to avoid ambiguous injection.

## 5. Channel adapters for StepExecutionRequest over JMS

This section illustrates wiring **remote partitioning** between manager and workers. Examples target **Spring Batch 5.2.x + Spring Integration 6.x + Jakarta JMS**. JMS client libraries, brokers, and dependencies must be compatible; verify Java DSL overloads against your exact patch version.

### 5.1. Defining destinations and contract

```text
Queue batch.partition.requests:
    manager --> worker
    Payload: StepExecutionRequest

Queue batch.partition.replies:
    worker --> manager
    Payload: StepExecution result (per handler protocol)
```

The two queues have distinct purposes; never share one queue for both requests and replies. In real deployments, destinations also need proper producer/consumer permissions along with retention, TTL, DLQ, and monitoring policies.

### 5.2. Manager: internal channels and broker adapters

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;

@Configuration
class PartitionManagerMessagingConfig {

    @Bean("partitionRequests")
    MessageChannel partitionRequests() {
        return new DirectChannel();
    }

    @Bean("partitionReplies")
    PollableChannel partitionReplies() {
        return new QueueChannel(500);
    }

    @Bean
    IntegrationFlow partitionRequestsToJms(
            @Qualifier("partitionRequests") MessageChannel requests,
            ConnectionFactory connectionFactory) {

        return IntegrationFlow.from(requests)
            .handle(Jms.outboundAdapter(connectionFactory)
                .destination("batch.partition.requests"))
            .get();
    }

    @Bean
    IntegrationFlow partitionRepliesFromJms(
            ConnectionFactory connectionFactory,
            @Qualifier("partitionReplies") PollableChannel replies) {

        return IntegrationFlow.from(
                Jms.messageDrivenChannelAdapter(connectionFactory)
                    .destination("batch.partition.replies"))
            .channel(replies)
            .get();
    }
}
```

**Explanation:**

- `partitionRequests` is the channel the manager builder/handler uses to send requests.
- `Jms.outboundAdapter(...)` takes messages from the channel and sends them to the broker queue.
- `Jms.messageDrivenChannelAdapter(...)` consumes replies from the broker and pushes them into `partitionReplies`.
- `QueueChannel` is a pollable channel inside the manager's application context, **not a durable broker queue**; capacity 500 is only an example internal buffer limit.
- If the manager crashes, messages sitting inside the in-memory `QueueChannel` may be lost; end-to-end durability also depends on JMS acknowledgements, transactions, and request/reply recovery mechanics.

The code above is only **the transport layer**. It does not include `RemotePartitioningManagerStepBuilderFactory`, `Partitioner`, `JobRepository`, listeners, reply correlation, or message serialization. Those parts must be implemented separately.

### 5.3. Worker: receiving requests and processing

On the worker, a `StepExecutionRequestHandler` resolves the right step and execution. Core configuration example:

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
StepExecutionRequestHandler workerStepHandler(
        JobRepository jobRepository,
        StepLocator workerStepLocator) {

    StepExecutionRequestHandler handler =
        new StepExecutionRequestHandler();
    handler.setJobRepository(jobRepository);
    handler.setStepLocator(workerStepLocator);
    return handler;
}
```

Wiring inbound requests and outbound replies:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;

@Bean
IntegrationFlow workerPartitionFlow(
        ConnectionFactory connectionFactory,
        StepExecutionRequestHandler workerStepHandler) {

    return IntegrationFlow.from(
            Jms.messageDrivenChannelAdapter(connectionFactory)
                .destination("batch.partition.requests"))
        .handle(workerStepHandler, "handle")
        .handle(Jms.outboundAdapter(connectionFactory)
            .destination("batch.partition.replies"))
        .get();
}
```

**Mandatory contract:** The worker must define a business `Step` bean matching the name sent by the manager in `StepExecutionRequest`. It also needs access to the `JobRepository` holding worker execution/context metadata, along with dependencies to run its reader/processor/writer.

In real applications, configuring the inbound endpoint for **consumer concurrency**, transactions, acknowledgement, error channels, retries/DLQs, serializers, and header mappers is mandatory. With a default message-driven listener on failure, **how ACK/redelivery behaves depends on transaction and container configuration**; never assume exceptions automatically trigger redelivery.

### 5.4. Connecting transport to the remote partitioning manager step

With Spring Batch Integration 5.2 builders, the target wiring looks like:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilderFactory;
import org.springframework.messaging.MessageChannel;

@Bean
Step remotePartitionManager(
        RemotePartitioningManagerStepBuilderFactory factory,
        Partitioner orderPartitioner,
        @Qualifier("partitionRequests") MessageChannel requests,
        @Qualifier("partitionReplies") MessageChannel replies) {

    return factory.get("remotePartitionManager")
        .partitioner("orderWorkerStep", orderPartitioner)
        .gridSize(4)
        .outputChannel(requests)
        .inputChannel(replies)
        .build();
}
```

This example omits declaring the `orderPartitioner` and worker `orderWorkerStep` beans. Builders and wiring change across Spring Batch generations, so do not copy blindly into 6.x. The key point is that **the builder manages the Batch side**, while the JMS adapters above connect Batch channels to middleware.

## 6. Channel adapters for remote chunking

Remote chunking also uses request/reply, yet payloads and units of work are **completely different**.

```text
Remote chunking:
  Manager:
    reader -> build chunks -> ChunkMessageChannelItemWriter
           -> outbound adapter -> chunk.requests queue

  Worker:
    inbound adapter -> ChunkRequest
    -> ItemProcessor -> business ItemWriter
    -> ChunkResponse -> outbound adapter -> chunk.replies queue

  Manager:
    inbound adapter -> reply channel
    -> aggregate chunk results and complete step
```

### 6.1. Spring Batch 5.2 manager step example

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step remoteChunkManager(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Order> orderReader,
        MessageChannel chunkRequests,
        PollableChannel chunkReplies) {

    return new RemoteChunkingManagerStepBuilder<Order, Order>(
            "remoteChunkManager", jobRepository)
        .chunk(200)
        .reader(orderReader)
        .outputChannel(chunkRequests)
        .inputChannel(chunkReplies)
        .transactionManager(transactionManager)
        .build();
}
```

`RemoteChunkingManagerStepBuilder` automatically uses `ChunkMessageChannelItemWriter` on the manager; **do not plug a business JDBC writer into the manager**. The reader stays on the manager, while workers execute the business processor/writer.

`chunkRequests` must connect to an outbound adapter; `chunkReplies` must receive inbound responses from the broker. In Spring Batch 5.2, the manager's reply channel uses a pollable type per the builder API. Do not confuse an internal `PollableChannel` with a JMS queue—adapters are what bridge those two concepts.

### 6.2. Worker flow and adapters

With `RemoteChunkingWorkerBuilder`:

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
IntegrationFlow orderWorkerFlow(
        MessageChannel workerChunkRequests,
        MessageChannel workerChunkReplies,
        ItemProcessor<Order, ProcessedOrder> processor,
        ItemWriter<ProcessedOrder> writer) {

    return new RemoteChunkingWorkerBuilder<Order, ProcessedOrder>()
        .inputChannel(workerChunkRequests)
        .outputChannel(workerChunkReplies)
        .itemProcessor(processor)
        .itemWriter(writer)
        .build();
}
```

The inbound JMS/AMQP adapter must push `ChunkRequest<Order>` onto `workerChunkRequests`; the outbound adapter takes `ChunkResponse` from `workerChunkReplies` to send back to the manager. `Order` and `ProcessedOrder` in the code are business DTOs provided by the application.

**Never share a request queue** between remote partitioning and remote chunking without a strict router/contract: partition handlers expect `StepExecutionRequest`, while chunking workers expect `ChunkRequest`.

## 7. Correlation and replies: how the manager learns outcomes

In a multi-worker system, chunks or partitions can finish **out of send order**:

```text
Sent requests:     A  B  C  D
Received replies:     C  A  D  B
```

The manager must distinguish:

1. Which **JobExecution/StepExecution** does the reply belong to?
2. Which request or chunk is the reply answering?
3. Is the reply a completion, an error, a duplicate from redelivery, or a message from an earlier run?
4. Can aggregation proceed only when all results arrive? If some are missing, when should it time out or escalate?

### 7.1. Identifiers to track

| Identifier | What is it for? | Note |
| --- | --- | --- |
| `jobExecutionId` | Ties to a specific job run | Do not confuse with `JobInstance` |
| `stepExecutionId` | Ties to a step/partition execution | Can change on restart |
| Partition key | Identifies the assigned business slice | Must stay stable for the same `JobInstance` |
| Request ID / chunk ID | Correlates individual requests | Needs rules that are sufficiently unique and stable across replays |
| Correlation headers | Lets routers/aggregators match responses to requests | Must be preserved across adapters and serializers |
| Trace ID | Links manager, broker, and worker logs | Does not replace an idempotency key |

**Do not take `JMSMessageID` and treat it as a permanent business key across retries.** A republish can receive a new transport message ID even when the logical request is unchanged. Deduplication/idempotency keys must be designed around meaningful work units.

### 7.2. Header mapping across JMS

Spring Integration mapping between Spring Message headers and JMS headers/properties **does not automatically preserve every header**. Headers such as `correlationId`, `sequenceNumber`, `sequenceSize`, or custom routing headers must be verified against your adapter and version.

In newer Spring Integration branches, default header mapper behavior can differ from older examples. When using JMS for remote chunking, Batch Integration documentation highlights the need to ensure correlation/sequence headers are mapped properly. **Do not rely on default header mapping if a flow requires specific headers**: configure a compatible mapper and test real requests/replies through the broker.

Example test flow:

```text
1. Manager sends ChunkRequest #47 (jobExecution=123).
2. Worker 2 receives and processes #47.
3. Broker returns ChunkResponse #47 to manager.
4. Manager correlation matches chunk #47 / jobExecution=123.
5. Replay response #47 -> system does not overwrite another chunk's result.
6. Send response for jobExecution=122 -> not misattributed to job 123.
```

This integration test matters far more than merely unit testing `.send()` on a `DirectChannel`.

## 8. Serialization and securing batch requests

Messages sent through a broker usually need payload serialization. Common failures include:

- Manager sends a Java object from one library version while a worker uses a different class version or package.
- DTOs lack an explicit version/schema contract, causing deserialization errors during rolling deployments.
- Required correlation headers are dropped or converted to the wrong type.
- Messages contain too many items, exceeding broker limits or causing heap/GC pressure.
- Sending an entire object graph of `Job`, datasource, or Spring proxies instead of simple identifiers.
- Allowing arbitrary Java type deserialization from untrusted messages, opening security vulnerabilities.

### 8.1. Recommended contract

For job launches, prefer a clean DTO:

```json
{
  "schemaVersion": 1,
  "requestId": "run-20261126-settlement",
  "type": "JOB_LAUNCH",
  "jobName": "settlementJob",
  "parameters": {
    "businessDate": "2026-11-26",
    "sourceVersion": "snapshot-20261126"
  }
}
```

For `StepExecutionRequest` and `ChunkRequest` defined by Spring Batch Integration, use a serializer/contract that **both nodes genuinely support**. Do not alter framework payloads manually without updating the matching handler.

### 8.2. Security rules

- Restrict queues/destinations by producer and consumer permissions.
- Use TLS/mTLS or transport authentication supported by your infrastructure.
- Never put passwords, access tokens, or unnecessary PII inside requests, headers, or logs.
- Validate job names, parameters, payload sizes, and business scope before executing.
- Restrict deserializable types; for external messages, prefer schema-governed JSON/Avro/Protobuf over unrestricted Java deserialization.
- Keep separate audit logs for the user/application requesting launches and execution outcomes.

## 9. Transactions, acknowledgements, retries, and dead-letter queues

A channel adapter is just one link across multiple systems:

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Target database
    participant R as Reply channel
    M->>B: publish batch request
    B-->>M: transport confirm (per config)
    B->>W: deliver request
    W->>D: process and commit data
    D-->>W: commit succeeds
    W->>B: publish reply
    B->>R: deliver reply to manager
    R-->>M: update result
```

**There is no automatic ACID transaction spanning the entire chain above.** Depending on configuration:

- Publishing a request to the broker has broker-level transactions/acks.
- Worker receives/acks messages according to listener container and redelivery policy.
- Writer transacts with the target database via the worker's transaction manager.
- Publishing the reply may sit outside the DB write transaction.
- Manager updates `JobRepository` in its own metadata transaction.

### 9.1. Dangerous failure windows

| Scenario | Possible state | Design requirement |
| --- | --- | --- |
| Manager sends request then disconnects before confirm | Broker may have accepted it without manager knowing | Stable request ID, deduplication, and reconciliation |
| Worker receives then crashes before processing | Message may be redelivered per ack config | Redelivery and bounded retries |
| Worker commits DB then crashes before ack/reply | Data written while manager remains unaware | Idempotent writer, reconciliation |
| Worker sends reply while manager shuts down abruptly | Reply may stay in broker or be lost per config | Durable replies, correlation, and recovery |
| Poison message fails deserialization forever | Consumer may retry endlessly | Retry budget, DLQ, alerts, and controlled replay |
| Multiple workers receive same request due to replay | Risk of concurrent writes to the same data slice | Partition locking/fencing or idempotency |

`At-least-once delivery` does not mean `exactly-once business effect`. For large jobs, treat redelivery and restarts as normal cases that must be tested.

### 9.2. ACK does not mean business completion

An inbound adapter can ack messages under a listener transaction; exact ack behavior depends on configuration. An ACK confirms **transport receipt/handling under that policy**, not that the entire job or downstream transaction chain finished completely.

For job launching, **ACKing the launch message** may make sense right after the job is registered, paired with a separate mechanism to track `COMPLETED` or `FAILED`. For remote chunking, the manager still needs `ChunkResponse` and must reconcile incomplete chunks.

### 9.3. Do not retry every error under one rule

Categorize errors:

| Error category | Examples | Typically appropriate action |
| --- | --- | --- |
| Transient | Broker connection timeout, database deadlock | Bounded retry with backoff |
| Overload | API returns `429`, broker queue backlog too deep | Rate limiting, backpressure, `Retry-After` |
| Contract error | Unparseable DTO, wrong schema version | DLQ/quarantine; fix producer/consumer |
| Unauthorized | Job name outside allowlist, insufficient permissions | Reject/audit; never retry infinitely |
| Business error | Bad item data, invalid key | Skip/fail per defined policy |
| Uncertain outcome | Worker committed but reply was lost | Query metadata/destination; do not replay blindly |

## 10. Backpressure and bounding request volume

When a manager can generate requests faster than workers process them, backlog grows:

```text
Manager produces 600 chunks/min
Workers process 450 chunks/min
=> backlog grows ~150 chunks/min (if rates stay constant)
```

After 20 minutes, 3,000 chunks may be waiting. If each message carries 500 large items, broker memory/disk pressure and restart recovery times can become severe.

### 10.1. Different control knobs

| Knob | Controls | Note |
| --- | --- | --- |
| `gridSize` | Partition count hint for the partitioner | Does not throttle requests/sec |
| `chunkSize` | Items per chunk in remote chunking | Affects payload size and replay cost |
| Broker queue quota / TTL | Storage capacity and message age | Full queues need explicit error/backpressure handling |
| Listener concurrency | Consumers processing messages | Must not exceed DB/API quotas |
| `QueueChannel` capacity | In-JVM internal buffer | Does not replace persistent broker queues |
| Polling / timeouts | How long to wait for replies | Does not prove workers have stopped |
| Producer rate limit | Request publish rate | Check impact on transactions/checkpoints |

Do not make `QueueChannel` unbounded just to avoid immediate errors. Huge in-memory buffers can exhaust heap; endlessly growing broker queues just shift the bottleneck to disk and blow past SLAs.

### 10.2. One way to estimate capacity

With remote chunking, steady-state pipeline throughput (items/s) is bounded approximately by:

\[
R_{\text{job}} \lesssim \min(R_{\text{reader}},\ R_{\text{publish}},\
R_{\text{broker}},\ R_{\text{workers}},\ R_{\text{destination}}).
\]

Suppose the manager reads 8,000 items/s while the broker sustains 5,000 items/s and the target database writes 3,000 items/s. Adding workers only helps when aggregate worker capacity is currently below **3,000 items/s**; if the database is already the bottleneck, queues just grow longer.

### 10.3. When does remote partitioning lighten broker load?

Remote partitioning typically sends requests at the **partition** level while workers read/write data directly; remote chunking sends **every chunk of items** through the broker. With 10 million items and chunk size 500, remote chunking emits roughly 20,000 data-bearing chunk requests, whereas remote partitioning may emit only a few dozen partition requests (excluding retries and auxiliary messages).

This illustrates **different work-dispatch units**, not a guarantee that one model is always faster. Remote partitioning requires workers that can read the source and independent partitionability; remote chunking helps when a centralized reader is required.

## 11. End-to-end observability: request in, worker runs, reply back

### 11.1. Minimum metrics

| Location | Metrics | Purpose |
| --- | --- | --- |
| Manager producer | Requests/s, publish latency, publish failures | Is request emission the bottleneck? |
| Broker | Queue depth, oldest message age, redeliveries, DLQ | Are workers keeping up; are there poison messages? |
| Worker consumer | Active consumers, handler duration, failure rate | Are consumers and compute resources sufficient? |
| Batch metadata | `JobExecution`/`StepExecution` status, counters | What is the actual batch outcome? |
| Reply pipeline | Outstanding requests, response latency, correlation errors | Are replies lost, delayed, or misrouted? |
| Database | Pending connections, lock waits, IOPS, commit time | Is the destination saturated? |
| Data correctness | Duplicate/missing business keys, checksums | Did retries/restarts stay accurate? |

If using tracing, include `traceId` and execution/request IDs in logs across manager, adapters, and workers. However, **never confuse a trace ID with an idempotency key**: tracing is for observability, whereas idempotency must be durable and stable per business unit.

### 11.2. Querying JobRepository

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

With partitioning, there is usually a manager step plus multiple `workerStep:partitionN` rows; do not add the manager's aggregated `READ_COUNT` to all workers and treat that as unique items. With remote chunking, chunk request counts do not correspond 1:1 to worker `StepExecution` rows.

**Metadata alone does not tell you how many times each message was redelivered.** Debugging the protocol requires combining broker metrics with correlation logs.

## 12. Common configuration issues and diagnostics

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| Manager sends messages but workers never receive them | Wrong destination/binding, missing inbound adapter | Inspect queues, consumers, permissions, logs |
| Two JVMs declare `DirectChannel` with the same name but do not talk | Missing transport adapters | Add real JMS/AMQP adapters |
| Worker receives payload but handler reports wrong type | Mixing `ChunkRequest` and `StepExecutionRequest` | Separate queues or add contract-aware routers |
| Worker `Step` not found | `StepLocator` misses bean or name mismatches | Check step names and bean contexts |
| Worker finishes but manager keeps waiting | Lost reply, broken mapping/correlation | Trace reply queues and headers |
| Reply from another job gets misattributed | Missing correlation/`jobExecutionId` | Test concurrent jobs and routing |
| `ClassNotFoundException` on worker | DTO/framework version mismatch | Check BOM and serialized contract |
| JMS adapter fails deserialization | Incompatible payload or disallowed type | Check schema/version/allowlist |
| DLQ grows rapidly | Poison messages or repeated worker errors | Inspect root cause, classify, and replay safely |
| Queue grows while throughput stays flat | Database/API/worker overload | Measure DB locks, consumer durations, quotas |
| Redelivered job launch request starts unwanted job | Missing request deduplication/identifying parameters | Review `JobInstance` semantics and idempotency |
| Worker commits DB yet request is redelivered | Lost ACK/reply | Unique keys, transactions, idempotency |
| Spring Batch 6 code fails to compile on 5.2 | Major/minor API changes | Check artifact version and Javadoc |

## 13. Integration testing and fault injection

**Scenario:** Application A manages a batch job processing 2 million invoices. A uses remote partitioning to split data into eight partitions; two worker JVMs consume requests via a JMS broker, read/write data, and send replies. A scheduler service can also send requests to launch new jobs.

Design tests for:

1. **Happy path:** Send a `JobLaunchRequest` (or launch DTO converted into an internal request); verify creation of the right `JobInstance`/`JobExecution`, rejecting jobs not on the allowlist.
2. **Proper routing:** Send eight `StepExecutionRequest`s with partition contexts; verify requests reach valid workers, workers resolve the right `Step` bean, and replies return to manager.
3. **Wrong contract:** Intentionally send a `ChunkRequest` to the partitioning queue; the system must reject/quarantine cleanly instead of casting blindly.
4. **Missing reply:** Block the reply path after a worker commits; inspect repository state, manager timeout behavior, and duplicate-prevention safeguards.
5. **Broker redelivery:** Crash a worker after DB write before ACK/reply; verify replay produces no duplicate business-key rows.
6. **Adapter restart:** Restart the manager alone while messages remain in the broker; verify durable queues and correlation keep working.
7. **Concurrent jobs:** Run two `JobExecution`s sharing queues; ensure replies/statuses never cross-contaminate.
8. **Header mapping:** Use real JMS to confirm required correlation/sequence headers survive both outbound and inbound adapters.
9. **Overload:** Reduce workers or shrink the DB pool so backlog builds; measure queue age, completion time, and backpressure behavior.
10. **Poison message:** Send a schema-invalid payload; verify bounded retries, DLQ routing, and that other consumers do not stall.
11. **Restart:** Fix the fault and restart the same `JobInstance`; completed partitions are typically skipped while failed ones recover from checkpoints.
12. **Reconciliation:** Compare input and output business IDs; never treat ACKed message counts as validly processed records.

### Self-check questions

1. Why does simply declaring `DirectChannel` on both manager and worker not make them communicate over the network?
2. What is the role of the inbound adapter on the worker, and what is the role of the outbound adapter on the manager?
3. How does `JobLaunchRequest` differ from `StepExecutionRequest` and `ChunkRequest` in terms of unit of work?
4. Why should you avoid serializing an entire `Job` bean onto a JMS queue when receiving requests from external systems?
5. Does a worker processing `ChunkRequest` create a new `StepExecution` for each chunk?
6. What problems can a delayed or replayed reply cause if correlation is missing?
7. When is `PollableChannel` used, and why does it not replace a durable broker queue?
8. Why is a message ACK not proof that the target database committed?
9. If a worker commits to the DB and crashes before replying, what mechanism makes replay safe?
10. Which metrics help pinpoint whether the bottleneck is at the producer, broker, worker, or database?
11. Does a `RemoteStep` (6.x) request automatically create multiple partitions like remote partitioning?
12. When increasing JMS consumers fails to raise throughput, which limits should you inspect?

## 14. References

- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html).
- [Spring Batch Reference — Launching Jobs Through Messages](https://docs.spring.io/spring-batch/reference/spring-batch-integration/launching-jobs-through-messages.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Integration Reference — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html).
- [Spring Integration Reference — AMQP Support](https://docs.spring.io/spring-integration/reference/amqp.html).
- [Spring Integration Reference — Channels](https://docs.spring.io/spring-integration/reference/channel.html).

**Takeaway:** A channel adapter is the bridge between **internal Spring Integration `MessageChannel`s** and **external middleware**. In distributed batch operations, manager and workers must wire inbound/outbound directions properly, send the right request type (`JobLaunchRequest`, `StepExecutionRequest`, or `ChunkRequest`), and handle replies/correlation according to the protocol. Adapters do not replace `JobRepository`, checkpoints, transactions, retries/restarts, or idempotency. Design the message contract and end-to-end observability before scaling up workers or request rates.
