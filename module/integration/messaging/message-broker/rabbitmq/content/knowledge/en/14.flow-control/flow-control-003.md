# Low vs. High Prefetch and Impact on Latency, Throughput, and Memory

An email-sending system using RabbitMQ has two consumers: **A** takes roughly 2 seconds per email, while **B** normally takes 100 ms. When configured with a very high prefetch, A can be pre-delivered many messages and hold them in the **unacknowledged** state even while B sits idle. Consequently, some emails wait a long time inside A while the dashboard may show the queue nearly out of **ready** messages. Raising prefetch does not speed up A's CPU; sometimes it degrades work-distribution fairness and increases consumer memory usage.

Conversely, if each message processes in a few milliseconds while network latency is high, setting **prefetch=1** can force the consumer to wait for the broker to deliver the next message after every ACK, reducing throughput. The real problem is not picking low or high prefetch by gut instinct, but **balancing latency, throughput, memory consumption, and recoverability**.

This lesson belongs to the **Flow Control** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. We continue building asynchronous messaging systems with exchanges, queues, bindings, routing, Java, and Spring AMQP—focusing on consumer-side prefetch while connecting it to **consumer acknowledgement, publisher confirms, retries, dead-lettering, quorum queues, load limits, security, and cluster operations**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what `basic.qos(prefetch_count)` limits when consumers use manual acknowledgement.
2. Distinguish **low prefetch**, **high prefetch**, **concurrency**, **queue backlog**, and **publisher flow control**.
3. Analyze the impact of prefetch on **throughput**, **queue waiting time**, **end-to-end latency**, **unacked delivery count**, memory, and consumer fairness.
4. Understand **per-consumer** scope in RabbitMQ and the **global/channel-wide** option when calling `basicQos`.
5. Design measurements with `prefetch=1, 10, 50`, fast/slow processing, and multiple consumers without fabricating benchmark numbers.
6. Configure practical implementations using **RabbitMQ Java Client** and **Spring AMQP**.
7. Tune prefetch systematically using metrics, retry policies, idempotency, and resource limits.

## 2. What Does Prefetch Actually Limit?

In RabbitMQ with **AMQP 0-9-1**, when a consumer uses **manual acknowledgement** (`autoAck=false`), the prefetch count determines how many **unacknowledged deliveries** the broker may leave pending within the applied scope.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Exchange"}
    E --> Q[("task.q<br/>Ready messages")]
    Q -->|"prefetch = 3"| C["Consumer A"]
    C --> U["Holding at most 3<br/>unacked deliveries"]
    C -.->|"basic.ack"| B["RabbitMQ broker"]
    B -.->|"Free quota<br/>issue next delivery"| Q
~~~

Intuitively:

- The broker delivers message 1, 2, and 3; all remain unacked.
- Upon reaching **3 outstanding deliveries**, the broker pauses issuing more deliveries to that consumer per the applicable limit.
- When the broker receives a valid ACK or NACK/reject, the outstanding count drops and more can be delivered.
- Remaining messages in the queue can continue waiting, or be delivered to **another consumer** with remaining quota.

Prefetch is a mechanism for **limiting in-flight deliveries**, not the number of CPU threads, an application-created batch size, or a guarantee that RabbitMQ will use an exact fixed amount of RAM.

### Ready and Unacknowledged Are Different States

| State | Meaning | How Does Prefetch Affect It? |
| --- | --- | --- |
| **Ready** | Messages in queue waiting for delivery | Exhausted consumer quota can cause ready to grow |
| **Unacknowledged** | Delivered messages where the broker has not received ACK/NACK/reject to end pending state | Prefetch caps outstanding count within configured scope |
| **Consumer finished in DB** | Business side effect completed | Broker does not know this until a valid ACK arrives |
| **Acknowledged** | Broker processed ACK for the delivery | In-flight quota is freed |

**`messages_ready=0` does not prove all business work is done.** Many messages may still be held at consumers unacknowledged; inspect `messages_unacknowledged` alongside processing duration logs.

## 3. Why Does Prefetch Affect Throughput?

With `prefetch=1`, a consumer holds only one unacked delivery at a time. After processing, it sends ACK, the broker receives the ACK, and only then can it deliver the next message within quota. If network latency is significant, waiting for the ACK → next-delivery round-trip can reduce throughput.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer (prefetch=1)
    B->>C: Delivery #1
    C->>C: Process #1
    C->>B: basic.ack #1
    Note over B,C: Quota just freed
    B->>C: Delivery #2
    C->>C: Process #2
    C->>B: basic.ack #2
~~~

With `prefetch=10`, the broker can pre-send multiple deliveries without waiting for the first message's ACK. This enables **pipelining** and hides part of the network latency.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer (prefetch=3)
    B->>C: Delivery #1
    B->>C: Delivery #2
    B->>C: Delivery #3
    C->>C: Process #1
    C->>B: basic.ack #1
    B->>C: Delivery #4 (quota available)
    C->>C: Process #2
    C->>B: basic.ack #2
~~~

**However:** if the callback has only **one sequential processing thread**, high prefetch does not turn it into ten parallel tasks. It mainly increases pre-delivered messages; CPU/DB bottlenecks remain.

## 4. Low Prefetch: Benefits and Trade-offs

Values like `1` or `2` are useful when messages take long to process, consume lots of memory, carry critical side effects, or require fairly balanced distribution across consumers.

### Benefits

- **Fewer unacked deliveries** per consumer, reducing hoarded messages if one instance slows down.
- **Better work redistribution** when fast and slow consumers read the same queue.
- **Lower memory pressure** from pre-received payloads and job state.
- When a consumer dies, fewer deliveries need to be requeued/redelivered from it.
- Easier to reason about ack/nack and processing order, especially `prefetch=1` with synchronous consumers.

### Trade-offs

- With very fast messages and slow networks, may **underutilize throughput** waiting on ACK → delivery round-trips.
- The queue may accumulate ready backlog even while consumer CPU still has spare capacity.
- Few consumers combined with overly low prefetch can create unnecessary bottlenecks.

**Do not default every service to prefetch=1.** It fits heavy workloads or fairness needs, but can be inefficient for thousands of tiny, fast tasks.

## 5. High Prefetch: Benefits and Risks

Values like `50`, `100`, or higher can be helpful when consumers process quickly, network infrastructure has latency, and sufficient processing capacity/memory exists.

### Benefits

- Allows the broker to **push ahead** multiple deliveries, reducing idle gaps between messages.
- Supports pipelining and worker pools when the application has genuine **concurrent processing**.
- Can increase throughput if the prior bottleneck was an overly small in-flight window.

### Risks

- Slow consumers can **hoard many messages**; other consumers cannot easily reclaim them while the channel stays open.
- **Queue waiting time can be hidden:** ready drops while messages wait in internal consumer queues.
- Increases **unacknowledged** count, memory for payloads/state, GC pressure, or thread pool queue depth.
- If an instance crashes, many unacked deliveries must be resolved/requeued, triggering a large redelivery wave.
- Can worsen **p95/p99 end-to-end latency** even while throughput increases.
- With large messages, `prefetch × consumer count × message size` can represent substantial RAM even before overhead.

There is no single fixed "high" value for all systems. `prefetch=20` with 1 KiB messages and 5 ms processing is completely different from `prefetch=20` with 5 MiB messages and 30-second processing.

## 6. Comparison Table: Low, Medium, and High

| Aspect | Low Prefetch | Medium Prefetch | High Prefetch |
| --- | --- | --- | --- |
| Network pipelining | Minimal | Balanced | Better when network-bound |
| Throughput on fast tasks | Can be limited | Usually improves | Can rise up to saturation |
| Throughput when DB/CPU saturated | Not necessarily much lower | Bounded by DB/CPU | **Does not surpass** processing capacity |
| Queue ready | May stay high | Load-dependent | May drop while work remains unfinished |
| Unacknowledged | Low | Moderate | Can be high |
| Consumer RAM | Usually few buffered payloads | Moderate | High risk |
| Fairness across fast/slow consumers | Usually better | Needs measurement | Easy for slow consumer to hoard work |
| Recovery after crash | Fewer deliveries to recover | Moderate | Potential large redelivery burst |
| Tail latency | Good in some heavy workloads | Needs measurement | Can rise due to buffering/hoarding |

**These are tendencies**, not benchmark numbers applicable to every broker. Results depend on consumer code, queue type, payload size, channel count, network latency, storage, and publisher rate.

## 7. Prefetch, Latency, and Throughput Do Not Move Together

A generic "latency" metric can easily mislead. Distinguish at least these intervals:

~~~text
T0  Publisher emits message
T1  Broker enqueues message
T2  Broker delivers message to consumer
T3  Consumer starts actual processing
T4  Business transaction commits
T5  Broker processes ACK

Queue waiting latency: T2 - T1
Consumer internal waiting: T3 - T2
Processing latency: T4 - T3
Ack/settlement delay: T5 - T4
End-to-end: T4 - T0 (until business completion)
~~~

Depending on goals, you may measure **T5 − T0** if tracking up to broker ACK processing; from the application side there is no individual receipt per consumer ACK, so interpret measurement bounds carefully. **Consumer ACK does not prove a DB transaction committed** if code ACKs too early.

### Why Can High Prefetch Worsen p99 Latency?

Illustrative example: A and B both read from `email.q`. A processes 1 message/second; B processes 10 messages/second. High prefetch can allow **A to pre-receive a large batch**, while B finishes its share quickly and sits waiting.

~~~mermaid
flowchart LR
    Q[("email.q")] -->|"Large prefetch: early delivery"| A["Consumer A<br/>10 pre-held messages<br/>slow processing"]
    Q -->|"Large prefetch: early delivery"| B["Consumer B<br/>fast processing"]
    A --> WA["Many messages wait<br/>inside A"]
    B --> WB["May sit idle while<br/>A still has backlog"]
~~~

Result: **queue ready may be low**, yet certain messages wait a long time at A. Lowering prefetch can let the broker allocate further work to B more frequently. Absolute fairness is not guaranteed: broker scheduling, consumer readiness timing, and network also matter.

### Throughput Cannot Grow Forever

When the bottleneck is DB writes or CPU processing, raising prefetch from 10 to 100 may merely keep **100 messages waiting** instead of 10 without making transactions faster. Inspect **processing time, CPU, DB connection pool, and ACK rate**, not just delivered count.

## 8. Quantitative Modeling with Little's Law

In a system near steady state, **Little's Law** helps reason about in-flight scale:

\[
L = \lambda W
\]

Where:

- `L`: average number of jobs **within the segment under consideration**.
- `\lambda`: average completion rate, in **messages/second**.
- `W`: average time spent in that segment, in **seconds**.

If we examine deliveries from broker dispatch to broker ACK processing, **L approximates the average unacknowledged deliveries** within the measurement scope, assuming steady conditions and consistent statistics.

### Hypothetical Example

A consumer averages 20 messages/second. Average time from delivery receipt to processed ack is 0.25 seconds:

\[
L \approx 20 \times 0.25 = 5\;\text{deliveries}
\]

In this workload, `prefetch=1` could choke the pipeline; `prefetch=10` might suffice to avoid limiting the in-flight window, **if the processing engine truly sustains that rate**. This is purely an **illustrative calculation**, not a default recommended prefetch.

### An Intuitive Upper Bound

With `C` consumers and `P` prefetch per consumer, outstanding deliveries are generally bounded near `C × P` within the applicable scope. When average delivery hold time is `W` and quota is the bottleneck, rate `\lambda` can hardly exceed:

\[
\lambda \lesssim \frac{C \times P}{W}
\]

This is an **approximate in-flight window bound**, not an exact throughput predictor: network time, CPU, DB, batch ACKs, queue contention, and changing load all affect it. If each consumer runs 1 message sequentially at a time, raising `P` beyond pipelining needs will **not** add real workers.

## 9. Memory Sizing: It's Not Just Queue Size

Suppose you have **8 consumers**, each with `prefetch=50`, and average payload **128 KiB**.

Deliveries that can be simultaneously outstanding under a common per-consumer model:

\[
8 \times 50 = 400\;\text{deliveries}
\]

Total size **for bodies alone**:

\[
400 \times 128\;\text{KiB} = 50\;\text{MiB}
\]

**50 MiB is a hypothetical payload-size calculation**, not actual RAM measurement. Actual RAM needed can be higher due to objects, JSON decoding, allocations, buffering, thread queues, client libraries, and GC; nor does it mean broker and client always hold an exact 50 MiB copy everywhere.

### Where Should You Measure?

| Location | Pressure Type | Symptoms |
| --- | --- | --- |
| **Consumer heap** | Delivered payloads, JSON objects, task queues, buffers | GC pauses, OOM, rising latency |
| **Consumer worker pool** | Tasks waiting to execute, bounded DB pool | Prolonged unacked deliveries |
| **RabbitMQ broker** | Metadata/queues/in-flight tracking, memory alarms | Slow publishing, flow control, resource alarms |
| **Queue/storage** | Ready backlog, persistent/quorum queue storage | Rising disk usage, rising message age |
| **Network** | Transferring large payloads and crash redeliveries | High bandwidth, increased latency |

If payloads are **1 MiB** instead of **128 KiB**, 400 bodies equal roughly **400 MiB of body data** before overhead. Hence **prefetch must be evaluated alongside message size and concurrency**.

## 10. Does RabbitMQ Apply Prefetch Per-Consumer or Per-Channel?

This is a common point of confusion between the **AMQP 0-9-1 specification** and **RabbitMQ** behavior:

- In RabbitMQ, a standard `basicQos(prefetchCount)` call (equivalent to `global=false`) applies as a **separate limit per new consumer on the channel**.
- Using `basicQos(prefetchCount, true)` can enforce a **shared per-channel limit** across consumers on that channel, at coordination cost.
- If both per-consumer and channel/global limits are set, RabbitMQ can enforce **both**, requiring a consumer to satisfy both conditions before receiving more messages.

~~~java
// RabbitMQ: normally limits to 10 unacked per consumer
// registered after this call on the channel.
channel.basicQos(10);

// Variant: total limit of 20 unacked shared
// by consumers on the channel, global=true.
// channel.basicQos(20, true);
~~~

### Two Consumers Sharing a Channel Example

| Configuration | Two consumers A/B on the same channel | Interpretation |
| --- | --- | --- |
| `basicQos(10)` | A can hold up to 10, B can hold up to 10 | **Per consumer**, not 10 combined |
| `basicQos(10, true)` | A and B share a quota of 10 on the channel | **Per channel** under RabbitMQ semantics |
| One prefetch per separate channel | Channels A and B have independent quotas | Usually easier to reason about when scaling consumers |

Do not toggle `global` just to reduce outstanding counts without measuring coordination overhead. Consumers reading queues across different nodes may incur extra coordination when a shared limit is enforced.

### Two Special Cases

**`prefetch=0`** under RabbitMQ semantics means **unlimited** unacked deliveries by that prefetch count, not "receive no messages." This is not a safe default for slow consumers or large payloads.

**`autoAck=true`** causes the broker not to wait for consumer ACKs, so **prefetch no longer acts as a manual-ACK in-flight backpressure control** as discussed here. Do not use `autoAck=true` and expect `prefetch=5` to protect a slow callback's memory.

Default and effective limits can also be influenced by **broker config, listener containers, or queue type/version**. Configure explicitly and measure actual state rather than guessing from defaults.

## 11. Prefetch vs. Concurrency, Batching, and Publisher Flow Control

These settings address **different bottlenecks**:

| Setting | What Does It Limit? | What Does It NOT Mean? |
| --- | --- | --- |
| **Prefetch** | Unacked deliveries the broker may issue to a consumer/channel | CPU threads or processed tasks |
| **Consumer concurrency** | Concurrent consumer/callback execution paths | That each consumer always hits optimal throughput |
| **Worker pool size** | Concurrent business tasks executing in the app | That the broker automatically knows which tasks finished |
| **Batch ACK** | Combining ACK signals for multiple deliveries per policy | That all deliveries automatically completed business work |
| **Queue max-length / TTL / overflow** | Retained messages and eviction behavior when limits hit | A replacement for consumer prefetch |
| **Publisher confirms** | Broker reporting publish outcome | Managing consumer quota |
| **Broker flow control / alarms** | Protecting the broker under resource/publisher pressure | A specific per-consumer prefetch value |

**Flow control is not prefetch.** RabbitMQ has publisher-protection mechanisms (such as connection blocking on resource alarms) and consumer-side backpressure via manual ACK/prefetch. One cannot replace the other.

### Increasing Concurrency Does Not Always Reduce Latency

Scaling consumers to 32 when the DB only has an 8-connection pool can make consumers wait on the DB, keeping more deliveries unacked. You must **align three limits: prefetch, consumer concurrency, and downstream capacity**.

## 12. When Does High Prefetch Make Work Distribution Unfair?

Suppose **4 consumers** read from `invoice.q`, each running at a different speed. The broker can pre-issue a batch of deliveries to a consumer whenever it has remaining quota. A slow consumer already holding many messages **does not automatically return them** just because another instance is idle, as long as its channel stays open and it has not NACKed/requeued.

~~~mermaid
flowchart TB
    Q[("invoice.q")]
    Q -->|"Prefetch 100"| A["Consumer A: slow<br/>holds many unacked"]
    Q -->|"Prefetch 100"| B["Consumer B: fast<br/>may finish its own batch"]
    Q -->|"Prefetch 100"| C["Consumer C: normal"]
    A --> W["Some jobs wait long at A<br/>while B may sit idle"]
~~~

Replacing `prefetch=100` with `prefetch=5` can reduce messages held by A, giving B opportunities to receive more work. **This is a plausible tendency to verify in the lab**, not a guarantee of a strictly fair scheduling algorithm.

### Conditions Causing Severe Hoarding

- **Uneven** message processing times: some take milliseconds, others take minutes.
- Consumers with differing CPU/DB resources or experiencing GC pauses.
- Large prefetch relative to actual workers.
- **Unbounded** internal task queues.
- Consumers failing to ACK while waiting on downstream services yet still holding other deliveries.

In these scenarios, lower prefetch and **splitting queues by workload type/SLA** can outperform merely adding consumers.

## 13. Java Client: Setting Prefetch and Manual ACK Properly

Examples target **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), Java 11+, RabbitMQ at `localhost:5672`. Vhost `qos-lab` and a lab user already exist with permissions to declare topology, publish, and consume.

The producer below declares a direct exchange, a durable queue, sends persistent events with timestamps, and waits for **batched publisher confirms**. This part does not use prefetch: prefetch belongs to **consumers**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public class PrefetchProducerDemo {
    static final String EXCHANGE = "qos.events";
    static final String QUEUE = "qos.tasks.q";

    public static void main(String[] args) throws Exception {
        int count = args.length > 0 ? Integer.parseInt(args[0]) : 200;
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("qos-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "task.created");

            channel.confirmSelect();
            for (int i = 1; i <= count; i++) {
                String id = "task-" + i;
                long sentAt = System.currentTimeMillis();
                var props = new AMQP.BasicProperties.Builder()
                    .messageId(id)
                    .contentType("text/plain")
                    .deliveryMode(2)
                    .headers(Map.of("publishedAtEpochMs", sentAt))
                    .build();

                channel.basicPublish(
                    EXCHANGE, "task.created", true, props,
                    id.getBytes(StandardCharsets.UTF_8));
            }
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed batch size=" + count);
        }
    }
}
~~~

**Note:** `messageId="task-1"` is reused across multiple lab runs. To compare latency accurately, start with an **empty queue** or add a unique run ID; do not mix stale messages. Publisher confirm is not consumer acknowledgement. In the lab the queue is pre-bound; production deployments must handle `mandatory`/returns independently of confirms.

## 14. Java Client: A Consumer Running with Configurable Prefetch

This example uses the same queue with **manual ACK** after a simulated processing duration. It takes two arguments: **prefetch** and **processingDelayMs**; launch multiple processes for independent consumers.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public class PrefetchConsumerDemo {
    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                "Usage: PrefetchConsumerDemo <prefetch> <delayMs>");
        }
        int prefetch = Integer.parseInt(args[0]);
        long processingDelayMs = Long.parseLong(args[1]);
        if (prefetch < 0 || processingDelayMs < 0) {
            throw new IllegalArgumentException("Values must be >= 0");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("qos-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(prefetch); // Execute before basicConsume.

            DeliverCallback callback = (consumerTag, delivery) -> {
                long started = System.currentTimeMillis();
                long tag = delivery.getEnvelope().getDeliveryTag();
                String id = delivery.getProperties().getMessageId();
                String text = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                var headers = delivery.getProperties().getHeaders();
                Object sentAt = headers == null
                    ? null : headers.get("publishedAtEpochMs");
                try {
                    // Simulate sequential processing in callback.
                    Thread.sleep(processingDelayMs);
                    // Production: must complete business transaction.
                    channel.basicAck(tag, false);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Lab: close connection so broker handles unacked.
                    return;
                }
                long finished = System.currentTimeMillis();
                long age = sentAt instanceof Number
                    ? finished - ((Number) sentAt).longValue() : -1;
                System.out.printf(
                    "id=%s tag=%d prefetch=%d processingMs=%d"
                    + " eventAgeMs=%d body=%s%n",
                    id, tag, prefetch, finished - started, age, text);
            };

            channel.basicConsume(
                "qos.tasks.q", false, callback,
                tag -> System.err.println("Cancelled: " + tag));

            System.out.println("Listening; Enter to close...");
            System.in.read();
        }
    }
}
~~~

### Proper Interpretation

- `channel.basicQos(prefetch)` runs **before registering the consumer** for expected per-consumer limiting.
- `basicConsume(..., false, ...)` enables manual acknowledgement.
- The code runs **synchronously inside the callback**; raising prefetch does not spawn extra worker threads.
- `eventAgeMs` measures message age from publisher timestamp to consumer completion; it includes time before consumption. This is a lab measurement, **not pure queue latency**; clocks on separate publisher/consumer hosts must be synchronized.
- After `basicAck`, the application knows it **sent the ACK request**; AMQP 0-9-1 has no separate consumer-ACK receipt.
- If connection drops after DB commit but before the broker processes the ACK, the message can **redeliver**; use a stable `eventId` and idempotency.
- `prefetch=0` is **unbounded**; test only on lab queues with bounded message counts.

This example measures QoS impact and **lacks DB transactions, retry/DLX, schema validation, or graceful shutdown** for production. When `Thread.sleep` is interrupted, the example skips ACKing; the broker can redeliver once the channel/connection terminates. Real services need proper shutdown procedures so channels do not linger with stranded deliveries.

## 15. Lab A: Comparing Prefetch 1, 10, and 50

**Prerequisites:** vhost `qos-lab`, test queue free of stale messages and unintended consumers. Rounds must keep **the same message count, consumer count, simulated delay, host/network, and queue type** for valid comparison.

### Setup Per Round

1. Ensure the queue is empty by draining prior messages or creating a **new lab queue**; do not delete/purge queues with others' data.
2. Start the consumer with a specific `prefetch` and `delayMs=100`.
3. Send **200 messages** using `PrefetchProducerDemo`.
4. Observe queue drain time, ACK rate, ready/unacked, client CPU/RAM, and `eventAgeMs`.
5. Repeat with `prefetch=1`, `10`, `50` across multiple runs to reduce noise. Measure p50/p95/p99 if sample size permits.

Example commands once compiled with RabbitMQ Java Client on the classpath:

~~~text
# Consumer terminal; run one case per round
java PrefetchConsumerDemo 1 100
java PrefetchConsumerDemo 10 100
java PrefetchConsumerDemo 50 100

# Publisher terminal; emit 200 fresh messages per round
java PrefetchProducerDemo 200
~~~

**Do not run all three consumer commands simultaneously** if the round aims to compare **one consumer** across prefetch settings. Do not just check producer `waitForConfirmsOrDie` time: that measures **publisher confirms**, not consumer completion time for 200 messages.

### Metric Recording Template (Do Not Fill Fake Numbers)

| Prefetch | Consumers | Actual Throughput (msg/s) | p95 Event Age (ms) | Peak Unacked | Heap/GC | Notes |
| ---: | ---: | --- | --- | --- | --- | --- |
| 1 | 1 | *Measure in lab* | *Measure in lab* | *Measure* | *Measure* | Baseline |
| 10 | 1 | *Measure in lab* | *Measure in lab* | *Measure* | *Measure* | Pipelined |
| 50 | 1 | *Measure in lab* | *Measure in lab* | *Measure* | *Measure* | Potentially more buffering |

Because the example callback **runs sequentially at 100 ms/message**, business throughput is only around **10 messages/second** ignoring overhead; high prefetch does not turn the callback into 50 workers. This is a simple theoretical expectation, **not a measured result**.

## 16. Lab B: Fast/Slow Consumers and the Fairness Problem

Use the same queue but run **two independent consumers**. Make A slow and B fast:

~~~text
Consumer A: PrefetchConsumerDemo 50 800
Consumer B: PrefetchConsumerDemo 50 50
Publisher:  PrefetchProducerDemo 200
~~~

Repeat with both consumers using `prefetch=1` or `5`.

### What to Observe

| Observation | What High Prefetch Can Cause | What Low Prefetch Can Help With |
| --- | --- | --- |
| Initial messages delivered to A | A holds many unprocessed messages | A holds fewer |
| Messages processed by B | B cannot pull messages held by A | B gets more opportunities while ready messages remain |
| p95/p99 event age | High if many messages wait inside A | Can be lower |
| `messages_unacknowledged` | Can be high | Usually smaller |
| Queue drain time | Can be dragged out by A holding messages | Can improve |

Exact per-message counts are non-deterministic: RabbitMQ delivery scheduling, networking, and registration timing vary. **Record observed data** rather than treating a specific delivery split as an invariant.

### An Additional Scenario to Try

Keep B running and **close A's connection while A holds many unacked deliveries**. The broker can requeue A's unacked deliveries and re-issue them to B. Repeat with low prefetch to compare redelivery volume and recovery time. Never test this by stopping a production broker or killing real business processes.

## 17. Lab C: High Prefetch with Large Payloads

To see RAM limits, run a separate lab with larger payloads (e.g., **128 KiB** per message), bounded count, and heap monitoring.

1. Modify the lab producer to emit bodies of the chosen size without sensitive data.
2. Test `prefetch=5`, then `20`, `50` with the same consumer count.
3. Measure **heap/RSS, GC pauses, ready/unacked, event age**, documenting JVM heap limits and machine specs.
4. Try modest concurrency increases without exceeding the DB connection pool.
5. Stop if memory alarms/OOM occur or broker/client impacts other systems.

**Do not treat `unacknowledged × payload` as a direct RAM measurement.** That formula only estimates in-flight payload data for planning. Actual memory also depends on object representations, buffering, streaming, GC, queue type, and RabbitMQ internals.

## 18. Lab D: Prefetch and Forgetting Manual ACK

In a **separate lab consumer**, simulate a code bug where some deliveries **are never ACKed/NACKed**:

~~~java
// Anti-pattern: illustrative only, DO NOT use in production.
channel.basicConsume("qos.tasks.q", false,
    (consumerTag, delivery) -> {
        System.out.println("Received but not acknowledged: "
            + delivery.getEnvelope().getDeliveryTag());
        // Missing ACK/NACK: prefetch quota will fill up.
    },
    consumerTag -> { });
~~~

With `prefetch=5`, the consumer can receive around 5 deliveries and then receive no more until outstanding deliveries settle or the channel closes (ignoring other QoS/policy variations). Upon channel close, the broker can requeue unacked deliveries.

**Do not use `basicAck(tag,true)` to "flush everything quickly" if messages remain unprocessed.** Batch ACKs can lose business work; classify errors and use NACK/retry/DLX per policy instead of fake ACKs.

## 19. Spring AMQP: Configuring Prefetch with Listener Concurrency

With **Spring Boot** and `spring-boot-starter-amqp`, `SimpleRabbitListenerContainerFactory` is commonly configured via:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: qos-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 4
        max-concurrency: 8
        prefetch: 10
~~~

Meaning:

- `concurrency: 4`: initial concurrent consumers per **simple listener container** policy.
- `max-concurrency: 8`: upper bound the container can scale to under configured conditions.
- `prefetch: 10`: **per-consumer** in-flight delivery limit in standard setup.
- `acknowledge-mode: auto`: **Spring container manages ACKs based on listener outcome**; **unlike** Java Client AMQP `autoAck=true`.

With `C=4` consumers and `P=10`, the system can hold **roughly up to 40 unacked deliveries** under this example's per-consumer boundary (when exactly 4 consumers are active). If the container scales to 8, that can reach ~**80**, excluding other consumers reading the queue, and subject to actual batch/container settings.

### Synchronous Listener: Let the Framework ACK

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TaskListener {
    private final TaskService taskService;

    public TaskListener(TaskService taskService) {
        this.taskService = taskService;
    }

    @RabbitListener(queues = "qos.tasks.q")
    public void onMessage(Message message) {
        String payload = new String(
            message.getBody(), StandardCharsets.UTF_8);

        // processIdempotently(...) must return after DB commit.
        // On unhandled exception, container applies error policy.
        taskService.processIdempotently(payload);
        // Do not call basicAck manually; Spring AUTO manages it.
    }
}
~~~

`TaskService` is a **hypothetical business service** that must implement transactions/idempotency; the example only shows where processing fits. Never swallow exceptions and return "success" if the DB did not commit. In Spring, **batchSize, acknowledge timeout, and listener container type** can affect ACK/unacked timing; always check your specific version and settings.

### MANUAL Acknowledgement When Explicit Control Is Needed

If switching to `acknowledge-mode: manual`, you must invoke ACK/NACK with the right delivery tag and channel:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "qos.tasks.q")
public void consumeManual(Message message, Channel channel)
        throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    String payload = new String(
        message.getBody(), StandardCharsets.UTF_8);
    taskService.processIdempotently(payload);
    channel.basicAck(tag, false); // Only after service commits.
}
~~~

This is a **method snippet inside a listener bean that already has `taskService`**, not a complete Java class. Do not run AUTO and MANUAL listeners on the same queue during a tuning lab if comparing one fixed mode; they become **competing consumers**. If `taskService` throws, this snippet does not ACK, though production needs proper error handling/retry/channel-close logic. Never use `multiple=true` when tasks complete out of order.

### Spring `DIRECT` Listener Container

Spring AMQP also provides a direct listener container with different settings from the simple container (e.g., consumers per queue). When switching container types, **do not blindly copy `concurrency`/scaling assumptions**; verify actual consumer counts in the Management UI and version docs.

## 20. Practical Tuning: Find "Enough," Not "Largest"

Recommended workflow:

1. **Define SLOs:** target throughput, p95/p99 end-to-end latency, memory limit, backlog drain time, duplicate tolerance.
2. **Profile workload:** p50/p99 payload size, p50/p95/p99 processing time, DB pool, and true concurrency.
3. **Measure baseline:** current prefetch, consumer count, ACK rate, ready/unacked, CPU/heap/GC, and queue age.
4. **Increase incrementally:** `1 → 5 → 10 → 20 → 50` is an *example* sequence, not a mandatory standard.
5. **Hold other variables constant** between runs; use multiple trials and identical load profiles.
6. **Select the lowest value meeting throughput SLOs** while keeping tail latency, unacked, RAM, and recovery healthy.
7. **Set guardrails:** memory limits, concurrency caps, max in-flight, retry budgets, DLQs, and alarms.
8. **Test failures:** worker crash, connection loss, slow DB, broker failover, and redelivery.
9. **Monitor post-deploy:** re-tune when traffic or message sizes shift.

Do not raise prefetch when the root cause is **stuck consumer ACKs** or **DB timeouts**. Doing so only pushes more work into the unacked region and can prolong incidents.

### Initial Value Guidelines

| Workload | Starting Values to Test (Not Rules) | What to Monitor |
| --- | --- | --- |
| Very heavy, uneven processing | `1–5` | Fairness, tail latency, processing timeouts |
| Synchronous service, moderate DB I/O | `5–20` | DB pool, ready/unacked, p95 ACK |
| Small, fast jobs, noticeable network latency | `10–50` | Throughput, CPU, body buffering |
| Parallel consumer with bounded worker pool | Match worker count and processing time | Task queue, memory, completion order, ack lane |
| Very large payloads | Start low and measure RAM | Heap/RSS, GC, disk/network |

**These are experimental ranges**, not RabbitMQ recommendations for every version. Each row must be validated against real load.

## 21. How Do Ack/Nack, Retries, and DLQs Affect Prefetch?

Prefetch limits deliveries **awaiting ACK**, so ack/nack policies directly affect quota:

| Behavior | Effect |
| --- | --- |
| `basicAck(tag,false)` after processing | Frees one outstanding delivery |
| `basicNack(tag,false,true)` | Ends unacked state for current delivery and requests requeue; may redeliver very fast |
| `basicNack(tag,false,false)` | Does not requeue; may go to DLX/DLQ if configured |
| No ack/nack | Holds quota until channel/connection closes or timeout/policy intervenes |
| `basicAck(tag,true)` | ACKs all outstanding with tag ≤ tag on channel; **dangerous under parallel processing** |
| Consumer crash | Broker may return unacked deliveries to queue for redelivery |

**Hot requeue loop:** If the DB fails consistently and the consumer immediately calls `nack(requeue=true)`, a message can loop repeatedly, spiking CPU, network, redelivery rate, and starving healthy messages. Never treat high prefetch as a fix; use **backoff, retry limits, DLX/DLQ**, and error classification.

### Prefetch and Idempotency

When a consumer completes DB work yet disconnects before the broker receives the ACK, the message may be redelivered. With `prefetch=100`, a crash can leave **many** unacked deliveries to resolve; with `prefetch=1`, the scope is smaller. **Both still require idempotency** by `eventId`; never use `deliveryTag` as a business key.

## 22. Quorum Queues and Prefetch: In-Flight Control Still Matters

**Quorum queues** improve node-failure resilience via replication/consensus, but do not eliminate operational costs from issuing many unacked deliveries:

- Outstanding deliveries still consume resources per queue and consumer semantics.
- On consumer crash, unacked deliveries can still redeliver.
- Delivery limit/poison-message handling may affect retries and DLX depending on version/config.
- Some RabbitMQ versions/configs enforce an effective cap on quorum queue consumer prefetch to protect resources/logs; **check your running version** before setting very high prefetch.
- Quorum queues **do not** speed up consumers, **do not** fix DB bottlenecks, and **do not** guarantee exactly-once.

Benchmark classic vs. quorum queues separately when changing queue type. Never compare two benchmark runs with different durability/replication settings and attribute the difference solely to prefetch.

## 23. Metrics and Alerts to Monitor

| Metric | Detects | Appropriate Action |
| --- | --- | --- |
| `messages_ready` | Backlog awaiting delivery | Check throughput/consumer count |
| `messages_unacknowledged` | Delivered messages being held | Check prefetch, processing time, DB, missing ACKs |
| Publish rate vs deliver/ack rate | Producer faster than consumer | Throttle publisher, scale consumers safely |
| Processing latency p50/p95/p99 | Slow/variable business logic | Profile CPU/DB/downstream |
| Event age or queue age p95/p99 | Publish-to-completion time SLO | Cross-check ready and internal buffering |
| Consumer count/active status | Instance down or cancelled | Health checks, connectivity, ACLs |
| Redelivery rate | Crashes, requeue loops, or lost ACKs | Retry budget, idempotency, timeouts |
| Heap/RSS, GC pauses | Prefetch/payload/worker pool too big | Lower quotas, bounded queues, profile |
| Memory/disk alarms, flow control | Broker overloaded | Slow publishing, inspect storage |
| DLQ ingress/age | Poison messages or retries exhausted | Investigate failures and replay safely |
| Quorum health/leader | Node/replica failures impacting availability | Check majority, failover |

### Sample Log

~~~json
{
  "service": "email-consumer",
  "queue": "qos.tasks.q",
  "consumerId": "consumer-A",
  "prefetch": 10,
  "eventId": "task-101",
  "deliveryTag": 31,
  "redelivered": false,
  "processingMs": 130,
  "eventAgeMs": 470,
  "outcome": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

This is an **illustrative application-generated log**, not automatically emitted by RabbitMQ. `ACK_REQUESTED` means the application invoked ACK; if the network drops, the broker might not receive it. Never attach per-message `eventId`/`deliveryTag` as Prometheus metric labels due to very high cardinality; keep IDs in logs/traces.

### Lab Queue Inspection CLI

~~~bash
rabbitmqctl list_queues -p qos-lab name messages_ready messages_unacknowledged consumers
rabbitmqctl list_consumers -p qos-lab
~~~

Management UI also displays queues, channels, consumer prefetch, and deliver/ack rates over time. If `messages_ready=0` yet SLAs remain slow, check **unacked, consumer processing latency, and JVM heap** before assuming the system has cleared its work.

## 24. Security and Operational Safety During Load Tests

- **Use lab vhosts/queues only** and non-real message data; never run destructive load tests on production brokers.
- Separate **read** permissions for consumers, **write** for publishers, and **configure** permissions when deploying topology.
- Use TLS where transport encryption is needed; load credentials from secret managers or protected environment variables.
- Do not log full payloads containing PII/tokens; use controlled eventIds/traceIds for measurement.
- Enforce **caps on emitted message count, payload size, test duration, heap limits**, and stop conditions.
- Do not purge/delete production queues to get a clean baseline; create a new lab queue.
- When changing queue type, replication, prefetch, concurrency, or schema, change one thing at a time with rollback capability and re-measure.
- When a consumer dies mid-test, wait for the broker to requeue/restore and reconcile duplicates; never declare message loss solely because `ready=0` at one instant.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Higher prefetch always yields higher throughput." | DB/CPU already saturated; adds buffering/unacked | Measure saturation point and pick just enough |
| "`Prefetch=1` is always slow." | For long jobs with negligible network, can be ideal | Measure actual workload |
| "`Prefetch=50` means 50 threads." | Callback may still run sequentially | Separate prefetch from concurrency |
| "`Queue ready=0` means no work left." | Many deliveries may be unacked | Check both ready **and** unacknowledged |
| "Prefetch is shared across all consumers on a channel." | RabbitMQ normally applies per-consumer with `global=false` | Understand QoS scope |
| "`basicQos(0)` stops message delivery." | RabbitMQ interprets 0 as **unlimited** | Choose a positive finite value |
| "Auto ACK is controlled by prefetch like manual." | No ACK wait to bound in-flight | Use manual ACK when backpressure is needed |
| "High prefetch fixes a slow DB." | Only retains more messages in RAM | Tune DB/pool, lower concurrency |
| "Spring AUTO equals Java Client autoAck=true." | Spring AUTO ACKs after listener; AMQP autoAck doesn't wait | Choose the right mode |
| "ACK before commit to free quota sooner." | Crash after ACK loses business work | Commit/idempotency before ACK |
| "Use `basicAck(tag,true)` in a worker pool for speed." | Bulk ACKs unfinished tasks by mistake | ACK individually, coordinate per channel |
| "NACK requeue backs off automatically." | Can spin in a hot loop | Bounded retries and DLX/DLQ |
| "Quorum queues make prefetch irrelevant." | Unacked/backpressure and finite resources still apply | Benchmark quorum queues separately |
| "Just add consumer CPU." | Bottleneck may be DB/network/disk | Use metrics to pinpoint bottleneck |

## 26. Production Readiness Checklist

- [ ] Confirmed consumers use **manual ack** or a Spring listener mode with suitable ACK semantics.
- [ ] Know whether prefetch applies **per consumer** or **per channel**, without false assumptions about `global`.
- [ ] Have measurements of throughput, p95/p99 latency, queue ready/unacked, and heap/RSS.
- [ ] Tested low/medium/high prefetch values on the **same workload**.
- [ ] Consumer counts and worker pools are bounded and aligned with DB/downstream capacity.
- [ ] Never increase prefetch when `messages_unacknowledged` is stuck or the database is failing.
- [ ] Implemented eventId/idempotency for redeliveries after consumer crashes.
- [ ] No ACKing before commit and no unsafe cumulative ACKs during parallel execution.
- [ ] Configured retry budgets, backoff, DLX/DLQ, and hot-requeue alerts.
- [ ] Bounded in-flight publishes/publisher confirms and understood broker resource flow control.
- [ ] p95/p99 payload sizes fit within the RAM budget across consumer count × prefetch.
- [ ] Benchmarked classic/quorum under identical conditions; checked version limits.
- [ ] Configured memory/disk guardrails, heap limits, queue max-length/TTL, and rollback plans.
- [ ] Tested consumer shutdown, lost ACKs, node failover, load spikes, and backlog recovery.
- [ ] Enforced per-vhost ACLs, TLS/secret management, and redacted sensitive payload logging.

## 27. Self-Assessment Questions and Exercises

1. What does prefetch count limit under manual acknowledgement? Does it limit worker thread count?
2. With `prefetch=1`, why can network latency degrade a fast consumer's throughput?
3. For a consumer processing sequentially at 200 ms/message, does raising prefetch from 1 to 100 turn it into 100 workers?
4. Two consumers share a channel calling `basicQos(10)`. In standard RabbitMQ usage, how many unacked deliveries can each consumer receive?
5. How does `basicQos(10,true)` differ from `basicQos(10)` in applied scope?
6. What does `prefetch=0` mean? Why is it dangerous with large payloads?
7. If `messages_ready=0` yet `messages_unacknowledged=400`, can you conclude processing is complete?
8. Using Little's Law, if `\lambda=40` messages/second and `W=0.5` seconds, roughly how many average outstanding deliveries exist in that processing segment?
9. Why can high prefetch let slow consumers hoard messages and raise tail latency?
10. Distinguish prefetch, concurrency, worker pool size, and publisher flow control.
11. In Spring AMQP, how does `AUTO` acknowledgement differ from AMQP `autoAck=true`?
12. When a consumer crashes after DB commit but before ACK, does low prefetch eliminate duplicate risk?
13. Why must you not call `basicAck(tag,true)` simply because a worker finished a higher tag?
14. Design a lab comparing `prefetch=1,10,50` with identical message count, delay, and consumer count. What metrics must you record?
15. Propose guardrails when testing `prefetch=50` with 1 MiB payloads, 8 consumers, and bounded JVM heap.

## 28. References

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer, `global`, default configs, and RabbitMQ behavior.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, unacknowledged, delivery tags, publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, QoS, acknowledgement timeout, and concurrency.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): internal flow control and publisher pressure, distinct from consumer prefetch.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms and blocking publishers.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): queue replication, resource usage, and limits.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basicNack`, `requeue`, `multiple`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX/DLQ and poison messages.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.basicQos`, `basicConsume`, `basicAck`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener containers, `prefetchCount`, `concurrency`, ACK modes.

### Key Takeaway

**Prefetch caps the number of unacknowledged deliveries the broker may issue to a consumer/channel per QoS scope.** **Low** prefetch usually reduces consumer-held messages, improves fairness, and saves memory, though it can limit throughput when network/pipelining bottlenecks dominate. **High** prefetch can boost throughput for fast tasks, yet easily inflates unacked counts, buffering, memory, and tail latency when slow consumers exist; it **never increases concurrency or DB speed on its own**. In RabbitMQ, `basicQos(n)` normally applies **per consumer**, whereas `global=true` applies a channel-wide limit; `prefetch=0` means unlimited. **Measure against real workloads**, pick the smallest value meeting throughput and p95/p99 latency SLOs, and balance it with consumer count, payloads, heap, retries/DLQ, and fault tolerance.
