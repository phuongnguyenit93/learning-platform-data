# Distinguishing Consumer Prefetch from Broker Flow Control in RabbitMQ

## 1. Introduction: Two Throttles at Opposite Ends of the Broker

An e-commerce service emits `OrderCreated` events continuously. Publishers send to an **exchange**, RabbitMQ uses **bindings** and **routing keys** to route into `orders.process.q`, and Java or Spring AMQP consumers read the queue, write to the database, and then ACK.

Suppose publishers emit 5,000 messages/second while combined consumer capacity is only 600 messages/second. In the RabbitMQ Management UI, `Ready` climbs rapidly. A developer tries raising `basicQos(1)` to `basicQos(100)`, expecting the broker to throttle the publisher. In reality, **prefetch only changes how many delivered messages a consumer can hold unacknowledged**. Undelivered messages continue accumulating in the queue.

When the broker faces write-rate, memory, or disk pressure, RabbitMQ applies **flow control and resource alarms** targeting the **publisher → broker** path. These are not `basic.qos`, do not emit the same signals, and do not guarantee the business database keeps up.

**Key takeaway:** consumer prefetch caps delivered-but-unacknowledged work on the receiving side; broker flow control throttles ingress into the system when the broker or its internal components come under pressure. End-to-end protection still requires **bounded publishing, admission control, publisher confirms, consumer acknowledgements, queue limits, retries/DLQ, and monitoring**.

### Learning Objectives

After this lesson, you can:

1. Trace the flow `publish → exchange → queue Ready → delivery Unacked → consumer ACK`.
2. Understand `basic.qos`/`prefetch`: per-consumer scope in RabbitMQ, value 0, and effects on memory and concurrency.
3. Distinguish **connection state `flow`**, **resource alarm `blocked`**, and **AMQP `connection.blocked`/`connection.unblocked`**.
4. Explain why a consumer with low prefetch **does not automatically slow down publishers**.
5. Configure Java Client and Spring AMQP examples combining application backpressure with publisher confirms.
6. Test in a lab, interpret `Ready`/`Unacked`, spot bottlenecks, and protect the system under overload.

## 2. Data Flow Model and Throttling Locations

```mermaid
flowchart LR
    SRC["Event source<br/>API / batch / outbox"] --> P["Publisher<br/>bounded pending confirms"]
    P -->|"basic.publish"| X{"RabbitMQ<br/>Exchange"}
    X -->|"binding + routing key"| Q[("Queue<br/>Ready")]
    Q -->|"basic.deliver<br/>prefetch credit"| C["Consumer<br/>Unacked / processing"]
    C -->|"business commit"| DB[("Business DB")]
    C -.->|"consumer basic.ack"| Q
    X -.->|"publisher confirm<br/>ACK/NACK"| P
    F["Broker flow control<br/>and resource alarms"] -.->|"slow/block publish path"| P
```

The diagram shows **two distinct feedback loops**:

- **Consumer delivery credit:** `basic.qos(prefetch)` and consumer acknowledgements determine how many more deliveries a consumer may receive.
- **Broker publish acceptance capacity:** internal flow control and memory/disk resource alarms regulate publisher pace when RabbitMQ infrastructure can no longer ingest safely.

Publisher confirm ACK is **not** consumer ACK. Publisher confirm indicates the broker assumed responsibility for the publish per queue/exchange semantics; consumer ACK indicates the consumer finished the delivery per application contract. Neither proves the database committed if the app ACKs at the wrong point.

### 2.1. Three Distinct Backlog Regions

| Backlog Region | Location | Primary Signal | What Actually Bounds It |
|---|---|---|---|
| **Pending publish / confirm** | Publisher app RAM/outbox | Executor queue, in-flight futures, rising confirm latency | Bounded executor, count/byte window, rate limit, outbox |
| **Ready** | RabbitMQ queue | Rising `messages_ready` | Consumer capacity, queue TTL/max length/overflow, source policies |
| **Unacked** | Broker tracking deliveries; consumer holding/processing | Rising `messages_unacknowledged` | Consumer prefetch, concurrency, processing/ACK speed |

**No single parameter controls all three regions.** Setting prefetch = 1 does not cap Ready messages; setting `x-max-length` does not bound publisher executor memory; broker memory alarms do not replace per-tenant rate limits.

## 3. What Is Consumer Prefetch?

### 3.1. `basic.qos` Is an Unacked Delivery Limit

With RabbitMQ Java Client, e.g.:

```java
channel.basicQos(10);
channel.basicConsume(
    "orders.process.q",
    false, // manual consumer acknowledgement
    deliverCallback,
    cancelCallback
);
```

In standard RabbitMQ usage, `basicQos(10)` caps the number of **delivered but unacked** messages for **each consumer** created after this call on the channel under RabbitMQ semantics. Once that consumer holds 10 unacked deliveries, the broker stops sending more to it until deliveries are ACKed/NACKed or conditions change.

| Prefetch count | Meaning for Manual-ACK Consumer | Notes |
|---:|---|---|
| `1` | One Unacked delivery at a time per consumer in standard setup | Easy to verify; may limit throughput on ultra-fast work |
| `10` | Up to ~10 unacked deliveries | Deeper pipelining, yet holds more work/bytes |
| `100` | Can hold very many unacked messages | Must evaluate RAM, concurrency, and processing latency |
| `0` | No limit via `prefetch_count` | Does not mean "receive zero messages"; risks load imbalance |

**Separating concepts:**

- `prefetch` does **not** set a byte count, cap total queue messages, or set a `messages/second` rate.
- `prefetch` is **not** thread count. A sequential consumer callback can still receive multiple pending deliveries depending on client/framework dispatch.
- `basic.qos` does **not** govern publisher confirms or producer TCP send buffers.
- Delivered-but-unacked messages remain broker-tracked; if consumer/channel/connection closes, the broker can return them to the queue for redelivery depending on queue and policy.

### 3.2. Default Prefetch and Per-Consumer Scope

In AMQP 0-9-1, `basic.qos` originated as a channel-oriented QoS model; RabbitMQ implements practical semantics differing from the specification's channel-shared reading in common setups:

- `channel.basicQos(10)` corresponds to `global=false` in standard Java Client usage and applies a **separate limit to each new consumer** on the channel.
- `channel.basicQos(15, true)` requests a **channel-shared limit**. If both per-consumer and global limits exist on a channel, RabbitMQ can enforce both; sharing credit across queues/consumers on a channel adds coordination overhead.
- If one channel hosts three consumers at prefetch 10 each, combined Unacked across them **can reach ~30**, rather than automatically capping at 10 without a channel-shared limit.
- Brokers can also enforce a configured **default consumer prefetch** if clients omit it; Spring AMQP also sets version-specific defaults. Set it explicitly in labs.

Illustrative example of both scopes (not necessarily configuring both in the lab):

```java
channel.basicQos(10);         // per-consumer in standard RabbitMQ
channel.basicQos(15, true);   // channel-shared limit
```

When sharing a channel across multiple consumers, understand both **delivery dispatch** and multi-threaded channel usage. Production is usually simpler when containers manage channels per consumer worker with explicit prefetch rather than sharing one channel intricately.

### 3.3. Prefetch and ACK Are Directly Linked

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ queue
    participant C as Consumer prefetch=2
    Q->>C: Deliver A
    Q->>C: Deliver B
    Note over Q,C: 2 deliveries Unacked, credit exhausted
    Note over Q: 10 Ready messages still waiting
    C-->>Q: ACK A after business commit
    Q->>C: Deliver C
    Note over Q,C: B + C can still be Unacked
    C-->>Q: ACK B
```

ACK restores credit; the broker can keep delivering while Ready messages and consumer availability exist. If consumers stop ACKing because downstream stalls, `Unacked` hits the prefetch cap, and then `Ready` grows at the publisher rate.

**Spring `AcknowledgeMode.AUTO` differs from AMQP `autoAck=true`.** With Spring listener containers, `AUTO` ACKs when the listener **returns normally**; AMQP `autoAck=true` does not wait for processing outcomes. Use manual ACK or proper Spring AUTO semantics for reliable processing.

### 3.4. Why Doesn't Prefetch Guarantee Fairness or Ordering?

With consumers `A` and `B` at `prefetch=100`, `A` may receive many messages before `B` finishes starting. While `A` holds many Unacked, `B` cannot "reclaim" deliveries already handed to `A` simply by lowering prefetch.

Small prefetch limits how many messages a slow consumer hoards and gives peers opportunities, yet **does not guarantee a 50% share per worker/tenant**, nor commit ordering across concurrent consumers. Consumer priority `x-priority`, Single Active Consumer, per-tenant routing, and scheduling fairness are separate mechanisms.

### 3.5. Prefetch and Auto ACK

Under `autoAck=true`, the broker considers a message ACKed upon delivery, so **prefetch by unacked count does not provide the same control effect as manual ACK**. A very slow consumer can still accumulate excessive work inside memory/framework buffers. If capping active work is the goal, use manual ACK / proper Spring container semantics and bounded executors.

## 4. What Is Broker Flow Control?

Broker flow control is RabbitMQ's mechanism to **slow down data intake** when an internal component or queue falls behind publishers, protecting the broker from overload. It does not require consumers to call `basic.qos` and does not depend directly on a specific consumer.

### 4.1. Connection State `flow`

RabbitMQ can show a publisher connection in state `flow` when internal flow control engages. The broker applies backpressure to sending connections so ingress does not outpace internal forwarding/processing components.

- The `flow` state can **appear transiently**, toggling rapidly between `running` and `flow` under heavy load.
- `flow` **does not automatically mean** the broker ran out of memory or disk; it can reflect bottlenecks in internal pipeline/queue processes.
- Flow control throttles publishers; it does **not** alter consumer prefetch.
- Applications still need to watch confirms, pending counts, latency, network, CPU, and queue health to pinpoint the real bottleneck.

Because storage/execution mechanics vary across classic, quorum, and stream queues, never invent a universal rule like "at X Unacked the broker enters `flow`." That is **not a RabbitMQ formula**.

### 4.2. Memory/Disk Resource Alarms and `blocked` Connections

RabbitMQ also enforces **resource alarms** when memory usage or free disk space crosses configured safety thresholds. When an alarm triggers, the broker can **block publishing connections** to prevent accepting more data and worsening the situation. In a cluster, an alarm can affect publishers on other nodes via RabbitMQ's cluster-wide resource alarm propagation.

| Situation | Primarily Affected | Action Required |
|---|---|---|
| Internal `flow` state | Publisher throttled by pipeline/queue process | Measure ingress vs. egress, confirm latency, queue/node capacity |
| Memory alarm | Publishing blocked until pressure eases | Check node memory, backlog, consumers, policies; don't blindly raise RAM |
| Disk free alarm | Publishing blocked to protect data | Check disk free limit, filesystem, retention, queue growth |
| Consumer exhausts prefetch credit | **That consumer** receives no more deliveries | Measure Unacked, DB latency, ack/nack, concurrency |

Broker memory/disk alarms **are not a substitute for ingress rate limiting**. If publishers enqueue work into unbounded RAM queues while connections are blocked, the application can OOM even as the broker protects itself.

### 4.3. `connection.blocked` / `connection.unblocked` Are Distinct Signals

RabbitMQ provides **connection.blocked** notifications for capable clients when the broker blocks a publisher due to a resource alarm. Once the alarm clears, the broker can send **connection.unblocked**.

However:

- Receiving `connection.blocked` does not stop all consumer deliveries; the broker can normally keep serving consumers to drain backlog.
- **Not every `flow` state emits `connection.blocked`.** They are separate mechanisms/signals.
- `connection.unblocked` does not guarantee the broker is fully healthy or back to pre-incident throughput.
- If the network drops, notifications may never arrive; timeouts, heartbeats, and connection lifecycle monitoring are still required.

**Do not equate AMQP's `channel.flow` command with RabbitMQ's observed `flow` status.** RabbitMQ does not rely on `channel.flow` as its primary publisher throttling control in practice. In Java Client, `BlockedListener` reflects **resource-based blocking**, not per-pulse internal flow control callbacks.

### 4.4. Backpressure Can Propagate Over TCP and Clients

When the broker slows socket reads or blocks publishing, TCP/client buffers can fill; publish calls, frame writes, or confirm waits slow down. Yet **`basicPublish` returning** does not prove the broker wrote the message; publisher confirms are required.

For asynchronous publishers, bound all three:

```text
pendingConfirmCount  <= MAX_PENDING_MESSAGES
pendingPayloadBytes  <= MAX_PENDING_BYTES
ingressQueuedTasks   <= MAX_QUEUED_TASKS
```

When out of slots, throttle the source, reject overload cleanly, or persist into a **quota-bounded durable outbox**. Never trade an unbounded broker buffer for an unbounded JVM buffer.

## 5. Comparison Table: Prefetch vs. Broker-Side Throttling

| Aspect | Consumer Prefetch | Broker Internal Flow Control | Broker Resource-Based Blocking |
|---|---|---|---|
| Direct goal | Bound **unacked** consumer deliveries | Throttle when internal components lag ingress | Protect broker when memory/disk thresholds trigger |
| Config / trigger | `basic.qos(prefetch)`, listener container | Broker self-regulates on pipeline pressure | `vm_memory_high_watermark`, `disk_free_limit`, alarm thresholds |
| Which side is affected? | Broker **delivering to consumers** | Broker **receiving from publishers** | Broker **receiving from publishers** |
| Observable signal | `Unacked` near prefetch; `Ready` grows | Connection may show `flow` state | Connection may show `blocked`, `connection.blocked` notification |
| Immediately changes consumer ACKs? | No; application must still send ACKs | Does not auto-ACK any messages | Does not auto-ACK any messages |
| Per-tenant quota? | No | No | No |
| Stops publishers from growing unbounded RAM queues? | No | No; app still needs bounded input/confirms | No; app still needs bounded input/confirms |
| Makes broker spawn more consumers? | No | No | No |
| Possible when queue Ready=0? | Yes, with few Unacked or no new messages | Yes, from other publish paths/internal processes | Yes, since node/cluster alarms need not stem from this queue |

**Mnemonic:** prefetch limits **the broker feeding consumers**; flow control is **the broker slowing publisher intake**; resource alarms are **emergency brakes when resources run low**.

### 5.1. All Called "Backpressure," Yet Scoped Differently

*Backpressure* describes pushing back on upstream sources when downstream lags. Multiple layers may exist:

```text
HTTP/API admission control
    ↓
Bounded publisher in-flight window
    ↓
RabbitMQ internal flow / memory-disk alarms
    ↓
Queue Ready backlog / max length / TTL
    ↓
Consumer prefetch credit
    ↓
DB connection pool / external API rate limit
```

If a downstream DB slows down, that slowdown does not automatically throttle HTTP ingress merely because prefetch is low. End-to-end protection requires **propagating overload signals** to producers/rate limiters or holding durable backlog within planned capacity.

## 6. Combined Scenarios: Why Observations Often Mislead

### 6.1. Scenario A — Slow Consumers, Broker Not Yet in Alarm

Suppose:

```text
Publisher rate = 1,000 msg/s
Consumer count = 2
Processing rate per consumer = 50 msg/s
Prefetch = 5 per consumer
```

Once both consumers hold up to ~10 unacked deliveries total, new deliveries remain in `Ready`. Combined processing capacity is ~**100 msg/s**, trailing publish rate by **900 msg/s**, so backlog grows rapidly if steady and unbounded by TTL/overflow.

**Prefetch = 5 does NOT mean the publisher can send at most 10 messages.** Publishers keep sending and receiving confirms within broker capacity. Only when backlog stresses internal resources/disk/memory will the broker flow/throttle/block publishers at its own layer.

```mermaid
flowchart LR
    P["Publisher<br/>1000 msg/s"] --> Q[("Queue Ready grows")]
    Q --> C1["Consumer A<br/>prefetch=5"]
    Q --> C2["Consumer B<br/>prefetch=5"]
    C1 --> DB[("DB: slow processing")]
    C2 --> DB
    Q -.->|"Backlog can grow"| AL["Resource pressure<br/>if sustained"]
```

### 6.2. Scenario B — Publisher in `flow`, Yet Consumer Has Spare Prefetch

Suppose the broker handles many queues or slow storage replication, putting a publisher connection in state `flow`. Queue `orders.process.q` has `Ready=0` and the consumer holds just one Unacked message despite prefetch=20.

There is **no contradiction**: flow control can originate from publisher/broker pipeline capacity or unrelated workloads, not the observed consumer's prefetch.

Do not raise prefetch to "fix" `flow` when the queue has no consumption backlog. Measure connection states, confirm latency, node disk/memory, queue types/replication, network, and peer queues.

### 6.3. Scenario C — Memory Alarm Causes Publisher `blocked`

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant R as RabbitMQ node
    participant C as Consumer
    P->>R: basic.publish ...
    Note over R: Memory/disk resource alarm triggers
    R-->>P: connection.blocked(reason)
    Note over P: Pause/slow publishing, keep pending bounded
    R->>C: Deliveries allowed per prefetch
    C-->>R: ACK after processing
    Note over R: Resources recover, alarm clears
    R-->>P: connection.unblocked
    P->>R: Resume with throttling
```

This is a **conceptual diagram**, not guaranteeing instantaneous frame/callback delivery. Frames may already sit in socket/client buffers when blocking begins. Network drops can prevent notifications from arriving. Resume only with load control—never dump the entire RAM buffer at once.

### 6.4. Scenario D — Raising Prefetch Increases Unacked Without Raising Throughput

A consumer calls the DB for 200 ms/message **sequentially**. Raising prefetch from 1 to 100 lets the broker push ahead many deliveries, raising `Unacked` and RAM. Without concurrency or useful pipelining, business throughput remains pinned near ~5 messages/second on that consumer.

With multiple concurrent workers, prefetch above 1 reduces idle gaps from round-trip/network latency. Even then, never assume "largest is best"; measure throughput, latency, and GC after each change.

### 6.5. Scenario E — `Prefetch = 0` Does Not Save the Producer

`prefetch=0` means **no count limit on unacked deliveries** in AMQP QoS, not disabling consumption. A slow consumer or one with a large internal buffer can receive too many messages, spiking memory/latency and preventing redistribution across peers.

Even before RabbitMQ hits a memory alarm, the consumer app can OOM from holding too many in-flight payloads. Always enforce **finite prefetch**, bounded processing, and timely ACKs.

## 7. Capacity Math and Metric-Driven Prefetch Selection

### 7.1. Approximate Unacked Cap by Consumer Count

With `C` consumers, prefetch `P` each, and no extra global limits or special queue caps:

\[
\text{Unacked}_{\max} \approx C \times P.
\]

Example: 8 consumers, prefetch 25: the broker can keep ~**200 unacked deliveries** for that group. If payloads average 256 KiB, payload data alone for 200 deliveries equals roughly **50 MiB** if client/consumer buffers retain them all; actual memory also includes object overhead, deserialization, and downstream structures.

**Note:** this is a delivery count bound under those conditions, not an exact JVM memory contract; overhead, batching, network buffers, framework allocations, and other consumer groups/queues also consume RAM.

### 7.2. Throughput, Processing Latency, and In-Flight Work

By Little's Law in steady state:

\[
L \approx \lambda \times W.
\]

Where `L` is in-progress/pending work, `λ` is completions/second, and `W` is receipt-to-ACK duration (seconds).

Example: target 400 messages/second, average receipt-to-ACK time 0.05 seconds:

```text
L ≈ 400 × 0.05 = 20 in-flight deliveries
```

Total prefetch of 20 can serve as an initial reference **if** workload is steady, processing is sufficiently parallel, and tail latency is small. To handle bursts and p95/p99 latency, measure empirically rather than mechanically treating average `L` as optimal prefetch.

### 7.3. Prefetch and Processing Concurrency Differ

Suppose a Spring listener container configures:

```text
concurrentConsumers=4
prefetchCount=20
```

This normally creates **four consumers** capable of holding up to ~**80 unacked deliveries** (20 per consumer), **not** 80 parallel processing threads. With synchronous listeners, each consumer executes one handler invocation at a time; pre-delivered messages wait in buffers/client.

If business logic needs 40 concurrent DB operations, design **actual concurrency** (with matching DB pool/CPU), rather than raising prefetch from 20 to 200.

### 7.4. An End-to-End Load-Limit Problem

Given hypothetical parameters:

| Component | Limit |
|---|---:|
| Accepted HTTP ingress | 1,200 events/s |
| Publisher confirm window | 200 attempts |
| RabbitMQ queue | Buffers backlog, subject to TTL/overflow policies |
| Consumer workers | 5 |
| Consumer prefetch | 10/worker |
| Effective consumer processing | 100 msg/s per worker |

Total consumer capacity is ~**500 msg/s**, trailing ingress by **700 events/s**. Expanding the publisher window from 200 to 2,000 does not fix this gap; it only inflates in-flight attempts and memory usage. If high ingress persists, you must:

1. Scale and optimize consumers/downstream where feasible.
2. Throttle ingress or slow outbox dispatchers.
3. Provision calculated queue/backlog capacity and retention.
4. Alert on message age, backlog, and disk/memory alarms.
5. Define an overload policy if traffic exceeds SLAs long-term.

## 8. RabbitMQ Java Client Example: Manual ACK with Configurable Prefetch

Example uses **Java 17+**, RabbitMQ Java Client (`com.rabbitmq:amqp-client` 5.x), and a lab broker/vhost. It declares a durable classic queue, opens **one consumer/channel**, sets prefetch from CLI arguments, simulates slow work, and ACKs afterward.

### 8.1. Complete Consumer Demo

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public final class PrefetchConsumerLab {
    private static final String QUEUE = "lab.flow.orders.q";

    public static void main(String[] args) throws Exception {
        int prefetch = args.length == 0
            ? 1 : Integer.parseInt(args[0]);
        if (prefetch < 0) {
            throw new IllegalArgumentException("prefetch must be >= 0");
        }

        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);

        try (Connection connection =
                 factory.newConnection("prefetch-lab-consumer");
             Channel channel = connection.createChannel()) {
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-queue-type", "classic")
            );

            channel.basicQos(prefetch);
            System.out.println("Consumer prefetch=" + prefetch);

            channel.basicConsume(
                QUEUE,
                false, // manual ack: broker waits for completion
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String text = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8
                        );
                        // LAB: simulate slow processing. Production must
                        // invoke service/transaction and commit before ACK.
                        Thread.sleep(800);
                        System.out.println("Processed: " + text);
                        channel.basicAck(tag, false);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        // LAB: return delivery when worker interrupted.
                        // Production needs bounded retries/backoff/DLQ.
                        if (channel.isOpen()) {
                            channel.basicNack(tag, false, true);
                        }
                    }
                },
                consumerTag ->
                    System.out.println("Consumer canceled")
            );

            new CountDownLatch(1).await(); // keep process alive
        }
    }
}
```

**Reading the example:**

1. `basicQos(prefetch)` is called **before `basicConsume`** to configure the upcoming consumer.
2. `autoAck=false` tells the broker to keep deliveries Unacked until ACKed or resolved by channel lifecycle.
3. `Thread.sleep(800)` is purely for observable pacing; in production, ACK **after** transactions/side effects safely complete.
4. If the process crashes before ACK, the broker can redeliver. Real business consumers must be **idempotent**, never using `redelivered` to mean work already finished.
5. One sleeping callback can slow client dispatch; **do not infer actual processing concurrency from observed `Unacked`**.
6. `prefetch=0` here demonstrates having no count limit; never leave it running long with huge payloads or on production clusters.

### 8.2. What This Example Does Not Claim

- No real database/transaction: printing `Processed` only proves simulated execution ran, not a business commit.
- No DLX/DLQ in this topology; repeatedly interrupting and requeuing could create a hot retry loop. Use only in an isolated prefetch lab.
- Does not directly trigger broker internal `flow`; it configures **consumer QoS**.
- Does not act as a publisher; run a separate publisher program to drive ingress and observe flow.

## 9. Java Client: Publisher with Bounded Confirms and `BlockedListener`

A proper lab publisher addresses **two independent problems**:

1. When the broker confirms slowly, **never** retain unbounded publish attempts in the JVM.
2. When the broker emits `connection.blocked`, stop pushing huge waves of publishes as if the connection were healthy.

The code below sends only **small messages** (200 total), allowing **at most 32 unconfirmed attempts**. It uses a separate connection from the consumer in Section 8. `BlockedListener` updates state/metrics quickly; **no blocking operations run inside callbacks**.

### 9.1. Illustrative Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedFlowPublisherLab {
    private static final String EXCHANGE = "lab.flow.orders.x";
    private static final String QUEUE = "lab.flow.orders.q";
    private static final int TOTAL = 200;
    private static final int MAX_IN_FLIGHT = 32;

    private static void settle(
        long deliveryTag,
        boolean multiple,
        boolean ack,
        ConcurrentNavigableMap<Long, String> pending,
        Semaphore credits,
        CountDownLatch done,
        AtomicInteger nacks
    ) {
        List<Long> sequences = multiple
            ? new ArrayList<>(
                pending.headMap(deliveryTag, true).keySet()
              )
            : List.of(deliveryTag);

        for (Long sequence : sequences) {
            String id = pending.remove(sequence);
            if (id != null) {
                if (!ack) {
                    nacks.incrementAndGet();
                    // Production: mark attempt NACKED/reconcile.
                }
                credits.release();  // only when removed from pending
                done.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(10_000);
        factory.setRequestedHeartbeat(30);

        // Keep lab simple: disable automatic channel recovery
        // while pending sequences have not been reconciled.
        factory.setAutomaticRecoveryEnabled(false);

        AtomicBoolean blocked = new AtomicBoolean(false);
        Semaphore credits = new Semaphore(MAX_IN_FLIGHT);
        ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
        CountDownLatch done = new CountDownLatch(TOTAL);
        AtomicInteger nacks = new AtomicInteger();
        AtomicInteger returns = new AtomicInteger();

        try (Connection connection =
                 factory.newConnection("bounded-flow-publisher");
             Channel channel = connection.createChannel()) {

            connection.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason) {
                    blocked.set(true);
                    System.err.println("Broker BLOCKED: " + reason);
                }

                @Override
                public void handleUnblocked() {
                    blocked.set(false);
                    System.out.println("Broker UNBLOCKED");
                }
            });

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-queue-type", "classic")
            );
            channel.queueBind(QUEUE, EXCHANGE, "orders.created");

            channel.confirmSelect();
            channel.addConfirmListener(
                (tag, multiple) -> settle(
                    tag, multiple, true,
                    pending, credits, done, nacks
                ),
                (tag, multiple) -> settle(
                    tag, multiple, false,
                    pending, credits, done, nacks
                )
            );
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                // Do not log sensitive payload bodies.
                // Production: correlate return by attemptId.
            });

            for (int i = 1; i <= TOTAL; i++) {
                // Slow down on resource alarm;
                // time-bounded so we don't wait indefinitely.
                long deadline = System.nanoTime() +
                    TimeUnit.SECONDS.toNanos(15);
                while (blocked.get()) {
                    if (System.nanoTime() >= deadline) {
                        throw new IllegalStateException(
                            "Broker blocked for too long"
                        );
                    }
                    Thread.sleep(100); // outside callback
                }

                if (!credits.tryAcquire(
                    10, TimeUnit.SECONDS
                )) {
                    throw new IllegalStateException(
                        "In-flight confirm window is full"
                    );
                }

                String eventId = "evt-flow-" + i;
                byte[] body = (
                    "{\"eventId\":\"" + eventId + "\"}"
                ).getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                long seq = -1;
                boolean registered = false;
                try {
                    // Single thread publishing on this channel.
                    seq = channel.getNextPublishSeqNo();
                    pending.put(seq, eventId);
                    registered = true;
                    channel.basicPublish(
                        EXCHANGE, "orders.created",
                        true, props, body
                    );
                } catch (Exception publishError) {
                    // Frame may have been sent before exception.
                    // Stop lab; production marks UNKNOWN + reconciles.
                    if (!registered) {
                        credits.release();
                    } else if (pending.remove(seq) != null) {
                        credits.release();
                    }
                    throw publishError;
                }
            }

            if (!done.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Confirm timeout; pending=" + pending.size()
                );
            }
            if (nacks.get() > 0 || returns.get() > 0) {
                throw new IllegalStateException(
                    "NACK=" + nacks.get() +
                    ", unroutable=" + returns.get()
                );
            }

            System.out.println(
                "Confirmed " + TOTAL +
                " publishes; max pending=" + MAX_IN_FLIGHT
            );
        }
    }
}
```

### 9.2. What Does the Code Correctly Demonstrate?

- `Semaphore(MAX_IN_FLIGHT)` caps **unconfirmed publishes**. Acquire a permit before publishing; `ack`/`nack` callbacks remove the pending entry and release the permit **exactly once**.
- The callback handles `multiple=true` by iterating all incomplete sequences up to the confirmed tag. This highlights the difference between **publisher confirm sequences** and **consumer delivery tags**.
- `BlockedListener` records resource-block status; the `while (blocked.get())` loop runs on the **publisher thread**, never inside the callback, with a timeout to avoid infinite hangs.
- `mandatory=true` and the return listener detect unroutable messages, which is **distinct** from memory/disk resource alarms; a return does not mean the broker is blocked.
- `factory.setAutomaticRecoveryEnabled(false)` is set **only for the lab** so old-channel confirm sequences never mix with recovered channels. Production needs supervisors/outbox and version-appropriate connection recovery strategies.
- Publishers and consumers should use **separate connections** to isolate publish pressure from receiving/acking; two channels on one connection do not provide full transport isolation.

### 9.3. Limitations of the Example

1. Window 32 caps only **message count**, not total bytes. This example uses tiny payloads; production needs `MAX_PAYLOAD_BYTES`, `MAX_PENDING_BYTES`, and bounded ingress queues.
2. If `connection.blocked` arrives between checking state and calling publish, a publish may still start; a single boolean cannot prevent every in-flight frame. **Never replace** bounded confirms with one boolean flag.
3. On confirm timeout or connection loss, pending attempts have **UNKNOWN** outcome. The lab stops and closes; production must reconcile via outbox and rely on consumer idempotency rather than blindly retrying.
4. `connection.blocked` **is not emitted for every internal `flow` state**. Monitor internal flow separately via Management UI/CLI/metrics.
5. 200 tiny messages will not trigger memory/disk alarms; seeing no blocked callback **does not prove** `BlockedListener` isn't working.
6. `basicPublish` returning does not prove broker acceptance; the program still waits on publisher confirms.

### 9.4. Why Should Callbacks Never Sleep or Retry?

Confirm and blocked callbacks normally run on client dispatch threads, so they must remain **fast and non-blocking**. If a callback calls `credits.acquire()` or blocks on I/O tied to that same connection, deadlocks/stalls can occur.

**Never retry directly inside a confirm callback** by republishing on the same channel and waiting for confirm. Record failures in a **bounded** outbox/task queue so a separate publisher worker schedules retries. Keep `eventId` unchanged across retries so consumers can deduplicate.

## 10. Spring AMQP: Prefetch Belongs to Listener Containers, Not `RabbitTemplate`

In Spring AMQP, prefetch usually resides on the **listener container** creating consumers. `RabbitTemplate` is the **publishing** component, requiring separate configuration of publisher confirms, returns, and backpressure to manage reliability and in-flight sends.

### 10.1. Container Factory Bean with Finite Prefetch

Spring Boot/Spring AMQP example with `ConnectionFactory` pointed at the right vhost:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitConsumerFlowConfig {
    @Bean("boundedPrefetchFactory")
    public SimpleRabbitListenerContainerFactory factory(
        ConnectionFactory connectionFactory
    ) {
        SimpleRabbitListenerContainerFactory f =
            new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(connectionFactory);
        f.setConcurrentConsumers(2);
        f.setMaxConcurrentConsumers(2);
        f.setPrefetchCount(5);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setDefaultRequeueRejected(false);
        return f;
    }
}
```

Here **two consumers** each get prefetch **5** under standard RabbitMQ QoS semantics; one listener group can hold **up to ~10 unacked deliveries** in simple cases, excluding other consumer groups or instances.

Spring's `AcknowledgeMode.AUTO` is **not** AMQP `autoAck=true`: the container ACKs after the listener method finishes. For reliable jobs, commit the business transaction before returning and enforce idempotency against redelivery.

### 10.2. Corresponding Listener

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SlowOrdersListenerLab {
    @RabbitListener(
        queues = "lab.flow.orders.q",
        containerFactory = "boundedPrefetchFactory"
    )
    public void receive(Message message) throws Exception {
        String event = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        // Only simulates slow processing in LAB.
        // Production: validate + @Transactional service
        // + idempotent commit before method returns.
        Thread.sleep(800);
        System.out.println("Handled " + event);
    }
}
```

Declare `lab.flow.orders.q` in the **right vhost** before starting the listener or manage it via `RabbitAdmin`/deployment provisioning; topology can be shared with the Java lab (just avoid running multiple consumers simultaneously when taking simple single-consumer measurements).

`defaultRequeueRejected=false` rejects failed listener deliveries without requeuing by default where applicable—it is **not** a complete retry policy. Messages reach a DLQ only with valid DLX/bindings. Production should classify transient vs. permanent errors and use bounded/backoff retries instead of one blanket default.

### 10.3. Configuring via Spring Boot `application.yml`

In Spring Boot setups using the `simple` container, you can also configure:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 5
        concurrency: 2
        max-concurrency: 2
        acknowledge-mode: auto
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Two configuration groups serve opposite directions:**

- `listener.simple.prefetch`, `concurrency`: govern **consumer delivery/ACK**.
- `publisher-confirm-type`, `publisher-returns`, `template.mandatory`: govern **publisher confirms and routing feedback**.

Enabling correlated confirms **does not automatically cap in-flight sends**. An application using Spring `RabbitTemplate` must still bound incomplete futures/correlation objects and total queued bytes.

### 10.4. Do Not Confuse Bounded Spring Publishing with Listener Prefetch

Illustrative Spring publisher:

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CorrelationData correlation =
    new CorrelationData(UUID.randomUUID().toString());

// Register callback BEFORE publishing.
correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null || confirm == null) {
        // UNKNOWN: timeout/connection failure, needs reconciliation.
    } else if (!confirm.isAck()) {
        // NACKED: needs error workflow/bounded retry.
    } else if (correlation.getReturned() != null) {
        // UNROUTABLE: mandatory return, wrong exchange/binding.
    } else {
        // Broker confirmed to at least one routed queue.
    }
});

rabbitTemplate.convertAndSend(
    "lab.flow.orders.x",
    "orders.created",
    jsonPayload,
    correlation
);
```

This is an **illustrative fragment inside a service that already has `RabbitTemplate` and `jsonPayload`**, not a complete publisher: the callback is attached **before sending** so early confirms aren't missed; production code must also acquire count/byte slots before `convertAndSend`, release on outcome, and handle publish exceptions. Moreover, `getFuture()` does not enforce built-in timeouts/retries, and callbacks must avoid slow I/O.

When designing a service that both publishes and consumes, consider **separating send and receive connections** if publishers face resource alarms/blocking. Separating two `Channel`s on one connection does not create full transport isolation; evaluate separate connections/connection factories and lifecycle management.

## 11. Hands-On Lab Comparing Both Mechanisms

### 11.1. Setup

Use an **isolated lab RabbitMQ**, Management UI (typically `http://localhost:15672`), permissions to declare exchanges/queues/bindings in the lab vhost, and Java Client. Never exhaust memory/disk or deliberately trigger resource alarms on a production cluster.

Set `RABBITMQ_URI` with a properly vhost-encoded AMQP URI:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

In this example URI, `%2F` represents the default vhost `/`; credentials are placeholders and never real secrets. If TLS is required, configure proper listeners/CAs/hostname verification.

Topology:

```text
Exchange: lab.flow.orders.x    (direct, durable=true)
Queue:    lab.flow.orders.q    (classic, durable=true)
Binding:  orders.created → lab.flow.orders.q
```

Run `PrefetchConsumerLab` or `SlowOrdersListenerLab` to consume, and `BoundedFlowPublisherLab` to publish. If the publisher has not run yet, pre-declare exchange/binding in Management UI, or let the publisher code declare them.

### 11.2. Experiment A — No Consumers

1. Stop all consumers on the lab queue.
2. Run the publisher to send 200 messages and wait for publisher confirms.
3. Observe queue `Ready` increase (absent TTL/overflow/other consumers).
4. Observe `Unacked=0` since no deliveries went to consumers.

**Conclusion:** publishers can send messages to the queue **even with zero consumers**. No prefetch value is "blocking the publisher" in this experiment.

### 11.3. Experiment B — `Prefetch = 1`

1. Use a clean queue for the run or carefully clear the **lab** backlog.
2. Start one `PrefetchConsumerLab 1` instance before publishing.
3. Run the 200-message publisher.
4. Observe `Unacked` hovering around **1** while the handler sleeps 800 ms, while `Ready` climbs and then drains per ACK.
5. Compare when the publisher finishes confirms versus when the consumer finishes all 200 business tasks.

**Conclusion:** the broker can confirm all 200 publishes while the consumer is still working, within broker capacity. `Prefetch=1` only keeps one delivery awaiting ACK at the consumer.

### 11.4. Experiment C — `Prefetch = 10` or `50`

1. Restart the consumer with `PrefetchConsumerLab 10` (and another round with `50`), ensuring a clean queue or consistent baseline.
2. Keep message count, payload, broker, CPU, and 800 ms delay identical.
3. Measure max `Unacked`, ACK rate, consumer heap usage, and total processing duration.

**Conclusion:** Unacked rises with prefetch, yet because the single lab callback runs sequentially, **business throughput barely increases**. Excessive prefetch holds more messages inside consumer/client buffers.

### 11.5. Experiment D — Sustained Slow Consumer

1. Have the publisher send moderate bursts (e.g., up to 200 messages per sample batch) while consumer throughput trails ingress.
2. Track `Ready`, `Unacked`, publish/ACK rates, and processing latency over time.
3. Verify small prefetch **does not cap total Ready messages at that same value**.
4. Stop sending if backlog/disk passes your lab safety threshold; never fill disk completely.

**Conclusion:** a large broker backlog can accumulate without triggering resource alarms. Protecting the cluster requires rate/queue limits, capacity planning, and overload criteria.

### 11.6. Experiment E — Observing `flow` or `blocked` Without Dangerous Alarms

On a lab broker under sufficient load, observe connection states:

```text
rabbitmqctl list_connections name state channels
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
rabbitmq-diagnostics alarms
```

These commands run **in an environment with RabbitMQ CLI and appropriate privileges**, not as Java code or instructions for an automated lesson runner to execute blindly. Depending on RabbitMQ version, Management UI also shows connection states and resource alarms.

- If a publisher connection shows `flow` while `rabbitmq-diagnostics alarms` reports no memory/disk alarm, that reflects **internal flow control**, not a blocked notification.
- If a resource alarm and `blocked` connection appear in an authorized test, `BlockedListener` can emit the corresponding notification.
- If neither `flow` nor `blocked` appears in small batches, **that is completely normal**. Not every small lab triggers broker pressure.
- **Never lower memory watermarks to extremes or fill disk** on a shared cluster to force states; use an isolated fault-injection lab with an operator-approved rollback plan.

### 11.7. Experiment F — Spring Listener Prefetch

1. Stop the Java consumer; run only the Spring listener with `boundedPrefetchFactory`.
2. Set `concurrentConsumers=2`, `prefetch=5`; publish the same test message count.
3. Observe up to ~10 Unacked across the two consumers in the simple setup.
4. Change prefetch to 1 while keeping concurrency 2. Compare Unacked, ACK rate, and memory.
5. To isolate broker flow separately, **do not** alter both publisher and prefetch simultaneously; change one group of variables per test.

### 11.8. Observation Log Table

| Test | Prefetch / Consumers | Expected `Ready` | Expected `Unacked` | Broker Flow / Alarm |
|---|---|---|---|---|
| A | No consumers | Likely rises | 0 | Likely absent |
| B | 1 consumer × prefetch 1 | Queues and drains with ACKs | ~1 while processing | Not caused directly by prefetch |
| C | 1 consumer × prefetch 10/50 | Follows processing pace | Up to 10/50 | Independent of prefetch count |
| D | Sustained ingress > processing | Grows over time | Bounded by prefetch | May appear if broker hits pressure |
| E | Observe publisher connection | Load-dependent | Consumer-dependent | `flow`/alarm/`blocked` are distinct signals |
| F | 2 consumers × prefetch 5 | Load-dependent | Max ~10 in example | Not implied by `Unacked=10` |

**Note:** UI polls periodically, consumers may ACK between refreshes, and other queue policies can alter counts. Read metrics for trends in full context rather than asserting exact instantaneous `Unacked` snapshots.

## 12. Which Metrics and Charts Pinpoint the Real Bottleneck?

### 12.1. Publisher-Side Metrics

| Metric | Meaning | Action When Abnormal |
|---|---|---|
| Publish attempts/second | Is demand rising or falling? | Compare with broker and consumer capacity |
| Confirm ACK/NACK rate | How fast the broker confirms publishes | Investigate rising NACKs or slow ACKs |
| Confirm latency p50/p95/p99 | Broker publish confirmation speed | Inspect node/queue replication/storage/network |
| Pending confirm count | Unconfirmed attempts in JVM | Enforce count window, never wait infinitely |
| Pending confirm bytes | Outstanding payload/metadata size | Enforce separate byte budget |
| Ingress/bounded executor queue depth | Work waiting to publish in app | Reject/backpressure or quota-bounded durable outbox |
| `connection.blocked` events | Publisher blocked by resource alarm | Check memory/disk alarms, reduce ingress |
| Connection state `flow` | Broker throttling ingest path | Measure internal bottlenecks and throughput |
| Mandatory returns/`NO_ROUTE` | Publishes routed to zero queues | Check exchanges, bindings, routing keys |
| Publisher timeout/unknown attempts | Unable to confirm publish outcome | Reconcile outbox, avoid blind retries |

These are **essential metric categories**, not claims that every name exists out-of-the-box in one exporter. Custom names like `publisher.pending.bytes` or `publisher.confirm.timeout` must be instrumented cleanly. Never use `eventId` as a metric label due to high cardinality.

### 12.2. RabbitMQ Queue and Node Metrics

| Metric | Question It Answers | Interpretation Limits |
|---|---|---|
| `messages_ready` | How many messages await delivery? | Does not reveal producer buffers in RAM |
| `messages_unacknowledged` | How many deliveries await consumer ACK? | Does not directly show active CPU threads |
| Consumer count / capacity | Enough consumers and delivery readiness? | High consumer count does not mean DB has capacity |
| Deliver/ack/redeliver/nack rates | Delivery, completion, and redelivery pace | ACKs can trail commits or fire prematurely on buggy code |
| Queue depth/age | How much SLA lag from backlog? | Account for TTL/overflow and retries |
| Connection states (`running`, `flow`, `blocked`) | Broker throttling or blocking intake? | Never conflate `flow` and `blocked` |
| Memory/disk alarms | Safety resource thresholds crossed? | Alarms don't identify which consumer caused the bottleneck |
| Node memory/disk, CPU, I/O, network | Where is infrastructure saturated? | Adding RAM won't fix a DB bottleneck |
| Quorum queue leaders/replicas | Replication/majority/leader transitions? | Separate from consumer delivery credit |

Useful qualitative formulas:

```text
queue_backlog_growth_rate
    ≈ enqueue_rate - successful_dequeue_rate

publisher_window_utilization
    = publisher_pending_confirm_count / publisher_max_pending_count

consumer_prefetch_utilization
    = consumer_unacked_count / configured_consumer_prefetch_count
```

These formulas are approximations under tidy assumptions: delivery ACKs, rejects, DLX, TTL, multi-bindings, and consumer cancellations can cause real rates to diverge. If `prefetch=0`, **never** divide by zero to compute utilization.

### 12.3. Common Symptom Matrix

| Observation | Priority Hypothesis | Investigation Path |
|---|---|---|
| `Ready` rises, `Unacked` near `C×P` | Consumers/downstream slow, credit exhausted | Processing latency, DB pool, consumer ACKs, prefetch, concurrency |
| `Ready` rises, `Unacked=0` | Zero consumers or unsubscribed/error-blocked | Consumer count, queue/vhost, channel logs |
| `Ready` low, publisher connection `flow` | Broker throttling ingest/internal pipeline | Node I/O, queue type, network, confirm latency |
| `Ready` low, connection `blocked` | Memory/disk alarm possibly from another workload | Cluster-wide broker alarms, disk free, memory |
| High `Unacked`, low consumer CPU | Large prefetch, blocked callback/DB, or waiting workers | Thread dumps, DB/API latency, GC, executor queue |
| Confirm latency p99 climbs, pending window full | Broker/storage/network slow or blocked | Publish rate, I/O, queue replication, alarms |
| Publisher heap grows while broker queue stays small | Missing bounded windows/queues, retained futures/payloads | Heap profile, pending count/bytes, executor depth |
| Publisher confirm ACK, yet business queue empty | Consumers already ACKed, TTL/overflow, or unexpected routing | Mandatory returns, bindings, AE, deliver/ack metrics |
| Many redeliveries after scale-down | Unacked deliveries when consumers closed/crashed | Graceful shutdown, idempotency, prefetch, ACK timing |
| Raising prefetch doesn't raise throughput | Bottleneck is not the delivery pipeline | DB, thread concurrency, CPU, batch transactions |

### 12.4. Incident Diagnostic Workflow

When a service reports "RabbitMQ is slow," do not start by raising prefetch:

1. **Pinpoint the stalled segment:** publisher publish/confirm wait, queue holding backlog, or slow consumer business processing?
2. **Check Ready/Unacked:** high Ready with low Unacked differs completely from Unacked pinned at prefetch.
3. **Check connection state:** `flow` differs from `blocked`; cross-check broker memory/disk alarms.
4. **Measure confirm latency:** is the publisher window full? How many bytes are pending?
5. **Measure consumer latency:** are DB/APIs slower? Do workers ACK after commit without retry loops?
6. **Check queue type/cluster:** quorum replication, leader, disk flushes, network, vhost limits, TTL/overflow policies.
7. **Assess long-term balance:** does ingress exceed sustainable processing capacity?
8. **Apply controlled load reduction:** throttle sources, shrink batches, scale downstream where justified, manage backlog/outbox.

A dashboard showing only `Ready` without `Unacked`, confirm latency, queue age, and resource alarms invites misdiagnosis.

## 13. Components Needed for End-to-End Backpressure Architecture

### 13.1. At the Publisher: Protecting RAM and Handling Unknown Outcomes

A reliable publisher needs:

- **Publisher confirms** to learn broker acceptance; classify lost confirms as `UNKNOWN`.
- **`mandatory=true` + returns** to catch unroutable messages; confirm ACK **can still arrive** for unroutable messages.
- **Bounds on in-flight message count and bytes**, not merely a 2-thread `Executor` holding millions of queued `Runnable`s.
- **Admission control** before deserializing/retaining large bodies; reject or throttle upstream when credit runs out.
- **Transactional outbox** when business transactions already committed and events cannot be lost on publisher crash.
- **Idempotent consumers** because publisher retries after lost confirms can emit duplicates.

Example pipeline:

```mermaid
flowchart TD
    API["Business API"] --> AUTH["Validate / tenant authorization"]
    AUTH --> TX["DB transaction + outbox event"]
    TX --> D["Bounded outbox dispatcher"]
    D --> C{"In-flight count and<br/>byte budget left?"}
    C -->|No| PAUSE["Throttle, wait for credit<br/>no unbounded RAM buffer"]
    PAUSE --> C
    C -->|Yes| PUB["RabbitMQ publisher"]
    PUB --> CONF{"Confirm + routing outcome"}
    CONF -->|ACK, routed| SENT["Mark broker accepted"]
    CONF -->|NACK/RETURN/UNKNOWN| ERR["Bounded reconcile/retry"]
```

A `connection.unblocked` event must never trigger the dispatcher to load the **entire outbox backlog** into heap. Resume gradually within measured windows.

### 13.2. At the Broker: Queue Limits and Resource Alarms Are Not SLAs

RabbitMQ supports TTL, max length, max bytes, overflow behavior, and policies to keep queues from growing infinitely. Yet they carry **business semantics**:

- `drop-head` can evict older messages on limit breach (dead-lettered if configured).
- `reject-publish` can reject new publishes at limit, affecting publisher confirm outcomes.
- TTL can expire messages before processing.
- Dead-lettering to DLQs depends on DLX/bindings and policies—setting `x-max-length` alone does not guarantee safe retention.

For critical workloads, overflow/drop/TTL choices are **product and reliability decisions**, not mere tuning tweaks. Never purge backlogs to clear memory alarms without valid recovery paths.

### 13.3. At the Consumer: Suitable Prefetch and ACK After Commit

Consumers need:

- Finite prefetch matched to message size, concurrency, and memory budget.
- Business transactions/idempotency, **ACK after commit**.
- Bounded retries with backoff and dead-lettering for poison messages; continuous `basicNack(requeue=true)` can create **hot loops**.
- Monitoring consumer acknowledgement timeouts; holding Unacked too long can make the broker close channels and redeliver.
- Graceful shutdown to minimize redeliveries during deploys/scale-downs.
- Isolating incoming deliveries from **unbounded** executor queues; prefetch does not govern downstream app buffers.

### 13.4. Quorum Queues and Replication Do Not Eliminate Prefetch

Quorum queues use replication/leader/majority for durability/HA when nodes are healthy, yet consumers still must bound outstanding deliveries. Prefetch limits messages held at clients/consumers; flow control/resource alarms can still trigger from replication, disk I/O, or publisher pressure.

Raising prefetch **does not increase quorum majority**, fix an unavailable leader, or accelerate replica sync. Quorum queues enforce delivery limits/poison-message behaviors per version/policy; excessive redeliveries can dead-letter or drop messages depending on config. Always check queue type and RabbitMQ version before setting expectations.

### 13.5. RabbitMQ Streams Have Distinct Flow-Control Semantics

RabbitMQ **streams** follow an append-only log model with offsets/replay/retention rather than deleting messages upon consumer ACK. Stream protocol uses **credit-based consumption** and offset tracking per API/consumer model; never assume classic/quorum AMQP 0-9-1 `basicQos(prefetch)` semantics apply identically to stream-native clients.

If replay is needed, use streams with appropriate credit/offsets, while still aligning business commits and offset checkpoints to prevent duplicate side effects. Classic/quorum listener prefetch is not one-size-fits-all across queue models.

### 13.6. Multi-Tenant Fairness and Security

A shared multi-tenant queue can be read safely by consumers with finite prefetch regarding delivery counts, yet **prefetch provides zero per-tenant quotas**. One heavy tenant can still flood the backlog and starve others.

Appropriate controls may include:

- Per-tenant producer/API rate limiting and per-tenant in-flight budgets.
- Separate queues by SLA tier or fixed sharded queues.
- Fair scheduling/worker pools where minimum shares are strictly required.
- Authenticated tenant context and per-tenant idempotency keys, never trusting raw tenant claims inside JSON payloads.
- Scoped vhost/queue/exchange permissions and TLS/secret management.

Never use consumer `x-priority` to "fix" missing per-tenant quotas: it ranks **which consumer receives deliveries**, not fairness by message tenant ID.

## 14. Design Mistakes and Fallacies to Avoid

| Misconception / Flawed Design | Consequence | Correct Approach |
|---|---|---|
| "`Prefetch = 10` caps the broker at 10 messages." | Queue Ready keeps growing; risk of disk full | Prefetch caps **consumer Unacked**, not publishing directly |
| "`Prefetch = 0` disables the consumer." | Consumer can receive huge batches | 0 means **no QoS count limit** |
| "Three consumers on one channel at prefetch 10 max out at 10 total." | Can hold ~30 Unacked | Standard RabbitMQ applies per-consumer when `global=false` |
| "`Prefetch 100` runs 100 parallel threads." | RAM/Unacked grow without throughput gain | Prefetch is credit; concurrency is separate |
| "Broker `flow` means memory alarm." | Misdiagnoses node/queue issues | Internal flow control occurs without resource alarms |
| "Seeing `flow` always triggers Java `BlockedListener`." | App misses expected callbacks | `BlockedListener` tracks resource-based `connection.blocked`, not all `flow` |
| "Broker `blocked` completely halts consumers." | Fails to drain backlog | Resource alarms mainly target publishing; isolate consumer connections |
| "Once `unblocked`, dump every RAM-buffered message." | Immediate re-overload burst | Ramp up gently, watching confirm lag and queue age |
| "Queue max length protects producer heap." | Publisher can OOM on executors/futures | Bound ingress and in-flight count/bytes in the **application** |
| "Publisher confirm ACK proves consumer ACKed." | Prematurely marks business work done | Publisher confirms and consumer ACKs are **independent** |
| "ACK right on receipt safely frees credit." | Crash before commit loses work | ACK after transaction or durable handoff |
| "Infinite nack requeue lets the DB recover." | Hot retry loop adds load | Backoff/bounded retries, DLQ, circuit breakers |
| "Raise prefetch to clear disk alarm." | Doesn't cut long-term backlog if consumers are slow | Fix real bottleneck, cut ingress / scale downstream |
| "`RabbitTemplate` with confirms can't lose events." | Crash after DB commit before publish | Transactional outbox with safe retries |
| "Consumer prefetch fairly shares capacity across tenants." | Noisy neighbor still hogs the queue | Per-tenant rate limits/schedulers/queue isolation |

### 14.1. Beware Limits That Silently Drop Data

Under overload, some try lowering `x-message-ttl` or `x-max-length` sharply. That makes `Ready` drop and alarms clear, yet **messages may simply be discarded** rather than processed.

For critical events, verify:

- Are dropped records dead-lettered to durable storage with monitoring?
- Does the DLQ have adequate capacity, retention, and access controls?
- Do publishers receive negative confirms/returns or overload responses?
- Is there an audit trail showing incomplete business events?
- When retrying after timeouts, are consumers idempotent against duplicates?

**"The backlog cleared" does not equal "the backlog was processed."** Cross-check business success, ACK rates, and outbox/inbox states before concluding.

### 14.2. Resource Alarms Are Not Autoscaling Triggers

Recurring memory/disk alarms mean the broker is defending itself. Never base autoscaling solely on `connection.blocked`, and never wait for alarms before scaling consumers. Alert earlier on **queue age, backlog growth, consumer utilization, confirm latency, and resource headroom**.

If sustained producer throughput exceeds total processing capacity, even adding 10 consumers against a fixed DB pool will fail. Capacity must be evaluated end-to-end across exchanges/queues, RabbitMQ nodes/storage, Java listeners, databases, external APIs, and quotas.

## 15. Configuration and Operations Checklist

### 15.1. Consumer

- [ ] `basic.qos(prefetch)` or `listener.simple.prefetch` set **explicitly**, knowing 0 means unlimited.
- [ ] Confirmed whether `prefetch` is **per consumer** or **per channel/global** in current setup.
- [ ] Counted **actual consumers** (instances × concurrency), not just `@RabbitListener` classes.
- [ ] ACK after business transaction commits; idempotency covers redeliveries.
- [ ] Prefetch/heap budget sized for real message payloads.
- [ ] Bounded retry/backoff and valid DLX/DLQ; no hot nack requeue loops.
- [ ] Tested connection loss and graceful shutdown with Unacked deliveries.

### 15.2. Publisher

- [ ] Using publisher confirms (and mandatory returns where needed) to classify outcomes.
- [ ] Bounded **pending confirm count and bytes**, no unbounded executor queues.
- [ ] `BlockedListener` updates state quickly; no sleeping/publishing/retrying inside callbacks.
- [ ] Timeouts, `UNKNOWN` state, outbox/reconciliation when confirms go missing.
- [ ] On broker blocked/flow or rising confirm latency, throttle ingress safely.
- [ ] Never treat `basicPublish` returning as broker receipt or consumer completion.
- [ ] Evaluated separating publisher/consumer connections to avoid resource-blocking coupling.

### 15.3. Broker and SLAs

- [ ] Monitoring `Ready`, `Unacked`, queue age, deliver/ACK rates per workload.
- [ ] Monitoring connection `flow`, `blocked`, memory/disk alarms as **distinct signals**.
- [ ] Monitoring CPU, I/O, disk free, network, queue leader/replicas/quorum health.
- [ ] Queue TTL, max length/bytes, overflow, DLX/DLQ aligned with **message criticality**.
- [ ] Measured consumer capacity and downstream DB/API, never assuming higher prefetch increases throughput.
- [ ] Per-tenant/SLA rate limits and overload procedures that never leak sensitive data.
- [ ] Practiced on a lab broker without forcing memory/disk alarms on shared clusters.

## 16. Scenario-Based Self-Assessment

### Q1 — `Prefetch = 1`, Publisher Sends 10,000 Messages

A consumer sets `basicQos(1)` and ACKs after processing. Can the publisher send more than one message before the consumer ACKs the first?

**Answer:** Yes. `Prefetch=1` only restricts the consumer to holding **one Unacked delivery**; remaining messages can be accepted by the broker as `Ready`, subject to resource capacity and queue policies.

### Q2 — Raising Prefetch from 10 to 100

A single-consumer system processes messages sequentially at 500 ms each. Will raising prefetch 10 → 100 guarantee 10× business throughput?

**Answer:** No. With a sequential 500 ms handler/DB operation bottleneck, throughput stays near 2 messages/second; larger prefetch merely increases buffered/Unacked deliveries and RAM. Measure concurrency and latency.

### Q3 — `flow` Without a Memory Alarm

Management UI shows a publisher connection in `flow`, while `rabbitmq-diagnostics alarms` shows no memory/disk alarms. Is that contradictory?

**Answer:** No. Internal flow control can throttle publishers **without** a resource alarm. Check pipeline/storage/replication, confirm latency, and queue/node metrics.

### Q4 — Missing `BlockedListener` Callback

The broker shows `flow`, yet the Java client never invokes `handleBlocked`. Is the code definitely buggy?

**Answer:** No. `BlockedListener` handles `connection.blocked` during **resource-based blocking**, not every pulse of internal flow control.

### Q5 — Four Consumers, Prefetch 20

With no global channel limit, four consumers each set prefetch 20. How many combined unacked deliveries can the group hold?

**Answer:** Around **80** in standard setups, not 20. Still, that does not mean 80 threads execute in parallel.

### Q6 — `prefetch=0`

In RabbitMQ, does `basicQos(0)` mean the broker stops delivering messages?

**Answer:** No. It means **no QoS count limit**. This can be risky for slow consumers or large messages.

### Q7 — Queue `Ready` Climbs, `Unacked` Pinned at Limit

Two consumers with prefetch=5 process 1 msg/s each while the producer sends 100 msg/s. `Ready` climbs continuously. Where must you intervene?

**Answer:** Ingress exceeds processing capacity by ~98 msg/s, growing the backlog. Scale real processing capacity, throttle ingress, or enforce quotas and backlog policies—**never** just raise prefetch hoping the broker stops publishing.

### Q8 — Broker Blocked and Consumer ACKs

A memory alarm blocks publishers. Should you immediately shut down all consumers to "reduce load"?

**Answer:** Not by default. Consumers help **drain backlog** and free resources. Check downstream health, backlog/Unacked, and connection layout; a shared publish/consume connection may suffer interference, so separate connections when needed.

### Q9 — Buffering in JVM When Broker Is Blocked

A service handles `connection.blocked` by piling unbounded publish `Runnable`s into a default `LinkedBlockingQueue`. Is the system protected?

**Answer:** No. Unbounded buffers risk JVM OOM. Use bounded executors/inputs, payload limits, pending confirm windows, and quota-bounded durable outboxes.

### Q10 — Publisher Confirm ACK When Consumer Lags

A publisher receives ACKs for 500 messages while consumers only processed 10. Did the broker ACK erroneously?

**Answer:** No. Publisher confirms do not wait for consumer ACKs. If routed validly, messages sit in `Ready` or `Unacked`, and the broker accepted responsibility per queue semantics.

### Q11 — Quorum Queue Leader Election

A quorum queue briefly loses its leader and confirm latency spikes. Does raising consumer prefetch from 10 to 100 address the cause?

**Answer:** Not directly. Inspect replicas/majority/leader/network/disk rather than using consumer prefetch to fix the replication path.

### Q12 — Large Messages

Each message is 2 MiB across 20 consumers with prefetch=50. What is the max unacked payload volume if all deliveries fill up?

**Answer:** `20 × 50 = 1,000 deliveries`; theoretical payload reaches ~**2,000 MiB (~1.95 GiB)** excluding object overhead and client/network buffers. Size memory budgets and prefetch for actual payload sizes.

### Capstone Exercise

A Spring Boot application runs 3 pods, each with 4 consumers at prefetch=25. Publishers emit 2,000 messages/second while combined consumer completion rate is ~700 messages/second. After 10 minutes:

1. Estimate max Unacked deliveries **per prefetch** in the simple model.
2. Estimate Ready backlog growth ignoring TTL/overflow under steady rates.
3. Will doubling prefetch sustainably solve the throughput deficit?
4. Which signals indicate the broker is in `flow` vs. `blocked`?
5. What must the publisher side do to avoid unbounded RAM growth?

**Suggested answers:** (1) `3 × 4 × 25 = 300` max Unacked in the simple limit; (2) `(2000−700) × 600 = 780,000` added messages over 10 minutes without drops/limits; (3) no if downstream still handles only 700 msg/s; (4) distinguish connection state `flow`, `blocked`/`BlockedListener`, and node memory/disk alarms; (5) bounded pending count/bytes, admission control, durable outbox, timeouts/reconciliation, and throttling.

## 17. References and Conclusion

Consult official RabbitMQ/Spring AMQP documentation matching your **deployed version**:

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): RabbitMQ vs. channel QoS, per-consumer prefetch, and global limits.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): internal flow control, `flow` connection state, and publisher throttling.
- [RabbitMQ — Memory Alarms](https://www.rabbitmq.com/docs/memory): memory thresholds, resource alarms, and publishing flow protection.
- [RabbitMQ — Disk Free Alarms](https://www.rabbitmq.com/docs/disk-alarms): `disk_free_limit` and broker behavior on low disk.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connections, resource-based blocking, and connection monitoring.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): how consumer and publisher ACKs differ.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): retries, acknowledgements, and network failures.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `SimpleRabbitListenerContainerFactory`, prefetch, and acknowledgement modes.

**Summary:** `consumer prefetch` is **delivery-side credit** capping unacked deliveries per consumer; `broker flow control` is **backpressure on the publish path** when the broker cannot ingest fast enough; and memory/disk alarms **block publisher connections** to protect resources. `flow` and `blocked` are not identical states, and `connection.blocked` callbacks do not replace monitoring internal flow.

A resilient Java/Spring AMQP RabbitMQ system requires **proper consumer prefetch and ACKs**, **bounded in-flight + confirms/returns on publishers**, **appropriate broker backlog/TTL/DLX limits**, alongside **outbox, idempotency, security, and node/cluster observability**. Merely raising prefetch or waiting for broker flow control will never solve sustained ingress outpacing processing capacity.
