# Dynamic Chunk Distribution to Workers in Spring Batch Remote Chunking

## 1. Why Is Dynamic Chunk Distribution Needed?

Suppose a job processes 1,200,000 records. Reading data from the database is relatively fast, whereas normalizing, calling services, and writing results for each record takes significant time. If the manager statically assigns 300,000 records to each of four workers, one slow worker can drag out the entire job while the other three sit idle.

**Dynamic chunk distribution to workers** solves this by splitting the item stream into relatively small *chunks*, placing requests onto a shared queue, and letting workers pull work according to their actual consumption capacity. Faster workers process more chunks than slower ones; the manager does not need to know ahead of time which node will process which chunk.

In Spring Batch **remote chunking**:

- The **Manager** runs a Spring Batch `Step`, executes `ItemReader`, and groups items into chunks.
- `ChunkMessageChannelItemWriter` sends `ChunkRequest` over a message channel and collects `ChunkResponse` from workers.
- **Middleware** (such as a JMS queue or RabbitMQ) routes requests to consumers and delivers replies.
- **Workers** receive chunks, run `ItemProcessor`/`ItemWriter`, and return replies to the manager.

This lesson sits in the **Remote Chunking** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module: learning how to scale large workloads through work distribution, bottleneck measurement, thread safety, retry/restart handling, and choosing concurrency based on actual resources.

After this lesson, you will be able to accurately explain how workers pick up work, configure a basic manager/worker setup on Spring Batch 5.2, tune pending chunk limits, detect unbalanced worker load, and design safely around redelivery.

> **Version scope:** API snippets use **Spring Batch 5.2.x**, Spring Batch Integration, and Spring Integration 6.x. Spring Batch 6.1 introduced a different builder; check the documentation for your exact version before copying code.

## 2. Where Does "Dynamic" Apply in the Flow?

```mermaid
flowchart LR
    subgraph MANAGER["Manager JVM"]
        READER["ItemReader reads items"] --> CHUNK["Assemble chunk size = 100"]
        CHUNK --> WRITER["ChunkMessageChannelItemWriter"]
        REPLY["Receive ChunkResponse"] --> WRITER
    end
    subgraph BROKER["Middleware"]
        QUEUE[("Work queue: chunk requests")]
        REPLY_QUEUE[("Reply queue")]
    end
    WRITER -->|"ChunkRequest #1, #2, #3..."| QUEUE
    QUEUE -->|"Idle worker pulls"| WA["Worker A"]
    QUEUE -->|"Idle worker pulls"| WB["Worker B"]
    QUEUE -->|"Idle worker pulls"| WC["Worker C"]
    WA --> REPLY_QUEUE
    WB --> REPLY_QUEUE
    WC --> REPLY_QUEUE
    REPLY_QUEUE --> REPLY
```

For dynamic distribution to work properly, the middleware needs **one logical request queue with competing consumers** and must guarantee that each message is delivered to one consumer **per delivery attempt**. If a consumer fails, the message can be redelivered per broker policy. Avoid publish-subscribe/topic semantics where every worker receives a copy of the same chunk.

Difference from **remote partitioning**: remote chunking ships **actual items** over middleware while the manager retains reading responsibility; remote partitioning dispatches `StepExecution` requests with data ranges so workers typically read their own slices. Choose remote chunking when **processing/writing is far heavier than reading** and shipping items over the network is acceptable.

### 2.1. Example: Workers with Different Speeds

Suppose the manager produces 12 chunks `C01` through `C12`, 100 items each. There are three workers: A is fast, B is medium, and C is slow. One *possible* execution schedule is:

| Worker | Processed Chunks | Chunk Count |
| --- | --- | ---: |
| A (fast) | `C01`, `C04`, `C06`, `C08`, `C10`, `C11`, `C12` | 7 |
| B (medium) | `C02`, `C05`, `C09` | 3 |
| C (slow) | `C03`, `C07` | 2 |
| **Total** | **12 chunks** | **12** |

This is an illustrative example, **not a schedule guaranteed by Spring Batch**. Message brokers vary in prefetch, dispatch policies, and consumer concurrency; send timing, fetch speed, network latency, and redelivery also affect distribution. Correctness requires: every chunk is processed successfully with none skipped, and if redelivery occurs, side effects remain safe.

### 2.2. "Dynamic" Does Not Mean Splitting an In-Flight Chunk

Once Worker A receives `C01`, the manager does not automatically split `C01` in half to help Worker A. The scheduling unit is the **entire chunk**. A worker may reprocess an entire chunk on failure; if a single chunk is very slow, it still creates *tail latency* even while other workers sit idle.

To improve load balance, tune **chunk size** small enough to distribute work evenly, yet not so small that messaging and transaction overhead dwarfs actual processing.

## 3. Lifecycle of a Chunk and Relationship with Metadata

1. The manager reads items inside an active `StepExecution`. `ItemReader` should have deterministic ordering and proper checkpointing for restart.
2. The manager gathers up to `chunkSize` items, builds a `ChunkRequest` with sequence/step metadata, and sends it to the request channel.
3. The channel adapter forwards the request to the broker; middleware dispatches it to one worker consumer.
4. The worker receives the request and executes `ChunkProcessorChunkHandler`, running the processor (if any) and writer. The writer updates the target system, typically within an application-configured transaction.
5. The worker emits `ChunkResponse`, carrying the outcome and `StepContribution` or error details.
6. The manager collects replies and aggregates worker statistics into its `StepExecution` state. The manager can evaluate completion only once pending requests are resolved per active policy.

`ChunkRequest` and `ChunkResponse` are Spring Batch Integration's protocol types; do not replace them with a custom DTO payload expecting the builders to handle it automatically. Correlation headers must be preserved intact across Spring Integration and middleware adapters.

| Commonly Confused Terms | Meaning |
| --- | --- |
| `chunkSize = 100` | Each request typically carries up to 100 items, except the final chunk |
| `workerCount = 4` | Four consumers/instances are pulling work at that time |
| `throttleLimit = 8` | Manager caps the number of **pending chunk requests**, not creating eight workers |
| `broker prefetch = 1` | Broker-specific: limits messages pre-dispatched per consumer per deployment policy |
| `queue depth = 50` | 50 messages queued/buffered as measured by the broker; does not include all in-flight counts |
| `reply count` | Number of replies received by the manager; must account for correlation and reply outcomes |

**Transaction note:** an ACKed JMS request **does not mean** worker data has been committed in the database. Conversely, a DB commit followed by a worker crash before ACK/reply can trigger broker redelivery. Therefore, distinguish *message delivery*, *business effect*, and *batch metadata*.

## 4. Responsibilities of Manager, Broker, and Workers

### Manager: Assemble Chunks and Bound In-Flight Work

The manager is a single process hosting a central `ItemReader`. In Spring Batch 5.2, `RemoteChunkingManagerStepBuilderFactory` helps build a `Step` backed by `ChunkMessageChannelItemWriter`; key settings include:

- `reader(...)`: item source; must support deterministic ordering/checkpointing for restarts.
- `chunk(100)`: size of each dispatched chunk.
- `outputChannel(...)`: channel feeding the outbound adapter into the broker.
- `inputChannel(...)`: a `PollableChannel` from which worker replies are pulled.
- `throttleLimit(8)`: caps unacknowledged chunk requests, providing backpressure on the manager.
- `maxWaitTimeouts(60)`: limits the **number of wait cycles with no results at the end of the step**. This value is a **timeout count**, not simply 60 seconds; each cycle's duration depends on the messaging gateway's receive timeout.

In 5.2, `throttleLimit` and `maxWaitTimeouts` are methods on `RemoteChunkingManagerStepBuilder` that propagate to the underlying message writer. These limits prevent the manager from flooding requests endlessly when workers or the broker slow down or become unresponsive.

### Broker: Dispatch According to Consumption Capacity

The broker maintains the request queue, delivery/ACK, prefetch, consumer registrations, and redelivery per configuration. The manager merely pushes chunks into a **shared logical queue**; the broker decides which consumer receives each delivery. Depending on the broker, a consumer may buffer several prefetched requests locally before finishing the first, skewing distribution.

To prevent slow workers from hoarding messages, tune **prefetch/credit** to a small value (such as 1 or a few messages) and configure consumer concurrency for your specific broker. There is no single generic Spring Batch "prefetch" parameter across all middleware.

### Worker: Consume According to Actual Capacity

A worker runs a flow that receives `ChunkRequest`, invokes `ItemProcessor`/`ItemWriter`, and returns `ChunkResponse`. Once finished and ready for more, the worker continues pulling requests from the queue. A single instance may run multiple listener consumers if the processor/writer, DB pool, and system resources permit.

Workers must be **stateless across chunks** or manage explicit, synchronized state. Never store `currentChunk`, `currentOrderId`, or shared buffers in mutable fields on singleton processors or writers. Typically, a remote chunking worker is not a separate Batch `Job` with independent per-chunk `StepExecution` metadata; the manager owns the overall step.

## 5. Spring Batch 5.2 Configuration Example

Assume a table `orders(id BIGINT PRIMARY KEY, processed BOOLEAN NOT NULL)` where the manager reads IDs in a fixed `[1, upperBound)` range and workers set `processed = TRUE`. While the job runs, no IDs are inserted, deleted, or modified in that range. This template demonstrates **middleware-level dynamic distribution**; production deployments still require full data protection and restart policies.

### 5.1. Manager Step with Throttle Limit

The `@Bean` definitions below belong to a `@Configuration` class annotated with `@EnableBatchIntegration`. The application must also configure `JobRepository`, `PlatformTransactionManager`, `DataSource`, JMS connectivity, and a `Job` referencing `managerStep`.

```java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.step.tasklet.TaskletStep;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilderFactory;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;

@Configuration
@EnableBatchIntegration
public class DynamicChunkManagerConfig {

    @Bean
    public DirectChannel requestsToWorkers() {
        return new DirectChannel();
    }

    @Bean
    public QueueChannel repliesFromWorkers() {
        // Illustrative: in-memory channel; design durable replies for production.
        return new QueueChannel(200);
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<Long> orderIdReader(
            DataSource dataSource,
            @Value("#{jobParameters['upperBound']}") Long upperBound) {
        return new JdbcCursorItemReaderBuilder<Long>()
                .name("orderIdReader")
                .dataSource(dataSource)
                .sql("SELECT id FROM orders " +
                     "WHERE id >= 1 AND id < ? ORDER BY id")
                .preparedStatementSetter(ps -> ps.setLong(1, upperBound))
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
                .throttleLimit(8)
                .maxWaitTimeouts(60)
                .build();
    }
}
```

With this setup, the manager's writer is automatically replaced with `ChunkMessageChannelItemWriter`. **Do not attach a JDBC writer on the manager** when doing remote chunking: business writes belong on workers. When raising `throttleLimit`, account for broker capacity, consumer count, and processing duration; larger limits do not automatically make workers faster.

### 5.2. Wiring Channels to JMS Queues with Spring Integration

The flows below illustrate both directions on the **manager**. Assume a JMS `ConnectionFactory` and provisioned queues `batch.chunks.requests`/`batch.chunks.replies`.

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;

@Bean
public IntegrationFlow managerRequestsToJms(
        ConnectionFactory connectionFactory,
        @Qualifier("requestsToWorkers") DirectChannel requests) {
    return IntegrationFlow.from(requests)
            .handle(Jms.outboundAdapter(connectionFactory)
                    .destination("batch.chunks.requests"))
            .get();
}

@Bean
public IntegrationFlow jmsRepliesToManager(
        ConnectionFactory connectionFactory,
        @Qualifier("repliesFromWorkers") QueueChannel replies) {
    return IntegrationFlow
            .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                    .destination("batch.chunks.replies"))
            .channel(replies)
            .get();
}
```

These two flows are `@Bean` methods placed in the manager configuration class from section 5.1 (along with required imports). JMS queues are **distinct** from `DirectChannel` and `QueueChannel`: broker queues handle cross-process transport, whereas Spring Integration channels connect components inside one JVM.

For a demo, an in-memory `QueueChannel` makes it easy to observe replies entering the manager. However, if the inbound adapter ACKs a reply and the manager JVM crashes before polling it, the reply can be lost even if the broker uses persistent messages. In production, consider durable/recoverable reply channels, suitable ACK policies, correlation routing, and reconciliation.

### 5.3. Worker: Consuming Automatically from the Request Queue

On the worker side, each instance configures **the same request queue name**, the same payload contract, and one processing flow. The manager never calls Worker A or Worker B directly. Workers can be scaled up or down operationally when backlogs form.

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
public class DynamicChunkWorkerConfig {

    @Bean
    public DirectChannel workerRequests() {
        return new DirectChannel();
    }

    @Bean
    public DirectChannel workerReplies() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow jmsRequestsToWorker(
            ConnectionFactory connectionFactory,
            @Qualifier("workerRequests") DirectChannel requests) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination("batch.chunks.requests"))
                .channel(requests)
                .get();
    }

    @Bean
    public ItemWriter<Long> processedFlagWriter(
            JdbcTemplate jdbcTemplate,
            PlatformTransactionManager transactionManager) {
        TransactionTemplate transaction = new TransactionTemplate(transactionManager);
        return chunk -> transaction.executeWithoutResult(status -> {
            List<Object[]> args = chunk.getItems().stream()
                    .map(id -> new Object[] {id})
                    .toList();
            jdbcTemplate.batchUpdate(
                    "UPDATE orders SET processed = TRUE " +
                    "WHERE id = ? AND processed = FALSE", args);
        });
    }

    @Bean
    public IntegrationFlow chunkWorkerFlow(
            @Qualifier("workerRequests") DirectChannel requests,
            @Qualifier("workerReplies") DirectChannel replies,
            ItemWriter<Long> processedFlagWriter) {
        return new RemoteChunkingWorkerBuilder<Long, Long>()
                .itemWriter(processedFlagWriter)
                .inputChannel(requests)
                .outputChannel(replies)
                .build();
    }

    @Bean
    public IntegrationFlow workerRepliesToJms(
            ConnectionFactory connectionFactory,
            @Qualifier("workerReplies") DirectChannel replies) {
        return IntegrationFlow.from(replies)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination("batch.chunks.replies"))
                .get();
    }
}
```

The worker flow generated by `RemoteChunkingWorkerBuilder` reads `ChunkRequest` and calls the writer. Omitting a processor means items pass straight through to the writer. If business transformations are needed, add `.itemProcessor(...)` before `.itemWriter(...)` while ensuring thread-safe logic.

`TransactionTemplate` in this example groups the chunk's database updates into **one DB transaction**. It does not create an atomic transaction spanning database and broker. If the worker commits the DB and crashes before sending the reply/ACK, the request can be redelivered. The `AND processed = FALSE` predicate guards a *flag update*, which is insufficient for payments or event emission.

The beans above illustrate the implementation model; a complete application also needs `ConnectionFactory`, `DataSource`/`JdbcTemplate`, transaction manager, safe converters, listener tuning, broker persistence, error handling, and monitoring. If workers run on separate nodes, they must connect to the same broker and target database per your chosen architecture.

### 5.4. Adding Workers Without Changing Manager Code

Suppose each worker processes an average of 3 chunks/sec and the manager has pending requests:

| Active Workers | Theoretical Processing Capacity | Condition to Achieve |
| --- | --- | --- |
| 1 worker | 3 chunks/sec | Sufficient requests; broker and DB not limiting |
| 2 workers | 6 chunks/sec | Both consume concurrently without significant contention |
| 4 workers | 12 chunks/sec | `throttleLimit` allows enough pending requests; DB/network keep up |
| 8 workers | 24 chunks/sec | Manager, broker, and DB must sustain load; linear scaling is not guaranteed |

These numbers are **model assumptions**, not benchmarks. When adding a worker mid-job, chunks already dispatched by the broker to existing consumers **do not automatically migrate to the new worker**. The new worker picks up queued or newly dispatched chunks. If a worker stops abruptly, the broker can redeliver unacknowledged requests per its policy.

## 6. Why Do Workers Sometimes Receive Uneven Work?

Dynamic distribution balances load well only when middleware gives workers work opportunities matching their real capacity. The following factors skew distribution:

### 6.1. Prefetch and Consumer Credit

Many brokers **pre-dispatch** multiple messages to consumers and buffer them client-side. Slow Worker C may still hold several buffered requests while Worker A has finished and sits idle. Broker monitoring should distinguish:

- **Queued / ready**: messages still in the broker queue, available for any consumer.
- **Dispatched / in-flight / unacknowledged**: messages handed to a consumer but not yet ACKed.
- **Redelivered**: messages being or already re-sent after session rollback or disconnect.

Metric names vary by broker. Depending on workload characteristics, lowering prefetch/credit to a small value (such as 1 or a few messages) improves fairness at the cost of extra broker/network round-trips and potentially lower peak throughput. Never hard-code one broker's tuning policy across every middleware type.

### 6.2. Chunk Length and Per-Chunk Processing Cost

Having 100 items each does not mean every chunk takes the same time: one item might trigger 20 queries while another runs a single `UPDATE`. Under skewed workloads, smaller chunks reduce **long-lived worker hoarding**, though they increase request count.

If a chunk fails repeatedly, the queue can fill with redeliveries; never allow a poison message to retry indefinitely. Enforce bounded retries and route to a DLQ or fail the job per policy.

### 6.3. Heterogeneous Worker Capacity

Workers on nodes with fewer CPUs, smaller connection pools, worse network links, or different code versions run slower. Dynamic distribution adapts partially through ACK/fetch pacing, but **cannot fix** misconfigured resources or code bugs on its own. When disparities are large, consider isolating worker pools by job type, standardizing resource requests/limits, and aligning deployment versions.

### 6.4. Manager Backpressure

In Spring Batch 5.2, `throttleLimit` caps pending chunk requests. Setting `throttleLimit = 2` with 16 workers leaves most workers idle because the manager allows at most two unresolved requests at a time. Conversely, setting 10,000 just because you have 16 workers is risky: messages pile up in queues, memory, and the broker whenever downstream slows down.

Increase `throttleLimit` incrementally while watching **actually busy consumers**, reply latency, queue depth, message size, and DB metrics. Capping in-flight requests is a **backpressure** mechanism; it is not a way to pin specific chunks to specific workers.

### 6.5. Reply Routing with Multiple Managers

If two managers read from **one shared reply queue** via competing consumers, Manager A may consume a response meant for Job B. Having correlation headers present does not mean the broker automatically knows which consumer owns which reply. Design separate reply destinations per manager/run, or use selectors/routers thoroughly tested for concurrent runs. Never let a reply get ACKed or discarded just because the wrong consumer did not recognize the chunk.

## 7. Data Correctness Under Redelivery, Timeouts, and Restarts

### 7.1. A Message Can Be Executed Multiple Times

Queue-based dynamic distribution normally relies on **at-least-once delivery** and replay on errors. Consider this real-world sequence:

```text
1. Manager sends ChunkRequest(C17)
2. Broker delivers C17 to Worker A
3. Worker A updates DB and commits successfully
4. Worker A crashes before ACK or sending ChunkResponse(C17)
5. Broker redelivers C17 to Worker B
6. Worker B reprocesses the same C17
```

If Worker B's writer executes `balance = balance + 100`, the amount can be added twice. The broker has no idea the DB side effect already committed. Hence, remote chunking **does not guarantee end-to-end exactly-once semantics out of the box**.

Business-appropriate mitigations:

1. For state-flag updates, use idempotent conditions such as `SET processed = TRUE WHERE processed = FALSE`.
2. For ledger entries, fees, or accumulations, use a stable **operation ID** tied to the logical work and record it in a ledger/inbox table with a unique constraint inside the same DB transaction as the business update.
3. If workers emit downstream messages after DB writes, use a transactional outbox and idempotent downstream consumers.
4. Maintain audit/reconciliation keyed by `jobRunId`, logical record ID, and operation key to distinguish *delivery* attempts from *business commits*.

Do not rely solely on `JMSMessageID` as an idempotency key. When requests are regenerated across a manager restart, transport message IDs can change even though they represent the same logical work.

### 7.2. Worker Failures Before Commit, After Commit, and After Reply

| Failure Point | What Can Happen | Required Design |
| --- | --- | --- |
| Worker receives request, hasn't started | Request redelivered after rollback/disconnect | Retry policy + message durability |
| During write, before DB commit | DB rolls back; message may be replayed | Explicit transactions, stable input data |
| DB committed, reply/ACK not yet sent | Data written, manager unaware | Idempotency, reply retry/reconciliation |
| Reply sent, then worker crashes | Reply may already be in broker/manager | Correlation, response dedup if needed, durable reply path |
| Manager crashes after pulling reply into RAM | Reply may have left broker without being processed | Durable reply channel, restart/reconciliation |

**DB transaction ≠ JMS transaction ≠ Batch metadata transaction.** A `TransactionTemplate` around the writer protects only the database managed by that transaction manager. Configuring a JMS transacted listener controls broker-layer ACK/rollback, not atomic synchronization with the DB unless a proper distributed transaction is designed.

### 7.3. Retries and DLQs

Never infinitely retry deterministic data errors such as missing columns, undeserializable payloads, or permanent validation failures. Use bounded redelivery/backoff and a dead-letter queue; attach alerts, correlation IDs, and root causes so records can be fixed and replayed safely.

Transient errors such as DB timeouts, flaky networks, or temporary broker unavailability can be retried, but determine **whether the request may already have executed its side effect** before re-dispatching. Manager retries, worker retries, and broker redelivery are **three separate layers**; stacking them carelessly can trigger retry storms.

### 7.4. Restarts and Immutable Source Data

The manager uses `ItemReader` and `JobRepository` to maintain checkpoints. When restarting **the same `JobInstance`**, source data needs stable ordering and boundaries. If the manager queries `WHERE status = 'NEW'` while workers flip `status`, the read window can shift and cause skipped or duplicated records; use fixed ID ranges or an immutable manifest/snapshot instead.

Do not assume all stale requests and replies have drained from queues after a job failure. Upon restart, enforce a **stale message** handling policy distinguishing job/run/correlation so replies from an old run are never picked up by another manager. For critical data pipelines, rehearse restarts end-to-end against real metadata, broker queues, and target tables.

## 8. Optimizing Practical Capacity

Let:

- `R_m`: manager read and request-creation rate (items/sec).
- `R_w`: aggregate worker processing/writing rate (items/sec).
- `R_b`: broker/network capacity after serialization (items/sec).
- `R_d`: database or downstream limit (items/sec).

A rough steady-state pipeline throughput estimate:

\[
R_{\text{job}} \lesssim \min(R_m, R_w, R_b, R_d)
\]

For example, if the manager achieves 1,500 items/sec, the broker achieves 2,000, each worker achieves 250 across four workers, and the DB caps at 900:

\[
R_{\text{job}} \lesssim \min(1500, 4 \times 250, 2000, 900) = 900
\]

Adding two more workers lifts theoretical `R_w` to 1,500, yet **the DB remains the 900 items/sec ceiling**. In practice, orchestration, queuing, locking, GC, and tail-chunk skew reduce measured throughput even further below this theoretical bound.

### Choosing Chunk Size

Assume 1,000,000 items:

| Chunk Size | Expected Requests | Notes |
| --- | ---: | --- |
| 10 | 100,000 | Fine-grained distribution, high message/transaction overhead |
| 100 | 10,000 | Reasonable starting baseline across many workloads |
| 1,000 | 1,000 | Fewer messages, but larger payloads and heavy rework on retry |
| 10,000 | 100 | High risk of a few huge chunks dominating tail job runtime |

Request count is `ceil(totalItems / chunkSize)`. For large items, measure **serialized bytes** (message size), not just item counts. If each item is ~30 KB, a 1,000-item chunk is already ~30 MB before metadata—easily exceeding broker quotas or straining memory.

### Tuning in Order

1. **Baseline:** measure a single-worker job, recording items/s, read/process/write times, broker latency, and DB wait.
2. **Chunk size:** test 50, 100, 250, and 500 items on the same snapshot, watching message size, retry cost, and p95 completion latency.
3. **Pending limit:** raise `throttleLimit` from a conservative start until workers stay busy; watch queue depth and pending replies.
4. **Consumers:** increase worker count or listener concurrency within CPU/DB pool budgets; avoid changing every variable simultaneously.
5. **Prefetch/credit:** adjust if messages stall on slow workers; weigh fairness against aggregate throughput.
6. **Compare end-to-end job duration:** pick the configuration delivering steady throughput and reliable restarts, not merely peak requests/sec.

### Metrics to Monitor

| Metric | What It Reveals |
| --- | --- |
| Request and reply `queue depth` | Backlog, slow downstream, or broken reply path |
| `in-flight / unacked` | How many messages are held by consumers without acknowledgment |
| `consumer count` and busy ratio | Whether workers are actually pulling work |
| Per-chunk p50/p95/p99 latency | Slow processing chains, long tails, oversized chunks |
| Redelivery count, DLQ size | Repeated failures, poison data, idempotency exposure |
| Reader duration and dispatch rate | Whether the manager is the bottleneck |
| DB connection wait, locks, throughput | Whether scaling workers is saturating the DB |
| Pending replies, timeouts, mismatched correlation | Whether the manager receives replies properly |
| Total `READ_COUNT`, `WRITE_COUNT`, distinct target rows | Post-run data reconciliation |

Broker metric names and semantics depend on the implementation; never infer that an "empty" queue means zero active work, because delivered-but-unacked messages may still be executing.

## 9. Verifying Dynamic Distribution in Practice

### 9.1. Testing Distribution Across Fast and Slow Workers

Prepare an input set of 1,000 IDs with `chunkSize = 100`, `throttleLimit = 4`, and three worker instances connected to the request queue. In a test environment, inject artificial delays per instance (e.g., A: 100 ms/chunk, B: 250 ms/chunk, C: 500 ms/chunk) and log by `workerId` and `chunkSequence`.

Expected behavior—**not a rigid schedule**:

- The manager dispatches 10 requests of 100 IDs each.
- Worker A typically completes more chunks than C if the broker dispatches based on consumption rate and prefetch does not hoard messages on slow consumers.
- All three workers pull from the same queue without the manager pre-assigning chunks.
- Every input ID is updated once **in terms of business effect**; any redelivery is detected and handled idempotently.
- The manager reaches `COMPLETED` only after collecting all expected results; replies may arrive out of request order.

Repeat three times while inspecting queue metrics and timings; **do not write a test asserting "A must receive exactly 6 chunks"** because dynamic scheduling guarantees no fixed ratio.

### 9.2. Scaling Up Workers Mid-Job

1. Start the manager and one worker, letting requests accumulate in the broker.
2. Record queue depth, in-flight count, and items/s over a steady measurement window.
3. Start a second worker pointing to the same queue with the same payload version.
4. Verify the new worker picks up unclaimed messages, throughput rises if resources have headroom, and the DB exhibits no abnormal lock/connection errors.
5. Continue scaling workers until throughput plateaus; verify whether the bottleneck lies in the manager reader, broker, or DB.

Do not purge in-flight requests or try to "reclaim" chunks from older workers just because a new worker joined. Work redistribution relies on valid rollback/redelivery semantics without causing duplicate side effects.

### 9.3. Abruptly Stopping a Worker

Simulate Worker A crashing with unacknowledged requests, then observe:

1. The broker redelivers unacknowledged requests per configured policy.
2. Worker B receives and reprocesses the request, or the message moves to DLQ if limits are exceeded.
3. The DB contains no duplicate results thanks to operation keys, unique constraints, or idempotent logic.
4. The manager receives correlated replies for pending requests, or fails/times out transparently without false success.

Kill workers only in test environments with backups. For production readiness, also rehearse failure right after DB commit before sending the reply, as that window most easily triggers duplicates.

### 9.4. Testing Overload and Recovery

Temporarily shrink the worker connection pool or add DB latency to slow workers down. Observe whether `throttleLimit` keeps pending requests within bounds, whether the broker shows abnormal backlogs or expirations, and whether the manager surfaces clear timeouts. Once DB performance recovers, verify the queue drains completely and final totals are accurate.

A critical edge case to test is **lost or misrouted replies**: run two concurrent jobs and verify routing/correlation. If both managers share one reply queue without proper routing, results can destabilize even when workers process every request accurately.

### 9.5. Verifying Results via Metadata and Target Tables

With the standard Spring Batch metadata schema:

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

In remote chunking, the manager can aggregate `WRITE_COUNT` from worker replies. That is a Batch metric, **not proof that every side effect in the DB or external services happened exactly once**. Cross-check distinct target IDs, idempotency audits, and request/reply/DLQ logs.

If an audit log records `runId`, `chunkSequence`, `workerId`, `attempt`, and `sourceId`, you can distinguish normal dynamic distribution from redelivery:

```text
run=2026-01 seq=7 worker=A attempt=1 outcome=DB_COMMITTED
run=2026-01 seq=7 worker=B attempt=2 outcome=DUPLICATE_SUPPRESSED
```

Two log entries for `seq=7` do not automatically mean two successful writes. Their meaning depends on log stage, commit boundaries, and idempotency rules. Avoid writing sensitive item contents into message logs.

## 10. Anti-Patterns to Avoid

### 10.1. Pre-Assigning "Fixed Slices per Worker"

Forcing the manager to send C01–C04 to A, C05–C08 to B, and C09–C12 to C lets slow workers create stragglers. That is static assignment, forfeiting remote chunking's core benefit. Use **one logical work queue** with competing consumers so idle workers grab the next chunk.

### 10.2. Using Broadcast Topics for Requests

Topics deliver requests to multiple subscribers, causing every worker to receive the same chunk. When you need **each request processed by one consumer per delivery**, choose a queue or equivalent work-queue semantics. Verify consumer-group behavior explicitly when using non-JMS middleware.

### 10.3. Growing Chunk Size Unboundedly to Cut Message Count

Oversized chunks inflate payloads, memory footprint, retry rework cost, and tail latency when one heavy chunk remains. Measure processing time per chunk, byte size, and broker timeouts; never tune solely to minimize request count.

### 10.4. Adding Workers While Ignoring `throttleLimit`, Prefetch, and the DB

Running 20 workers with `throttleLimit = 2` will not keep 20 requests in flight. Conversely, setting the limit too high creates huge broker backlogs, overwhelms the DB, and complicates reply tracking. Balance limits, listener concurrency, prefetch, and connection pools against real telemetry.

### 10.5. ACKing Early and Writing to the DB Afterward

If a message is ACKed before the DB commit and the worker crashes, the broker may never redeliver the request. Choose matching listener transaction/ACK semantics; if a downstream handler catches an error without notifying the container, remember the broker may treat delivery as complete.

### 10.6. Assuming "Durable Queue = Exactly Once"

Persistent delivery reduces message loss, yet requests can still be redelivered after failures. Enforce idempotency and reconciliation—especially for payments, event publishing, or APIs outside DB transactions.

### 10.7. In-Memory-Only or Improperly Routed Replies

A manager crash after JMS ACK can drop replies sitting in an in-memory `QueueChannel`. Two managers sharing a reply queue without selectors/routing can consume each other's responses. Design reply paths matching real durability and concurrency needs, and verify with crash tests.

### 10.8. Shipping Oversized or Version-Incompatible Objects

JMS `ObjectMessage` can depend on matching Java classes and deserialization policies; never open deserialization allowlists carelessly. Prefer versioned schemas/codecs when manager and workers deploy independently. Watch message sizes against broker limits.

## 11. Quick Troubleshooting Table

| Symptom | Common Cause | Check and Fix |
| --- | --- | --- |
| Queue backlog grows continuously | Too few/slow workers, DB bottleneck, poison message | Check busy consumers, DB wait, redelivery/DLQ; scale the true bottleneck |
| Workers idle despite queued work | Prefetch held by another worker, disconnected listener, exhausted resources | Compare ready vs. unacked/dispatched, consumer count, adjust prefetch/credit |
| More workers yet flat throughput | Manager reader, `throttleLimit`, broker/network, or DB is the limit | Measure stage-by-stage and fix the actual bottleneck |
| Fast worker gets very few chunks | Broker dispatch/prefetch and timing | Trace chunk→worker assignments; check prefetch, ACK, and concurrency |
| Job hangs near completion | Missing/late replies, timeouts, or broken correlation | Check pending requests, reply queue, header mapper, worker errors, `maxWaitTimeouts` |
| Duplicate side effects after crash | Broker redelivery with non-idempotent writer | Add operation IDs, unique constraints, ledger/inbox/outbox |
| `Null correlation not allowed` | Required headers stripped by adapter | Inspect `correlationId`, `sequenceNumber`, `sequenceSize`, and version-specific JMS header mapper |
| Every worker processes the same chunk | Using pub-sub/topic instead of a work queue | Switch request destination to a queue/competing-consumer equivalent |
| Worker fails to deserialize request | Payload class/codec/schema version mismatch | Align schemas, versions, allowlists, and test rolling deployments |
| Requests never reach new worker | Wrong queue subscription, auth/network, broker prefetch | Check destination, consumer registration, ACLs, listener health |
| Requests loop endlessly, queue never drains | Unbounded retry/redelivery, unrecoverable data errors | Enforce bounded retries, backoff, and alerted DLQ |

## 12. Pre-Production Design Checklist for Dynamic Distribution

- [ ] Confirmed remote chunking is appropriate because the manager reader is not the primary bottleneck.
- [ ] Requests are distributed via a queue with competing consumers; never broadcast the same chunk to all workers.
- [ ] Manager maintains deterministic ordering and stable boundaries across restarts.
- [ ] `chunkSize`, `throttleLimit`, worker count, and prefetch/credit are measured and intentionally tuned.
- [ ] Worker writer/processor are concurrency-safe; DB pool supports total consumer concurrency.
- [ ] Broker queue persistence, ACK, redelivery, DLQ, and TTL policies are explicitly defined.
- [ ] Side effects are idempotent or backed by a reconciliation plan on redelivery.
- [ ] Reply channel durability/recovery matches required reliability levels.
- [ ] Replies cannot be consumed by the wrong manager; headers and chunk correlation remain intact.
- [ ] Metrics cover queue depth, unacked counts, busy workers, p95 latency, retries, throughput, and DB wait.
- [ ] Tested worker crashes before/after commit, manager crashes, broker restarts, and replays.
- [ ] Final business output verified independently beyond `JobRepository` metadata.

## 13. Summary and References

**Dynamic chunk distribution** means the manager builds appropriately sized requests, middleware hands them to active workers, and idle workers continue pulling work while the queue has items. This improves load balancing for uneven processing costs, yet it **does not split an already-dispatched chunk**, does not speed up the manager's reader, and does not guarantee exactly-once behavior across crashes or redeliveries. In operations, monitor **pending limits, queue dispatch, worker capacity, the DB, and reply recovery** together.

Official references for verifying each API and concept:

- [Spring Batch 5.2 — Scaling and Parallel Processing: Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html).
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilderFactory](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilderFactory.html).
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html).
- [Spring Batch 5.2 API — ChunkMessageChannelItemWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkMessageChannelItemWriter.html).
- [Spring Integration Reference — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html).
