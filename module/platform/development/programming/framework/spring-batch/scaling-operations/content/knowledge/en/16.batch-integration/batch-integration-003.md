# Remote chunking via Spring Integration

## 1. Goal and problem statement

In Spring Batch, a **chunk-oriented step** usually places its three components—`ItemReader`, `ItemProcessor`, and `ItemWriter`—in the same application. When processing large datasets, if reading is fast while processing/writing is slow, we can keep the reader on the **manager** and ship read chunks to multiple **workers** running in separate processes.

**Remote chunking via Spring Integration** implements that model using `MessageChannel`s and `IntegrationFlow`s. Spring Batch Integration provides the `ChunkRequest`/`ChunkResponse` protocol along with manager/worker builders. Spring Integration transfers requests and replies over middleware (such as a JMS broker), while letting you configure adapters, channels, routing, and monitoring.

For example: a job has 1,000,000 events that must be classified and updated in a database. The reader fetches IDs quickly, but each ID requires an expensive lookup and write. By sending 100 IDs per request to a shared queue, three workers can consume chunks concurrently without the manager having to assign “which chunk goes to which worker.”

This lesson belongs to the **Spring Batch Integration** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module's goal is to scale Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed models; measure bottlenecks; ensure thread safety, retry/restart; and select an architecture based on real resources. Remote chunking fits when you want to scale **processing/writing** while a centralized reader can still keep up with the required rate.

After this lesson, you will be able to:

- Explain the flow of `ChunkRequest` and `ChunkResponse` between the manager, middleware, and workers.
- Wire `RemoteChunkingManagerStepBuilderFactory` and `RemoteChunkingWorkerBuilder` with Spring Integration `IntegrationFlow`s.
- Distinguish in-JVM channels from broker queues, as well as unidirectional adapters from bidirectional gateways.
- Identify limitations around serialization, correlation, timeouts, transactions, and restarts.
- Design failure tests, idempotency, backlog observability, and concurrency tuning based on actual resources.

> **Version:** The Java examples below use **Spring Batch 5.2.x**, **Spring Integration 6.x**, **Spring Framework 6.x**, Java 17+, and `jakarta.jms`. Spring Batch 6.1 introduces a new builder structure for remote chunking; verify the API for your application's version before adapting code.

## 2. Two collaborating systems: Spring Batch Integration and Spring Integration

| Component | Primary responsibility |
| --- | --- |
| **Spring Batch Core** | `Job`/`Step`, reader, processor, writer, transactions, checkpoints, `JobRepository`, and restarts |
| **Spring Batch Integration** | `ChunkMessageChannelItemWriter`, `ChunkRequest`, `ChunkResponse`, manager/worker builders, and aggregating chunk contributions |
| **Spring Integration** | `MessageChannel`, `IntegrationFlow`, service activators, adapters/gateways, routing, and middleware connectivity |
| **Middleware** such as JMS | Cross-process queues, delivery/ACK, consumer concurrency, message persistence, and configured redelivery |
| **Worker application** | Processes/writes chunks, manages business transactions, and emits replies |

### Interaction diagram

```mermaid
flowchart LR
    subgraph M["Manager application"]
        R["ItemReader"] --> C["Batch into chunks"]
        C --> BW["ChunkMessageChannelItemWriter"]
        BW --> OUT["requestsToWorkers · DirectChannel"]
        IN["repliesFromWorkers · PollableChannel"] --> BW
    end
    subgraph B["Middleware / JMS broker"]
        Q1[("batch.chunks.requests")]
        Q2[("batch.chunks.replies")]
    end
    OUT -->|"Outbound adapter"| Q1
    Q1 -->|"Inbound adapter"| WI["requestsFromManager · DirectChannel"]
    subgraph W["A worker application (scalable to multiple instances)"]
        WI --> H["ChunkProcessorChunkHandler"]
        H --> P["ItemProcessor (optional)"]
        P --> WR["ItemWriter"]
        H --> WO["repliesToManager · DirectChannel"]
    end
    WO -->|"Outbound adapter"| Q2
    Q2 -->|"Inbound adapter"| IN
```

The diagram shows **a single worker instance**. When running additional instances, each instance has its own inbound adapter subscribing to `batch.chunks.requests`. The broker distributes deliveries across competing consumers so idle workers pick up new work. Even though a message is delivered to only one consumer *per delivery attempt*, the broker can still redeliver it when a session rolls back or a consumer crashes.

### Sequence of a chunk

1. The manager reads items and groups up to `chunkSize` items.
2. `ChunkMessageChannelItemWriter` sends a `ChunkRequest` over the Spring Integration `outputChannel`.
3. The outbound adapter puts the request into the broker; a worker's inbound adapter receives the request from the queue and forwards it to `inputChannel`.
4. The worker processes/writes the chunk and creates a `ChunkResponse`; its outbound adapter sends the reply to the broker.
5. The manager's inbound adapter delivers the reply to a `PollableChannel`; the manager receives, correlates, and updates results, finishing only once waiting for replies is resolved.

The manager is responsible for reading. Workers are responsible for processing/writing; each worker does not strictly need its own `JobRepository` or `Job` when only performing remote chunking. This setup differs from **remote partitioning**, where the manager divides data regions and workers typically run a batch step themselves to read their assigned region.

## 3. Understanding channel and endpoint types properly

### 3.1. Internal channels are not broker queues

| API / endpoint | Location | Characteristics |
| --- | --- | --- |
| `DirectChannel` | Inside one Spring ApplicationContext | Sends messages directly to subscribers; processing normally runs synchronously on the sender's thread |
| `QueueChannel` | Inside one JVM (when using the default store) | `PollableChannel` holding messages in an in-memory buffer for the receiver to poll |
| JMS queue | Outside the JVM, on the broker | Moves messages across processes; supports persistence and redelivery depending on the broker |
| `IntegrationFlow` | Inside Spring Integration | Declares a chain of endpoints/channels processing messages |
| Inbound channel adapter | External → application boundary | Reads/receives messages from an external source and pushes them into a channel |
| Outbound channel adapter | Application → external boundary | Takes messages from a channel and sends them to an external system |
| Inbound/outbound gateway | Bidirectional communication boundary | Encapsulates a request-reply pattern at a single endpoint |

For example, the manager's `QueueChannel(256)` is only an in-application buffer; it **does not become a durable queue simply because the data just passed through JMS**. If a reply has already been ACKed off the broker before the manager polls it, a JVM crash can lose that reply.

### 3.2. Why use two unidirectional channel adapters instead of a JMS gateway?

Remote chunking already has its own request/reply protocol: the manager sends multiple chunks and may receive responses out of send order. With this pattern, we normally build **two unidirectional integration flows** per side: outbound requests and inbound replies. Spring Batch Integration handles chunk correlation; Spring Integration only handles transport.

`Jms.outboundAdapter(...)` differs from `Jms.outboundGateway(...)`. A standalone JMS gateway typically sends one request and waits for one reply under gateway semantics; using it arbitrarily in a remote chunking flow can accidentally introduce an extra blocking/timeout layer and correlation mismatch with `ChunkMessageChannelItemWriter`. Choose endpoints according to the protocol contract provided by Spring Batch Integration.

### 3.3. Spring Integration is a transport-swappable intermediary layer

On the Batch side, the builders accept a `MessageChannel` and a `PollableChannel`, without forcing manager code to know JMS queue names. The integration adapter layer can be swapped to another technology (such as AMQP) if you replace the inbound/outbound endpoints appropriately and test payload handling, durability, consumer semantics, correlation, and transactions.

This **does not mean swapping the adapter alone is enough** in every case. Every broker has different ACK semantics, ordering, prefetch, TTL, header mapping, and codecs; to switch transports, you must re-verify the protocol end-to-end, not just swap dependencies.

## 4. Dependencies, data, and runtime prerequisites

With Spring Boot and an ActiveMQ Artemis JMS broker, you can use:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-batch"
    implementation "org.springframework.batch:spring-batch-integration"
    implementation "org.springframework.integration:spring-integration-core"
    implementation "org.springframework.integration:spring-integration-jms"
    implementation "org.springframework.boot:spring-boot-starter-artemis"
    implementation "org.springframework.boot:spring-boot-starter-jdbc"
}
```

This is a **reference combination**; versions should be managed by the Spring Boot BOM while ensuring Spring Batch and Spring Integration compatibility. Workers do not necessarily need `spring-boot-starter-batch` when only running integration flows and business logic, but they must have `spring-batch-integration` and item/`ChunkRequest` classes compatible with the manager.

Suppose the source/target table is:

```sql
CREATE TABLE import_event (
    event_id BIGINT PRIMARY KEY,
    processed BOOLEAN NOT NULL DEFAULT FALSE
);
```

The manager only reads the list of `event_id` values within a fixed ID range. Workers receive `Long` values and perform conditional updates. For a real system, establish an input snapshot/version and a rule against mutating IDs during the run so the reader can restart safely.

Example JMS connection configuration (placed in **both manager and worker**, replacing the hostname per environment):

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: ${JMS_USER}
    password: ${JMS_PASSWORD}
```

The two queues `batch.chunks.requests` and `batch.chunks.replies` must be provisioned or auto-created according to broker policy; do not assume queues always exist. Credentials come from environment variables or a secret store. Production requires TLS and per-queue ACLs.

## 5. Manager example with Spring Batch 5.2 + Spring Integration

The beans below live in the **manager application**. `@EnableBatchIntegration` enables Spring Batch Integration configuration and provides `RemoteChunkingManagerStepBuilderFactory`. Spring Boot or custom configuration must still provide `JobRepository`, transaction manager, `DataSource`, and `JobLauncher`.

### 5.1. Configuring the manager step and channels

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

@Configuration
@EnableBatchIntegration
public class ManagerIntegrationConfig {

    private static final String REQUEST_QUEUE = "batch.chunks.requests";
    private static final String REPLY_QUEUE = "batch.chunks.replies";

    @Bean
    public DirectChannel requestsToWorkers() {
        return new DirectChannel();
    }

    @Bean
    public QueueChannel repliesFromWorkers() {
        // Demo: in-memory PollableChannel; does not yet provide durable replies.
        return new QueueChannel(256);
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<Long> eventIdReader(
            DataSource dataSource,
            @Value("#{jobParameters['upperBoundExclusive']}") Long upperBoundExclusive) {

        if (upperBoundExclusive == null || upperBoundExclusive <= 1L) {
            throw new IllegalArgumentException("Invalid upperBoundExclusive");
        }

        return new JdbcCursorItemReaderBuilder<Long>()
                .name("eventIdReader")
                .dataSource(dataSource)
                .sql("SELECT event_id FROM import_event "
                    + "WHERE event_id >= 1 AND event_id < ? "
                    + "ORDER BY event_id")
                .preparedStatementSetter(
                        ps -> ps.setLong(1, upperBoundExclusive))
                .rowMapper((rs, rowNum) -> rs.getLong("event_id"))
                .saveState(true)
                .build();
    }

    @Bean
    public TaskletStep remoteChunkManagerStep(
            RemoteChunkingManagerStepBuilderFactory factory,
            JdbcCursorItemReader<Long> eventIdReader,
            @Qualifier("requestsToWorkers") DirectChannel requests,
            @Qualifier("repliesFromWorkers") QueueChannel replies) {

        return factory.<Long, Long>get("remoteChunkManagerStep")
                .chunk(100)
                .reader(eventIdReader)
                .outputChannel(requests)
                .inputChannel(replies)
                .throttleLimit(8)
                .maxWaitTimeouts(40)
                .build();
    }

    @Bean
    public Job importEventJob(
            JobRepository jobRepository,
            @Qualifier("remoteChunkManagerStep") TaskletStep managerStep) {

        return new JobBuilder("importEventJob", jobRepository)
                .start(managerStep)
                .build();
    }

    @Bean
    public IntegrationFlow managerRequestsToJms(
            ConnectionFactory connectionFactory,
            @Qualifier("requestsToWorkers") DirectChannel requests) {

        return IntegrationFlow.from(requests)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination(REQUEST_QUEUE))
                .get();
    }

    @Bean
    public IntegrationFlow jmsRepliesToManager(
            ConnectionFactory connectionFactory,
            @Qualifier("repliesFromWorkers") QueueChannel replies) {

        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination(REPLY_QUEUE))
                .channel(replies)
                .get();
    }
}
```

### 5.2. Analyzing the wired APIs

| Call | Meaning |
| --- | --- |
| `factory.<Long, Long>get("remoteChunkManagerStep")` | Creates a manager builder wired with `JobRepository` and the transaction manager |
| `.chunk(100)` | Up to 100 items sent per chunk, except possibly the final chunk |
| `.reader(eventIdReader)` | Selects the manager's single reader; state is checkpointed per `StepExecution` |
| `.outputChannel(requests)` | Selects the channel for sending `ChunkRequest`s to middleware |
| `.inputChannel(replies)` | Selects the `PollableChannel` from which the manager retrieves `ChunkResponse`s from workers |
| `.throttleLimit(8)` | Limits the number of pending chunk requests; provides backpressure |
| `.maxWaitTimeouts(40)` | Caps **the number of wait timeouts without a reply at the end of the step**, not automatically 40 seconds |
| `Jms.outboundAdapter` | Sends messages from the Spring Integration channel to the request queue |
| `Jms.messageDrivenChannelAdapter` | Listens on the reply queue and feeds messages into the Spring Integration channel |

Important point: the manager builder **provides `ChunkMessageChannelItemWriter` itself**. Do not call `.writer(customWriter)` on that builder; this method on `RemoteChunkingManagerStepBuilder` does not support replacing the writer like a standard chunk step. Business `ItemProcessor` and `ItemWriter` normally live on the workers.

`@StepScope` gives the reader isolated state per execution and resolves `upperBoundExclusive` at runtime. In this example, IDs are read in ascending order; workers updating the `processed` column **do not alter the filter condition**. Still, real applications must lock/snapshot the source if IDs could be inserted or deleted within the active range.

`QueueChannel(256)` is a concise choice to illustrate the reply channel because the manager builder requires a `PollableChannel`. It is **not a complete reply-recovery solution if the JVM crashes**; Section 9 explains how to evaluate that risk.

### 5.3. Logical flow inside the manager, message by message

```text
Batch reader
  -> ChunkMessageChannelItemWriter
      -> requestsToWorkers (DirectChannel)
          -> JMS outbound adapter
              -> batch.chunks.requests (broker)

batch.chunks.replies (broker)
  -> JMS message-driven inbound adapter
      -> repliesFromWorkers (QueueChannel)
          -> ChunkMessageChannelItemWriter receives result
              -> StepContribution / StepExecution status
```

Spring Integration is responsible for connecting message endpoints; Spring Batch Integration is responsible for matching replies to their corresponding chunks. Do not create an alternative reply flow that bypasses `ChunkResponse` and the correlation metadata Batch Integration requires.

## 6. Worker example: Spring Integration processing ChunkRequest

The worker application **does not need to launch a Batch Job per chunk**. It starts a listener on the request queue, processes messages, and publishes replies. Multiple instances with the same configuration can be deployed to compete for work.

### 6.1. Configuring a worker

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

@Configuration
@EnableIntegration
public class WorkerIntegrationConfig {

    private static final String REQUEST_QUEUE = "batch.chunks.requests";
    private static final String REPLY_QUEUE = "batch.chunks.replies";

    @Bean
    public DirectChannel requestsFromManager() {
        return new DirectChannel();
    }

    @Bean
    public DirectChannel repliesToManager() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow jmsRequestsToWorker(
            ConnectionFactory connectionFactory,
            @Qualifier("requestsFromManager") DirectChannel requests) {

        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination(REQUEST_QUEUE))
                .channel(requests)
                .get();
    }

    @Bean
    public ItemWriter<Long> markProcessedWriter(
            JdbcTemplate jdbcTemplate,
            PlatformTransactionManager transactionManager) {

        TransactionTemplate transaction = new TransactionTemplate(transactionManager);
        return chunk -> transaction.executeWithoutResult(status -> {
            List<Object[]> args = chunk.getItems().stream()
                    .map(id -> new Object[] { id })
                    .toList();
            jdbcTemplate.batchUpdate(
                    "UPDATE import_event SET processed = TRUE "
                    + "WHERE event_id = ? AND processed = FALSE", args);
        });
    }

    @Bean
    public IntegrationFlow remoteChunkWorkerFlow(
            @Qualifier("requestsFromManager") DirectChannel requests,
            @Qualifier("repliesToManager") DirectChannel replies,
            ItemWriter<Long> markProcessedWriter) {

        return new RemoteChunkingWorkerBuilder<Long, Long>()
                .itemWriter(markProcessedWriter)
                .inputChannel(requests)
                .outputChannel(replies)
                .build();
    }

    @Bean
    public IntegrationFlow workerRepliesToJms(
            ConnectionFactory connectionFactory,
            @Qualifier("repliesToManager") DirectChannel replies) {

        return IntegrationFlow.from(replies)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination(REPLY_QUEUE))
                .get();
    }
}
```

`RemoteChunkingWorkerBuilder` builds an `IntegrationFlow` with `ChunkProcessorChunkHandler` as a service activator: it takes the request, invokes the processor/writer, and sends a `ChunkResponse`. If `itemProcessor(...)` is not provided, the builder uses a pass-through mechanism. When data transformation is needed, add an appropriate `.itemProcessor(...)` before `.itemWriter(...)`.

The example writer uses `TransactionTemplate` to update a chunk within **one DB transaction**. `JdbcTemplate` can be shared across threads once configured, but a processor/writer with per-chunk mutable state must not be an uncontrolled mutable singleton. Writing state with `WHERE processed = FALSE` reduces the effect of reprocessing the same ID; for operations like crediting/debiting balances or calling external APIs, a fuller idempotency mechanism is required.

### 6.2. When running more workers

A single request queue is consumed by multiple worker instances using **competing consumers**. Each time the broker dispatches a request, one worker receives it; faster workers tend to pull more chunks. In practice, distribution still depends on broker dispatch policies, prefetch, and concurrency, so exact equal chunk counts per worker are not guaranteed.

Worker instances must use **the same message contract version**; worker/consumer counts must be bounded by CPU, threads, memory, DB connection pool, and target-system latency. If the source reader or broker is already the bottleneck, adding workers may not improve throughput.

### 6.3. Keeping worker modules independent of Batch metadata

A remote chunking worker only needs to receive a request, run its logic, and send a response. Unlike remote partitioning, each request does not correspond to a managed worker `StepExecution`. The manager holds `JobRepository` and aggregates `READ_COUNT`/`WRITE_COUNT` from replies. If you need per-worker observability, rely on structured logs, metrics, and audits rather than expecting one `BATCH_STEP_EXECUTION` row per chunk.

## 7. Message contract: payload, serializer, and correlation

### 7.1. Do not lose `ChunkRequest`/`ChunkResponse`

Before crossing the adapter, the manager wraps `ChunkRequest<Long>` inside a Spring Integration message. Once the worker finishes, `ChunkResponse` comes back. This is **Spring Batch Integration's internal protocol**; the manager uses the response content to determine which chunk was processed and to aggregate `StepContribution`.

If you need to log, attach a trace ID, or convert formats to traverse a broker, preserve all required data. Do not arbitrarily convert a `ChunkRequest` payload into a JSON string without a symmetric converter and feed it straight into the worker builder.

Contract conditions that must align:

| Element | Constraint |
| --- | --- |
| Item type | Items/DTOs have compatible structure and schema across manager and workers |
| Chunk request/response | Both sides use compatible versions of `spring-batch-integration` |
| Serializer/converter | What the sender encodes must decode identically on the receiver, and vice versa |
| Headers | Preserve correlation/sequence headers used by the flow |
| Size | Chunks stay within message size limits, broker memory/disk limits, and timeouts |
| Reliability | Critical messages need persistent delivery, ACK/redelivery, and recovery policies |

In Spring Batch 5.x, chunk message classes support serialization. Demos using JMS `ObjectMessage` can work when items are serializable and converters match. However, Java object deserialization depends on classpath/version and carries security risks if a broker accepts untrusted messages. Production systems should use **a versioned/schema-defined codec**, restrict allowed deserializable types, and test rolling deployments before upgrading workers.

### 7.2. Spring Integration headers differ from JMS headers

Spring Integration's `correlationId` and JMS's `JMSCorrelationID` are **not necessarily the same value or automatically mapped symmetrically**. In addition, some flows use `sequenceNumber`/`sequenceSize` for message aggregation. Inspect mappers on both sides:

```text
Manager output channel:
  payload = ChunkRequest
  headers = correlationId, sequenceNumber, sequenceSize, ...
      ↓
JMS outbound converter/header mapper
      ↓
Broker message
      ↓
JMS inbound converter/header mapper
      ↓
Worker input channel:
  payload is still ChunkRequest
  headers needed for routing/correlation are still intact
```

The reply path must preserve equivalent metadata in the reverse direction. In Spring Integration 6.x, `DefaultJmsHeaderMapper` generally maps user properties appropriately; starting in **Spring Integration 7.0.6+**, inbound user property mapping changed, so Spring Batch documentation requires explicitly allowlisting `correlationId`, `sequenceNumber`, and `sequenceSize` (or allowing headers per policy). If these headers are lost, the reply handler may fail with `Null correlation not allowed` or wait until timeout.

More important than specific header names is **inspecting actual messages after they pass through the adapter** on your exact version stack. Whenever changing a message converter, transformer, router, or bridge, verify both payload type and headers; a flow that unintentionally strips or rewrites headers can break reply correlation.

### 7.3. A shared reply queue across multiple managers is risky

If two managers are running two different jobs and subscribe to the same reply queue as competing consumers, manager A may **consume/ACK** a `ChunkResponse` belonging to manager B. A correlation field inside the payload does not make the broker route to the right consumer unless you have a matching **selector/router**.

A safer operational pattern is routing responses per manager/run—for instance, using separate reply destinations or a tested router/selector layer. When sharing one queue, you must also handle late responses arriving after an earlier job has restarted or ended.

## 8. Reliability between Spring Integration and JMS

### 8.1. When a worker receives the same message again

Middleware can redeliver a request when a listener throws an exception, a session rolls back, a consumer crashes, or an ACK is lost. For example:

```text
Manager sends ChunkRequest #42
Broker delivers #42 to Worker A
Worker A writes to DB and COMMITS
Worker A crashes before JMS ACK / publishing reply
Broker redelivers #42 to Worker B
Worker B reprocesses the same #42
```

**“One consumer receives one delivery”** does not mean **“business logic executes once across all failures.”** `TransactionTemplate` in the example guarantees the worker's DB transaction, not that the DB commit and JMS ACK/reply commit atomically together.

| Failure timing | What can happen | Protection layer |
| --- | --- | --- |
| Manager sends request before broker persists it | Request is not guaranteed to be processed | Persistent delivery, transaction/commit boundaries, and reader restart |
| Worker crashes before DB commit | DB rolls back; broker may redeliver request | Bounded retries, stable reader/input |
| Worker commits DB then crashes before reply/ACK | Message is redelivered even though DB already changed | Idempotency key + constraints + audit |
| Reply enters manager's in-memory `QueueChannel` then manager crashes | Reply may be lost after broker ACK | Durable reply path and reconciliation |
| Manager times out while worker is still running | DB write may finish after manager reports failure | Reasonable timeouts and state checks before replaying |

### 8.2. Idempotency by logical work unit

When a worker only sets a flag `processed = TRUE`, adding `WHERE processed = FALSE` typically prevents repeated updates after success. For **non-idempotent** actions such as debiting funds, generating invoices, sending notifications, or incrementing totals, a stable business identifier is required:

```sql
CREATE TABLE processed_operation (
    batch_run_id VARCHAR(100) NOT NULL,
    event_id BIGINT NOT NULL,
    operation_type VARCHAR(30) NOT NULL,
    PRIMARY KEY (batch_run_id, event_id, operation_type)
);
```

Within the **same DB transaction** as the business mutation, the worker inserts the key `(batchRunId, eventId, operationType)`; it executes the mutation only when the key has not yet been recorded. Exact insert-if-absent syntax depends on the database, and two consumers racing on the same operation key must be guarded by a real unique constraint.

`JMSMessageID` should not be the sole idempotency key: the manager can recreate requests on restart, generating new transport message IDs for the same logical work. If the worker also publishes messages or calls APIs outside the DB transaction, add a transactional outbox and target-system idempotency.

### 8.3. ACK, transactions, and error channels

An inbound message-driven adapter typically relies on a `MessageListenerContainer`. Transacted/ACK session configuration must match how the flow handles exceptions. Suppose a worker throws an uncommitted DB error:

- If the exception propagates back up to the container, the JMS session can roll back and the message is redelivered per broker policy.
- If an error flow **swallows the exception** and reports completion, the container may ACK/commit the delivery even though the business step failed.
- If the DB commit succeeds but the outgoing JMS reply fails, the DB itself does not roll back unless coordinated via a matching transaction; you must cover that failure window with idempotency and reconciliation.

Do not assume simply adding `@Transactional` to a Java method makes JMS, the DB, and Spring Batch metadata join **one atomic transaction**. If you require spanning multiple resources atomically, you need a compatible distributed/JTA-XA transaction architecture and must accept its operational cost; many systems choose at-least-once delivery plus verified idempotency instead.

### 8.4. Avoiding reply ACKs before durable storage

In the example, the inbound reply adapter places messages into an in-memory `QueueChannel`. Once the broker considers a reply consumed before the manager polls it, a JVM crash can lose the reply. To meet production recovery goals, evaluate one of these options:

1. A reply channel backed by a durable message store or polling directly from middleware, if supported by your version and lifecycle-tested.
2. Consumer transaction/ACK configuration such that responses are not removed from the broker before a durable processing point.
3. A replay/reconciliation strategy if workers already committed but the manager missed replies.
4. Isolating reply destinations per manager/run or ensuring selectors/routers route replies strictly to the rightful consumer.

No single channel adapter setting turns the entire pipeline into exactly-once across all crashes and network partitions. Recovery guarantees must be tested on your real broker/JVM/DB stack.

### 8.5. Retries, timeouts, and dead-letter queues

There are at least three levels to distinguish:

- Retries on the **Spring Batch manager** when reading/sending chunks or handling results per step policy.
- Retries/recovery on the **worker** when processor/writer fails.
- **Broker redelivery** when a JMS delivery is rolled back, disconnected, or unACKed.

If all three levels retry without bounds, a transient DB outage can trigger a retry storm. Set clear limits, backoff, and a DLQ; permanent data errors such as malformed schemas should be quarantined for investigation. Include `jobExecutionId`, chunk ID, attempt count, and failure cause in logs while avoiding sensitive payloads.

The manager's `maxWaitTimeouts` is **a count of wait intervals at step end**, not a number of seconds. Actual elapsed wait time also depends on `MessagingTemplate`'s receive timeout and adapter/broker latency. A timeout indicates the manager does not yet know the outcome—it **does not prove** workers have not committed data.

## 9. Restarts, checkpoints, and stable data

Because the manager still reads the input, reader restartability is critical. With `JdbcCursorItemReader`, `saveState(true)` persists state in `StepExecutionContext` alongside Batch's transaction/chunk commits; when restarting the same `JobInstance`, the manager uses metadata to resume according to framework mechanics.

However, checkpoints do not automatically freeze the **set of records** if the application still allows source mutations. For instance, `SELECT ... WHERE processed = FALSE ORDER BY event_id` changes its result set as workers update `processed`, easily causing skipped or duplicated items on reader or job restart.

Design rules:

- Fix **identifying JobParameters**, a cutoff watermark, or a manifest so the input domain stays stable.
- Keep ordering and data mapping identical across restarts; do not alter sources, schemas/serialization, or item semantics while a job is running.
- Do not arbitrarily change chunk size, request-generation logic, or converter versions between a failed run and its restart while old requests/replies are still sitting in the broker.
- Tie operation keys to logical work units, because recreated chunk requests may carry different transport message IDs.
- When stale requests/replies exist, decide explicitly whether to replay, deduplicate, quarantine, or clean up based on verified `JobInstance` state; avoid deleting messages manually without reconciling the DB first.
- Ensure a job is never marked completed just because the request queue is empty; chunk results must be received and aggregated according to the Batch Integration protocol.

## 10. Performance tuning based on real resources

### 10.1. Where bottlenecks can exist

| Stage | Common bottleneck | Metrics to measure |
| --- | --- | --- |
| Manager reader | Slow SQL, missing indexes, I/O, or single-threaded reading limit | `READ_COUNT`/s, DB read latency, CPU |
| Chunk serialization | Oversized items, complex class graphs, high GC | Bytes/message, serialization time, GC pauses |
| Broker/network | Queue backlog, disk quota, throughput, or slow ACKs | Ready/unacked counts, publish rate, consume rate, broker disk |
| Worker processor | CPU, external HTTP/DB calls, internal locks | Chunk latency, busy ratio, p95 service latency |
| Worker writer | Connection pool, index updates, lock contention | DB connection wait, TPS, deadlocks/rollbacks |
| Reply path | Broken correlation, non-durable reply channel, timeouts | Pending replies, mismatched responses, timeout count |

Adding more workers only helps when aggregate processing/writing speed is still the limiting factor and other stages have spare headroom. If the manager reader only emits 800 items/sec, adding workers capable of 5,000 items/sec in theory cannot generate more input.

### 10.2. Intuitive throughput formula

Let `R_m` be manager speed (items/s), `R_w` be total worker capacity, `R_q` be transport throughput expressed in items/s, and `R_d` be database/downstream capacity:

\[
R_{\text{job}} \lesssim \min(R_m, R_w, R_q, R_d)
\]

Suppose the manager reads `1,500 items/s`, there are four workers each processing `300 items/s`, the broker handles `2,000 items/s`, and the DB allows `900 items/s`:

\[
R_{\text{job}} \lesssim \min(1500,1200,2000,900)=900
\]

Increasing workers from four to eight without scaling DB capacity still caps theoretical max throughput near `900 items/s`. In practice, actual throughput may be even lower due to network, serialization, locking, and chunk-size skew.

### 10.3. Chunk size, pending limit, and worker count

With `1,000,000` items:

| Chunk size | Expected requests | Trade-off |
| --- | ---: | --- |
| 10 | 100,000 | More load-balancing granularity; high messaging overhead |
| 100 | 10,000 | Reasonable starting point for benchmarking |
| 1,000 | 1,000 | Fewer requests; large payloads, high replay cost |
| 10,000 | 100 | Risk of long processing tails and broker rejecting oversized messages |

The request count is roughly `ceil(totalItems / chunkSize)`. But chunk size is not just item count: if one item is around 40 KB, a 1,000-item chunk is already roughly 40 MB before serialization overhead; measure actual byte sizes and broker message limits.

When tuning:

1. Measure a baseline with one worker and one chunk size, recording read, send, process, write, and total job times.
2. Scale workers 1 → 2 → 4 → 8, comparing throughput and DB wait times on the same input snapshot.
3. Holding worker count steady, adjust chunk size moderately to balance request overhead against latency/replay cost.
4. Tune `throttleLimit` so enough pending requests keep workers busy without unbounded queue and memory growth.
5. Measure broker prefetch/consumer credit; a slow worker holding many unACKed messages can starve fast workers.
6. Choose the configuration based on **total job completion time, accuracy, and recoverability**, not just chunks/sec.

The manager's in-memory `QueueChannel` also has a capacity. If the inbound adapter pushes replies into a full channel, it may block or error depending on flow configuration; monitor how fast the manager drains replies and do not treat in-memory buffers as infinite.

## 11. Testing remote chunking via Spring Integration

### 11.1. Happy path with multiple workers

Prepare 250 `import_event` rows with IDs 1–250 and `processed = FALSE`. Start the broker, manager, and two workers sharing the two configured queues. Use identifying parameter `upperBoundExclusive = 251` and chunk size `100`.

Key expectations:

- The manager reads exactly **250 items** and produces three chunks of 100, 100, and 50 items.
- The two workers may process chunks in different orders and distributions; **do not assert that each worker receives the exact same chunk count**.
- The manager receives all replies of the expected type correlated to the right `StepExecution`; the job transitions to `COMPLETED`.
- `import_event` has exactly 250 rows with `processed = TRUE`, and no events outside the input domain are updated.
- No orphaned requests/replies belonging to the job remain stuck after reconciling results.

Do not assert `WRITE_COUNT` strictly from `UPDATE` row counts alone: the writer reports `StepContribution` and statistics depending on `ItemWriter` logic; check both metadata and database state. Using `UPDATE ... WHERE processed = FALSE` can cause a replay to update 0 rows even though the chunk was received and processed.

### 11.2. Contract testing at adapter boundaries

A useful test is observing or intercepting messages in a controlled way at four points:

```text
A. requestsToWorkers (manager before adapter)
B. requestsFromManager (worker after adapter)
C. repliesToManager (worker before adapter)
D. repliesFromWorkers (manager after adapter)
```

At A and B, verify the payload decodes to the expected `ChunkRequest<Long>`; at C and D, verify `ChunkResponse`. For each pair, verify sequence metadata, execution identity, and correlation headers used by the implementation. If logging, only log chunk/trace IDs and payload sizes—avoid printing personal data.

### 11.3. Rehearsing each failure window

| Scenario | How to test in a test environment | Outcome to prove |
| --- | --- | --- |
| Worker fails **before** DB commit | Intentionally throw an exception inside the writer | DB rolls back; request is retried/redelivered within bounds |
| Worker fails **after** DB commit | Kill worker before JMS reply/ACK | Request replay produces no duplicate side effects |
| Broker disconnects | Drop broker connection while requests are in-flight | Message recovery, reconnect, timeouts, and DLQ follow policy |
| Manager crashes with pending replies | Stop JVM after inbound reply arrives, before manager polls | Reply path/reconciliation neither marks a “false success” nor loses work |
| Poison payload | Send a malformed-schema message to the test queue | Bounded redelivery, DLQ routing, clear logs and alerts |
| Two managers running concurrently | Run two jobs sharing real reply infrastructure | Neither manager steals/ACKs another run's replies |
| Skewed workload | Worker A runs 5x slower than Worker B | Broker still routes most chunks to the ready worker without abnormal long-tail stalls |
| Restart same `JobInstance` | Force job failure, then restart with fixed input | No lost progress or duplicated effects; stale messages handled properly |

Do not just check “a reply arrived”: **verify the final business data**, because a worker can commit and then lose the reply.

### 11.4. Reading metadata and metrics

Reference query against the standard Spring Batch metadata schema:

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

Combine with middleware dashboards:

- `requests published/s`, `requests delivered/s`, ready, unacked, and redelivered counts.
- `replies published/s`, pending replies, wrong-correlation replies, and timeout counts.
- Latency from send → worker start, worker processing, worker commit → manager receiving reply.
- Manager and worker CPU/GC/memory; database connection waits, lock waits, and TPS.
- Committed operation keys, rejected duplicates, DLQ count, and distinct target items.

An **unacked** message is still unfinished work, even if the dashboard's “ready queue depth” is 0. Likewise, an empty reply queue does not prove the manager has received and durably recorded every result.

## 12. Configuration troubleshooting table

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Manager sends requests but workers never run | Wrong JMS queue, inactive listener, ACL/network/broker issue | Verify destinations on both adapters, consumer registration, connectivity |
| Worker receives requests but never invokes writer | Wrong `inputChannel`, unregistered flow, converter failure | Inspect `IntegrationFlow`, payload type, handler, and error channel |
| Manager receives no replies even though workers wrote data | Wrong reply destination, inactive inbound adapter, reply ACKed into RAM | Trace reply path from worker output to manager `PollableChannel` |
| `Null correlation not allowed` or replies fail to correlate | Correlation headers stripped by mapper/transformer | Check payload, `correlationId`, `sequenceNumber`, `sequenceSize` per version |
| Many workers running yet job stays slow | Manager reader, broker, serialization, or DB is the bottleneck | Measure each stage; tune chunk size, pending limit, and worker count |
| Duplicate DB data after worker crash | JMS redelivery combined with non-idempotent side effects | Unique constraints, operation ledger, transactional outbox |
| Two concurrent managers hang waiting | Competing consumers on shared reply queue stealing each other's runs | Use per-run/manager reply queues or strict selectors/routers |
| Many replies arrive and overflow manager channel | Small `QueueChannel` capacity, slow manager consumption | Measure reply rate; design durable channels and backpressure |
| Job restart misses or duplicates items | Changing input set/ordering, incompatible checkpoints | Fix snapshot/watermark and identifying parameters |
| Messages fail to deserialize | Manager/worker class, converter, or schema/version mismatch | Contract testing, compatible rollouts, type allowlists |
| Poison message loops infinitely | Missing redelivery limits or error flow swallowing exceptions | Bounded retries, backoff, DLQ, and alerting |

## 13. When to use and not use remote chunking?

| Context | Usually sensible approach | Reason |
| --- | --- | --- |
| Fast reader, heavy process/write, moderate items | **Remote chunking** | Workers share load dynamically per chunk; manager focuses on reading |
| Data source splittable by file/range and each worker can read itself | **Remote partitioning** | Smaller messages; avoids making manager a reader bottleneck |
| Single machine has spare CPU, I/O, memory and simple workers | **Multi-threaded step / local partitioning** | Fewer moving parts to operate |
| Independent steps can run concurrently within one job | **Parallel steps** | Clean separation of business branches managed by Spring Batch flow |
| Items too large or network constrained | Move compute closer to data or partition at source | Avoid serializing/shipping full payloads through the broker |
| Strict correctness required for non-DB side effects | Add idempotency/ledger/outbox/reconciliation | Broker queues do not provide cross-system exactly-once |

Spring Integration is helpful when you want to **decouple chunk-processing protocol from middleware**. Switching brokers can swap adapters and routing configuration, but never skip testing serialization, correlation, ordering, ACKs, and durability because each technology has distinct operational semantics.

## 14. Pre-production design checklist

- [ ] Real bottleneck confirmed in processing/writing; manager reader has sufficient speed.
- [ ] `ChunkRequest`/`ChunkResponse` use matching versions and strictly managed serializers.
- [ ] Manager has request `MessageChannel` and reply `PollableChannel` wired properly.
- [ ] Worker `IntegrationFlow` registers inbound adapter, handler, and outbound adapter properly.
- [ ] Requests use a queue with competing consumers; do not broadcast the same chunk to every worker.
- [ ] Replies route strictly to the right manager/run, preserving correlation headers and crash recovery.
- [ ] JMS persistent delivery, listener ACK/transactions, redelivery/backoff, DLQ, and quotas are explicit.
- [ ] Worker processors/writers are thread-safe for the consumer count; DB pools are not overloaded.
- [ ] Side effects use idempotency/ledger/outbox; worker crash after DB commit has been tested.
- [ ] Manager input uses watermarks/snapshots and safe checkpoints across restarts.
- [ ] `chunkSize`, `throttleLimit`, consumer count, and prefetch are tuned via benchmarks.
- [ ] End-to-end metrics, queue backlog alerts, DLQ monitoring, timeouts, and data reconciliation are in place.

## 15. Takeaways

**Spring Batch Integration** provides the mechanism to split a chunk step into a data-reading manager and remote processing/writing workers; **Spring Integration** provides channels and flows connecting both sides to JMS or other middleware. A working setup requires **two message paths**: requests from manager to workers, and responses from workers back to manager.

Sustainable scaling depends not just on worker count, but also on reader speed, message size, broker/network, transactions, correlation, idempotency, restarts, and observability. Once the message contract and failure recovery are properly designed, you can scale workers according to measured throughput and actual resources while keeping data correctness under control.

### Official references

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing / Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html).
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilderFactory](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilderFactory.html).
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html).
- [Spring Integration Reference — Message Channel Adapter](https://docs.spring.io/spring-integration/reference/channel-adapter.html).
- [Spring Integration Reference — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html).
