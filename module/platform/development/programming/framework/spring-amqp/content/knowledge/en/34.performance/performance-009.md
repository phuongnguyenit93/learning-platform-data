# Evaluating Queue Backlogs, Priority Messages, and Skewed Load

A system built with **Spring AMQP** might ingest 10,000 requests per minute, receive successful publisher confirms, and keep `@RabbitListener` running—yet users still wait for their orders to process. In RabbitMQ, **queue backlogs** grow when producers outpace processing capacity, consumers stall on downstream resources, failing messages loop in excessive retries, or a subset of queues/shards absorbs skewed traffic while others sit nearly empty.

A common reflex is raising `prefetch`, adding consumers, or enabling **message priority**. Yet those knobs solve completely different problems. Prefetch is not thread count, adding consumers does not lift database bottlenecks, and message priority only influences **which ready message is picked next**—it never recalls low-priority messages already prefetched and never guarantees a high-priority transaction always finishes first.

This lesson belongs to the **Performance** chapter of the **SPRING_AMQP** module. Using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, consumer acknowledgements, retries, and dead-lettering, we will diagnose backlogs, priority mechanisms, and skewed loads using **measured data**, then apply adjustments without sacrificing business correctness.

**After this lesson, you will be able to:**

- Interpret `messages_ready`, `messages_unacknowledged`, publish/deliver/ACK rates, redeliveries, and work age accurately.
- Estimate backlog growth rate and drain time while producers continue publishing.
- Explain the limits of RabbitMQ **message priority**, its interaction with `prefetchCount`, and parallel processing.
- Configure a classic priority queue and publish priorities via `RabbitTemplate` in Spring AMQP.
- Detect **hot queues**, **hot shards**, **slow consumers**, **poison messages**, and load skew across instances/nodes.
- Design business-key partitioning, separated priority lanes, or admission control/backpressure aligned with SLAs.
- Structure benchmarks and alerts to improve **p95/p99 end-to-end latency**, not merely raw messages/second.

## 1. What Is a Queue Backlog Really?

Backlog is work that has entered the system but **has not yet completed against the target outcome**. In RabbitMQ AMQP 0-9-1, the broker commonly reports:

| Metric | Meaning | Common Misconception |
| --- | --- | --- |
| `messages_ready` | Messages sitting in the queue awaiting delivery to a consumer | "This is all unfinished work" |
| `messages_unacknowledged` | Messages delivered but not yet ACKed; may be processing or buffered in prefetch | "All of these are actively running on CPU" |
| `messages` | Typically `ready + unacknowledged` combined | "These are guaranteed completed business transactions" |
| `consumers` | Subscriptions registered on the queue | "N consumers means N messages commit every instant" |
| Publish / deliver / ACK rate | Rate of broker operations | "ACK equals successful business completions" |
| Redelivery rate | Messages delivered again | "Consumers definitely deduplicated them safely" |
| DLQ depth | Messages resting in the dead-letter queue | "Failed messages are done and handled" |

Suppose a system has `ready=9,000`, `unacked=1,000`, and retries waiting in a side queue. The **primary queue backlog** is roughly 10,000 unfinished deliveries, while the **end-to-end business backlog** may also include retry queues, unpublished outbox rows, and ACKed tasks whose downstream steps have not settled.

```mermaid
flowchart LR
    P["Publisher / Outbox"] --> X["Exchange"]
    X --> Q["Primary queue<br/>ready = 9000"]
    Q --> C["Consumers<br/>unacked = 1000"]
    C -->|"Commit + ACK"| D["Business DB"]
    C -->|"Backoff retry"| R["Retry queue"]
    R -->|"TTL/DLX"| Q
    C -->|"Permanent error"| E["DLQ"]
    Q -.-> M["RabbitMQ metrics"]
    C -.-> A["App: latency / success"]
    D -.-> A
```

**Scope dictates the metric:** if the SLA states "orders must be invoiced within 30 seconds", measure the **age of events lacking an invoice** from the business source. Low `messages_ready` while all events are trapped in a retry queue is still an SLA breach.

### 1.1. "Ready = 0" Does Not Mean Zero Backlog

With 20 consumers and `prefetch=100`, the broker can pre-deliver thousands of messages. `messages_ready` drops to 0 while `messages_unacknowledged` surges. If each consumer handles **one** message at a time, most deliveries simply wait inside client prefetch buffers rather than actively executing.

The same happens if listeners receive messages and hang on a DB lock, call slow external APIs, or forget to ACK in manual mode. To know whether work is actually progressing, inspect **ACK rate, business commit rate, listener duration, and message age**, not just ready depth.

## 2. Estimating Backlog Growth Rate and Drain Time

Let:

- `λ` (*lambda*): rate of new messages arriving at the queue, in messages/second.
- `μ` (*mu*): **effective completion rate**, usually taken from post-success ACKs; if ACKs do not reflect success, use business metrics.
- `B`: current backlog measured over the same boundary.
- `Δt`: measurement interval, in seconds.

In a simplified steady-rate model without retry loops or dropped messages:

\[
\Delta B \approx (\lambda-\mu)\,\Delta t
\]

When `μ > λ`, the time to drain the backlog toward 0 while continuing to accept new arrivals is approximately:

\[
T_{\text{drain}}\approx\frac{B}{\mu-\lambda}
\]

Conversely, if `μ \leq λ` persistently, **you cannot drain the backlog simply by waiting**.

### Calculation Example

Suppose the system receives **850 messages/second** while consumers complete **750 messages/second**:

- The backlog grows by about **100 messages/second**.
- Over 10 minutes, the backlog expands by roughly **60,000 messages**.
- After optimizations lift processing throughput to **1,100 messages/second** while the producer stays at 850 messages/second, net drain capacity is **250 messages/second**.
- With a **60,000-message** backlog at that point, estimated drain time is `60,000 / 250 = 240 seconds`, or roughly **4 minutes**.

All figures above are for **rough capacity planning**. In reality, λ/μ fluctuate, messages vary in processing duration, retry loops inject extra deliveries, and DB or broker bottlenecks shift with load.

### 2.1. Applying Little’s Law Within Consistent Boundaries

In a **stable** system with metrics spanning the exact same boundary, Little’s Law gives:

\[
L = \lambda_{\text{effective}} \times W
\]

Where `L` is the average items in the **measured stage**, `λ_effective` is effective throughput, and `W` is average residence time in **that stage**. Never divide queue `messages_ready` by end-to-end time spanning database, retries, and downstream processing and treat the result as exact.

For example, if an average of **2,000 messages wait in the queue** at a steady **400 messages/second**, mean queue waiting time is roughly **5 seconds** under stability. Even then, tail latency, message priority, prefetch, and skewed load can force a subset of messages to wait **far longer** than the mean.

**Conclusion:** evaluate backlogs along at least three dimensions: **unfinished item count**, **ingress–egress rates**, and **work age/latency**.

## 3. Locate the Bottleneck Before Increasing Concurrency

Raising `concurrentConsumers` usually helps only when consumer capacity itself is the **parallelizable** choke point. If commit time is rising because the database connection pool is exhausted, adding consumers makes things worse.

| Symptom | Initial Suspect | Evidence to Collect |
| --- | --- | --- |
| `ready` climbs, `consumers=0` | Listener not subscribed, missing queue, permission/connection failure | Container events, broker `consumer_count`, logs |
| `ready` climbs, `unacked` very low | Consumers not pulling fast enough, tiny prefetch, stalled executor, dispatch error | Deliver rate, thread pool, listener startup, channel closes |
| `unacked` near `prefetch × consumers`, slow ACKs | Slow listener, DB lock/API timeout, missed ACK, or large prefetch buffering | Listener p95/p99, DB pool, thread dumps, ACK mode |
| Redeliveries spike, low success throughput | Hot NACK/requeue, crash loop, or poison message | Retry counts, DLQ, exception categories |
| Slow publisher confirms, connection blocked | Broker memory/disk alarm, network or storage pressure | Broker alarms, disk I/O, confirm latency |
| Only one queue/shard builds backlog | Hot key, skewed routing, slow consumer on that shard | Per-shard arrival rate, key distribution, worker latency |
| High broker CPU after enabling priority | Too many priority levels, message churn/queue overhead | CPU, memory, throughput, priority distribution |

### 3.1. Distinguishing Three Latencies

1. **Publish latency:** from `RabbitTemplate` send until the producer receives broker confirmation, if confirms are enabled.
2. **Queue waiting latency:** from queue entry until a consumer begins processing; not necessarily exposed directly by broker metrics.
3. **Processing/completion latency:** from listener start until business transaction/side effect finishes, before ACK/retry.

End-to-end latency generally spans all three **plus retries**, though you should never sum them mechanically when an event replays multiple times. Use **event IDs** and reliable timestamps to measure business latency.

If tuning `prefetch` drives apparent queue wait toward 0 only to leave messages waiting longer inside consumer prefetch buffers, **end-to-end latency may not improve at all**.

## 4. How Does Message Priority Work in RabbitMQ?

**Message priority** is metadata attached to a message. The broker can favor **ready messages in a priority-enabled queue** over lower-priority ones. It does not mean high-priority messages preempt CPU immediately, halt low-priority work already executing, or commit ahead of every other message.

For a priority-enabled **classic queue**, declare the queue with argument `x-max-priority`. Messages are published with an integer `priority`; the broker uses the queue setting to order ready deliveries. Choose **few priority levels** because each level adds resource/scheduling overhead; RabbitMQ typically recommends a low number such as **5** rather than spreading across dozens or hundreds of levels.

```text
orders.priority (classic queue, x-max-priority = 5)

ready: LOW-A(p=1), LOW-B(p=1), HIGH-C(p=5), LOW-D(p=1)

If HIGH-C is still ready when the broker picks the next delivery:
   HIGH-C can be delivered ahead of ready LOW-* messages.

However, if LOW-A/LOW-B were already prefetched to a consumer:
   HIGH-C does NOT pull them back to the queue;
   HIGH-C also does NOT preempt an in-flight transaction.
```

### 4.1. Differences by Queue Type

| Queue Type | Priority Mechanism | Decision Notes |
| --- | --- | --- |
| **Classic queue** | Supports multiple priority levels via `x-max-priority` | More levels add overhead; priority mainly affects ready messages |
| **Quorum queue** | Recent RabbitMQ versions offer a **two-priority mechanism** (normal/high) with distinct rules | Do not assume classic `x-max-priority` applies; check exact broker version and quorum behavior |
| **RabbitMQ stream** | Append-only log/offset model, not a classic `x-max-priority` reordering work queue | Split streams/partitions or lanes and handle priority in the app if needed |

**Never assume compatibility merely from the word "queue".** Any design relying on priority must verify the queue type and documentation for the exact **RabbitMQ release** deployed. You cannot convert an existing classic queue into a quorum queue by redeclaring the same name with new arguments.

### 4.2. Two Things Message Priority Cannot Do

**It cannot preempt in-flight work.** Consumer A may already be running a 20-second API call for a low-priority task. A high-priority task arriving later still has to wait for available execution capacity.

**It cannot guarantee a strict SLA.** If high-priority arrivals stay too dense, low-priority work can starve indefinitely; if consumers or retries vary on the same queue, completion order still depends on processing duration, DB locks, redeliveries, and routing. Priority is **relative scheduling preference**, not a deadline contract.

## 5. Configuring a Classic Priority Queue with Spring AMQP

Example service with a priority queue receiving `invoice.create` commands:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoicePriorityTopology {

    @Bean
    DirectExchange invoiceCommandsExchange() {
        return new DirectExchange("invoice.commands", true, false);
    }

    @Bean
    Queue invoicePriorityQueue() {
        // Lab chooses a CLASSIC queue to illustrate x-max-priority.
        return QueueBuilder.durable("invoice.priority")
                .withArgument("x-queue-type", "classic")
                .withArgument("x-max-priority", 5)
                .build();
    }

    @Bean
    Binding invoicePriorityBinding(Queue invoicePriorityQueue,
                                   DirectExchange invoiceCommandsExchange) {
        return BindingBuilder.bind(invoicePriorityQueue)
                .to(invoiceCommandsExchange)
                .with("invoice.create");
    }
}
```

**Compatibility warning:** if the environment already has `invoice.priority` declared without `x-max-priority`, redeclaring with the new argument can fail with `406 PRECONDITION_FAILED`. Priority queues must be provisioned accurately from the start or migrated cleanly to a new queue. If the broker/vhost enforces a default queue type or policy, verify operational conditions.

### 5.1. Setting Priority in RabbitTemplate

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class InvoicePriorityPublisher {
    private final RabbitTemplate rabbitTemplate;

    public InvoicePriorityPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String invoiceId, int requestedPriority) {
        int normalized = Math.max(0, Math.min(5, requestedPriority));
        String body = "CREATE|" + invoiceId;

        rabbitTemplate.convertAndSend(
                "invoice.commands", "invoice.create", body,
                message -> {
                    message.getMessageProperties().setMessageId(invoiceId);
                    message.getMessageProperties().setPriority(normalized);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

`MessageProperties.setPriority(...)` sets the AMQP 0-9-1 message property. `x-max-priority` governs how the queue supports/ranks that value; **setting priority on a message sent to a queue without priority support yields no prioritization**. This example clamps input to 0–5, whereas production needs **governed business rules**: who may request priority, quotas on high priority, auditing, and never trusting arbitrary priorities supplied by untrusted external clients.

**Note:** persistent delivery mode and durable queues aid durability under appropriate conditions, yet do not provide "exactly once" processing. Producers should use publisher confirms/returns and an outbox when commands must not be lost; consumers should be idempotent and ACK post-commit.

### 5.2. Listener with Deliberate Concurrency and Prefetch

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoicePriorityListenerConfig {
    @Bean("invoicePriorityListenerFactory")
    SimpleRabbitListenerContainerFactory invoicePriorityListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(5);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoicePriorityListener {
    private final InvoiceService service;

    public InvoicePriorityListener(InvoiceService service) {
        this.service = service;
    }

    @RabbitListener(
        id = "invoice-priority-worker",
        queues = "invoice.priority",
        containerFactory = "invoicePriorityListenerFactory")
    public void onInvoiceCreate(String command) {
        // Application-implemented InvoiceService: transaction + idempotency.
        service.processOnce(command);
    }
}
```

In `AcknowledgeMode.AUTO`, the container ACKs after the listener returns cleanly, while exceptions follow the listener/error-handler policy. Never call `basicAck` manually in AUTO mode. When explicit per-delivery control is needed, use `MANUAL` mode and ACK **after transaction commit**.

**Do not treat `prefetch=5` as a universal optimum.** It is simply an experimental choice balancing throughput against messages buffered inside consumers. With priority queues, **measure high/normal/low latency after every prefetch adjustment**.

## 6. How Prefetch Affects Priority "Sharpness"

RabbitMQ cannot reprioritize messages **already delivered** to a consumer. When `prefetchCount` is high, many low-priority messages can be pulled from the queue and buffered on the client; high-priority arrivals must wait for those in-flight credits/slots to clear.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Priority queue
    participant C as Consumer (prefetch=4)
    P->>Q: LOW-1, LOW-2, LOW-3, LOW-4
    Q->>C: Deliver LOW-1..LOW-4 (unacked)
    P->>Q: HIGH-5
    Note over Q,C: HIGH-5 cannot recall already-delivered LOW-*
    C-->>Q: ACK LOW-1
    Q->>C: Credit freed to deliver HIGH-5
```

| Configuration | Potential Benefit | Risk / Cost |
| --- | --- | --- |
| Single consumer, `prefetch=1` | Prioritizes ready messages on every credit grant; easy to observe | Throughput can drop on ultra-fast messages over high network latency |
| Multiple consumers, `prefetch=1` | Parallelism with minimal consumer-side buffering | High can still commit after already-running low tasks |
| Multiple consumers, `prefetch=20` | Cuts round-trips/broker waits, can raise throughput | More low messages sit unacked; high waits longer for workers |
| Large prefetch + async handlers | Can hold lots of work in the client | Complex ACK/thread safety, out-of-order completion, higher memory |

Suppose 4 consumers run with `prefetch=20`. The broker can dispatch up to roughly **80 unacknowledged deliveries** under normal scenarios; that **does not mean 80 messages process concurrently**. With synchronous SMLC listeners, about four consumer threads actively work while the rest wait.

**Tuning strategy:** raise prefetch to boost throughput only when network round-trips actually bottleneck you; if keeping high-priority latency low is the goal, try lowering prefetch and measure **high-priority p95/p99 wait times** alongside total throughput. Lowest prefetch does not always win—workload and queue type matter.

## 7. Message Priority Is Not Consumer Priority

RabbitMQ also has **consumer priority**, typically set via the `x-priority` argument on `basic.consume`. It determines **which consumer is preferred to receive deliveries** from the same queue, without changing the priority of **messages** inside the queue.

| Mechanism | Attached To | What It Controls |
| --- | --- | --- |
| **Message priority** | Message `priority` property + priority-enabled queue | Which ready message gets dispatched first when levels differ |
| **Consumer priority** | Consumer subscription argument `x-priority` | Which consumer is preferred to receive messages |
| **Routing/queue lane priority** | Exchanges, queues/bindings, worker pools | Dedicates capacity/resources to specific work classes |
| **Business priority** | Business contracts, deadlines, tenant tiers | Defines SLAs and classification; not automatic in RabbitMQ |

For example, two consumer groups read the same queue: a "primary" group with higher consumer priority than a "standby" group. That **does not make HIGH messages process ahead of LOW messages** without message priority or dedicated lanes.

Never use consumer priority as a multi-tenant fairness scheduler: consumer priority is not weighted-fair queueing across customers.

## 8. Single Priority Queue vs. Separate Priority Queues (Lanes)?

When one worker pool handles similar tasks and the goal is simply "HIGH usually goes first while ready", **a single classic priority queue** may suffice. When strict deadlines apply or task durations vary wildly across classes, consider **separate lanes**:

```mermaid
flowchart LR
    P["Order API"] --> X{"orders.commands<br/>direct exchange"}
    X -->|"priority.high"| H["orders.high<br/>Dedicated queue"]
    X -->|"priority.normal"| N["orders.normal<br/>Dedicated queue"]
    X -->|"priority.bulk"| L["orders.bulk<br/>Dedicated queue"]
    H --> HC["High worker pool<br/>reserved capacity"]
    N --> NC["Normal worker pool"]
    L --> LC["Bulk worker pool<br/>bounded"]
    HC --> D["Order DB"]
    NC --> D
    LC --> D
```

| Criterion | Single Priority Queue | Multiple Queues / Lanes |
| --- | --- | --- |
| Topology | Simpler | More queues, bindings, and consumers |
| Ready-message prioritization | Handled by broker inside one queue | Handled by routing + per-lane capacity allocation |
| Isolating slow bulk jobs | Limited: shared worker pool can saturate | Can reserve workers/CPU/DB connections for high lane |
| Risk of starving low | Possible if high arrives continuously | Needs quotas/fairness; bulk lane can still starve of resources |
| Observing backlog by class | Requires custom app metrics/context | Built-in `ready/unacked/age` per queue |
| Adjusting priority allocation | Constrained by queue arguments/logic | Can tune worker pools/routing flexibly |
| Guarantees high always meets SLA | **No** | Still **no**, if shared downstream saturates |

**Never automatically route every "VIP" action into high priority.** If every request gets tagged HIGH, prioritization collapses. Enforce quotas and business-governed classification rules.

### 8.1. Configuring Lane-Based Routing

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderLanesTopology {
    @Bean
    DirectExchange orderCommandsExchange() {
        return new DirectExchange("orders.commands", true, false);
    }

    @Bean Queue highOrdersQueue() {
        return QueueBuilder.durable("orders.high").build();
    }
    @Bean Queue normalOrdersQueue() {
        return QueueBuilder.durable("orders.normal").build();
    }
    @Bean Queue bulkOrdersQueue() {
        return QueueBuilder.durable("orders.bulk").build();
    }

    @Bean
    Binding bindHigh(Queue highOrdersQueue,
                     DirectExchange orderCommandsExchange) {
        return BindingBuilder.bind(highOrdersQueue)
                .to(orderCommandsExchange).with("priority.high");
    }
    @Bean
    Binding bindNormal(Queue normalOrdersQueue,
                       DirectExchange orderCommandsExchange) {
        return BindingBuilder.bind(normalOrdersQueue)
                .to(orderCommandsExchange).with("priority.normal");
    }
    @Bean
    Binding bindBulk(Queue bulkOrdersQueue,
                     DirectExchange orderCommandsExchange) {
        return BindingBuilder.bind(bulkOrdersQueue)
                .to(orderCommandsExchange).with("priority.bulk");
    }
}
```

You can then bind **separate listener factories** to each queue with tailored concurrency and prefetch. Remember **downstream resources may still be shared**: three separate Java pools hitting one 20-connection database still contend. To truly reserve capacity for high priority, also isolate or budget DB concurrency, API rate limiters, or pool reservations.

### 8.2. When Tasks Have Ordering Dependencies

Splitting HIGH and LOW events for **the exact same `orderId`** across two queues lets a newer version **overtake** an older version. Priority never fixes business correctness: enforce **event versions**, conditional updates, idempotency, or partitioning by `orderId`. For **ordered delta** workloads that must apply every transition sequentially, never skip or reorder an older event simply because a newer one carried higher priority.

## 9. Skewed Load: Causes Go Beyond Queue Configuration

**Skew** happens when a few queues, keys, consumers, or nodes absorb most traffic or cost while the rest sit idle.

### 9.1. Five Common Types of Skew

| Skew Type | Symptom | Possible Causes |
| --- | --- | --- |
| **Hot aggregate/key** | Events for `customerId=A`/`orderId=X` pile onto one worker/shard | Key-based partitioning, "whale" customer generating high volume |
| **Hot queue** | Queue A has huge `ready`, B/C nearly empty | Skewed routing/bindings or uneven workload |
| **Slow consumer** | One instance holds many unacked, low ACK rate | DB/network to specific shard, GC pauses, CPU, heavy messages |
| **Heavy message mix** | Message counts look balanced, yet one subset takes multiples longer | Uneven per-message cost (large files, API timeouts) |
| **Node/leader locality** | One queue leader/replica/node runs hot while others sit idle | Queue placement, disk I/O, network, quorum replicas, cluster layout |

**Counting messages alone cannot measure load.** If Queue A and Queue B both receive 10,000 messages/s, yet Queue A takes 2 ms/message while Queue B takes 200 ms/message, their CPU/I/O demands differ dramatically. A simple demand metric:

\[
\text{workload demand} \approx
\text{arrival rate}\times\text{mean processing time}
\]

For example, A: `100 msg/s × 0.01 s = 1` busy worker equivalent; B: `100 msg/s × 0.2 s = 20` busy worker equivalents, assuming parallelizable work with no external choke points. Do not equate this with CPU cores when handlers block on I/O; it is a simplified **concurrency demand** estimate.

### 9.2. Prefetch Can Skew Distribution

When two consumers share a queue with a large `prefetch`, a fast-pulling consumer can grab many unacknowledged deliveries. If that consumer later slows down on DB or GC, its prefetched messages **are not automatically reclaimed** for an idle peer. The broker can only dispatch messages **still in `ready`** as credits open.

To stop messages from sitting "parked" on slow consumers, try lowering prefetch and checking `unacked` skew across consumers/channels. Never assume the broker guarantees strict round-robin or **processing-cost fairness**—you cannot infer fair load sharing from message counts alone.

## 10. Partitioning by Key: Preserving Order While Accepting Hot Shards

To process many orders in parallel while keeping **per-`orderId` ordering**, route across sharded queues:

```text
shard = stableHash(orderId) % 4

orders.shards (exchange)
  ├─ orders.shard.0 -> consumer shard 0
  ├─ orders.shard.1 -> consumer shard 1
  ├─ orders.shard.2 -> consumer shard 2
  └─ orders.shard.3 -> consumer shard 3

All events for the same orderId always land on the same shard.
```

Illustrative producer computing a deterministic routing key from UTF-8 bytes:

```java
import java.nio.charset.StandardCharsets;
import java.util.zip.CRC32;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class ShardedOrderPublisher {
    private static final int SHARD_COUNT = 4;
    private final RabbitTemplate rabbitTemplate;

    public ShardedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId, String eventPayload) {
        CRC32 crc = new CRC32();
        byte[] key = orderId.getBytes(StandardCharsets.UTF_8);
        crc.update(key, 0, key.length);
        int shard = (int) (crc.getValue() % SHARD_COUNT);

        rabbitTemplate.convertAndSend(
                "orders.shards", "orders.shard." + shard, eventPayload);
    }
}
```

This is a **routing snippet**, not a complete implementation. You still must declare the exchange and each queue/binding, attach event IDs, use persistent delivery/outbox, and handle publisher confirms/returns. `CRC32` here is only a deterministic hash for sharding, **never a security mechanism**.

### Why Do Shards Still Skew?

Hashing balances **key counts** fairly well when keys are diverse, yet **cannot guarantee equal load per key**. If one customer or order emits 100× more events than others, the shard holding that hot key still runs much hotter than the other three.

Scaling from 4 to 8 shards by flipping `%4` to `%8` while old backlogs remain can move future events for the same `orderId` to another queue and **scramble processing order**. Plan shard migrations carefully: versioned routing, draining, stable mappings, or cutovers only after prior events settle safely.

If a single ultra-hot key saturates a shard, adding shards **may not help**, because the same key cannot span multiple concurrent consumers under strict sequential ordering without versioning/serialization redesign. Optimize hot-key processing, batch where legal, or evolve contracts toward version guards / commutative operations.

### 10.1. One Consumer per Shard Is Not Enough If Upstream Publishes Out of Order

Keeping a single active consumer per shard preserves delivery and synchronous queue order, yet you must also guarantee **events for the same key are published in sequence**, retries do not reorder them, and consumers handle redeliveries idempotently. Notably, if parallel publishers emit v3 before v2, the broker has no awareness of business sequence.

Enforce domain ordering with `aggregateId` + `version`, producer transaction/outbox, consumer version checks, and gap handling where needed.

## 11. Retries, DLQ, TTL, and Queue Limits Obscure Backlogs

A growing queue backlog does not always mean high business arrival rates. It can stem from **one message endlessly NACK-requeued**, or a retry queue holding a large wave about to flood back in.

### 11.1. Retry Storm

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant D as Database
    B->>C: Event E1
    C->>D: Write
    D-->>C: Timeout
    C-->>B: NACK requeue=true
    B->>C: E1 redelivered
    C->>D: Write
    D-->>C: Timeout
    C-->>B: NACK requeue=true
    Note over B,C: Tight retries inflate deliveries without raising business success
```

Looking only at `deliver rate`, the system may appear busy while `business_success_rate` hovers near 0. Tight retries compete with fresh messages for resources, adding queueing delay and cascading stalls.

**Fix:** separate transient vs. permanent errors, cap attempts, apply exponential backoff with jitter, use delayed retries where appropriate, route to DLQ/quarantine, and enforce **idempotency**. Count retries by event ID rather than relying solely on broker `redelivered`, since Spring in-process retries can occur without broker redelivery.

### 11.2. TTL, DLX, and Queue Limits

- TTL can expire messages or route them to a DLX when configured; **neither means business work succeeded**.
- `max-length`, `max-length-bytes`, and `overflow` (or policies) cap backlogs in certain queue configurations; overflow behavior **must be verified per queue type**. Some policies drop old messages or reject new publishes.
- With publisher confirms/returns, distinguish broker publish acceptance, queue routing, and actual business completion.
- If using TTL-based retry queues, business backlogs can **hide in retry queues**, invisible in the primary queue's `ready` count.
- A DLQ never resolves work automatically. Maintain review/replay runbooks, alerts, retention, and reconciliation.

**Never cap queues by dropping critical messages just to keep dashboards tidy.** When backlogs threaten memory or disk, enforce **admission control/backpressure** at ingress, per-tenant quotas, or explicit rejections backed by durable replay sources. Define drop/keep policies upfront per business requirements.

## 12. Benchmark Experiment: Measuring Throughput and Tail Latency by Priority

A meaningful benchmark fixes **workload and measurement boundaries**, varies one factor at a time, measures across multiple windows, and excludes warm-up from steady-state numbers.

### 12.1. Experiment Parameter Suite

| Parameter | Test Values | Why |
| --- | --- | --- |
| Consumer count | `1, 4, 8, 16` | Find useful scaling range and DB saturation |
| Prefetch | `1, 5, 20, 100` | Trade throughput against priority latency and unacked volume |
| Message priority | `0/1/5` on properly declared classic queue | Test head-of-line behavior and high-priority latency |
| High-priority share | `1%, 10%, 50%` | See when high dominates and low starves |
| Processing time | `5 ms, 50 ms, 500 ms`; controlled simulated I/O | Same message counts, very different resource cost |
| Key distribution | Uniform, 80/20, single hot key at 30% | Measure shard skew |
| Retry rate | `0%, 1%, 10%` | Separate app error load from fresh publishes |
| Replicas/queue type | Organization-supported configurations | Compare durability/cost; do not extrapolate blindly across clusters |

**Never simulate latency with `Thread.sleep` in production code.** In isolated tests, controlled fault-injection/sleeps inside test workers can shape processing distributions, provided they are documented and never used as assertion synchronization.

### 12.2. Recording Event Timelines

Each test event carries:

```text
eventId
aggregateId
priorityClass = HIGH | NORMAL | BULK
producerCreatedAt
publisherConfirmedAt (if available)
listenerStartedAt
businessCommittedAt
attemptNumber
result = SUCCESS | RETRY | DLQ | FAILED
```

From these, compute:

- **End-to-end throughput:** unique `eventId`s completing business logic per second.
- **p50/p95/p99 completion latency per priority class**—never merge HIGH and LOW into one average.
- **Queue/consumer wait time:** difference between publish and listener start; requires clock sync or unified clock source with reported skew.
- **Growth rate of `ready + unacked`** and **oldest pending age**; track retry/DLQ separately.
- **Saturation:** CPU, memory, disk I/O, broker flow control, DB connection pools, thread executors, publisher confirms.
- **Fairness:** share of LOW messages still completing per interval even during heavy HIGH bursts.

### 12.3. Blank Result Table Template

| Case | Consumers | Prefetch | High Mix | Success Throughput (msg/s) | High p99 (ms) | Low p99 (ms) | Ready / Unacked | Conclusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Baseline | 4 | 1 | 10% | Measured | Measured | Measured | Measured | Reference point |
| A | 4 | 20 | 10% | Measured | Measured | Measured | Measured | Does prefetch delay high? |
| B | 8 | 5 | 10% | Measured | Measured | Measured | Measured | Does DB scale cleanly? |
| C | 4 | 5 | 50% | Measured | Measured | Measured | Measured | Check low starvation |
| D | 4+4 | 5 | Separate lanes | Measured | Measured | Measured | Measured | Weigh isolation cost |

No values above are measured results; **never fill in numbers by expectation**. For SLAs, what counts is *HIGH p99*, *LOW starvation*, *business completion rate*, and *fault recovery*, not merely peak normal-state throughput.

## 13. Monitoring Backlogs and Skew with Prometheus

RabbitMQ provides the Management UI/HTTP API and the `rabbitmq_prometheus` plugin. Scrape the broker at the appropriate endpoint; exact metric names vary by version and enabled families. When tracking specific queues, use `/metrics/detailed` with targeted metric families instead of enabling all per-object metrics indiscriminately.

### 13.1. Recommended Dashboard Signals

| Group | Signals | Interpretation |
| --- | --- | --- |
| Queue | `ready`, `unacked`, consumer count, queue existence | Is work waiting and are consumers attached? |
| Broker | Publish/deliver/ACK/redeliver rates | Ingress–egress balance and retry storms |
| Publisher | Confirm ACK/NACK/unknown, returns, outbox age | Are publishes succeeding and routing properly? |
| Spring listener | Success/error, p95/p99 duration, retry count, restarts | Are handlers processing and committing quickly? |
| Capacity | Broker CPU/disk, DB pool/latency, executor active/queued | Where are resources saturating? |
| Priority | Arrival/success/latency split by HIGH/NORMAL/BULK | Is High actually faster and is Low starving? |
| Shards | Per-shard arrival/ACK/oldest age, hot-key share | Is load skewed across shards? |
| Business | Pending age, SLA breaches, dedup hits, DLQ outcomes | Are users getting results on time? |

When using the **detailed** RabbitMQ endpoint, metrics include names like `rabbitmq_detailed_queue_messages_ready`, `rabbitmq_detailed_queue_messages_unacked`, and `rabbitmq_detailed_queue_consumers`. Before copying queries, verify exact metric/label/endpoint names on your broker and remember queues can move nodes/leaders.

### 13.2. Illustrative PromQL

Assuming Prometheus scrapes detailed metrics with `vhost` and `queue` labels:

```promql
# Ready backlog on the invoice priority queue:
rabbitmq_detailed_queue_messages_ready{
  vhost="orders-prod", queue="invoice.priority"
}

# Deliveries dispatched but not yet ACKed:
rabbitmq_detailed_queue_messages_unacked{
  vhost="orders-prod", queue="invoice.priority"
}

# Consumer count dropped to 0:
rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="invoice.priority"
} == 0

# A missing queue drops the series rather than reporting 0:
absent(rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="invoice.priority"
})
```

`absent()` also fires if the exporter or scrape stops working; pair with `up` and topology monitoring. If the same queue is scraped across multiple targets or node labels, verify aggregation logic to avoid **double counting**. Never blindly sum `ready` across quorum replicas.

### 13.3. Never Use `eventId` as a Metric Label

Logs carrying `eventId`, `orderId`, priority, and stage timestamps are invaluable for tracing. Turning `eventId`/`orderId` into Prometheus labels, however, creates an explosion of time series. For metrics, use bounded labels like **priorityClass**, **queue**, **service**, **environment**, and **outcome**. Keep specific IDs in traces/logs with appropriate security and retention policies.

## 14. Production Backlog Investigation and Mitigation Workflow

When paged for a "fast-growing queue backlog", follow a disciplined order so an apparently helpful fix does not break ordering or cause duplicates.

1. **Verify backlog scope:** which queue/vhost, ready vs. unacked, retry queue, DLQ, outbox, and business event age? Was a queue deleted or did the exporter stop?
2. **Analyze rates:** measure arrival `λ` and ACK/business completion `μ` over an adequate window; estimate `λ-μ`. Separate redeliveries/retries from fresh arrivals.
3. **Check consumers:** are subscriptions active, are `@RabbitListener`s running, any channel/permission/connection-recovery errors? Stuck on one message or all?
4. **Check resources:** handler p95/p99, DB locks/connections, remote API timeouts, executors, broker disk/memory alarms; locate the real bottleneck.
5. **Classify load:** share of high/normal/bulk, hot keys/shards, heavy payloads, or poison messages?
6. **Pick the lowest-risk mitigation:** stop tight retry loops, restore DB/consumers, fix routing, or throttle ingress before raising concurrency/prefetch.
7. **If changing topology:** favor dedicated queues/capacity reservation when SLAs demand it; preserve per-aggregate ordering and shard migration plans instead of casually redeclaring queue types/priority arguments.
8. **Verify against SLOs:** after changes, compare high/low p95/p99, unique completed events, backlog age, DLQ, and duplicates—not just falling `ready`.
9. **Reconcile:** if confirms were unknown or consumers crashed/retried, use event IDs/outbox/idempotency to verify zero lost or duplicate business work.

### 14.1. Matching Actions to Root Causes

| Verified Observation | Candidate Action | What to Verify |
| --- | --- | --- |
| Consumers dead / unsubscribed | Restore listeners, queues, permissions | Queue has consumers and business commits resume |
| DB pool full, slow transactions | Fix queries/locks, scale DB resources sensibly | Throughput climbs without overloading DB |
| Producer surge exceeds capacity | Admission control, rate limiting, controlled scaling | Zero lost commands; outbox/retries protected |
| High prefetch buffers LOW, HIGH waits | Lower prefetch or split into lanes | HIGH p99 drops while throughput/LOW stay acceptable |
| Single hot shard | Analyze key, optimize/redesign partitioning | Per-key order preserved; backlog migration avoids version inversions |
| Tight retry storm | Backoff, bounded retries, DLQ/quarantine | Redeliveries fall; real errors investigated |
| Heavy priority-queue overhead | Cut priority levels or split into lanes | Broker CPU/memory and latency improve |
| All hot queues sit on one node | Review leader placement / cluster sizing | Quorum preserved; durability intact |

**Never purge a backlog just to reset dashboards to 0.** Purging destroys unprocessed work. Only purge under an approved incident procedure when business rules permit discarding data and reconciliation exists.

## 15. Quantitative Practice: Four Recommended Scenarios

Use **dev RabbitMQ / Testcontainers** with isolated queues and synthetic data. Record broker config, queue type, prefetch, concurrency, message count, payload size, retry rate, and processing duration. Never run destructive load tests or purge queues in production.

### Scenario A — Backlog Growing from Insufficient Capacity

1. Publish at a steady **300 messages/second** to a test queue.
2. Tune consumers so processing completes at roughly **200 messages/second**.
3. Measure ready/unacked and business throughput every 30 seconds.
4. Predict backlog growth (~**100 messages/second**) and compare against observed data.
5. Increase consumer capacity **in the test environment**, measure drain speed, and check against `B/(μ-λ)`.

**Check:** if ACKs look high while DB writes fail, the business oracle must fail the test rather than claiming the backlog drained.

### Scenario B — Priority and Prefetch

1. Create a classic queue with `x-max-priority=5` before sending.
2. Publish many LOW (priority 1) messages, then HIGH (priority 5).
3. Run one consumer with `prefetch=1`; time publish-to-listener-start and publish-to-commit for HIGH vs. LOW.
4. Repeat with `prefetch=20` and 4 consumers under the same workload.
5. Observe why already-prefetched LOW messages **are not preempted**, and why HIGH does not always commit first.

**Never claim strict FIFO across every outcome**: dispatch depends on scheduling, queue arrival timing, credits, and topology. To observe priority clearly, build an **undelivered** LOW backlog first and publish HIGH while consumers are busy rather than relying on timestamps from parallel publishers.

### Scenario C — Skewed Load and Hot Shards

1. Create four shard queues with deterministic routing by `orderId`.
2. With uniform keys, measure arrival/ACK rates and backlog per shard.
3. Have one `orderId` emit 30% of traffic while keeping total messages/second unchanged.
4. Inspect the hot-key shard; distinguish **key skew** from **processing cost**.
5. Weigh adding consumers on the hot shard against **per-key ordering**. If parallel execution breaks version order, the result is unacceptable even with higher throughput.

### Scenario D — Retry Storms and Priority Starvation

1. Inject controlled transient errors on 10% of messages and simulate rapid NACK requeues.
2. Measure broker deliver/redeliver rates, business success rate, queue depth, and HIGH latency.
3. Replace with bounded backoff retries and a DLQ on exhaustion.
4. Push HIGH ratio very high; check whether LOW still finishes within acceptable SLA bounds.
5. Compare one priority queue vs. separate lane queues under identical DB limits.

**Record completely:** not just "queue emptied", but unique completed events, retries/DLQ, per-priority p95/p99, backlog age, CPU/DB saturation, and error rates.

## 16. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate View |
| --- | --- | --- |
| "`messages_ready=0` means zero backlog" | Deliveries may sit unacked, in retries, or pending downstream | Measure all stages and business completion |
| "Doubling consumers doubles throughput" | DB, API, broker, or hot keys may bottleneck | Locate bottleneck and measure saturation |
| "`prefetch=100` means 100 processing threads" | Prefetch is outstanding delivery credit | Separate thread concurrency from message buffers |
| "Priority 5 always finishes before priority 1" | Already-delivered work isn't preempted; durations differ | Measure high completion latency and tail |
| "Setting the message priority property is enough" | The queue may not support priority | Verify queue type and priority settings |
| "More priority levels are always better" | Each level adds overhead/complexity; rarely needed | Keep levels few with clear classification rules |
| "Consumer priority is the same as message priority" | One prioritizes subscriptions, the other prioritizes messages | Pick the right mechanism |
| "Hash sharding guarantees perfectly even load" | Hot keys still concentrate on one shard | Measure load per key and per shard |
| "Changing 4 shards to 8 is always safe" | Keys can move queues while backlogs remain | Plan migrations, versioned routing, and draining |
| "High deliver rate proves fast business work" | Tight retries can redeliver continuously | Measure unique business successes |
| "Adding a DLQ makes errors disappear" | DLQ holds unresolved work | Alert, review, and replay safely |
| "Queue `max-length` prevents data loss" | Overflow/TTL can drop or reject messages | Define policies, confirms/returns, and replay sources |

## 17. Self-Check Questions

1. `messages_ready=500`, `messages_unacknowledged=2,000`, 20 consumers with `prefetch=100`. Why can't you conclude all 2,000 messages are processing concurrently?
2. Producer sends 600 messages/s; consumers complete 450 messages/s. Roughly how much does the backlog grow after 5 minutes at steady rates with no retries?
3. Current backlog is 90,000 messages, producer continues at 500 messages/s, and consumers process 800 messages/s. What is the estimated drain time?
4. Why can raising `prefetch` boost throughput while **making HIGH messages wait longer** in a priority queue?
5. Which queue type uses `x-max-priority`? When moving to a quorum queue, which assumptions must be re-verified?
6. How does message priority differ from consumer `x-priority`?
7. When should HIGH/NORMAL/BULK be split into three queues instead of one priority queue?
8. Why can 4 hash-partitioned `orderId` shards still leave one shard bearing 50% of processing cost?
9. What can go wrong if you change `hash(orderId)%4` to `hash(orderId)%8` while older messages still sit in the shards?
10. Why can a surging `redelivery rate` make `deliver rate` look healthy while `business_success_rate` stalls?
11. Under continuous high-priority arrivals, what additional metrics detect starvation of LOW messages?
12. Which metrics tell you whether a backlog is driven primarily by broker, executor, DB, hot keys, or a retry storm?

## References

- [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority): classic queue message priority, `x-max-priority`, prefetch interactions, and priority level costs.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): queue model, version-dependent priority support, and deployment limits.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): outstanding deliveries, QoS, and concurrency interactions.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, consumer priority, and dispatch limits.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): queue metrics, exporter, detailed metrics, and cardinality.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): `max-length`, `overflow`, and full-queue trade-offs.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, TTL/retries, and handling failed messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACKs, redeliveries, publish confirms, and end-to-end reliability.
- [Spring AMQP — Message Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC/DMLC consumer count configuration.
- [Spring AMQP — Listener Container Properties](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, acknowledgements, retries, and concurrency.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, exchanges, queues, and bindings.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): message publishing, `MessagePostProcessor`, and publish confirmations.
