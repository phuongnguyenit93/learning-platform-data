# Cost of Persistence, Quorum Replication, and Transactions

## 1. Performance Tuning Must Start from Data Guarantees

In **Spring AMQP**, applications publish events with `RabbitTemplate`, route through exchanges and bindings to queues, and process them with `@RabbitListener`. When measuring performance, three questions come up repeatedly:

1. Why do **persistent messages** and **publisher confirms** alter publish confirmation latency?
2. Why do **quorum queues** write logs and replicate across multiple nodes, yet still achieve strong throughput on some workloads compared to classic queues?
3. Why does enabling `channelTransacted=true` reduce publishes per second, and does it actually replace publisher confirms or database transactions?

For example, suppose an ordering system wants to guarantee an `OrderPaid` event is not lost after the publisher succeeds. You can lower latency by dropping confirms, publishing transient messages, or using an unreplicated queue; however, doing so **changes the data durability contract**, rather than merely optimizing code.

> **Core idea:** Persistence, replication, and transactions are **three separate cost layers with distinct purposes**. Never pick the fastest configuration before defining durability, acceptable failure scope, and recovery behavior.

This lesson belongs to the **Performance** chapter of the `SPRING_AMQP` module. We will analyze memory, disk, network, Raft quorum, AMQP transactions, producer confirms, ACKs, and database transactions; then use Spring configuration, metrics, and controlled experiments to evaluate the trade-offs.

## 2. Three Cost Layers That Must Not Be Lumped Together

```mermaid
flowchart LR
    P["RabbitTemplate publisher"] --> X["Exchange + binding"]
    X --> Q{"Queue type"}
    Q -->|"classic"| C["Single queue replica<br/>local storage"]
    Q -->|"quorum"| L["Raft leader<br/>write-ahead log"]
    L -->|"Replicate"| F1["Follower A"]
    L -->|"Replicate"| F2["Follower B"]
    C --> CON["Consumer @RabbitListener"]
    F1 -.->|"Quorum committed"| L
    F2 -.->|"Quorum committed"| L
    L --> CON
    CON --> DB["Business database"]
    DB -->|"Commit done"| ACK["ACK delivery"]
```

| Layer | Additional Resources and Time | Guarantee It Targets | What It Does Not Guarantee Alone |
| --- | --- | --- | --- |
| **Persistence** | Serialization, buffers, file I/O, disk writes/flushes; storage mechanism depends on queue type | Data saved for recovery per queue and confirm guarantees | Multiple queue replicas; exactly-once consumer processing |
| **Quorum replication** | Raft leader/followers, inter-node network, multi-disk writes, coordination | Confirmed messages safely persisted across a surviving majority | All nodes healthy; availability after losing majority; atomic DB transactions |
| **AMQP transaction** | `tx.select`, `tx.commit`/`tx.rollback`, round-trips, coordination overhead | Groups AMQP operations within one channel transaction | Distributed transaction between RabbitMQ and DB; replacing idempotency |

A **durable** queue means queue metadata recovers across restarts; a **persistent** message means the publisher requests durable storage via delivery mode. These are **two separate properties**. In AMQP 0-9-1, having only one of the two is not enough to conclude messages survive all failures.

Furthermore, starting with RabbitMQ 4.0, **classic queues are not replicated**; to survive single-node loss, consider quorum queues or another fault-tolerant design. Never confuse a durable classic queue with a replicated queue.

## 3. Persistence: What the Broker Must Do Before a Publish Confirm

### 3.1. Durable Queues and Persistent Messages

Two declarations in Spring AMQP:

```java
Queue workQueue = QueueBuilder.durable("orders.work.q").build();
Queue temporaryQueue = QueueBuilder.nonDurable("orders.lab.tmp.q").build();
```

Durable queues typically recover when a node restarts. Non-durable queues are for temporary usage and **unsuitable for holding critical work across restarts**. In RabbitMQ 4.3+, non-durable **non-exclusive** queues are restricted under deprecated-feature policies; never use this temporary queue example in production designs.

For messages:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;

MessageProperties props = new MessageProperties();
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
props.setContentType("application/json");
props.setMessageId("evt-001");
Message message = new Message(jsonBytes, props);
```

`MessageDeliveryMode.PERSISTENT` maps to `delivery_mode=2` in AMQP 0-9-1. For the application to know the broker accepted the publish under the queue's guarantees, add **publisher confirms**. With persistent messages and a durable queue, the broker handles confirmation differently than for transient messages because persistence must be accounted for.

**Do not assume every queue fsyncs data identically before confirming:** RabbitMQ classic queues and quorum queues have different storage engines. RabbitMQ notes that classic queues can confirm durable messages once written to the filesystem without **necessarily waiting for `fsync` before sending the publisher confirm**; quorum queues require durable writes from a majority of replicas before confirming. Hence "persistent + confirms" **does not mean identical power-loss safety** across both queue types.

### 3.2. Why Batching and Pipelining Matter

Persisting messages sequentially as **wait for A's confirm before sending B** forces the producer to wait through repeated network/I/O round-trips:

```text
Publish A ─── wait confirm A ─── Publish B ─── wait confirm B ─── ...
```

By contrast, publisher confirms allow a producer to have multiple messages **awaiting ACK** on the publishing pipeline:

```text
Publish A → Publish B → Publish C → Publish D → ...
      ↘         ↘         ↘
        broker batch I/O / quorum replication
              ↙ ACK for corresponding publishes
```

RabbitMQ recommends **asynchronous confirms or batched publish-and-wait** rather than synchronous waits per message. This is typically how you raise throughput **without dropping confirmation guarantees**. In-flight publishes must be **bounded**; otherwise producer memory, callback queues, or retry volumes can grow unchecked.

### 3.3. Four Commonly Confused Configurations

| Configuration | When Suitable | Warning |
| --- | --- | --- |
| Classic, durable queue + persistent message, **no confirms** | Never use for critical events just for speed | Client does not know if the broker durably accepted the publish |
| Classic, durable queue + persistent message + confirms | Need retention across node restart, accept single-replica properties | Permanent node/disk loss can lose data; no queue HA |
| Quorum, durable, publisher confirms | Critical work queues needing minority-member fault tolerance | Uses more network/disk; requires active quorum |
| Transient messages or temporary queues | Regenerable data, ephemeral replies, labs | Never substitute for critical financial/order flows |

**Note:** Quorum queues persist messages regardless of initial delivery mode; still publish persistent messages if **dead-lettering to another queue** is configured because dead-lettered messages retain their original delivery mode. Just because a quorum queue persisted the original message does not guarantee DLX destinations will if the message was transient.

## 4. Quorum Replication: Paying the Raft Cost for Fault Tolerance

RabbitMQ **quorum queues** use **Raft**. Messages and queue state changes flow through the **leader** and replicate to **followers**. A quorum queue's publisher confirm is sent only after a majority of members have accepted and durably persisted the message per quorum rules.

```mermaid
sequenceDiagram
    participant P as Spring publisher
    participant L as Quorum leader (node A)
    participant B as Follower node B
    participant C as Follower node C
    P->>L: Publish E42
    L->>L: Write local log/disk
    L->>B: Raft replicate E42
    L->>C: Raft replicate E42
    B-->>L: Durably persisted
    Note over L,B: 2/3 majority reached
    L-->>P: Publisher confirm ACK
    C-->>L: May finish afterward
```

The diagram shows one illustrative sequence; frame transmission, disk writes, and follower responses **can actually overlap in parallel**. Not every replica must reply before a 3-member quorum reaches 2/3, yet a **majority** is mandatory for safety.

### 4.1. How Many Is a Majority?

With `N` members in **one quorum queue**:

\[
\text{quorum}(N) = \left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Members N | Minimum Members for Quorum | Max Member Failures Tolerated |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

By default, quorum queues try to place **three members** across distinct nodes when the cluster supports it. A quorum queue running on **a single node** has no node-fault tolerance just because its type is "quorum". Adding a new RabbitMQ node to a cluster **does not automatically add replicas to existing queues**; membership must be managed per RabbitMQ documentation.

If one node in a 3-member group fails, the remaining two still hold quorum. If two nodes fail, quorum is lost, and the queue prioritizes consistency over blindly accepting writes. This **trades availability for data safety** during partitions.

### 4.2. Where Does Replication Impact Performance?

| Component | Classic Queue | Quorum Queue |
| --- | --- | --- |
| Replication | Single replica (RabbitMQ 4.x) | Leader + followers per queue member count |
| Storage read/write | Local queue index / message store | Raft WAL and storage logs across replicas |
| Intra-cluster network | No queue-level message replication traffic | Leader ships log/coordination traffic to followers |
| Publisher confirm | Per classic and persistence semantics | Waits until message is safe on a **majority of members** |
| Failover | Losing the hosting node can make queue unavailable / lose data | Can elect a new leader if majority survives |
| Disk | One queue copy on owning node | Data on multiple nodes, WAL/metadata, and overhead |

A rough cluster-wide storage estimate for a 3-member replicated queue is **roughly three times the logical data size**, before WAL/indexes, compaction, retention, snapshots, and other overhead. This is not a rigid per-node provisioning formula; measure actual disk usage.

For latency, inter-node network RTT, SSD/NVMe latency, and leader placement matter heavily. Still, **never write "quorum always has lower throughput than classic"**. Modern RabbitMQ batches and optimizes Raft logs so many workloads achieve strong throughput on quorum queues; actual outcomes depend on message size, backlog, queue count, hardware, broker version, and concurrency. Quorum queues mainly have a harder time matching the **very lowest tail latency** due to consensus and durable writes.

### 4.3. Is Increasing from 3 to 5 Members Always Better?

No. A 5-member quorum tolerates two member failures instead of one, but:

- Increases replication targets, network traffic, and disk write amplification.
- Raises resync/rebalancing cost and membership management overhead.
- Can make confirm latency depend on the **third-fastest member** to reach majority instead of the second-fastest in a 3-member group.
- Does not inherently raise single-queue throughput; the leader still serializes state transitions.

Use **3 members** as your starting point for HA and raise to 5 only when fault-tolerance requirements, placement, and benchmarks justify it. Never blindly set replica count equal to total cluster nodes.

## 5. AMQP Transactions: Round-Trip Cost and Limitations

AMQP 0-9-1 defines:

```text
tx.select        -> put channel into transactional mode
basic.publish    -> publish message inside transaction
basic.publish
tx.commit        -> request transaction commit
tx.commit-ok     -> broker acknowledges commit
```

Consumers can also execute ACKs inside a transaction. However, these commands do not create a distributed transaction **with a database** and do not make consumer behavior exactly-once.

### 5.1. Why Transactions Are Usually Slower Than Confirms

When `RabbitTemplate` enables `channelTransacted=true`, Spring uses a transactional channel to publish/receive and commit/rollback AMQP operations. If the application publishes **one message and immediately commits**, every message pays an extra commit round-trip and broker transaction overhead. Over many messages, throughput can drop sharply compared to **pipelined asynchronous publisher confirms**.

RabbitMQ notes that per-message transactional publishing can cause a huge throughput gap compared to confirms; **never rely on a single fixed ratio** for capacity planning, as the gap depends on broker version, network, storage, and workload.

### 5.2. Transactions and Publisher Confirms Cannot Coexist on One Channel

This is an AMQP 0-9-1 protocol rule:

- `tx.select` puts a channel into transactional mode.
- `confirm.select` puts a channel into publisher confirm mode.
- **One channel cannot be both transactional and in confirm mode.**

Thus it is invalid to build a "comparison" that tries to enable both on the same channel and treat it as the strongest config. Run **two separate test configurations**, or separate components/channels per Spring's requirements.

### 5.3. Spring `@Transactional` Does Not Make DB + RabbitMQ an Atomic Commit

Example:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final OrderRepository repository;
    private final RabbitTemplate transactionalRabbitTemplate;

    public OrderCommandService(
            OrderRepository repository,
            RabbitTemplate transactionalRabbitTemplate) {
        this.repository = repository;
        this.transactionalRabbitTemplate =
                transactionalRabbitTemplate;
    }

    @Transactional
    public void createOrder(Order order) {
        repository.save(order);
        transactionalRabbitTemplate.convertAndSend(
                "orders.events.x", "orders.created", order.toEvent());
    }
}
```

For this example to use an AMQP transaction, **`transactionalRabbitTemplate` must have `setChannelTransacted(true)`** and a matching Spring transaction manager must govern the method. Then AMQP commit can be deferred via transaction synchronization alongside the database. This is **Best Efforts 1 Phase Commit**, not XA/two-phase commit. If the database commits and the AMQP commit subsequently fails, the two systems become **inconsistent**.

**Recommendation for critical events:** the DB transaction writes **both the order and an outbox row**, then a relay publishes with async confirms and marks `PUBLISHED` only on broker confirmation. Consumers require idempotency because relays can resend an event after timeouts. This pattern generally fits better than relying on AMQP transactions to couple two commits.

### 5.4. Comparing Three Publishing Paths

| Path | Model | Typically Bounded By | Key Takeaway |
| --- | --- | --- | --- |
| Fire-and-forget without confirms | Publish continuously; outcomes can be lost on failure | I/O and flow control | Never use as a "safe" baseline for orders |
| **Pipelined publisher confirms** | Send N messages, track ACK/NACK per send | In-flight window, storage/replication, consumers | Fits reliable publishers with retries/idempotency |
| **AMQP tx per message** | Publish then wait for `tx.commit-ok` | RTT and transaction handling | Does not replace DB atomicity; sharply reduces throughput |

## 6. Which Metrics Reflect Real Cost?

Measure **throughput**, **latency**, **durability outcomes**, and **resource cost** accurately instead of a single "messages/sec" chart.

### 6.1. Breaking Down the Timeline

An event-publishing request can span:

```text
T0: API receives request
T1: DB transaction commits
T2: RabbitTemplate sends basic.publish
T3: Broker routes to queue
T4: Broker completes persistence/replication
T5: Publisher receives confirm
T6: Consumer receives delivery
T7: Consumer commits business DB
T8: Broker receives consumer ACK
```

Distinct measurements:

- **Publish call latency**: from calling `RabbitTemplate.send(...)` until the method returns. With async confirms, this moment **does not prove the broker confirmed**.
- **Publisher confirm latency**: from publish until client receives confirm ACK/NACK (`T5 − T2`).
- **Queue waiting time**: message wait in the queue before consumption (`T6 − T3`), driven by backlog.
- **Business processing latency**: handler/DB time from receive to commit (`T7 − T6`).
- **End-to-end latency**: from business intent to consumer commit; may include retries/DLX.

Clocks across hosts can drift; cross-process latency needs synchronized clocks or tracing instrumentation rather than subtracting raw timestamps from two machines as exact truth.

### 6.2. A Useful Bound Estimate

If a publisher **awaits each confirm** with mean latency \(L\) seconds and only **one outstanding publish**:

\[
\text{Approximate throughput} \lesssim \frac{1}{L}
\]

With **up to \(W\)** publishes awaiting confirmation in flight:

\[
\text{Approximate throughput} \lesssim \frac{W}{L}
\]

This is only an **in-flight pipeline bound** via Little's Law, not a guarantee the broker achieves that rate. CPU, disk, network, queue leaders, consumers, and flow control can cap throughput lower.

Illustrative example (not an empirical benchmark):

| Mean Confirm Latency | Max In-Flight | Theoretical In-Flight Ceiling |
| ---: | ---: | ---: |
| 20 ms | 1 | 50 message/s |
| 20 ms | 20 | 1,000 message/s |
| 20 ms | 100 | 5,000 message/s |

Never raise \(W\) without bound. If the broker stalls or partitions, thousands of unresolved futures consume memory and trigger a **retry storm** on timeout. Use a bounded semaphore/backpressure and a durable outbox queue.

### 6.3. Keep Measurement Units Consistent

- `messages/s` must state **body size**, headers, encoding, consumer count, and destination queue count.
- `MiB/s` measures data bytes; a 100 KiB message behaves totally differently from a 100-byte message.
- `p50`, `p95`, `p99`, and `max` of **confirm latency** matter more than mean alone.
- Record **in-flight**, `messages_ready`, `messages_unacknowledged`, disk I/O, WAL/disk free, network, and CPU on every RabbitMQ node.
- Track ACK/NACK rates, returned unroutables, publisher timeouts, redeliveries, DLQ, DB errors, and **business duplicates prevented**.

## 7. Spring AMQP Example: Configuration and Confirm-Enabled Producer

Examples below target **Java 17+, Spring Boot 3.x / Spring AMQP 3.x**. For newer major releases, check compatible classes and properties before applying. The test broker needs permission to declare resources; switching from classic to quorum requires a **new queue**, since `x-queue-type` on an existing queue cannot be altered by redeclaration.

### 7.1. Declaring Two Benchmark Queues

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PerformanceTopology {

    @Bean
    public Declarables performanceDeclarables() {
        DirectExchange exchange =
                new DirectExchange("perf.events.x", true, false);

        Queue classic = QueueBuilder.durable("perf.classic.q").build();
        Queue quorum = QueueBuilder.durable("perf.quorum.q")
                .quorum()
                .build();

        return new Declarables(
                exchange, classic, quorum,
                BindingBuilder.bind(classic)
                        .to(exchange).with("perf.classic"),
                BindingBuilder.bind(quorum)
                        .to(exchange).with("perf.quorum")
        );
    }
}
```

This example assumes the test broker/vhost **does not already have** identically named queues. If the broker sets `default_queue_type=quorum`, the `classic` queue above must specify **explicit `x-queue-type=classic`** or matching vhost config so comparisons do not mix queue types. Add `.withArgument("x-queue-type", "classic")` to the builder if needed.

A quorum queue on a 3-node cluster can have 3 members; on a single-node broker, measurements **include zero network replication and do not represent HA**. `x-quorum-initial-group-size` must align with available healthy nodes and placement. Never force extra members on a single-node broker and call it a production benchmark.

### 7.2. Enabling Publisher Confirms and Returns

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 20
        acknowledge-mode: auto
```

`publisher-confirm-type: correlated` tracks each publish outcome. `publisher-returns: true` + `mandatory: true` detects unroutable messages. Spring's `acknowledge-mode: auto` means **the container ACKs after the listener succeeds**, unlike RabbitMQ consumer `autoAck=true` which does not wait for processing.

### 7.3. Producer Preserving `eventId` and Awaiting Confirm Safely

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReliablePublisher {
    private final RabbitTemplate template;

    public ReliablePublisher(RabbitTemplate template) {
        this.template = template;
    }

    // Demo uses synchronous wait to illustrate latency,
    // NOT the way to achieve maximum throughput.
    public void publishAndWait(
            String exchange, String routingKey,
            String eventId, byte[] jsonBody) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(eventId);

        // This ID represents ONE publish attempt; eventId stays
        // the same if the logical event needs to retry.
        CorrelationData attempt = new CorrelationData(
                eventId + "-" + UUID.randomUUID());

        template.send(exchange, routingKey,
                new Message(jsonBody, props), attempt);

        CorrelationData.Confirm confirm =
                attempt.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK: " + confirm.getReason());
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                    "Unroutable: " + attempt.getReturned().getReplyText());
        }
    }
}
```

**Requirements:** requires `CorrelationData.getFuture()` (Spring AMQP 3.x+) and confirms/returns enabled. Setting `mandatory` on the template is required to detect unroutable messages via returns; a confirm ACK can occur **even when no queue receives the message**.

This example intentionally **waits per confirm**, which can slow down the publisher. For production optimization, send multiple messages with **distinct futures**, enforce a bounded in-flight window, and await confirms asynchronously or in batches instead of blocking one thread per message.

On timeout, never assume "the broker never received it"; republishing can create **duplicates**. Reuse `eventId`, back with an outbox, and make consumers idempotent.

## 8. Same RabbitTemplate API, Two Different Transaction Modes

To evaluate **AMQP transactions** in an isolated benchmark, configure:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TransactionalTemplateConfiguration {

    @Bean("txRabbitTemplate")
    public RabbitTemplate txRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

Without an active external Spring transaction, operations on a transactional template typically wrap each operation in an AMQP commit/rollback. With an outer `@Transactional` database boundary and `channelTransacted=true`, RabbitMQ's transaction can synchronize with Spring via **Best Efforts 1PC**; that still **does not guarantee both systems commit atomically**.

**Critical for benchmarks:** never share a channel between transactional mode and confirm mode; they are **mutually exclusive** in AMQP 0-9-1. In your lab, run **two independent test passes** (confirms config vs. transactional config) with separate beans/connections so channels are never reused in the wrong mode.

Transactional execution example:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class TransactionalPublishExample {
    private final RabbitTemplate txTemplate;

    public TransactionalPublishExample(
            @Qualifier("txRabbitTemplate") RabbitTemplate txTemplate) {
        this.txTemplate = txTemplate;
    }

    public void sendOne(String eventJson) {
        // Demo: one publish and one AMQP commit.
        txTemplate.convertAndSend(
                "perf.events.x", "perf.classic", eventJson);
    }
}
```

When comparing against a publisher using **asynchronous confirms**, note explicitly that the two paths provide different semantics. Transactions can batch operations, yet using one large transaction for throughput stretches hold times, widens rollback blast radius, and makes message visibility timing harder to predict.

### When Transactions Are Unnecessary

| Goal | Usually Better Alternative |
| --- | --- |
| Know the broker accepted the event | Publisher confirms + mandatory returns |
| Protect DB write + event publish | Transactional outbox + confirm-based relay |
| Prevent duplicate processing | Inbox/unique constraint + idempotent handler |
| ACK only after DB commit | Synchronous Spring listener + DB transaction, ACK on outcome |
| Cut publish latency while keeping reliability | Bounded-in-flight async confirms, batching/pipelining |
| Require multi-op atomicity **strictly within one AMQP channel** | Evaluate `channelTransacted=true`; prove need with failure tests |

## 9. Consumer Throughput: Raising Concurrency Does Not Erase Persistence Cost

A consumer may run slowly due to the database, downstream HTTP calls, or CPU. Raising `concurrency` and `prefetch` only affects the **receiving side**—it does not eliminate broker disk fsyncs or quorum replication.

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkerFactoryConfiguration {

    @Bean("measuredListenerFactory")
    public SimpleRabbitListenerContainerFactory measuredFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

This configuration holds up to **40 unacknowledged deliveries across two consumers** under normal QoS. It does **not** mean 40 threads are querying the DB simultaneously: each synchronous consumer executes its listener on the container's schedule, while prefetch governs how many deliveries the broker keeps outstanding.

### 9.1. What Do Concurrency and Prefetch Change?

| Change | Can Improve | Can Harm |
| --- | --- | --- |
| Raising consumer count | Parallelizes handlers, hides DB/HTTP latency | Increases DB contention, reorders completions, adds connections/channels |
| Raising prefetch | Cuts wait for broker deliveries, boosts throughput | Raises memory/unacked, hurts fairness, widens redeliveries on crash |
| Batch/manual multi-delivery ACK | Reduces ACK frames on certain workloads | Risks ACKing uncommitted deliveries if `multiple=true` is misused |
| Shrinking message size | Cuts network/storage/serialization overhead | Must not strip required business fields |
| Reducing destination queues per publish | Reduces stored copies/fanout work | Changes routing/subscriber semantics |
| Adding quorum replicas | Raises fault tolerance with proper placement | Adds disk/network load and can raise confirm latency |

`AcknowledgeMode.AUTO` remains appropriate when synchronous listeners return only after the DB transaction commits. Never submit tasks to an executor and return immediately: the container can ACK before side effects complete. With async listeners/Futures, tie ACKs to completion via Spring AMQP and test failure windows.

### 9.2. Use Database Idempotency So You Never Trade Correctness for Throughput

Multiple consumers and retries can produce duplicates:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Inside **one database transaction**:

```text
BEGIN
  INSERT processed_events(event_id)
    ON CONFLICT DO NOTHING
  IF inserted:
    update business state / create shipment
COMMIT
Spring AMQP listener returns successfully -> ACK
```

If the consumer commits to the DB and crashes before ACKing, RabbitMQ can redeliver. The unique constraint makes the retry a no-op—**neither replication nor publisher confirms make delivery exactly-once on their own**.

## 10. Proper Benchmark Design: Change One Factor per Run

Before benchmarking, build an isolated environment with RabbitMQ matching **production major version, cluster layout, disk type, and RTT**. Testing on a single Docker container on a laptop does not represent 3-node quorum replication.

### 10.1. Controlled Variables

| Group | Hold Constant |
| --- | --- |
| Payload | Sizes 1 KiB / 16 KiB / 128 KiB; production-representative small/large mix |
| Producer | Instance count, channels, connections, in-flight window, rate limits |
| Routing | Exchange type, queues hit per publish, key distribution |
| Consumer | Consumer count, prefetch, ACK mode, simulated DB duration |
| Broker | RabbitMQ version, queue type, replica count/membership, leader placement |
| Infrastructure | CPU, RAM, SSD/NVMe, disk alarms, inter-node network, TLS |
| Data state | Empty initial queue or identical backlog; never mix runs |
| Measurement | Warm-up, measurement window, p50/p95/p99, throughput, error counts |

Never run benchmarks on a production broker serving live orders. Saturation tests can fill disks and trigger memory/disk alarms, impacting the entire vhost/node.

### 10.2. Minimum Experiment Matrix

| Case | Queue | Message | Producer Reliability | What It Measures |
| --- | --- | --- | --- | --- |
| A | Classic durable | Persistent | Confirms (pipelined) | Reliable single-replica baseline |
| B | Quorum 3 members | Persistent | Confirms (pipelined) | Replication and consensus cost |
| C | Classic durable | Persistent | AMQP transaction per publish | Commit round-trip cost |
| D | Quorum 3 members | Persistent | AMQP transaction | Combined cost where supported; never mix with confirms on same channel |
| E | Classic durable | Transient | No confirms | Lab throughput ceiling **only**; never substitute for Case A |
| F | Quorum 3 members | Persistent | Confirms (window 1 vs 100 vs 500) | Pipelining effect and in-flight bounds |

Run each case multiple times, alternating order to eliminate warm-cache/I/O bias. Compare not only peak throughput but also **confirm p99, free disk, recovery time, queue backlog, and publish errors**.

### 10.3. RabbitMQ PerfTest on a Test Broker

[RabbitMQ PerfTest](https://perftest.rabbitmq.com/) simulates AMQP 0-9-1 publishers/consumers with options for message size, persistence, confirmations, prefetch, and queue types.

Example on a **Bash shell** after downloading a compatible `perf-test.jar`:

```bash
# Classic queue: persistent messages, 1 publisher,
# 2 consumers, max 200 unconfirmed publishes.
java -jar perf-test.jar \
  --id classic-confirm-lab \
  --queue perf-classic-lab \
  --producers 1 --consumers 2 \
  --size 1024 --flag persistent \
  --confirm 200 --qos 100

# Quorum queue: same message size, publisher, and consumers.
# Must run against a 3-node test CLUSTER to measure real replication.
java -jar perf-test.jar \
  --id quorum-confirm-lab \
  --quorum-queue --queue perf-quorum-lab \
  --producers 1 --consumers 2 \
  --size 1024 --flag persistent \
  --confirm 200 --qos 100
```

Flags shown reflect current PerfTest conventions: `--quorum-queue` declares a quorum queue; `--confirm` sets max unconfirmed publishes; `--qos` sets consumer prefetch. Always use **fresh queue names** to avoid colliding with existing queues of another `x-queue-type`. Run `java -jar perf-test.jar --help` on your installed jar in case flags vary.

**Never compare a confirm-enabled producer against a confirm-disabled producer and call one queue type "faster"**: that changes the acknowledgment protocol, not just the queue. Likewise, consumers receiving new messages does not prove publishes would survive simultaneous cluster power loss.

### 10.4. Sample Result Table to Populate (Not Real Measurements)

| Case | Throughput (msg/s) | Confirm p95 / p99 | Disk Write (MB/s) | Intra-Cluster Network (MB/s) | Lost/Duplicates After Fault Test |
| --- | --- | --- | --- | --- | --- |
| A | Fill from benchmark | Fill measured | Fill measured | Fill measured | Reconciled |
| B | Fill from benchmark | Fill measured | Fill measured | Fill measured | Reconciled |
| C | Fill from benchmark | No confirm mode; measure `tx.commit` latency | Fill measured | Fill measured | Reconciled |
| D | Fill from benchmark | Measure `tx.commit` latency | Fill measured | Fill measured | Reconciled |

**Reports must tie to SLOs and decisions:** e.g., "end-to-end p99 under 400 ms, broker durable & replicated confirmed, tolerates single-node loss, zero double charges" is a far better engineering criterion than "hit 10,000 msg/s" alone.

## 11. Hands-On Scenarios on Durability and Recovery

### Experiment A — Persistence Is Not Successful Publish

1. Create a classic durable queue and use persistent messages.
2. Temporarily disable publisher confirms **on the lab broker only**, publish many messages, and simulate a connection drop / producer kill.
3. Inspect which messages actually exist in the queue and reconcile IDs.
4. Re-run with confirms; distinguish confirmed publishes from **unknown** outcomes.
5. Takeaway: never drop `eventId`/outbox just because the queue is durable.

### Experiment B — Quorum Surviving Single-Member Loss

1. Use a 3-node cluster; create a 3-member quorum queue. Check actual membership and leader via Management UI/CLI.
2. Publish persistent messages, wait for **publisher confirms**, and log every confirmed `eventId`.
3. Take down **one** member node cleanly; observe leader election if it was the leader.
4. Continue publishing/consuming while the remaining two members maintain quorum.
5. Reconcile confirmed event IDs against consumer/DB state; identify duplicates from retries.
6. Restore the node and observe follower catch-up. Never intentionally kill nodes in production.

### Experiment C — Loss of Quorum

1. On a 3-node lab cluster, simulate leaving only one member of the queue online.
2. Observe publish timeouts/NACKs/queue unavailability; never treat absence of an immediate client exception as broker commit.
3. Restore majority membership and wait for leader/replication to stabilize.
4. Retry unconfirmed events using the same logical `eventId`.
5. Verify inbox/DB idempotency creates zero duplicate side effects.

### Experiment D — Transactions vs. Confirms Across Two Separate Runs

1. Run with pipelined confirms; record throughput/confirm latency and CPU.
2. Stop the app, switch to a separate transacted config with identical payloads/routing, and measure throughput/`tx.commit` latency.
3. Inject an exception before commit in a transacted flow; verify rollback per AMQP semantics.
4. Combine DB transaction + AMQP and inject a failure **after DB commit but before AMQP commit** in the lab; observe why Best Efforts 1PC is not atomic.
5. Conclude how outbox/inbox solves recovery.

### Experiment E — Large Messages and Multi-Queue Fanout

1. Run cases A/B with 1 KiB, 16 KiB, and 128 KiB messages.
2. Increase destination queues per publish from 1 to 3 in an isolated test topology.
3. Watch **disk, inter-node network, publisher confirm latency, and memory**; fanout forces the broker to copy messages into multiple queues, potentially spanning multiple replication groups.
4. If PerfTest only tests a single queue, state that limitation clearly when production has dozens of queues.

## 12. Tune by Root Cause, Not Guesswork

| If You Observe... | Measure Next | Conditional Action |
| --- | --- | --- |
| High confirm p99 with low publisher CPU | Disk latency, quorum health, network RTT, I/O wait | SSD/NVMe, leader/follower placement, async confirms with sized window |
| Low throughput with window=1 | RTT and per-confirm wait duration | Widen bounded in-flight window; never drop confirms |
| Slow downstream DB, growing queue backlog | DB connection pool, query latency, consumer processing | Optimize handlers/DB, raise concurrency within bounds |
| `messages_unacknowledged` climbing fast | Prefetch, hung handlers, DB timeouts | Lower prefetch or fix bottleneck, inspect ACK lifecycle |
| Disk alarm triggered | Per-node disk free, WAL backlog, total queues/replicas | Add capacity, apply backpressure, tighten retention where valid |
| Quorum has no leader / cannot publish | Online members, majority, network partitions | Restore quorum; never force minority writes |
| 128 KiB messages tank throughput | Bytes/s, per-replica disk/network, serialization | Trim payloads or store blobs externally and pass references **where appropriate** |
| `tx.commit` becomes the bottleneck | RTT, commit frequency, ops per transaction | Migrate reliable publishing to confirms/outbox if semantics allow |
| Broker CPU overloaded from many queues | Queue count, consumers, leader distribution, churn | Partition/coalesce per proven topology; never merge queues blindly |
| Publish errors spike as rate rises | NACKs/returns/timeouts, flow control, disk alarms | Cap rate and in-flight count; add backoff retries |

Never change multiple variables at once. Raising `prefetch`, `concurrency`, and replica count in the same run makes it impossible to isolate what drove performance.

### Useful Metrics for Reconciliation

| Layer | Metrics / Counters |
| --- | --- |
| Spring producer | Publishes attempted, confirmed ACK/NACK, returns, timeouts, confirm p95/p99 |
| RabbitMQ queue | Publish rate, deliver rate, ACK rate, `messages_ready`, `messages_unacknowledged` |
| Quorum | Member count, queue leader, replication lag/health, leader elections, catch-up |
| RabbitMQ node | Disk free/alarm, disk I/O wait, WAL, memory, CPU, network throughput |
| Consumer | Listener latency, error/retry/requeue/DLQ counts, DB transaction latency |
| Business | Event IDs processed, duplicates prevented, missing aggregate versions, order state |

Micrometer Observation can instrument Spring AMQP producers/consumers, yet **tracing spans or method durations do not replace publisher-confirm latency**; instrument future callbacks or scoped confirm timing directly. RabbitMQ cluster metrics must come from the broker's Prometheus exporter/management telemetry.

## 13. Dangerous Misconceptions

1. **"A durable queue guarantees messages are never lost."** You must account for persistent messages, publish confirmations, and queue type.
2. **"Publisher confirm ACK means the consumer ACKed and committed to the DB."** Those are two independent processes.
3. **"Persistent messages on classic and quorum queues do the exact same fsync before confirming."** Storage/durability semantics differ.
4. **"A quorum queue on one node survives losing one node."** One member means 1/1 quorum; losing it leaves zero active queue members.
5. **"Adding quorum members always increases throughput."** Replication costs resources and the leader still serializes log entries.
6. **"Quorum queues are always slower than classic queues on every workload."** Benchmark your exact version, hardware, and workload instead of guessing from queue names.
7. **"Enabling AMQP transactions and publisher confirms on the same channel is safest."** The two modes are mutually exclusive.
8. **"Spring `@Transactional` makes DB commits and RabbitMQ commits atomic."** Best Efforts 1PC still has a failure window; outbox/inbox is usually needed.
9. **"Increasing consumer concurrency makes publishing confirm faster."** Consumer concurrency does not remove broker write/replication cost.
10. **"`prefetch=500` means 500 threads are processing."** Prefetch bounds outstanding consumer deliveries, not thread count.
11. **"Returning from `RabbitTemplate.send` means the publish is safe."** With async confirms, method return is not broker confirmation.
12. **"Turning off confirms and getting faster numbers proves the system is optimized."** You changed the durability contract.
13. **"Retrying a publish after timeout cannot duplicate."** The broker may already have persisted it; preserve logical event IDs.
14. **"Benchmarking one RabbitMQ node proves quorum cluster fault tolerance."** You must test member failures and majority recovery.

## 14. Self-Check Questions

1. What distinguishes **durable queues**, **persistent messages**, and **publisher confirms**?
2. Why don't RabbitMQ 4.x classic queues protect against permanent loss of the hosting node, even when durable?
3. For a 3-member quorum queue, how many members must remain alive? How does fault tolerance change with 5 members?
4. Which network, disk, and leader-placement factors affect quorum queue confirm p99?
5. Why doesn't `tx.commit` on an AMQP channel atomically commit a database transaction?
6. Can you enable `confirm.select` on a channel already in `tx.select` mode? Why or why not?
7. If a consumer commits to the DB and crashes before ACKing, does quorum replication prevent redelivery? What design handles it?
8. At \(L=20\) ms, why can publisher `window=1` severely cap throughput compared to `window=100`?
9. If `RabbitTemplate.send` returns immediately while its confirm future is still incomplete, can the API claim "message durably persisted"?
10. Design a benchmark comparing classic persistent+confirms vs. quorum persistent+confirms—which variables must stay fixed?
11. When throughput rises alongside DLQ/redelivery counts, why can't you declare tuning successful?
12. Describe when to use a **transactional outbox** and why consumer idempotency is still required.
13. If production runs three RabbitMQ nodes yet a quorum queue only has one member due to misconfiguration, what must you check before claiming HA?
14. Why must **message size and routed queue count** be reported alongside messages/s?

**Key Takeaway:** Persistence uses storage for durability, quorum replication uses Raft and majorities for node fault tolerance, and AMQP transactions add channel commit semantics with distinct overhead; **none of them alone gives you exactly-once delivery or database atomicity**. For critical event pipelines, select queue types by RPO/fault tolerance, pair **persistent messages, pipelined publisher confirms, post-commit ACKs, and idempotency/outbox**. Evaluate every tuning change to in-flight windows, consumer concurrency, prefetch, or transactions via **throughput, p95/p99, disk/network metrics, and fault-injection results**, never a single speed metric.

### Official References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, majorities, publisher confirms, reliability, limitations, and membership.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue storage and non-replicated scope.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACKs, confirms, batching, latency, and transaction vs. confirm modes.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): workloads, disk I/O, queue storage, WAL, and benchmarks.
- [RabbitMQ — How Are Messages Stored?](https://www.rabbitmq.com/blog/2025/01/17/how-are-the-messages-stored): comparing fsync/confirm behavior across classic, quorum, and streams.
- [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): transaction scope and when `tx.commit-ok` takes effect.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, external transactions, and Best Efforts 1 Phase Commit.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing, publisher confirms, returned messages, and scoped operations.
- [Spring AMQP — QueueBuilder JavaDoc](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/core/QueueBuilder.html): `.durable()`, `.quorum()`, and queue arguments.
- [RabbitMQ PerfTest](https://perftest.rabbitmq.com/): benchmarking, `--quorum-queue`, confirms, prefetch, and queue types.
