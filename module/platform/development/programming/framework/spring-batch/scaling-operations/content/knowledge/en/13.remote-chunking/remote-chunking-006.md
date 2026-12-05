# Load Balancing via Eager Consumers in Spring Batch Remote Chunking

## 1. What Are Eager Consumers and Why Do They Help Balance Load?

In **remote chunking**, the manager reads data, groups items into chunks, and dispatches processing requests to middleware. Multiple workers running in separate processes listen to the same work queue. When listeners are **ready to pull and process new work as soon as they can** (*eager consumers*), chunks are dynamically shared across workers, giving faster workers the opportunity to process more work than slower ones.

Spring Batch describes this advantage in *Scaling and Parallel Processing*: items are split dynamically and middleware distributes the work; if listeners are eager consumers, load balancing happens naturally. A critical prerequisite is that the middleware provides appropriate durable send/receive semantics and that each **delivery of a message** reaches only one consumer.

**Eager consumer does not mean turning prefetch up as high as possible.** In this lesson, *eager* describes a worker actively ready to consume work whenever idle. *Prefetch*, by contrast, describes how many messages the broker/client pre-dispatches to a consumer. If a slow worker buffers many messages due to prefetch, faster workers can starve for work, degrading load balance.

This lesson belongs to the **Remote Chunking** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is to learn how to scale Spring Batch for large data volumes through parallel and distributed patterns while still measuring bottlenecks accurately, preserving thread safety, handling retry/restart, and sizing configurations to real resources.

After this lesson, you will be able to:

- Distinguish **eager consumer**, **competing consumer**, **prefetch**, and **concurrency**.
- Explain why a shared queue enables faster workers to pick up more chunks.
- Configure a Spring Batch 5.2 and Spring Integration JMS manager/worker setup for dynamic distribution.
- Tune chunk size, in-flight limits, prefetch, and consumer counts from real measurements.
- Design for worker crashes, request redelivery, lost replies, and job restarts.

> **Version scope:** Java examples use Spring Batch **5.2.x**, Spring Integration **6.x**, Java 17, and JMS with `jakarta.jms`. APIs in newer versions may change; consult the Javadoc for your exact version before applying.

## 2. Why Does a Shared Queue Let Workers Self-Balance Load?

Suppose a system has 4 workers processing one million records. If partitioned statically into four sets of 250,000 records each, one slow worker can hold up the entire job even after fast workers finish.

In remote chunking, the manager breaks data into many small chunks—say 100 items/chunk—and sends them into **one logical work queue**. Each worker is a competing consumer pulling requests. Once done and ready again, a worker pulls another request from the queue. The manager never needs to pre-assign "items 1–1000 belong to Worker A, 1001–2000 to B."

```mermaid
flowchart LR
    R["Manager: ItemReader"] --> C["Build ChunkRequest C01, C02, C03..."]
    C --> Q[("Shared request queue")]
    Q -->|"available consumer"| A["Worker A · fast"]
    Q -->|"available consumer"| B["Worker B · medium"]
    Q -->|"available consumer"| D["Worker C · slow"]
    A --> QR[("Reply queue")]
    B --> QR
    D --> QR
    QR --> M["Manager: receive ChunkResponse"]
    M --> DONE["Update StepExecution state"]
```

Each `ChunkRequest` typically carries the read items plus sequence/step metadata required for workers to process and return a `ChunkResponse`. A single queue delivery must never be broadcast to every worker, because that would risk writing the same chunk multiple times.

### Example of a Possible Processing Schedule

Suppose there are 14 independent chunks. A is fast, B is medium, and C is slow; a plausible schedule is:

| Worker | Completed Chunks | Total |
| --- | --- | ---: |
| A | C01, C04, C06, C08, C10, C12, C13, C14 | 8 |
| B | C02, C05, C09, C11 | 4 |
| C | C03, C07 | 2 |
| **Total** | **14 chunks** | **14** |

This is only an **illustrative schedule**, not a fixed partitioning algorithm in Spring Batch or a JMS guarantee. Actual ordering depends on when listeners start pulling, per-worker speed, prefetch/credit, network conditions, broker dispatch policies, message priority, and redelivery. Never write a test asserting that Worker A must receive exactly eight chunks.

### Related but Distinct Concepts

| Concept | Meaning | Consequence |
| --- | --- | --- |
| **Eager consumer** | Worker/listener ready to pull more work whenever capable | Idle workers do not sit waiting for manual assignment |
| **Competing consumers** | Multiple consumers listening to the same queue, competing for requests | Each delivery of a request goes to one consumer |
| **Prefetch / consumer credit** | Number or byte volume of messages a broker can pre-dispatch | Excessive prefetch lets slow workers hoard requests |
| **Concurrency** | Number of consumers/sessions/threads processing simultaneously | Bounded by CPU, DB pool, memory, and downstream systems |
| **Chunk size** | Number of items typically sent per request | Governs granularity of work distribution |
| **In-flight / pending limit** | Number of unresolved requests the manager allows | Creates backpressure and bounds backlog |

"Automatic load balancing" here means **balancing work according to consumption readiness**, not guaranteeing equal chunk counts, equal record counts, or equal CPU time per worker.

## 3. Request/Reply Lifecycle and Responsibility Boundaries

1. The manager executes a Spring Batch `Step` with an `ItemReader` and a specialized `ChunkMessageChannelItemWriter`. The reader produces a deterministic sequential stream of items.
2. The writer packages a chunk into a `ChunkRequest`, attaches identifying metadata, and sends it through the Spring Integration output channel.
3. The middleware adapter publishes the request onto the broker queue. The broker delivers the request to a consumer per its dispatch policy.
4. The worker processes items using `ItemProcessor` (if present), `ItemWriter`, and appropriate transactions, then sends `ChunkResponse` back to the reply queue/channel.
5. The manager collects replies and statistics to determine step status, tracking outstanding requests and wait times.

| Component | What It Controls | What It Does Not Control |
| --- | --- | --- |
| Manager | Input reading, chunk size, pending request limit | Does not pre-select a specific worker for each chunk |
| Spring Batch Integration | `ChunkRequest`/`ChunkResponse` protocol, result aggregation | Does not automatically merge DB and JMS into a shared transaction |
| Broker/adapter | Queues, delivery, ACK, prefetch, redelivery | Does not know whether business side effects committed |
| Worker | Processing/writing items and replying, bounded by node capacity | Cannot migrate an in-progress chunk to another node on its own |
| Database/downstream | Transactions, locks, and business outcomes | Does not prove each JMS message was delivered only once |

In remote partitioning, the manager splits **data ranges** and workers typically read their own slices. Remote chunking instead ships **already-read items** over middleware. If the reader is the major bottleneck, adding eager consumers will not speed up the item stream.

## 4. Why Do Eager Consumers Still Balance Unevenly Sometimes?

### 4.1. The Worker Is Not Actually Free to Pull More

A worker may be blocked on a connection pool, waiting on I/O, or chewing through a heavy chunk. It cannot take the next chunk immediately if its listener is single-threaded and synchronous. Opening more consumers inside the same JVM increases concurrency but also increases contention if the DB is already saturated.

### 4.2. Excessive Prefetch: "Work Hoarding" on a Slow Consumer

With some brokers, requests are pushed into a consumer's client buffer before the worker begins processing. Suppose a queue has 20 requests; the broker pre-dispatches 8 messages to Worker C (slow) and 8 to Worker A (fast). Worker A finishes its 8 requests first yet cannot touch the messages already buffered at C. This is **prefetch hoarding**, not Worker C intentionally hogging work.

```text
Broker queue:  [C17] [C18] [C19] [C20]
Worker A:     (finished C01..C08)            -> idle
Worker C:     [C09..C16 prefetched]          -> processing C09 very slowly

Result: A cannot take C10..C16 if those messages were already
dispatched/buffered at C and the broker has not reclaimed or redelivered them.
```

That is why you must measure **ready messages** separately from **dispatched/unacknowledged messages**. A queue depth of 0 **does not** prove no work remains; messages may have left the broker queue into consumer in-flight buffers.

### 4.3. Prefetch Is Broker-Specific Configuration

- In **ActiveMQ Classic**, *prefetch limit* typically expresses the **message count** the broker may push ahead to a consumer.
- In **ActiveMQ Artemis**, `consumerWindowSize` controls client-side buffer **bytes**; `0` disables client buffering to improve fairness around slow consumers, while `-1` allows unbounded buffering with memory risk. Exact settings depend on the client/protocol used.
- In other middleware, similar controls are called consumer credit, link credit, or QoS/prefetch count.

Keeping prefetch small keeps work available in the queue for fast workers, though it increases client-broker round-trips. Consequently, **there is no single universal optimum**: benchmark both fairness and overall throughput.

**Do not equate "eager" with "infinite prefetch."** Eager means ready to *pull* work; high prefetch means *pre-receiving many messages early*, which can cause imbalance.

### 4.4. Uneven Load and Oversized Chunks

Two chunks of 100 items each can differ drastically in cost: one writes to a single table, while another makes numerous external service calls. The broker cannot split an already-delivered chunk in half. Oversized chunks keep a slow worker tied up on a huge block of work; tiny chunks inflate serialization, round-trip, transaction, and metadata overhead.

### 4.5. Manager Does Not Supply Enough Requests

If the manager dispatches slowly or sets too low a pending limit, workers sit idle even when the queue works properly. Spring Batch 5.2 provides `RemoteChunkingManagerStepBuilder.throttleLimit(long)` to cap unresolved chunk requests; a value of `2` prevents 16 workers from having enough concurrent work. This is **backpressure**, not consumer count.

## 5. Estimating Load-Balancing Bounds

Let:

- `c`: chunk size (items/chunk);
- `r`: manager read rate (items/s);
- `\mu_i`: execution rate of worker `i` (chunks/s);
- `b`: middleware transfer capacity (items/s);
- `d`: final DB/downstream write capacity (items/s).

A steady-state upper bound estimate:

\[
R_{\mathrm{job}}
\lesssim
\min\left(r,\;c\sum_{i=1}^{n}\mu_i,\;b,\;d\right)
\]

For example: 100 items per chunk, three workers achieving 4, 2, and 1 chunks/s respectively; manager reads 1,200 items/s, broker handles 1,500 items/s, and DB writes at most 600 items/s. Theoretical worker capacity is `(4 + 2 + 1) × 100 = 700 items/s`, yet overall job throughput remains DB-capped at roughly **600 items/s** (likely lower in practice due to contention).

Another example: the manager pushes 10 requests/s into the queue while workers combined process only 7 requests/s. Without backpressure, sustaining that mismatch for 60 seconds builds a **backlog of roughly 180 requests**. That signals a need to adjust processing capacity, dispatch rate, or pending limits; raising prefetch does not eliminate the `10 − 7 = 3 requests/s` gap.

### Observing Per-Worker Distribution

If Worker A handles 8 chunks, B handles 4, and C handles 2 in the same interval, also inspect **busy time**, **per-chunk latency**, and **unacked message counts**. A worker completing fewer chunks while 100% busy may already be running at full capacity. Equalizing **message counts** across every worker is rarely the right goal.

Useful metrics:

| Metric | What to Understand |
| --- | --- |
| `chunk/s` and `item/s` per worker | Actual consumption capacity; watch smaller final chunks |
| `busy ratio`, CPU, GC, memory | Whether workers are utilizing resources effectively |
| `p50/p95/p99 chunk latency` | Time dispersion, stragglers, and tail latency |
| `ready / dispatched / unacked` | Work queued on broker vs. pre-delivered to consumers |
| `redelivery count`, `DLQ size` | Retry storms, poison messages, and idempotency risk |
| `pending requests` on manager | Backpressure and risk of manager waiting on replies |
| `DB connection wait` and lock wait | Write bottlenecks as worker count rises |
| `reply latency`/timeouts | Whether the manager receives complete, accurate replies |

## 6. Spring Batch 5.2 Configuration with Eager Consumers and JMS

This example uses Spring Integration JMS with two queues: `orders.chunk.requests` and `orders.chunk.replies`. Manager and worker are **two separate applications** connecting to the same broker. To scale load, start additional instances of the worker application without editing any "worker A, B, C" list in the manager.

Assume the source is `orders(id BIGINT PRIMARY KEY, processed BOOLEAN)`. The manager reads IDs in `[1, maxIdExclusive)`; workers mark `processed = TRUE`. The goal of the example is to illustrate wiring and dynamic chunk distribution rather than building a full production app.

### 6.1. Manager: Build Chunks and Dispatch Requests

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
public class EagerManagerConfig {
    private static final String REQUESTS = "orders.chunk.requests";
    private static final String REPLIES = "orders.chunk.replies";

    @Bean
    public DirectChannel chunkRequests() {
        return new DirectChannel();
    }

    @Bean
    public QueueChannel chunkReplies() {
        return new QueueChannel(128); // Demo only: in-memory
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<Long> orderIdReader(
            DataSource dataSource,
            @Value("#{jobParameters['maxIdExclusive']}") Long maxIdExclusive) {
        return new JdbcCursorItemReaderBuilder<Long>()
                .name("orderIdReader")
                .dataSource(dataSource)
                .sql("SELECT id FROM orders " +
                     "WHERE id >= 1 AND id < ? ORDER BY id")
                .preparedStatementSetter(ps -> ps.setLong(1, maxIdExclusive))
                .rowMapper((rs, rowNum) -> rs.getLong(1))
                .saveState(true)
                .build();
    }

    @Bean
    public TaskletStep remoteStep(
            RemoteChunkingManagerStepBuilderFactory factory,
            JdbcCursorItemReader<Long> orderIdReader,
            @Qualifier("chunkRequests") DirectChannel requests,
            @Qualifier("chunkReplies") QueueChannel replies) {

        return factory.<Long, Long>get("remoteStep")
                .chunk(100)
                .reader(orderIdReader)
                .outputChannel(requests)
                .inputChannel(replies)
                .throttleLimit(8)
                .maxWaitTimeouts(40)
                .build();
    }

    @Bean
    public Job orderJob(
            JobRepository jobRepository,
            @Qualifier("remoteStep") TaskletStep remoteStep) {
        return new JobBuilder("orderJob", jobRepository)
                .start(remoteStep)
                .build();
    }

    @Bean
    public IntegrationFlow managerToBroker(
            ConnectionFactory connectionFactory,
            @Qualifier("chunkRequests") DirectChannel requests) {
        return IntegrationFlow.from(requests)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination(REQUESTS))
                .get();
    }

    @Bean
    public IntegrationFlow brokerToManager(
            ConnectionFactory connectionFactory,
            @Qualifier("chunkReplies") QueueChannel replies) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination(REPLIES))
                .channel(replies)
                .get();
    }
}
```

How to read this configuration accurately:

1. `factory.<Long, Long>get("remoteStep")` creates the **manager step** builder; `.chunk(100)` groups items, `.outputChannel(...)` sends requests, and `.inputChannel(...)` receives results. The builder wires `ChunkMessageChannelItemWriter` on the manager.
2. `.throttleLimit(8)` limits the **number of unresolved chunk requests**, preventing flooding middleware with work. The number 8 is **not** eight workers or eight JMS consumers.
3. `.maxWaitTimeouts(40)` is the retry count for polling results at step completion, **not automatically equal to 40 seconds**. Each wait depends on the messaging template/gateway's receive timeout.
4. `orderIdReader` uses `@StepScope` and a job parameter fixing the input range. The manager reader needs deterministic ordering, checkpoints, and stable boundaries across restarts. Never let workers mutate a filter predicate that causes the active read set to shift unpredictably.
5. `QueueChannel(128)` is an **in-memory queue inside the manager**, not a broker JMS queue. If the inbound JMS adapter ACKs a reply and the manager JVM crashes before polling it, that reply can be lost. Production needs proper reply recovery/durability design.

In Spring Batch 5.2, `@EnableBatchIntegration` provides `RemoteChunkingManagerStepBuilderFactory`. The application must still configure `JobRepository`, `PlatformTransactionManager`, `DataSource`, JMS `ConnectionFactory`, broker settings, and an appropriate message codec.

### 6.2. Worker: One Flow, Multiple Competing Instances

All workers target **the same request destination**, not one dedicated queue per worker. Workers run the same configuration while differing in hostname, instance ID, and listener consumer count. Worker example:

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
public class EagerWorkerConfig {
    private static final String REQUESTS = "orders.chunk.requests";
    private static final String REPLIES = "orders.chunk.replies";

    @Bean
    public DirectChannel incomingChunks() {
        return new DirectChannel();
    }

    @Bean
    public DirectChannel outgoingResults() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow brokerToWorker(
            ConnectionFactory connectionFactory,
            @Qualifier("incomingChunks") DirectChannel chunks) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination(REQUESTS))
                .channel(chunks)
                .get();
    }

    @Bean
    public ItemWriter<Long> orderWriter(
            JdbcTemplate jdbcTemplate,
            PlatformTransactionManager transactionManager) {
        TransactionTemplate transaction = new TransactionTemplate(transactionManager);
        return chunk -> transaction.executeWithoutResult(status -> {
            List<Object[]> rows = chunk.getItems().stream()
                    .map(id -> new Object[] {id})
                    .toList();
            jdbcTemplate.batchUpdate(
                    "UPDATE orders SET processed = TRUE " +
                    "WHERE id = ? AND processed = FALSE", rows);
        });
    }

    @Bean
    public IntegrationFlow chunkHandlingFlow(
            @Qualifier("incomingChunks") DirectChannel chunks,
            @Qualifier("outgoingResults") DirectChannel results,
            ItemWriter<Long> orderWriter) {
        return new RemoteChunkingWorkerBuilder<Long, Long>()
                .itemWriter(orderWriter)
                .inputChannel(chunks)
                .outputChannel(results)
                .build();
    }

    @Bean
    public IntegrationFlow workerToBroker(
            ConnectionFactory connectionFactory,
            @Qualifier("outgoingResults") DirectChannel results) {
        return IntegrationFlow.from(results)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination(REPLIES))
                .get();
    }
}
```

`RemoteChunkingWorkerBuilder` constructs a flow that receives `ChunkRequest`, invokes `ChunkProcessor` with the processor/writer, and emits `ChunkResponse`. Omitting a processor acts as a pass-through. The writer logic here runs one DB transaction for the IDs in the chunk; **this DB transaction does not cover the JMS ACK or reply**.

For setting `processed = TRUE`, the `AND processed = FALSE` predicate limits impact if the same request is redelivered. For crediting balances, generating invoices, or sending notifications, enforce explicit idempotency keys, ledgers, or outboxes.

### 6.3. Making Listeners Truly "Eager"

When deploying, ensure:

- Worker instances start cleanly and **register consumers** on the request queue; listeners are not paused/stopped or continuously reconnecting.
- Listeners immediately accept the next delivery upon completion; no unnecessary sleep or polling intervals leave workers idle while work waits.
- Concurrent consumers/threads utilize CPU and DB pools well without exceeding downstream capacity.
- Prefetch/consumer credit is tuned so slow workers do not hoard more requests than they can handle, validated by throughput measurements.
- No lock, synchronized block, or singleton state forces all workers/consumers into a single-file queue.

`Jms.messageDrivenChannelAdapter(...)` uses the Spring Integration/JMS listener container. In Spring Integration 6.x, the message-driven adapter may create a `DefaultMessageListenerContainer` with transacted behavior per configuration; production setups should verify and tune consumer concurrency, ACK mode, redelivery, error channels, and exception propagation. If supplying your own container, session/transaction configuration rests with the application.

**Do not equate "opening more consumers" with "increasing bandwidth"**: ten listeners sharing a four-connection DB pool can increase wait time rather than items processed. On brokers with consumer prefetch, too many consumers can also scatter work into opaque client buffers.

### 6.4. Replies Must Reach the Right Manager

If two independent managers concurrently consume from **one shared reply queue** via competing consumers, Manager A can pull a response belonging to Job B. Having a `correlationId` header does not make the broker route messages to the right process unless **routing or selectors** are configured.

In production, isolate reply destinations per manager/run or enforce strict routers/selectors. Verify `correlationId`, `sequenceNumber`, and `sequenceSize` header mapping across adapters. In Spring Integration 7.0.6+, inbound JMS header mapping requires explicit allowlisting for these headers; if stripped, the reply aggregator may hang indefinitely or throw `Null correlation not allowed`. Always match header-mapper API usage to your dependency version.

## 7. Three Crucial Performance Tuning Knobs

### 7.1. Chunk Size: Granularity of Work

Suppose 1,000,000 items with up to `c` items per request:

| `chunkSize` | Approximate Requests | Trade-Off |
| --- | ---: | --- |
| 10 | 100,000 | Fine distribution, but heavy message/transaction overhead |
| 100 | 10,000 | Often a solid baseline to test |
| 1,000 | 1,000 | Fewer requests, poor load balance when item weights vary |
| 10,000 | 100 | High risk of long tails, oversized messages, expensive retries |

Request count equals `ceil(totalItems / chunkSize)` when input splits evenly. Dynamic distribution balances better when there are **plenty of chunks relative to workers**, yet tiny chunks saturate the network and broker.

### 7.2. In-Flight Limit: Manager-Side Pressure

With `throttleLimit(8)` and 16 workers, the manager does not supply unlimited pending chunks. At most eight requests can await replies simultaneously, making it impossible to keep 16 workers busy concurrently. Raise the limit stepwise using measurements while bounding queue backlog, heap usage, and crash-recovery scope.

Choose a limit sufficient to:

- Keep queued work ready when a worker finishes a chunk;
- Avoid retaining excessive serialized items in heap or broker storage;
- Keep reply wait times and unacknowledged request counts under control;
- Avoid piling extra DB pressure once consumers have already saturated the connection pool.

### 7.3. Consumer Concurrency and Prefetch

Adding worker instances/consumers boosts parallel processing when CPU/processing is the bottleneck. However, when the DB is the bottleneck, higher concurrency amplifies lock waits, deadlocks, context switching, and retries.

Lowering prefetch improves fairness when workers run at different speeds; raising prefetch can boost throughput when processing is very fast and network round-trips dominate. To choose the right level, benchmark **the same dataset and chunk size**, comparing overall job throughput, worker idle ratios, and unacked counts.

### Tuning Sequence to Avoid Wrong Conclusions

1. Run a single-worker baseline, measuring reader rate, worker CPU, DB wait, and broker latency.
2. Hold `chunkSize` fixed and step worker count 1 → 2 → 4 → 8; observe whether throughput scales or the DB hits a ceiling.
3. If fast workers sit idle while slow workers hold many requests, inspect dispatched/unacked metrics and try reducing prefetch/credit.
4. Hold the chosen worker count fixed and test candidate chunk sizes; monitor p95 completion time, message size, and retry overhead.
5. Tune `throttleLimit` to supply enough pending requests without accumulating large backlogs; test worker/manager loss at the final settings.

A single bottleneck in the manager reader, broker disk/network, or DB caps the entire job. Load balancing via eager consumers improves **how work is shared**, not those underlying resource limits.

## 8. Data Correctness When Workers Become Unavailable

### 8.1. Messages Can Be Redelivered

Brokers typically provide **at-least-once delivery** when configured with persistence, transactions, and redelivery. A request handed to Worker A can return to the queue and be picked up by Worker B if A crashes or rolls back its session. Thus, distinguish:

- **One consumer per delivery attempt:** normally only one consumer receives a message instance on a given delivery.
- **One business execution per chunk:** this is an *end-to-end* goal requiring idempotency and transactional design—not guaranteed automatically by JMS.

Example failure window:

```text
T0: Manager sends ChunkRequest(C17)
T1: Broker delivers C17 to Worker A
T2: A updates DB and commits
T3: A crashes before sending reply / JMS ack
T4: Broker redelivers C17 to Worker B
T5: B reruns C17, so the DB must prevent duplicate effects
```

Here, load balancing automatically shifts work to a healthy worker. Yet it can also **re-route a request that already produced side effects**. With non-idempotent logic like `balance = balance + amount`, running twice corrupts balances. Use durable operation keys, unique constraints, or ledger/inbox tables to protect business transactions.

### 8.2. Transaction Boundaries to Keep Distinct

| Boundary | Guaranteed When Configured Properly | Remaining Gap |
| --- | --- | --- |
| Worker DB transaction | SQL statements in the same transaction commit/roll back together | Does not automatically include JMS ACK or JMS reply |
| JMS listener transaction/ACK | When handler fails and exception propagates, broker can roll back/redeliver | Does not prove the DB did not commit |
| Manager `JobRepository` | Persists job/step state and reader checkpoints | Does not strictly reflect external non-DB side effects |
| Reply correlation | Manager matches requests and responses | Does not protect a reply ACKed before durable persistence |

With a Spring Integration message-driven adapter, if an error flow "swallows" an exception and finishes normally, the JMS container may treat processing as successful and ACK/commit the delivery. Verify exception propagation, transactions, and error-channel wiring in your actual application.

### 8.3. Idempotency by **Logical Work Unit**

Suppose each item is `(orderId, action)` and workers assess a fee. A safe design defines a deterministic operation key such as `(batchRunId, orderId, action)`:

```sql
-- Example business reconciliation table, independent of JMS message IDs.
CREATE TABLE processed_operation (
    batch_run_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    action VARCHAR(30) NOT NULL,
    PRIMARY KEY (batch_run_id, order_id, action)
);
```

Inside a single DB transaction, the worker attempts to insert the operation key and applies the business change only if the key did not exist. If the key is already committed, a replay recognizes the work as done and skips duplicate side effects. Choose database-appropriate insert-if-absent syntax, handle concurrent insert races on the same key, and ensure the marker is persisted **in the same transaction as the business mutation**.

**Never use `JMSMessageID` as the sole operation key**: the manager can reconstruct requests after a restart, giving the same logical work a new transport ID. When calling external APIs, also use API idempotency keys and reconciliation; DB transactions do not roll back external systems.

### 8.4. Late, Lost, or Misrouted Replies

The manager may have dispatched a chunk and be awaiting its reply. If the worker commits to the DB and the reply is lost, the manager cannot know for sure the work succeeded; re-sending the request risks repeating side effects. Issues to address:

- **Durable reply path:** an in-memory `QueueChannel` can lose replies if the JVM crashes after the adapter ACKs the JMS message. Consider persistently backed channels or tested ACK/recovery designs.
- **Correlation:** preserve `ChunkRequest`/`ChunkResponse` headers and identities across adapters. With multiple concurrent managers, route/select replies strictly to the owning job/run.
- **Timeout:** wait long enough for slow chunks yet stay bounded so jobs detect failures. Timeouts **do not prove** the worker never committed.
- **Stale replies/requests:** after restarting the same `JobInstance`, handle leftover messages in the broker so they do not mix with the new run.

### 8.5. Restarting When Source Data Mutates

The manager still owns input reading. When restarting the same `JobInstance`, preserve reader ordering and input boundaries using a stable convention such as a snapshot, watermark, or batch manifest. If the source query uses `WHERE status = 'NEW'` while workers mutate `status`, reader results can shift between reads and restarts.

Use proper checkpointing via `ItemStream`/`ExecutionContext`, keep identifying job parameters consistent, and reconcile target records. Dynamic chunk redistribution to eager consumers does not replace the manager's restart contract.

## 9. Testing Load Balancing with Evidence

### 9.1. Happy-Path Scenario with Speed Skew

Prepare 1,200 source items with `chunkSize = 100` (roughly 12 requests). Run three workers on the same request queue. In a test environment, inject simulated per-worker latency:

| Worker | Simulated Delay / Chunk | Test Role |
| --- | --- | --- |
| A | 100 ms | Fast consumer |
| B | 250 ms | Medium consumer |
| C | 600 ms | Slow consumer |

Expectations:

1. Every worker registers a consumer and requests go through **one work queue**, not three separate queues.
2. All valid input IDs are processed accurately; none dropped, no duplicate business effects.
3. Worker A **tends** to process more chunks than C when the broker does not buffer too many requests on slow consumers.
4. Reply completion order may differ from dispatch order; the manager must still aggregate results accurately.
5. Across repeated runs, exact A/B/C counts may vary; **do not assert a fixed ratio**.

Record `workerId`, `chunkSequence`, `requestAcceptedAt`, `processingStartedAt`, `committedAt`, and `replyPublishedAt`. In audit logs, distinguish broker delivery time from when the worker actually begins processing.

### 9.2. Comparing the Impact of Prefetch

Keep the same 1,200 items, three workers, and chunk size. Test two broker settings suited to your middleware: low prefetch/consumer credit vs. default. On Artemis, `consumerWindowSize` is in **bytes**, so check actual message sizes rather than assuming one request equals one window unit.

Compare:

- Requests **completed** by each worker;
- Messages **dispatched but unacked** per worker;
- Fraction of time Worker A sits idle while Worker C holds buffered requests;
- Total job runtime and p95 chunk latency.

Low-buffering settings typically improve flexibility when worker speeds diverge sharply, though they can lower throughput when chunks are tiny and broker round-trips are expensive. Decide from measured results rather than theory alone.

### 9.3. Adding and Removing Workers Live

Start the manager with one worker and let the queue build a backlog. Then start a second worker on **the same request queue**. Verify the new worker picks up queued work and observe how throughput changes.

Gracefully stop Worker A while idle; Worker B continues picking up new requests. In a separate test, crash Worker A **with unacknowledged requests**, verifying broker redelivery or DLQ behavior follows policy with zero duplicate side effects. Never "manually delete messages" to fake load balancing, as that loses work.

### 9.4. Inducing Downstream Congestion

Constrain the DB connection pool or inject query latency in test. Observe whether:

- Adding consumers fails to raise `item/s` while `connection wait` climbs sharply.
- Manager `pending requests` hits `throttleLimit` and slows dispatch.
- Broker queue depth or unacked counts rise.
- Some chunks hit timeouts/retries; DLQ handling operates cleanly.

This confirms the bottleneck lies in the DB/downstream rather than assuming eager consumers stopped working.

### 9.5. Checking Metadata and Reconciling

With the standard Spring Batch metadata schema:

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

Metadata summarizes the manager step, yet there is typically **no independent worker `StepExecution` per chunk** as in remote partitioning. The manager's `WRITE_COUNT` can be aggregated from worker contributions. Therefore, combine per-worker logs/metrics with reconciliation against distinct target records, operation ledgers, redelivery counts, and DLQ counts.

## 10. Common Operational Failures

| Symptom | Possible Cause | Investigation and Fix |
| --- | --- | --- |
| Fast worker idle, slow worker holds requests | Prefetch/credit or dispatch buffer too high | Check dispatched/unacked counts, test lower prefetch, compare throughput |
| Queue has messages yet one worker receives none | Stopped listener, auth/network error, wrong destination subscription | Check consumer registration, container health, ACLs, logs |
| Many workers yet job stays slow | Manager reader, `throttleLimit`, broker, or DB is the bottleneck | Measure stage by stage, scale the constrained component |
| Adding consumers causes DB errors | Pool out of connections, lock waits/deadlocks climbing | Lower concurrency, inspect transactions, optimize SQL |
| Chunk processed twice after worker crash | JMS redelivery after DB commit with non-idempotent writer | Enforce operation keys, unique constraints, ledger, reconciliation |
| Queue never drains due to one looping message | Poison payload, unbounded retries | Cap redelivery/backoff and route to alerted DLQ |
| Manager waits forever though workers report success | Reply sent to wrong queue, ACKed before poll, lost/delayed correlation | Inspect reply routing/durability, header mapper, timeouts |
| Every worker receives the same chunk | Using topic/pub-sub or fan-out instead of a work queue | Use a queue with competing consumers for requests |
| Rerunning job misses or duplicates data | Changing reader input/order, stale broker messages, non-idempotent effects | Snapshot input, stabilize identifying parameters, test restart/replay and audit |
| Message deserialization failure | Item class/schema/serializer mismatch between manager and worker | Use versioned codecs/schemas, type allowlists, and test deployments |

## 11. Production Checklist

- [ ] Worker listeners stay ready to pull work whenever capable; no hardcoded per-worker static assignments.
- [ ] Requests flow through **one logical queue with competing consumers**; each delivery goes to one consumer.
- [ ] Eager consumption is distinguished from prefetch; broker/client buffers are measured and tuned to the workload.
- [ ] Manager reader has adequate speed, deterministic order, and restart checkpointing.
- [ ] `chunkSize` is small enough for load sharing without causing excessive message/transaction overhead.
- [ ] `throttleLimit` and consumer count avoid unbounded backlogs or resource contention.
- [ ] Worker processor/writer are concurrency-safe, and DB pool fits total concurrency.
- [ ] JMS messages/destinations have proper persistence, redelivery/backoff, DLQ, TTL, and capacity quotas.
- [ ] ACK, DB commit, and reply failure windows tested for both worker and manager crashes.
- [ ] Side effects are guarded by idempotency and reconciliation; "one consumer per delivery" is never mistaken for exactly-once.
- [ ] Replies route strictly to the owning manager/run; channels and correlation headers support recovery.
- [ ] Dashboards monitor ready/unacked queues, busy consumers, throughput, p95 latency, redeliveries, DB wait, and `WRITE_COUNT`.
- [ ] Live worker scale-out/in, low/high prefetch, broker restarts, and replays have been tested.

## 12. Conclusion

**Load balancing via eager consumers** is a major benefit of Spring Batch Remote Chunking: the manager splits items into moderate chunks, middleware maintains a shared work queue, and available workers pull chunks without static pre-assignment. Eager consumers gradually shift load toward faster workers, yet actual balance still depends on prefetch, consumer concurrency, chunk size, and manager/DB speeds.

To scale safely, measure **overall job throughput alongside latency and unacked messages**, test crashes/redeliveries, and protect side effects with idempotency. The goal is correctness, recoverability, and efficient resource utilization—not forcing every worker to process an identical chunk count.

### Official References

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing / Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html).
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilderFactory](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilderFactory.html).
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.0-SNAPSHOT/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html).
- [Spring Integration Reference — JMS Support and Message Driven Channel Adapter](https://docs.spring.io/spring-integration/reference/jms.html).
- [Apache ActiveMQ Artemis — Consumer Flow Control](https://activemq.apache.org/components/artemis/documentation/latest/flow-control.html).
