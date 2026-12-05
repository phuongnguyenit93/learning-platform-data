# JMS as a Remote Chunking Channel in Spring Batch

## 1. Problem and Goals

In a standard Spring Batch job, a `Step` reads, processes, and writes data in the same process. With **remote chunking**, the **manager** reads and groups items into chunks, then sends those chunks to **workers** in other processes or machines to process and write results. **JMS (Java Message Service)** is one middleware option that transports these chunks across JVMs through a message broker.

Example: a system needs to process 2 million orders. Reading IDs from the database is relatively fast, whereas checking business rules and writing results are CPU/I/O-intensive. The manager can send chunks of 100 IDs to a JMS queue; multiple workers compete to consume chunks and return results to the manager.

This lesson belongs to the **Remote Chunking Middleware** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, focusing on scaling Spring Batch for high-volume workloads, measuring bottlenecks, preserving thread safety, handling retries/restarts, and choosing architectures based on real resource constraints.

After this lesson, you will be able to:

- Explain the bidirectional request/reply flow between manager and workers over JMS.
- Wire `RemoteChunkingManagerStepBuilder` and `RemoteChunkingWorkerBuilder` to Spring Integration JMS.
- Distinguish a JMS broker queue from an internal `MessageChannel`, and manage correlation and response timeouts.
- Design resource limits, retry/redelivery, idempotency, restart handling, and observability.
- Know when remote chunking is a better fit than remote partitioning.

> **Versions:** Java examples target **Spring Batch 5.2.x**, Spring Framework 6.x, Spring Integration 6.x, Java 17+, and the JMS API in `jakarta.jms`. Spring Batch 6 and Spring Integration 7 introduce changes to verify when upgrading.

## 2. Request/Reply Architecture

```mermaid
flowchart LR
    subgraph Manager["Manager JVM"]
        RD["ItemReader"] --> CK["Chunk N items"]
        CK --> CW["ChunkMessageChannelItemWriter"]
        CW --> RQ["requestsToWorkers · DirectChannel"]
        RP["repliesFromWorkers · PollableChannel"] --> CW
    end
    subgraph Broker["JMS broker"]
        Q1[("batch.chunk.requests · Queue")]
        Q2[("batch.chunk.replies · Queue")]
    end
    RQ -->|"JMS outbound adapter"| Q1
    Q1 -->|"competing consumer"| W1["Worker A · processor/writer"]
    Q1 -->|"competing consumer"| W2["Worker B · processor/writer"]
    Q1 -->|"competing consumer"| WN["Worker N · processor/writer"]
    W1 --> Q2
    W2 --> Q2
    WN --> Q2
    Q2 -->|"JMS inbound adapter"| RP
```

A chunk moves through the following steps:

1. The manager reads items and groups them into a chunk, e.g., 100 IDs. Calling the special writer `ChunkMessageChannelItemWriter` packages the data into a `ChunkRequest`.
2. The Spring Integration outbound adapter moves the request from the `MessageChannel` to the **JMS request queue**.
3. The broker assigns each delivery to one consumer in the worker pool; the worker deserializes the request and runs `ItemProcessor` (if configured) and `ItemWriter`.
4. The worker creates a `ChunkResponse` with processing status/statistics and sends it to the **JMS reply queue**.
5. The Spring Integration inbound adapter returns the reply to the manager's channel. The manager correlates and collects results, then decides whether the `Step` succeeds or fails.

The manager can send additional chunks while earlier chunks are still waiting on workers. **Finishing all sends does not mean the job succeeded**: worker replies and execution state must still be evaluated.

### Easily Confused Layers

| Concept | Where it lives | Function |
| --- | --- | --- |
| `DirectChannel` | Inside one Spring Integration application | Dispatches messages directly to subscribed endpoints, typically synchronously |
| `QueueChannel` | Inside one application | A `PollableChannel` from which an in-app consumer polls messages; in-memory by default |
| **JMS queue** | Inside the broker | Transports/stores messages across multiple processes; supports persistence and redelivery as configured |
| `ChunkRequest` | Request payload | Contains chunk items, sequence, and execution-related metadata |
| `ChunkResponse` | Reply payload | Contains result/error status and the chunk's `StepContribution` |

An in-memory `QueueChannel` **does not offer durability comparable to a JMS queue**. If the inbound adapter has already ACKed a reply on the broker and the manager crashes before polling that reply from RAM, the reply can be lost. Therefore, the RAM-backed setup in the introductory example is only a first step to illustrate data flow.

## 3. Remote Chunking vs. Remote Partitioning

| Criterion | Remote chunking | Remote partitioning |
| --- | --- | --- |
| Who reads the source data? | **Manager** | Typically **workers** read their assigned partition themselves |
| What do messages carry? | Actual **items** in the chunk | Request to run a worker step plus partition/execution metadata |
| What does the worker do? | Processes/writes chunks | Executes a `Step` over its own data slice |
| Load balancing | Request queue dispatches chunks to idle workers | Depends on partition splitting and each partition's duration |
| Common bottlenecks | Manager reader, serialization, broker/network, target DB writes | Parallelizability of the underlying data source |
| Best fit when | Reading is fast while processing/writing is resource-heavy | Data divides cleanly by ID, file, range, or shard |

If the manager reader is already slow or serialized payloads are huge, adding workers may not improve throughput. If workers can independently read separate data ranges, remote partitioning usually cuts down middleware traffic.

## 4. JMS Broker, Message Contract, and Dependencies

### 4.1. Two JMS Queues

```text
batch.chunk.requests   # manager -> workers
batch.chunk.replies    # workers -> manager
```

Both destinations above are **queues**. For requests, avoid a JMS topic with multiple subscribers because each subscriber would receive copies of the same chunk. Configure the broker with appropriate capacity limits, queue durability, persistent delivery, ACLs, TLS, retry/backoff, and a dead-letter queue (DLQ).

With a queue, one request is given to **one consumer per delivery**, though it may be **redelivered** if the listener rolls back, crashes, or the broker never receives an ACK. JMS does not guarantee that business logic executes only once in every failure scenario.

### 4.2. Reference Dependencies (Gradle)

```groovy
dependencies {
    implementation "org.springframework.batch:spring-batch-core"
    implementation "org.springframework.batch:spring-batch-integration"
    implementation "org.springframework.integration:spring-integration-core"
    implementation "org.springframework.integration:spring-integration-jms"
    implementation "org.springframework.boot:spring-boot-starter-jdbc"
    implementation "org.springframework.boot:spring-boot-starter-artemis"
}
```

This stack uses **Spring Boot + ActiveMQ Artemis**; versions should be aligned using a compatible BOM. `spring-boot-starter-artemis` is an example JMS implementation and can be swapped for an equivalent broker/client.

The manager needs a Spring Batch `JobRepository`, transaction manager, job launcher, and item source. A remote chunking worker **does not necessarily need a `JobRepository` or its own Batch Job**; it is a Spring Integration application receiving, processing, and replying to messages.

### 4.3. Reply Correlation

Spring Batch Integration provides `ChunkRequest`/`ChunkResponse` and builders to manage chunk exchanges. When crossing JMS adapters, preserve the headers the framework uses to match replies:

- `correlationId` is a general **Spring Integration** header used when aggregating/correlating messages; do not equate it automatically with JMS `JMSCorrelationID`.
- `sequenceNumber` and `sequenceSize` may be needed by components managing message groups.
- `ChunkRequest` and `ChunkResponse` carry their own sequence/identity inside the payload managed by Spring Batch.

In Spring Integration **6.x**, `DefaultJmsHeaderMapper` generally maps appropriate JMS user properties. For **Spring Integration 7.0.6+**, the Spring Batch documentation highlights configuring an inbound allowlist for `correlationId`, `sequenceNumber`, and `sequenceSize` (or `"*"` when permitting all). If these headers are filtered out, the manager can fail to aggregate replies and throw `Null correlation not allowed`. Check your exact mapper version when configuring JMS inbound replies.

### 4.4. Safe Payload Conversion

Spring Batch 5.x defines `ChunkRequest` and `ChunkResponse` as `Serializable`. A demo can transport them as JMS `ObjectMessage` if all items are serializable. In production, consider a **codec with explicit schema/versioning** and deserialization allowlists; manager and workers must share a compatible payload contract. Unrestricted Java deserialization from an untrusted broker poses security risks, and class changes across deploys can render older messages unreadable.

## 5. Spring Batch 5.2 Example: Manager Reads IDs, Worker Updates DB

Assume table `orders(id BIGINT PRIMARY KEY, processed BOOLEAN)` with ascending IDs. The manager reads IDs in a bounded range; workers set `processed`. To support restart, `endExclusive` is an identifying job parameter and source records in this range remain stable within a `JobInstance`.

### 5.1. Broker Connection

On both manager and worker (ActiveMQ Artemis in this example):

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: ${JMS_USER}
    password: ${JMS_PASSWORD}
```

Every process must reach the same broker. If workers run on other machines, replace `localhost` with the proper broker address. Both queues must exist or be provisioned through controlled infrastructure management. Supply credentials from environment variables or a secret store.

### 5.2. Manager: Creating Request Channel, Reply Channel, and `Step`

Key imports:

```java
import jakarta.jms.ConnectionFactory;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.tasklet.TaskletStep;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilderFactory;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
```

```java
@Configuration
@EnableBatchIntegration
public class RemoteChunkManagerConfig {
    static final String REQUESTS = "batch.chunk.requests";
    static final String REPLIES  = "batch.chunk.replies";

    @Bean
    public DirectChannel requestsToWorkers() {
        return new DirectChannel();
    }

    @Bean
    public QueueChannel repliesFromWorkers() {
        return new QueueChannel(1000); // Demo: stored in RAM
    }

    @Bean
    public IntegrationFlow managerToJms(
            ConnectionFactory connectionFactory,
            @Qualifier("requestsToWorkers") DirectChannel requests) {
        return IntegrationFlow.from(requests)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination(REQUESTS))
                .get();
    }

    @Bean
    public IntegrationFlow jmsToManager(
            ConnectionFactory connectionFactory,
            @Qualifier("repliesFromWorkers") QueueChannel replies) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination(REPLIES))
                .channel(replies)
                .get();
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<Long> orderIdReader(
            DataSource dataSource,
            @Value("#{jobParameters['endExclusive']}") Long endExclusive) {
        return new JdbcCursorItemReaderBuilder<Long>()
                .name("orderIdReader")
                .dataSource(dataSource)
                .sql("SELECT id FROM orders " +
                     "WHERE id >= 1 AND id < ? ORDER BY id")
                .preparedStatementSetter(ps -> ps.setLong(1, endExclusive))
                .rowMapper((rs, rowNum) -> rs.getLong(1))
                .saveState(true)
                .build();
    }

    @Bean
    public TaskletStep managerStep(
            RemoteChunkingManagerStepBuilderFactory factory,
            JdbcCursorItemReader<Long> orderIdReader,
            @Qualifier("requestsToWorkers") DirectChannel requests,
            @Qualifier("repliesFromWorkers") QueueChannel replies) {
        return factory.<Long, Long>get("managerStep")
                .chunk(100)
                .reader(orderIdReader)
                .outputChannel(requests)
                .inputChannel(replies)
                .build();
    }

    @Bean
    public Job processOrders(
            JobRepository jobRepository,
            @Qualifier("managerStep") TaskletStep managerStep) {
        return new JobBuilder("processOrders", jobRepository)
                .start(managerStep)
                .build();
    }
}
```

`RemoteChunkingManagerStepBuilderFactory` creates a `TaskletStep` backed by `ChunkMessageChannelItemWriter`. `outputChannel` points to the request path and `inputChannel` points to a pollable reply channel. `chunk(100)` means 100 IDs per message (except the final chunk), **not 100 workers**.

`@StepScope` gives the reader per-execution state and resolves `endExclusive` at runtime. Avoid querying the source with `WHERE processed = FALSE` while workers concurrently flip `processed`, as the result set shifts; this example reads a fixed ID range instead. The manager requires Batch metadata and a transaction manager configured by Spring Boot or the application's Spring Batch setup. The in-memory `QueueChannel` is illustrative only; Section 7 covers production requirements.

### 5.3. Worker: Receiving Requests, Processing, and Replying

The worker runs in a **separate application** and can scale across multiple instances subscribed to the request queue. Key imports:

```java
import jakarta.jms.ConnectionFactory;
import java.util.List;

import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.config.EnableIntegration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
```

```java
@Configuration
@EnableIntegration
public class RemoteChunkWorkerConfig {
    static final String REQUESTS = "batch.chunk.requests";
    static final String REPLIES  = "batch.chunk.replies";

    @Bean
    public DirectChannel incomingRequests() {
        return new DirectChannel();
    }

    @Bean
    public DirectChannel outgoingReplies() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow jmsToWorker(
            ConnectionFactory connectionFactory,
            @Qualifier("incomingRequests") DirectChannel requests) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination(REQUESTS))
                .channel(requests)
                .get();
    }

    @Bean
    public TransactionTemplate workerTransaction(
            PlatformTransactionManager transactionManager) {
        return new TransactionTemplate(transactionManager);
    }

    @Bean
    public ItemWriter<Long> orderWriter(
            JdbcTemplate jdbcTemplate,
            TransactionTemplate workerTransaction) {
        return chunk -> workerTransaction.executeWithoutResult(status -> {
            List<Object[]> args = chunk.getItems().stream()
                    .map(id -> new Object[] {id})
                    .toList();
            jdbcTemplate.batchUpdate(
                    "UPDATE orders SET processed = TRUE " +
                    "WHERE id = ? AND processed = FALSE",
                    args);
        });
    }

    @Bean
    public IntegrationFlow chunkWorkerFlow(
            @Qualifier("incomingRequests") DirectChannel requests,
            @Qualifier("outgoingReplies") DirectChannel replies,
            ItemWriter<Long> orderWriter) {
        return new RemoteChunkingWorkerBuilder<Long, Long>()
                .itemWriter(orderWriter)
                .inputChannel(requests)
                .outputChannel(replies)
                .build();
    }

    @Bean
    public IntegrationFlow workerToJms(
            ConnectionFactory connectionFactory,
            @Qualifier("outgoingReplies") DirectChannel replies) {
        return IntegrationFlow.from(replies)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination(REPLIES))
                .get();
    }
}
```

`RemoteChunkingWorkerBuilder` builds an `IntegrationFlow` with a handler that processes `ChunkRequest`, invokes the processor/writer, and returns `ChunkResponse`. When `itemProcessor(...)` is omitted, the worker uses a pass-through processor. If heavy CPU work is needed before writing, you can add a processor, ensuring all concurrently accessed beans are thread-safe.

`orderWriter` wraps all IDs in a chunk inside a single DB transaction. `JdbcTemplate` is thread-safe once properly configured; avoid keeping `currentChunk`, counters, or mutable buffers in singleton writers. In the demo, `AND processed = FALSE` makes flagging relatively idempotent: redelivering the same ID does not update it a second time. However, charging fees, adding balances, calling APIs, or sending emails requires a dedicated idempotency key or ledger.

With `DirectChannel`, worker processing runs synchronously on the listener thread in this demo flow. Increase worker instances or listener consumers (after verifying thread safety) to raise concurrency. Even then, workers remain bounded by the connection pool, CPU, network, and DB speed.

> **Example limitation:** this illustrates a two-way JMS flow and is **not production-complete for HA or exactly-once behavior**. The manager's RAM `QueueChannel`, DB/JMS transactions, timeouts, and retry handling require further design and testing before running on critical data.

## 6. Conditions for Reliable Middleware Operation

### 6.1. Queues, Persistence, and Listeners

**The request queue** should allow multiple **competing consumers**: the broker gives each delivery to one consumer, while idle workers pick up subsequent requests. Do not create a separate queue per worker when dynamic load balancing is the goal.

**The reply queue** must have a routing strategy matching the manager. If two managers running different jobs subscribe to the same reply queue, Manager A might consume replies meant for Manager B. The framework may detect a mismatch or wait indefinitely for the right reply, failing the job. Use reply destinations isolated per manager/job run, or controlled selectors/routers; never assume a shared queue automatically routes replies by `jobExecutionId`.

| Broker/consumer setting | Practical role |
| --- | --- |
| Durable queue + persistent messages | Reduces loss of unprocessed requests/replies on broker restart (subject to broker persistence policy) |
| JMS transacted listener | When downstream processing fails and throws back to the listener container, the session can roll back so the broker redelivers |
| Redelivery delay and max attempts | Prevents tight infinite retry loops when the DB or downstream services are failing |
| DLQ | Holds poison messages for investigation after exceeding retry limits |
| Quotas and message-size limits | Prevents backlogs from exhausting broker memory/disk |
| TTL and expiry policy | Governs whether expired messages are dropped; too short a TTL causes lost work |
| ACLs/TLS/credential rotation | Restricts access and protects data in transit |

Spring Integration supports `Jms.messageDrivenChannelAdapter`; with `DefaultMessageListenerContainer`, transacted mode is recommended so the listener does not ACK a request when downstream handlers can still fail. When customizing the container, explicitly check acknowledgment, transaction manager, and error-channel handling. An error flow that swallows exceptions and completes normally can cause a message to be ACKed despite business failure.

### 6.2. Payload Serialization and Message Size

Remote chunking sends **actual items**, so payload size is roughly `chunkSize × item size` plus serializer overhead, metadata, and headers. For instance, 100 records × 20 KB is already ~2 MB before overhead. If a chunk exceeds JMS/broker limits, adding workers will not fix the failure.

Measure real byte size after serialization. Payloads should contain only data required for processing; avoid putting JPA object graphs with lazy relationships, database connections, streams, or non-serializable fields into requests. For PII payloads, protect transport, broker storage, and logs.

### 6.3. Header Mapper and Correlation

JMS has the standard `JMSCorrelationID` header; Spring Integration has the `correlationId` header. These two headers **are not the same key by default**. Spring Batch Integration matches each `ChunkResponse` to its `ChunkRequest`, and adapters must preserve the correlation headers.

When upgrading to Spring Integration 7.0.6+, check `DefaultJmsHeaderMapper`: newer documentation requires inbound mapping for user properties `correlationId`, `sequenceNumber`, and `sequenceSize`. API illustration for newer versions:

```java
// Conceptual illustration for Spring Integration 7.0.6+.
// Do not copy verbatim to Spring Integration 6.x:
DefaultJmsHeaderMapper mapper = new DefaultJmsHeaderMapper(
        "correlationId", "sequenceNumber", "sequenceSize");
```

Spring Integration 6.x has a different constructor signature; match the exact library stack you run. In a reply flow missing correlation, the manager can fail to aggregate responses and report `Null correlation not allowed` or wait until timeout. Inspect headers after outbound JMS, after inbound JMS, and right before the reply channel when diagnosing.

## 7. Transactions, Redelivery, and Consistency

JMS enforces delivery rules at the **messaging layer** as configured; it **does not automatically merge** the worker's DB transaction, JMS ACK, reply send, and `JobRepository` metadata into one atomic transaction.

| When failure occurs | Possible state | What must be protected |
| --- | --- | --- |
| Manager reads chunk, broker hasn't persisted request | Request may not exist durably | Persistent sends, commit/rollback control, and reader restart |
| Worker receives request and crashes **before DB commit** | DB rolls back; broker redelivers | Worker is safe to re-run the same chunk |
| Worker **commits DB then crashes before ACK/reply** | Data changed, yet broker may redeliver the same request | Idempotency on data/side effects |
| Reply reaches broker, manager crashes **before consuming** | Reply stays or is lost depending on ACK and buffering | Reply durability, recovery, and reconciliation |
| Request/reply times out | Unclear whether worker finished | Query actual state and enforce idempotency before retrying |

In the example, `TransactionTemplate` ensures DB updates for **one chunk** share a DB transaction. It is **not XA/JTA** spanning DB and JMS. If a system genuinely requires atomic commits across multiple resources, evaluate a transaction coordinator and broker/DB XA support along with operational cost; most workflows choose **at-least-once delivery + idempotency + reconciliation**.

### 7.1. Per-Operation Idempotency

With `UPDATE orders SET processed = TRUE WHERE processed = FALSE`, a replay does not apply a second state transition. That pattern is insufficient when workers run `balance = balance + 100`, create orders, charge fees, or emit events.

A stronger pattern:

1. Define a stable **operation key** per record/command, such as `(batchId, sourceRecordId, operationType)`.
2. Inside the same transaction as the business update, insert the operation key into a table with a **unique constraint**. If the key already exists, skip the side effect.
3. For messages emitted outside the DB, consider a **transactional outbox** and idempotent downstream consumers.
4. Reconcile target data, request counts, reply counts, retries, and DLQs at the end of every job.

Do not rely on `JMSMessageID` alone as a business key: a new message ID can be assigned on replay/restart even though it represents the same work. Keys must bind to the **logical unit of work**, not a single transport attempt.

### 7.2. Reply Durability on the Manager

The Section 5 example uses an in-memory `QueueChannel(1000)`. Suppose the inbound JMS adapter consumes a reply, finishes JMS handling, and puts the message onto the RAM channel; the manager crashes before polling. Even with a durable broker, that reply was ACKed off the broker and **can still be lost**.

For production, evaluate one of these approaches:

- A JMS-backed or persistent-message-store-backed `PollableChannel`, so unconsumed replies do not live solely on the heap.
- A transacted adapter/consumer with clear ACK boundaries sufficient to recover from a manager crash.
- Reply routing scoped by `JobExecution`/run to eliminate cross-manager confusion, plus a policy for cleaning up stale replies.
- Reconciliation when worker writes committed but replies never arrived, instead of blindly replaying non-idempotent side effects.

Enabling `sessionTransacted` alone does not turn DB + broker + RAM into an end-to-end transaction. Test **crashes at every point** to verify whether the architecture recovers properly.

### 7.3. Manager Restarts

The manager's reader needs checkpointing (`saveState(true)` in the example) and a durable `JobRepository`. When restarting **the same `JobInstance`**, input data and identifying parameters must remain stable. Mutating/re-sorting source data or changing chunking logic can make new chunks diverge from the prior run; record-level idempotency and reconciliation policies are essential safeguards.

Remote chunking workers do not each have their own `StepExecution` as in remote partitioning. Therefore, metadata in the manager's `JobRepository` and broker metrics must be reconciled together; never infer from step status alone that every external side effect ran exactly once.

## 8. Performance, Backpressure, and Resources

Suppose 2,000,000 items with a chunk size of 100:

\[
\text{Chunk count} \approx \frac{2{,}000{,}000}{100} = 20{,}000
\]

With 8 workers each averaging 4 chunks/second under ideal benchmark conditions:

\[
8 \times 4 \times 100 = 3{,}200\ \text{items/second}
\]

This is only an upper-bound worker estimate; real throughput may be capped by the manager reader, serialization, network, broker disk, or target DB.

| Change | Potential benefit | Risk / trade-off |
| --- | --- | --- |
| Increase `chunkSize` | Fewer messages, lower overhead and round-trips | Larger requests, more items re-tried on failure, higher latency/memory |
| Add worker instances | More processing/write capacity | Exceeding DB connection pool, lock contention, higher CPU/network |
| Speed up manager reader | Faster request dispatch | Queue backlog can surge if workers cannot keep pace |
| Limit in-flight / backpressure | Protects broker, JVM, and downstream | May lower peak throughput while improving stability |
| Compact payloads & efficient codec | Smaller size and network load | Requires schema/version management across nodes |

Measure `queue depth`, `in-flight requests`, worker consumer count, message size, item/s throughput, p95/p99 latency per stage, redeliveries, DLQ depth, CPU, memory, DB connection waits, and broker disk. Do not enlarge pools simply because the queue has items if the database is already saturated.

**Distinguish two timeouts:** client/broker TTL for **a single message** and how long the manager **waits for all results** are different settings. Setting TTL too short drops messages while workers are merely busy; setting wait timeouts too long delays failure detection. Choose values from empirical latencies and recovery SLAs.

## 9. Functional and Operational Testing

### 9.1. Scenario-Based Tests

1. **Happy path:** seed 250 source IDs, run the manager with `chunk(100)` and one worker. Expect 3 requests (100, 100, 50 items), all replies received, and 250 rows updated.
2. **Competing consumers:** scale to 3 workers with the same input snapshot. Verify chunks distribute across instances and final target results are identical.
3. **Worker crash before DB commit:** simulate failure; verify DB rollback and redelivery once the worker restarts.
4. **Worker crash after DB commit before reply:** verify repeated requests **cause no duplicate side effects**, testing both DB updates and any event-publishing flows.
5. **Broker restart:** restart the broker with queued requests/replies and observe persistence, consumer reconnects, timeouts, and DLQ behavior.
6. **Manager crash:** stop the manager while some requests have finished and replies are waiting. Verify durable reply recovery, restart, and reconciliation.
7. **Poison payload:** send an unconvertible request or a permanently invalid item. Verify bounded retries, DLQ routing, and alerts—avoid infinite retries.
8. **Load test:** benchmark 1/2/4/8 workers on identical data while monitoring throughput, DB, and broker to find the saturation point.

### 9.2. Metadata and Broker Monitoring

SQL against the standard Spring Batch metadata schema:

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

In remote chunking, the manager's `WRITE_COUNT` can reflect contributions aggregated from workers; do not treat it as SQL statements executed directly by the manager. Cross-check **distinct target rows**, processed requests/replies, redeliveries, and DLQs. Metadata alone does not prove external side effects were never duplicated.

Operational logs should include `jobExecutionId`/run ID, chunk sequence, attempt, worker instance, processing duration, queue name, and status. Never log entire chunks if they contain personal data.

### 9.3. Common Symptoms

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Request queue grows continuously | Workers down, slow processing, or DB bottleneck | Check consumers, DLQ, logs, DB latency, and worker health |
| Manager waits even though workers finished writing | Replies routed to wrong queue, correlation headers filtered, replies lost in RAM, or late | Check inbound adapter, header mapper, reply persistence, routing, and timeouts |
| `Null correlation not allowed` | `correlationId` header lost across JMS adapter in this version combination | Configure inbound mapper for your version; check `sequenceNumber`/`sequenceSize` |
| Duplicates after crash | JMS redelivery with non-idempotent writer | Unique keys, operation ledger, outbox/inbox, and reconciliation |
| Job times out even though DB updated | Worker committed, but ACK/reply was lost | Inspect failure window, reply durability, and DB state before replaying |
| More workers do not improve speed | Reader, broker, serialization, or DB is the bottleneck | Measure each stage; adjust chunk size or concurrency per measurements |
| Job A receives Job B's replies | Shared reply queue without routing | Isolate reply destinations or use selectors/routers with proper correlation |
| Payload deserialization failure | Incompatible converter, class version, or allowlist | Use a safe codec with consistent schemas/versions across manager and workers |
| Poison message keeps returning | Unbounded redelivery or error flow swallowing/mishandling exceptions | Cap retries, route to DLQ, and verify ack/rollback behavior |

## 10. Pre-Production Design Checklist

- [ ] Manager reader is not the primary bottleneck; process/write workload is heavy enough to justify remote execution.
- [ ] Requests use a JMS **queue** with competing consumers; replies route accurately to the right manager/run.
- [ ] All workers use compatible message contract/serializer versions with restricted deserialization permissions.
- [ ] `correlationId`, `sequenceNumber`, and `sequenceSize` headers are preserved across outbound/inbound adapters.
- [ ] Broker has required persistence enabled, ACLs/TLS, DLQ, quotas, backoff, and alerts.
- [ ] DB writer and external side effects are idempotent; transaction boundaries are clearly documented.
- [ ] Reply path is sufficiently durable and handles lost, late, or stale replies.
- [ ] Manager reader saves checkpoints, and input/job parameters remain stable across restarts.
- [ ] Tested network drops, broker restarts, worker crashes before/after commit, and manager crashes.
- [ ] Chunk size and worker counts are chosen from real throughput, queue depth, DB latency, and memory metrics.

**Key takeaway:** JMS enables Spring Batch to distribute chunks across workers and balance load through queues. Spring Batch Integration handles the `ChunkRequest`/`ChunkResponse` protocol; Spring Integration bridges the application and broker. Operational quality depends on **persistent delivery, correlation, retries, idempotency, reply recovery, and bottleneck measurement**—not worker count alone.

### Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing: Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilderFactory](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilderFactory.html).
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.0-SNAPSHOT/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html).
- [Spring Batch 5.2 API — ChunkMessageChannelItemWriter](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/ChunkMessageChannelItemWriter.html).
- [Spring Integration 6.4 — JMS Support](https://docs.spring.io/spring-integration/reference/6.4/jms.html).
