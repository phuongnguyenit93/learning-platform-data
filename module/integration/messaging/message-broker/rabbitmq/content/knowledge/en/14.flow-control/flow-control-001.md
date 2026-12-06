# Prefetch and the Unacknowledged Message Window

## Learning Objectives

After this lesson, you can:

- Explain how RabbitMQ **pushes deliveries** to consumers and why it is necessary to limit the number of **unacknowledged** messages.
- Distinguish `messages_ready`, `messages_unacknowledged`, total messages in a queue, `prefetch count`, and active consumer count.
- Use `basic.qos`/`channel.basicQos` to configure **prefetch**, understand RabbitMQ's common **per-consumer** semantics, and note considerations regarding `global`.
- Describe how `basicAck`, `basicNack`, `basicReject`, connection loss, and consumer acknowledgement affect the **unacked window**.
- Tune prefetch alongside consumer count, processing speed, DB connection pool, and system capacity, avoiding both **under-throughput** and **excessive in-flight messages**.
- Practice with **RabbitMQ Java Client** and **Spring AMQP**, test backlog/redelivery, monitor metrics, and build safe backpressure strategies.

## 1. Why Shouldn't the Broker Push Unboundedly?

Suppose Order Service sends 10,000 thumbnail-generation jobs to a RabbitMQ exchange. The exchange routes them into the `lab.flow.jobs` queue; Thumbnail Worker must download the image, transform it, and write the result. Each job may take 0.5–3 seconds, while the publisher produces hundreds of messages per second.

If the broker pushes a very large number of messages to **a slow consumer**, many messages can remain in a delivered-but-unacknowledged state. They consume application memory, increase risk if the worker dies, and other consumers may not be able to take those in-flight jobs.

**Prefetch** throttles the amount of work RabbitMQ can deliver **simultaneously without being ACKed** to a consumer when using manual acknowledgement.

```mermaid
flowchart LR
    P["Publisher<br/>100 jobs/s"] --> E{"Exchange"}
    E --> Q[("Queue<br/>lab.flow.jobs")]
    Q -->|"deliveries up to prefetch"| C["Consumer<br/>process + ACK"]
    C -.->|"basic.ack → return credit"| Q
    Q --- R["Undelivered messages<br/>remain ready"]
```

**Prefetch does not delete messages, does not create additional workers, and does not limit how many messages a publisher can send.** It limits the number of unacknowledged deliveries within its applied scope; the remaining messages can wait in the queue, subject to TTL, queue limits, and other operational policies.

### 1.1. Visualizing a Consumer's Window

Suppose a consumer has `prefetch=3` and manual ACK:

```text
Initial queue:  M1 M2 M3 M4 M5 M6
Consumer receives: M1 M2 M3

Ready in queue:               M4 M5 M6
Delivered but unacknowledged: M1 M2 M3
Remaining prefetch credit:    0

Consumer finishes M1 → basic.ack(M1)
Broker can deliver M4 next

Ready:   M5 M6
Unacked: M2 M3 M4
Credit:  0
```

The window is not a fixed batch of three messages. **Each ACK frees capacity to receive another delivery**, as long as the queue has ready messages, the consumer remains subscribed, and the broker can continue delivering.

## 2. States to Read Accurately

| Concept | Meaning | Common Misconception |
|---|---|---|
| **Ready** | Messages in the queue ready for the broker to deliver to an eligible consumer | Does not include deliveries already delivered but unacked |
| **Unacknowledged (unacked)** | Messages delivered under manual ACK for which the broker has not received completion confirmation | Does not mean the message has finished processing |
| **Total messages** | Ready + unacked messages under common queue counting | Not the total of every message ever published |
| **Prefetch count** | Limit on outstanding deliveries within the applied scope | Not the number of consumers or processing threads |
| **Consumers** | Number of consumer subscriptions on the queue | Two consumers on the same queue share work, not receive separate copies |
| **Ack rate** | Rate at which consumers ACK deliveries | Does not by itself prove the database committed correctly |
| **Redelivery** | Delivery re-delivered by the broker under applicable conditions | Not a new event sent by the publisher |

Quick lab measurement example:

```text
messages_ready            = 97
messages_unacknowledged   = 3
messages (current total)  = 100
consumers                 = 1
consumer prefetch         = 3
```

That is a **point-in-time snapshot**. After a few milliseconds, the worker may ACK and the broker may deliver more, so the numbers change. Do not infer that every `ready` message is an error, or that `ready=0` means the publisher never sent anything.

### 2.1. Why Should Unacked Still Be Counted?

Unacked messages represent **unfinished responsibility**. If the consumer dies, these deliveries can be requeued/redelivered according to queue mechanics; if the consumer holds onto them forever without ACKing, they continue occupying the window and can block the broker from sending more to that consumer.

High prefetch does not automatically mean better processing: it only allows more messages to be **delivered but not yet acknowledged**.

## 3. `basic.qos` and `prefetch_count`

In AMQP 0-9-1, the `basic.qos` method is used to configure Quality of Service (QoS) for message delivery. RabbitMQ Java Client provides:

```java
channel.basicQos(10);
```

In standard RabbitMQ usage, the call above sets **prefetch count = 10 per consumer** registered under the broker's `global=false` semantics.

```java
channel.basicQos(10); // Configure before registering the consumer.

channel.basicConsume(
        "lab.flow.jobs",
        false,        // manual ACK
        deliverCallback,
        cancelCallback);
```

**Manual ACK must be used for prefetch to establish a meaningful outstanding delivery window.** With AMQP `autoAck=true`, the broker does not wait for client ACK per delivery; prefetch by unacked count does not protect the application from overload in the same way.

### 3.1. Common Parameters

| API | Intent | Notes |
|---|---|---|
| `channel.basicQos(10)` | Prefetch count 10, `global=false` | Most common usage |
| `channel.basicQos(1)` | At most one outstanding delivery per consumer | Good starting point for heavy/sequential processing |
| `channel.basicQos(0)` | No limit via configured prefetch count | **0 does not mean stop delivering** |
| `channel.basicQos(10, false)` | Limit 10 under RabbitMQ per-consumer semantics | Same as the single-argument overload |
| `channel.basicQos(20, true)` | Sets a per-channel limit in RabbitMQ when using `global=true` | May reduce performance; check version and support |

RabbitMQ differs from the **AMQP 0-9-1 specification** interpretation in an important way: with `global=false`, the prefetch value is normally applied by the broker **independently to each consumer** rather than shared as a single limit across the entire channel.

**Version note:** per current RabbitMQ documentation, `global=true`/per-channel QoS **is deprecated and disabled by default starting in RabbitMQ 4.3**; it can only be used when the legacy feature is explicitly enabled. This mechanism incurs extra coordination overhead between channels and queues. **New designs should choose `global=false`/per-consumer**, and never copy global QoS settings into a new broker without verifying. See [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch).

### 3.2. What If Multiple Consumers Share the Same Channel?

Suppose:

```java
channel.basicQos(5); // global=false
channel.basicConsume("lab.flow.jobs", false, callbackA, cancelA);
channel.basicConsume("lab.flow.jobs", false, callbackB, cancelB);
```

Typically RabbitMQ applies **5 unacked per consumer**, not 5 unacked total across both subscriptions. The total unacked on that channel can reach around **10**, assuming no other broker limit applies and the queue has enough messages.

```text
Channel A
  Consumer A: unacked ≤ 5
  Consumer B: unacked ≤ 5

Total unacked on the channel can reach up to 10.
```

**ACK delivery tags are still channel-scoped**, even though prefetch applies per consumer. Do not confuse "per-consumer window" with "per-consumer multiple ACK": `basicAck(tag,true)` can still acknowledge outstanding deliveries on the **same channel**, including deliveries received by another consumer registered on that channel.

### 3.3. Applying Both Limits (Only on Brokers Still Supporting It)

In supported configurations/versions, if both **per-consumer** prefetch and a **per-channel** limit (`global=true`) are configured, RabbitMQ may need to enforce **both**:

```java
channel.basicQos(10, false); // at most 10 outstanding per consumer
channel.basicQos(15, true);  // at most 15 outstanding across the channel
```

Two consumers on that channel cannot simultaneously hold 10 outstanding deliveries each if the channel-wide limit of 15 still applies. Because **RabbitMQ 4.3 and later disable legacy global QoS by default**, this only illustrates semantics on brokers where it is still supported/explicitly enabled, **not a recommended configuration for new labs**.

### 3.4. `basic.get` Does Not Use Prefetch Like `basic.consume`

`basic.get` is an API to **pull one message** per call; `basic.qos` does not throttle these polling calls in the same way it throttles deliveries **pushed to registered consumers** by the broker.

```java
GetResponse response = channel.basicGet("lab.flow.jobs", false);
if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();
    // Business processing...
    channel.basicAck(tag, false);
}
```

You must still ACK if `basic.get(..., false)` returns a message. Do not use a tight polling loop of `basicGet` instead of `basic.consume` just to "bypass" prefetch, as it causes extra round-trips, fails to bound outstanding deliveries as expected, and overloads the broker.

## 4. How ACK/NACK Opens or Holds the Window

When `autoAck=false`:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
```

The broker frees credit for the ACKed delivery, allowing it to push further. Negative acknowledgements also exist:

```java
channel.basicNack(tag, false, true);  // Reject and requeue
channel.basicNack(tag, false, false); // Reject, do not requeue
channel.basicReject(tag, false);     // Reject a single delivery, do not requeue
```

| Action | Delivery Outcome | Window Impact |
|---|---|---|
| `basicAck(tag,false)` | Delivery completed | Frees one unacked slot |
| `basicNack(tag,false,true)` | Delivery rejected and requested to requeue | Frees the current slot, though the message may be redelivered immediately |
| `basicReject(tag,false)` | Delivery not requeued | Frees the slot; may dead-letter if DLX is configured |
| Channel/connection closes while unacked | Unacknowledged deliveries may be requeued/redelivered | Old consumer's window disappears; another consumer may receive them again |

**Do not repeatedly requeue a schema-invalid message just to keep credit available in the window.** That can create a hot loop rapidly cycling ready/unacked, spiking CPU, logs, and redelivery rate without making business progress.

### 4.1. ACK Only When Work Is Truly Complete

For database-writing business logic:

```text
basic.deliver → validate → transaction → COMMIT → basic.ack
```

If you ACK **before** DB commit, a worker crash can cause lost work. If the worker commits but the ACK fails to reach the broker, the message may be redelivered: **idempotency** by `eventId` or business key is required, never rely on delivery tag.

### 4.2. ACK `multiple=true` During Parallel Processing

```java
channel.basicAck(tag, true);
```

With `multiple=true`, the ACK covers **all outstanding deliveries with delivery tag ≤ tag on that channel**. If a worker finishes tag 12 before tags 10 and 11, `basicAck(12,true)` may **prematurely ACK 10 and 11 as well**.

**When processing in parallel, prefer per-delivery `basicAck(tag,false)`**, coordinating threads and channels properly. Delivery tags are **not** global IDs; never receive on channel A and ACK via channel B, even if both channels happen to have the same tag number.

## 5. Calculating the Unacked Window by Consumer Count and Processing Speed

### 5.1. Theoretical Limit Based on Prefetch

Suppose there are `C` consumer subscriptions reading from a queue, each with prefetch count `P` (non-zero) and manual ACK. Under common per-consumer configuration:

\[
U_{\text{max}} \approx C \times P
\]

Where `U` is the total number of **outstanding/unacked** deliveries; the actual limit is also affected by available messages, eligible consumers, other limits, and broker state.

Examples:

| Consumer count `C` | Prefetch per consumer `P` | Approximate unacked ceiling | Meaning |
|---:|---:|---:|---|
| 1 | 1 | 1 | Strict sequential processing if callback is non-parallel |
| 2 | 5 | 10 | Two consumers can hold 10 deliveries together |
| 4 | 10 | 40 | Up to around 40 jobs in-flight at the broker |
| 8 | 50 | 400 | Can create heavy RAM, DB, and redelivery pressure on failure |

**Do not conclude "400 messages are running in parallel."** `U=400` only means the broker has delivered up to that many messages without receiving ACKs yet; some may be queued in client memory or the application's executor.

### 5.2. Little's Law as an Estimation Tool

If workers process steadily at an average rate `λ` (jobs/second) and the time from delivery to ACK averages `W` (seconds), the approximate average in-flight deliveries is:

\[
L \approx \lambda \times W
\]

For example, if the actual rate is `λ=40` jobs/second and average delivery→ACK time is `W=0.2` seconds:

\[
L \approx 40\times0.2 = 8\ \text{deliveries}
\]

This suggests the system needs enough window/concurrency for around eight in-flight jobs to sustain that throughput. It is **not** a formula to set `prefetch=8` for every service: prefetch also depends on consumer count, latency variance, batch IO, callback threading, and ACK behavior.

### 5.3. Prefetch Does Not Create Processing Capacity

A listener performing synchronous work where each job takes 200 ms and has only **one business thread**:

```text
Processing per job: 200 ms
One sequential worker: ~5 jobs/second

prefetch=1  → ~5 jobs/second, if not network-bound
prefetch=10 → still ~5 jobs/second, if no concurrency is added
```

Increasing prefetch to 10 may reduce gaps between deliveries when network or IO pipelining is the bottleneck; **however, it does not turn one CPU-bound worker into 10 parallel workers**. To speed up truly parallelizable work, you must increase consumers/concurrency within DB, CPU, and downstream capacity limits.

### 5.4. One Approach to Choosing Initial Values

For a new service:

1. Measure **average and p95/p99 processing time** per job, throughput needs, and external system limits.
2. Determine how many workers/consumers can safely execute in parallel; do not exceed the DB pool or API rate limits.
3. Start with a **small, finite** prefetch, e.g., `1–10` for heavy work or `10–30` for IO-bound waiting, **purely as experimental values**.
4. Increase gradually in a measured environment, comparing throughput, end-to-end latency, unacked count, memory, and fairness.
5. Stop increasing once throughput saturates or other consumers' backlog/latency degrades.
6. Document settings per environment and re-benchmark after changing queue type, replicas, consumer count, or processing logic.

There is no single "best RabbitMQ prefetch" that fits every message type.

## 6. Fairness: A Slow Consumer Can Hoard Too Much Work

When multiple consumers compete for deliveries from the same queue, RabbitMQ considers **consumers with available capacity** based on prefetch and state. The system does not guarantee a strict 50/50 split or completion order matching publish order.

```mermaid
flowchart LR
    Q[("Queue<br/>200 jobs")] -->|"prefetch=50"| A["Worker A<br/>currently slow"]
    Q -->|"prefetch=50"| B["Worker B<br/>currently fast"]
    A -.->|"Slow ACKs"| Q
    B -.->|"Fast ACKs"| Q
```

If A holds 50 unacked deliveries and blocks for seconds waiting on a failing API, B **cannot pull those in-flight deliveries away from A**. They can only be redelivered in cases such as A NACKing/requeuing or A's channel/connection closing (per queue mechanics).

### 6.1. Low Prefetch Reduces Hoarding

With `prefetch=1`, each consumer holds only one outstanding delivery. A fast worker ACKs quickly and becomes eligible for new jobs, while a slow worker does not hoard 50 jobs sitting in its heap. This can be a good design when **work is slow/uneven**, even if it does not always yield peak throughput.

### 6.2. High Prefetch Improves Pipelining but Increases Risk

A larger prefetch can be useful if:

- Handling multiple controlled concurrent IO operations.
- Network latency between client and broker is high.
- The worker has true parallel processing capability with bounded executor/DB pools.

However, when a worker dies, many outstanding deliveries may return to the queue/redeliver, causing a burst of **duplicate processing**. Idempotency is required even with low prefetch; high prefetch increases the recovery blast radius.

### 6.3. Competing Consumers Differ from Pub/Sub

Two Billing instances both consuming `lab.flow.jobs` are **competing on the same queue**. Each side does not receive its own copy of every message.

If both Billing and Analytics must receive every event, you need **separate queues per consumer group** bound to the exchange; Billing's prefetch does not directly limit outstanding messages in the Analytics queue.

### 6.4. Single Active Consumer

A queue configured with **single active consumer** allows only one active consumer to receive messages at a time while others stand by. Prefetch still limits the active consumer's unacked count as supported.

This helps with certain workflows needing restricted parallelism, but it **does not guarantee exactly-once business processing**; when the active consumer dies, unacked deliveries can still redeliver and require idempotency.

## 7. Common Failures When the Window Is Full

### 7.1. Consumer Stays Connected but Stops Receiving More

```text
Queue:
  ready = 400
  unacked = 10
Consumer count = 1
Consumer prefetch = 10
Callback waiting on DB / forgot basicAck
```

The broker may have run out of credit for that consumer. Instead of blindly raising prefetch to 100, investigate **why those 10 deliveries have not completed**, whether there is a transaction error or blocked callback.

### 7.2. Consumer Crashes While Holding Unacked Deliveries

When a channel/connection closes unexpectedly, unacknowledged deliveries may be requeued/redelivered. Example:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant B as Consumer B
    Q-->>A: Deliver M1, M2 (prefetch=2)
    A->>A: Process M1, M2 without ACK
    Note over A: Connection lost
    Q-->>B: Redeliver M1/M2 when eligible
    B->>B: Check eventId for deduplication
    B->>Q: ACK after commit
```

For work with side effects, the ACK may be lost **after DB commit**. Therefore consumer B must not create a duplicate invoice/charge simply because it sees a redelivery.

### 7.3. Broker ACK Timeout

RabbitMQ includes a **consumer delivery acknowledgement timeout** in supported versions/configurations. If a delivery stays unacked longer than the limit, the broker may **close the channel with `PRECONDITION_FAILED`**; outstanding deliveries may be returned to the queue.

Do not fix this by immediately setting an infinite timeout whenever a single job runs long. Check HTTP/transaction timeouts, stuck workers, task SLA, job-splitting design, prefetch, and idempotency. Configuration names, default values, and tuning scopes **depend on RabbitMQ version and queue type**.

### 7.4. ACKing on the Wrong Channel or Double ACKing

A delivery tag is only meaningful on the **receiving channel**. If you ACK on a different channel, the broker may report `unknown delivery tag` or worse, mistakenly ACK a different channel's delivery that happens to share the same tag number.

`basicAck(tag,true)` (cumulative ack) can acknowledge messages that have not yet finished when callbacks run concurrently. This is a **correctness bug**, not a throughput optimization to use casually.

### 7.5. Permanently Invalid Messages and Hot Requeue Loops

A JSON payload that always fails parsing and is continuously `basicNack(tag,false,true)` causes the unacked slot to be freed and immediately reoccupied by **that exact same message**, creating a retry loop.

The solution is to **classify transient vs. permanent errors**, retry with backoff/limits, and configure a dead-letter/parking queue. Do not use prefetch as a substitute for retry design.

## 8. Prefetch Does Not Replace Publisher Flow Control

RabbitMQ has multiple distinct throttling layers:

| Mechanism | Direction | Function |
|---|---|---|
| **Consumer prefetch** | Broker → consumer | Limits unacked deliveries |
| **Manual ACK** | Consumer → broker | Signals when a delivery can be completed, freeing credit |
| **Publisher confirms** | Broker → publisher | Confirms broker handled the publish per semantics |
| **Producer-side in-flight cap** | Publisher application | Limits unconfirmed publishes, reducing memory/retry storms |
| **Broker connection blocking / resource alarms** | Broker → publisher connections | Applies backpressure when memory/disk is in alarm state |
| **Queue length/TTL/overflow policies** | Inside queue | Manages age and capacity; some options may **drop messages** |
| **Consumer concurrency / worker pool** | Inside application | Bounds actual concurrent work in progress |

### 8.1. End-to-End Relationship

```mermaid
flowchart LR
    P["Producer<br/>bounded in-flight"] -->|"publish + confirms"| Q[("RabbitMQ queue<br/>ready backlog")]
    Q -->|"prefetch window"| C["Consumer<br/>bounded concurrency"]
    C -->|"DB/API requests"| S["Downstream<br/>bounded capacity"]
    S -.->|"commit done"| C
    C -.->|"ACK frees credit"| Q
```

If a publisher sends 1,000 jobs/second while consumers only ACK 100 jobs/second, `prefetch=10` **does not automatically slow the publisher down to 100 jobs/second**. The queue can accumulate backlog at ~900 jobs/second (ignoring other variables). You need admission control/rate limiting, capacity planning, and source-side backpressure.

### 8.2. When the Broker Hits a Memory/Disk Alarm

RabbitMQ resource alarms and flow control affect publishers and do not mean "consumer prefetch is full." When publishers are blocked, the application must handle slow sends/timeouts safely; **do not increase prefetch** to try to fix a disk alarm.

### 8.3. Queue Limits Are Not Harmless Solutions

`max-length`, TTL, and overflow policies can cap backlog, but depending on configuration they may drop, dead-letter, or reject publishes. For invoices/payments requiring data durability, do not simply set a queue max length and assume all jobs will still be processed.

When work preservation is required, combine publisher confirms + return handling, durable/persistent or appropriate quorum queues, consumer manual ACK, retry/DLQ, and idempotency.

## 9. Java Client Lab — Publishing Multiple Messages to a Queue

This example uses **Java 17+** and dependency `com.rabbitmq:amqp-client`; default connection settings:

- RabbitMQ AMQP 0-9-1 at `localhost:5672`.
- Vhost `rabbitmq_lab`, user `lab_student` with appropriate permissions on resources prefixed with `lab.`.
- Environment variable `RABBITMQ_PASSWORD` holds the password.
- Named direct exchange `lab.flow.commands`, durable queue `lab.flow.jobs`, binding key `thumbnail.create`.

Run only on an **isolated lab vhost**. Do not delete, purge, or alter production queues just to make statistics look clean.

### 9.1. Publisher Creating Eight Test Jobs

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public class FlowControlLabPublisher {
    private static final String EXCHANGE = "lab.flow.commands";
    private static final String QUEUE = "lab.flow.jobs";
    private static final String KEY = "thumbnail.create";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, KEY);

            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        returns.incrementAndGet();
                        System.err.printf(
                                "Unroutable exchange=%s key=%s reason=%s%n",
                                exchange, routingKey, replyText);
                    });

            channel.confirmSelect();

            for (int i = 1; i <= 8; i++) {
                String eventId = "flow-%03d".formatted(i);
                String json = (
                        "{\"eventId\":\"%s\","
                        + "\"taskId\":\"thumbnail-%03d\","
                        + "\"schemaVersion\":1}"
                ).formatted(eventId, i);

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .contentEncoding("utf-8")
                                .deliveryMode(2)
                                .build();

                channel.basicPublish(
                        EXCHANGE, KEY, true, properties,
                        json.getBytes(StandardCharsets.UTF_8));
            }

            channel.waitForConfirmsOrDie(10_000);
            System.out.printf(
                    "Broker confirmed batch; returned=%d%n",
                    returns.get());
        }
    }
}
```

**Note two separate mechanisms:** publisher confirms indicate the broker handled the publish under the applicable conditions, while `mandatory`/return detects unroutable messages. If a confirm is lost due to a connection failure, the broker may already have accepted the events; production needs outbox/retry and idempotent consumers.

The publisher does not configure `basicQos` to limit send rate: **consumer prefetch does not apply to publishers**. At high throughput, publishers need bounded outstanding confirms, rate limiting, and separate flow-control monitoring.

### 9.2. Before Running the Consumer

Run the publisher once with no consumer active; you can observe **8 ready messages** in the queue. If the queue already has old data or another consumer is running, actual results will differ; the lab does not auto-purge.

Observation example:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

With a clean `lab.flow.jobs` queue and no consumers:

```text
name               messages_ready   messages_unacknowledged   consumers
lab.flow.jobs      8                0                         0
```

These are **expected illustrative values**, not verified output from the current environment.

## 10. Java Client — Consumer `prefetch=2` and Manual ACK

The following consumer receives messages via `basic.consume`, simulates ~1.5 seconds of processing, and **ACKs each delivery on the receiving channel**.

### 10.1. Consumer Program

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class FlowControlLabConsumer {
    private static final String QUEUE = "lab.flow.jobs";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        int prefetch = Integer.parseInt(
                System.getenv().getOrDefault("RABBITMQ_PREFETCH", "2"));
        if (prefetch < 1 || prefetch > 100) {
            throw new IllegalArgumentException(
                    "Prefetch lab must be in range 1..100");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        CountDownLatch completed = new CountDownLatch(8);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Queue was created earlier by Publisher or lab infra.
            // Consumer only needs read permission if not declaring topology.
            channel.basicQos(prefetch);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String message = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                System.out.printf(
                        "RECEIVED tag=%d redelivered=%s payload=%s%n",
                        tag, delivery.getEnvelope().isRedeliver(), message);

                try {
                    // Only simulates processing duration; no DB write.
                    Thread.sleep(1_500);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Do not ACK unfinished work.
                    // When connection closes, broker can redeliver.
                    return;
                }

                // ACK after completing the simulated work.
                // Do not use multiple=true without ensuring prior jobs finished.
                channel.basicAck(tag, false);
                completed.countDown();
                System.out.printf("ACK tag=%d%n", tag);
            };

            String consumerTag = channel.basicConsume(
                    QUEUE, false, onDelivery,
                    tag -> System.err.println(
                            "Broker cancelled consumer: " + tag));

            System.out.println(
                    "Subscribed prefetch=" + prefetch
                    + " consumerTag=" + consumerTag);

            // Demo receives 8 jobs or exits on timeout.
            boolean allDone = completed.await(40, TimeUnit.SECONDS);
            System.out.println("Completed lab jobs: " + allDone);

            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Reading the example accurately:**

1. `channel.basicQos(prefetch)` is called **before** `basicConsume` to assign the limit to the new consumer.
2. `basicConsume(...,false,...)` enables manual ACK; deliveries arrive via callback rather than a `basicGet` loop.
3. With `prefetch=2`, the broker can deliver the first two messages to the consumer before the callback processes/ACKs them.
4. The callback simulates sequential processing, so `prefetch=10` **does not automatically make this code process 10 jobs in parallel**.
5. When a delivery is ACKed, RabbitMQ can deliver the next message to maintain the window.
6. `CountDownLatch(8)` is **strictly for a lab with exactly eight jobs and no other consumers**. A production worker requires a long-lived lifecycle, graceful shutdown, and should not terminate on a 40-second timeout.

**Limitations:** this code only prints the payload and sleeps, without validating JSON schema or committing to a database; ACK here represents **simulated completion**, not completion of a real thumbnail job. Before production, you must add validation, transactions, idempotency, retry/DLQ, and error monitoring.

### 10.2. Expected State with a Clean Queue and `prefetch=2`

Right after the broker sends the initial deliveries:

```text
Ready in queue         ≈ 6
Unacked on queue       ≈ 2
Consumer subscriptions = 1
```

After the callback ACKs one job, the broker can deliver the next job:

```text
Ready                   ≈ 5
Unacked                 ≈ 2
ACK completed           = 1
```

These values are **observable state patterns**, not invariants; callback dispatch, ACK, network, and Management UI refreshes have latency. Once all eight jobs are ACKed and no stale messages exist, the queue returns to `ready=0`, `unacked=0`.

### 10.3. Why Doesn't `prefetch=10` Make This Program Five Times Faster?

In the example, the callback primarily executes:

```java
Thread.sleep(1_500);
channel.basicAck(tag, false);
```

Only one callback actively executes business logic sequentially on one consumer. A larger prefetch may cause more deliveries to wait ahead on the client, but **total processing time barely decreases**. To run multiple jobs in parallel, you must adjust **consumer count** or use a worker pool architecture with proper concurrency and ACK control.

### 10.4. Stopping the Consumer Before ACK

In an isolated lab, adjust the wait/logic so the client closes the channel **while deliveries remain unacked**; when another consumer is registered, the messages can be redelivered. At that point:

- `redeliver=true` may appear; do not use it as a sole retry counter.
- The delivery tag **is not necessarily the same as in the prior delivery**.
- The consumer must process idempotently because side effects may already have occurred before the ACK was lost.

Do not intentionally kill the broker, delete production queues, or create hot retry loops to test this.

### 10.5. Inspecting Consumers and Channels

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

Interpret these numbers alongside **consumer count**, effective prefetch, processing time, and measurement timing. Do not use queue depth to judge business correctness when a consumer might ACK quickly.

## 11. Spring AMQP — Configuring Prefetch and Concurrency

Spring Boot with `spring-boot-starter-amqp` uses a listener container to manage consumers. Common configuration for **SimpleMessageListenerContainer**:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 8
        concurrency: 2
        max-concurrency: 4
```

**Understanding the parameters accurately:**

- `acknowledge-mode: manual`: the application/handler decides when to call `basicAck` or `basicNack`.
- `prefetch: 8`: each consumer is normally allowed up to 8 outstanding deliveries from RabbitMQ.
- `concurrency: 2` and `max-concurrency: 4`: the container can run 2–4 consumers to process the queue via its concurrency scaling mechanism.
- With two active consumers, the max unacked window is approximately `2×8=16`; when scaled to four consumers, up to approximately `4×8=32`, **not 32 active database threads**.

**Important:** `acknowledge-mode: auto` in Spring means **the container ACKs after the listener succeeds per policy**, not AMQP `autoAck=true`. `acknowledge-mode: none` corresponds to AMQP no-ack; prefetch no longer creates the same manual unacked barrier.

### 11.1. Distinguishing the Two Spring Listener Container Types

| Container Type | Concurrency Configuration | Things to Note |
|---|---|---|
| `SimpleMessageListenerContainer` | `concurrentConsumers`, `maxConcurrentConsumers`; Boot `listener.simple.*` | Concurrency can scale within bounds |
| `DirectMessageListenerContainer` | `consumersPerQueue`; Boot `listener.direct.*` | Do not mechanically apply simple container properties |

A `@RabbitListener(containerFactory="...")` factory can **override the effective container/configuration choice**. When changing prefetch, verify which container factory is actually used rather than editing YAML and assuming all listeners changed.

### 11.2. Creating a Separate Spring Topology to Avoid Conflicts with the Java Lab

This example uses a **separate Spring queue**: `lab.flow.spring.jobs`. Do not redeclare the Java lab's `lab.flow.jobs` queue with different optional arguments, because RabbitMQ can return `PRECONDITION_FAILED` if the queue already exists with non-matching declarations.

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SpringFlowTopology {
    @Bean
    Declarables declarations() {
        DirectExchange commands =
                new DirectExchange("lab.flow.spring.commands", true, false);
        DirectExchange dlx =
                new DirectExchange("lab.flow.spring.dlx", true, false);

        Queue jobs = QueueBuilder.durable("lab.flow.spring.jobs")
                .deadLetterExchange("lab.flow.spring.dlx")
                .deadLetterRoutingKey("failed")
                .build();
        Queue failed = QueueBuilder.durable("lab.flow.spring.failed").build();

        return new Declarables(
                commands, dlx, jobs, failed,
                BindingBuilder.bind(jobs)
                        .to(commands).with("thumbnail.create"),
                BindingBuilder.bind(failed)
                        .to(dlx).with("failed")
        );
    }
}
```

In real environments, managing DLX via **RabbitMQ policies** is often easier to evolve than hardcoding queue x-arguments; do not modify optional arguments of an existing queue without a migration plan. Rejecting/nacking with `requeue=false` only routes to a parking queue when the DLX, target queue, binding, and permissions are properly configured.

### 11.3. Explicit Container Factory for a Consumer Group

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class FlowConsumerFactory {
    @Bean
    SimpleRabbitListenerContainerFactory flowManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(8);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

When `@RabbitListener` uses `flowManualFactory`, these settings are the direct configuration source for that factory. If you want to change from 8 to 16, edit the factory itself or unify around auto-configuration; **do not mix two conflicting configuration locations**.

### 11.4. Database Setup for Idempotent Processing

To ensure a redelivered message does not produce duplicate results:

```sql
CREATE TABLE processed_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE generated_thumbnails (
    thumbnail_id BIGSERIAL PRIMARY KEY,
    task_id VARCHAR(120) NOT NULL UNIQUE
);
```

Java record and service model:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ThumbnailJob(String eventId, String taskId) {}

@Service
class ThumbnailJobService {
    private final JdbcTemplate jdbc;

    ThumbnailJobService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(ThumbnailJob job) {
        int firstTime = jdbc.update(
                """
                INSERT INTO processed_events (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "thumbnail", job.eventId());

        if (firstTime == 0) {
            return; // Redelivery/publisher duplicate already processed.
        }
        jdbc.update(
                "INSERT INTO generated_thumbnails (task_id) VALUES (?)",
                job.taskId());
        // On error, @Transactional rolls back processed_event as well.
    }
}
```

This pattern only represents **database-contained side effects**, without actually transforming images. If thumbnails are uploaded to object storage or sent to external APIs, you need **idempotency keys/outbox/reconciliation** to manage out-of-transaction side effects.

### 11.5. MANUAL Listener: ACK After Commit, Controlled Error Branch

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

class InvalidFlowJob extends RuntimeException {
    InvalidFlowJob(String message) { super(message); }
    InvalidFlowJob(String message, Throwable cause) {
        super(message, cause);
    }
}

@Component
class ThumbnailFlowListener {
    private final ObjectMapper mapper;
    private final ThumbnailJobService service;

    ThumbnailFlowListener(ObjectMapper mapper, ThumbnailJobService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.flow.spring.jobs",
            containerFactory = "flowManualFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        ThumbnailJob job;

        try {
            job = validate(message);
        } catch (InvalidFlowJob invalid) {
            // Do not hot-requeue permanent errors.
            // Demo topology has DLX → parking queue.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Transaction is in another bean; returns only after commit/rollback.
            service.process(job);
        } catch (DataAccessException dbError) {
            // Demo: park DB errors for investigation/replay, avoiding hot requeue.
            // Production: classify transient/permanent and retry with delay.
            channel.basicReject(tag, false);
            return;
        }

        // Once commit succeeds or duplicate is recognized:
        channel.basicAck(tag, false);
    }

    private ThumbnailJob validate(Message message) {
        var properties = message.getMessageProperties();
        if (!"application/json".equals(properties.getContentType())) {
            throw new InvalidFlowJob("Unsupported contentType");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidFlowJob("Invalid body size");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidFlowJob("Malformed JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("taskId").isTextual()
                || json.path("taskId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new InvalidFlowJob("Invalid job schema");
        }
        return new ThumbnailJob(
                json.path("eventId").asText(),
                json.path("taskId").asText());
    }
}
```

This example demonstrates **manual ACK** and a DLX parking branch; it is not yet a retry scheduler. On DB error, data is routed to `lab.flow.spring.failed` **if the DLX actually routes successfully**. Operators/replay workers must handle replay safely; dead-lettering does not by itself guarantee every job eventually completes.

**Acknowledgement limitation:** if `basicAck` itself fails after DB commit, **do not catch and reject the same delivery**. The broker may redeliver because it did not receive the ACK; the processed-events table prevents subsequent processing from creating duplicate records.

### 11.6. Measuring the Window When Spring Scales Consumers

With `prefetch=8`:

```text
2 active consumers → up to ~16 unacked
3 active consumers → up to ~24 unacked
4 active consumers → up to ~32 unacked
```

This is the outstanding delivery ceiling **for that consumer group on that queue**, not a guarantee of 32 processing CPU threads. The Spring container, database pool, and actual resources determine throughput.

## 12. Monitoring Prefetch, Unacked, and Processing Latency

A single unacked chart is not enough to tell if the system is healthy. You need metrics plotted over the same timeframe and for the same **consumer group/queue**.

### 12.1. RabbitMQ Metric Group

| Metric | How to Read It | When Abnormal |
|---|---|---|
| `messages_ready` | Messages waiting for delivery | If steadily rising, receive/ACK rate is slower than enqueue rate |
| `messages_unacknowledged` | Deliveries awaiting ACK | If stuck at `C×P` ceiling for long, check for stuck workers/DB |
| Total `messages` | Ready + unacked on the queue | Shows current backlog, not historical publish count |
| Consumer count | Subscriptions reading the queue | If drops to 0, check deploys, permissions, connections |
| Delivery rate | How many messages/second the broker delivers | If low despite high ready, check prefetch/consumers |
| Ack rate | How many deliveries/second consumers confirm | If persistently below publish rate, backlog may grow |
| Redelivery rate | Messages re-delivered | If rising, check crashes, nack loops, ACK timeouts |
| Publish/confirm rate | Broker ingress and confirmation outcomes | Compare against actual consumption rate |
| Queue type/replica health | Classic/quorum and cluster state | If node/quorum fails, throughput and latency may fluctuate |

### 12.2. Application Metric Group

- **Delivery→ACK duration** p50/p95/p99, not just JSON parse time.
- **DB connection wait time**, transaction latency, lock contention, HTTP/API latency.
- **Truly active tasks**, tasks waiting in internal executors, thread pool queue depth.
- Validation failure rates, duplicates, retries, DLQ rate, and successful processing by `eventId`.
- CPU, heap, GC pauses, network throughput, channel count, and connection churn.
- Time from **publish → business completion**, which is the latency users and downstream systems care about.

If `unacked=100` but only two business threads are running and 98 tasks sit in an internal executor queue, raising prefetch to 1,000 will make things worse.

### 12.3. Checking on the Lab Broker

Assuming the lab RabbitMQ container is `rabbitmq-lab` and vhost is `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

These commands require administrative access on the lab, not necessarily permissions held by the consumer account. You can use the RabbitMQ Management UI/API or Prometheus plugin to observe trends over time. Do not grant full broker admin privileges to a service solely for monitoring.

**Note:** `list_channels` output typically shows channel-level statistics; if multiple consumers share a channel, you cannot infer exact per-consumer prefetch from a single aggregate number. `list_consumers` or corresponding Management API metrics can inspect per-subscription/QoS details depending on version.

### 12.4. Structured Logs

```json
{
  "service": "thumbnail-worker",
  "queue": "lab.flow.jobs",
  "eventId": "flow-001",
  "consumer": "thumbnail-worker-01",
  "deliveryTag": 12,
  "prefetch": 8,
  "processingMs": 1450,
  "ackOutcome": "ACK"
}
```

`deliveryTag` is **channel-scoped**; do not use it as an event ID across services or reconnects. For payloads with sensitive data, do not log bodies unconditionally; prefer event IDs, correlation IDs, error categories, and latencies.

## 13. Metric-Driven Prefetch Tuning Process

Perform this in an environment matching production load and data:

### Step 1 — Establish a Baseline

Record:

```text
Consumer count             = 2
Prefetch per consumer      = 1
Average processing latency = 180 ms
Ack rate                   = 9 jobs/s
Queue ready backlog        = 1,200 jobs
DB pool                    = 8 connections
```

These numbers are **purely hypothetical data** for the exercise. If a CPU/DB bottleneck exists, raising prefetch will not automatically improve the ack rate.

### Step 2 — Increase One Factor at a Time

For example, keep consumer count=2 and vary prefetch across `1 → 5 → 10 → 20`. At each level under the same load, measure:

- Ack rate and publish→completion time.
- p95/p99 delivery→ACK and DB transaction latency.
- Unacked peak, ready backlog, CPU/RAM, and GC.
- Redelivery after stopping one test worker in the lab.

Then keep an appropriate prefetch and test increasing consumer count if DB/CPU still have headroom. Avoid changing prefetch, consumer count, DB pool, and batch size simultaneously: it becomes very difficult to identify which change caused an improvement or regression.

### Step 3 — Set Safe Limits

For example:

```text
DB pool                    = 12 connections
Other concurrent tasks     = 4 connections
Max background transactions = 8 connections

Consumer concurrency is chosen so that
total concurrent transactions do not exceed the DB budget.
```

Where a listener opens one transaction per callback, scaling from 4 to 20 consumers can exhaust the DB pool if only eight connections are allocated to this group. Prefetch must also account for **messages buffered in heap/executors**, not only active DB transactions.

### Step 4 — Test Failure Scenarios

Do not benchmark only when everything is healthy:

1. Simulate slow DB or constrained connection pool.
2. Observe unacked hitting its ceiling and ready climbing.
3. Cancel/disconnect a consumer in an **isolated lab**.
4. Verify redelivery/idempotency and recovery time.
5. Evaluate memory with large payloads and high prefetch.
6. Adjust retry/backoff and alert thresholds.

### Step 5 — Roll Out Incrementally and Observe

When changing prefetch in an operational environment, verify that **new consumers receive the new configuration**. If calling `basicQos` on a channel that already has consumers, effective semantics for existing consumers depend on the broker/client/framework; in Spring, configuration changes are typically controlled via container lifecycle/restart. Do not assume all outstanding deliveries immediately vanish when lowering prefetch.

After rollout, monitor publisher confirm rate, consumer ack rate, backlog, memory, retries, and business outcomes.

## 14. Common Misconceptions

| Statement | True/False | Explanation |
|---|---|---|
| "`prefetch=10` means the queue only holds 10 messages." | **False** | Ready backlog can be much larger |
| "`basicQos(0)` means stop pushing." | **False** | 0 means no prefetch count limit |
| "Two `prefetch=5` consumers share 5 messages on the channel." | **Usually False** | RabbitMQ per-consumer default gives up to 5 to each consumer |
| "`global=true` should be the default for new systems." | **False** | Deprecated and disabled by default since RabbitMQ 4.3 |
| "`Prefetch=50` is always 50 times faster than `prefetch=1`." | **False** | Speed depends on workers/concurrency/DB/network |
| "High prefetch prevents the broker from losing messages." | **False** | Reliability requires ACK, persistence, idempotency, retries |
| "After manual ACK, an unacked slot can be freed." | **True** | The broker can deliver more when credit is available |
| "`basicNack(...,true)` always waits a few seconds before redelivery." | **False** | Requeue can redeliver immediately |
| "High unacked proves all jobs committed to DB." | **False** | They have only been delivered, not ACKed yet |
| "`basicAck(tag,true)` only ACKs the current consumer." | **False** | Multiple ACK is channel-scoped |
| "Spring AUTO is the same as AMQP no-ack." | **False** | Spring container normally ACKs after listener success |
| "Increasing prefetch can fix a RabbitMQ disk alarm." | **False** | Resource alarms belong to a different backpressure layer |
| "Adding a consumer to the same queue makes every consumer receive the same event." | **False** | Consumers compete, they do not fanout |
| "Low prefetch can improve fairness when slow jobs are uneven." | **True** | Reduces the number of jobs held in-flight by a slow consumer |
| "Prefetch is part of end-to-end backpressure design." | **True** | But it only throttles the broker→consumer window |

## 15. Testing Matrix

| ID | Scenario | Expected Outcome |
|---|---|---|
| T1 | One consumer, prefetch=1, manual ACK, queue has 10 messages | About one unacked delivery max; after ACK can receive next |
| T2 | One consumer, prefetch=3, held without ACKing | Broker can deliver three deliveries then pause when credit is full |
| T3 | Prefetch=3, ACK one delivery | Unacked drops; broker can deliver one more message |
| T4 | Prefetch=3, NACK one delivery with requeue=true | Current slot frees; message may redeliver quickly |
| T5 | Prefetch=3, reject requeue=false with valid DLX | Message is dead-lettered per config, no hot requeue |
| T6 | No DLX, reject requeue=false | Message may be dropped; document data-loss risk |
| T7 | Two consumers on one channel, prefetch=5, global=false | Each consumer has limit 5; total can reach ~10 |
| T8 | RabbitMQ 4.3 default, app requests global=true | Legacy global QoS is unsupported by default; use per-consumer |
| T9 | Prefetch=0 and manual ACK | No count limit from prefetch; must bound memory |
| T10 | AMQP autoAck=true | No manual ACK outstanding window like no-ack=false |
| T11 | One sequential consumer, raise prefetch 1→50 | Throughput does not necessarily scale proportionally |
| T12 | Two consumers on same queue, one is slow | Slow consumer can hoard up to limit; fast consumer continues receiving when credit available |
| T13 | DB commit, connection lost before ACK | Message may redeliver; idempotency prevents duplicate processing |
| T14 | Consumer fails to ACK beyond configured timeout | Broker may close channel, requeue/redeliver outstanding |
| T15 | ACK wrong channel or double ACK | May get `PRECONDITION_FAILED`; verify delivery tag scope |
| T16 | Spring manual factory: prefetch=8, concurrency 2→4 | Outstanding ceiling rises ~16→32 if enough consumers/messages |
| T17 | Spring `AUTO` listener succeeds | Container ACKs per policy, not AMQP no-ack |
| T18 | Publisher creates backlog faster than ack rate | Ready can grow even if consumer prefetch is unchanged |
| T19 | Broker disk/memory alarm | Must handle publisher backpressure; prefetch alone won't clear alarm |
| T20 | Messages via stream protocol instead of AMQP work queue | Must use corresponding credit/offset/retention mechanics, do not extrapolate from AMQP 0-9-1 `basic.qos` |

**Note:** do not test T13–T15 on queues holding orders, payments, or non-reproducible messages. Use dedicated queues in a lab vhost and synthetic event IDs.

## 16. Guided Practice Exercises

### Exercise 1 — Determine the Outstanding Window

RabbitMQ has a queue containing 100 messages. Three separate consumers each use manual ACK and prefetch=4.

**Question:** if all three consumers are ready, roughly how many messages at most can be unacked? Before any ACK, roughly how many messages remain ready?

**Answer:** roughly `3×4=12` unacked deliveries and `100−12=88` ready messages, assuming no other consumers/flow control, no messages added/removed, and all slots used. These numbers shift as ACKs/NACKs occur.

### Exercise 2 — How Does the Window Shift?

A consumer has prefetch=3 and holds delivery tags `11,12,13` unacked. The queue still has 50 ready messages.

**Task:** describe the state when the consumer calls:

```java
channel.basicAck(12, false);
```

**Answer:** tag 12 is no longer outstanding; the consumer retains tags 11 and 13. The broker can push a new message with the next tag, e.g., 14, bringing unacked back to 3. `messages_ready` decreases by one upon the new delivery, not from the ACK itself.

### Exercise 3 — Why Do Slow Consumers Cause Queue Growth?

A publisher generates 250 jobs/second. Eight consumers can complete 180 jobs/second total under steady state. No publisher rate limiting exists.

**Task:** explain why changing prefetch from 10 to 100 will not necessarily eliminate the backlog.

**Answer:** the bottleneck is business throughput at 180 jobs/second while ingress is 250. Ready can grow at ~70 jobs/second (ignoring other variables). Higher prefetch only increases in-flight without speeding execution; you need to increase processing capacity or throttle ingress, accounting for DB/CPU resources and backlog limits.

### Exercise 4 — Choosing Prefetch for Long vs. Short Tasks

Two job types:

- A: CPU-bound thumbnail generation, 4 CPU cores, each job uses substantial CPU.
- B: external API calls with 100–300 ms IO wait, allowed 20 concurrent requests.

**Question:** why shouldn't both necessarily choose `prefetch=100`?

**Hint:** for A, useful workers are bounded near CPU capacity, so high prefetch may just pile jobs onto the heap. For B, concurrency can match the API rate limit with prefetch just enough to cover wait time. Both require measuring p95 latency and memory.

### Exercise 5 — Finding the Fault from Metrics

Over 10 minutes:

```text
consumer_count = 1
prefetch       = 10
ready          = 900 and rising
unacked        = 10 steady
ack_rate       = 0
CPU            = low
DB latency     = very high
```

**Answer:** the consumer ran out of credit and is not progressing because callbacks/DB transactions are slow or stuck. Investigate DB pool/locks/timeouts rather than just raising prefetch. If deliveries linger long enough, they may hit consumer acknowledgement timeout and redeliver.

### Exercise 6 — Protecting ACK Under Concurrency

A channel delivers tags 101, 102, 103. Worker 103 finishes first while worker 101 is still writing data.

**Question:** should you call `basicAck(103,true)` to quickly free 3 credits?

**Answer:** No. Cumulative ACK can complete tags 101 and 102 before their business transactions commit. ACK tag 103 with `multiple=false` and ACK each delivery as it completes, or use a verified coordinator.

### Exercise 7 — Spring Config and Predicting Total Unacked

`FlowConsumerFactory` has `prefetch=8` and `maxConcurrentConsumers=4`. At measurement time there are **three actual consumers**.

**Question:** should you use 4 or 3 to estimate current unacked?

**Answer:** Use **3 active**, so the approximate ceiling is `3×8=24` (if no other limit applies). `maxConcurrentConsumers=4` is an upper scaling bound, not proof that four subscriptions are always active.

### Exercise 8 — Hot Retry Loop on Database Failure

A message fails parsing and the consumer calls `basicNack(tag,false,true)` repeatedly. Ready and unacked churn rapidly while ack rate stays near 0.

**Task:** redesign the processing loop.

**Hint:** permanent validation errors should go to parking/DLQ with alerts; transient errors need retry with backoff, attempt limits, and publisher confirms if republishing. Prefetch is not a schema-fixing mechanism.

### Exercise 9 — Testing Two Kinds of Channel QoS

You find legacy code:

```java
channel.basicQos(10, false);
channel.basicQos(20, true);
```

**Task:** identify the risk when deploying on default RabbitMQ 4.3+.

**Answer:** `global=true` is the global QoS feature deprecated and disabled by default starting in RabbitMQ 4.3. You must check the actual broker and migrate the design to **per-consumer prefetch**; do not assume this snippet works across all versions. See the RabbitMQ Consumer Prefetch documentation.

## 17. Quick Review Questions

**Q1.** Does prefetch limit the number of messages sitting in the queue?

**Answer:** No. It limits the number of **unacked** deliveries pushed by the broker within the QoS scope; the queue can hold many ready messages.

**Q2.** Under manual ACK, what happens when the prefetch count is reached?

**Answer:** RabbitMQ pauses pushing more messages to the full-credit consumer until an ACK/NACK or relevant delivery state change occurs.

**Q3.** Does `basicQos(0)` mean prefetch 0, receive no messages?

**Answer:** No. Value 0 means unlimited by prefetch count.

**Q4.** Does RabbitMQ normally apply `basicQos(10)` per consumer or per channel?

**Answer:** With default `global=false`, RabbitMQ normally applies it **separately per consumer**. This differs from the channel interpretation in the AMQP 0-9-1 specification.

**Q5.** Why can `basicAck(tag,false)` enable the broker to deliver the next message?

**Answer:** It completes an outstanding delivery and frees credit in the prefetch window.

**Q6.** Does raising prefetch from 1 to 50 turn a sequential worker into 50 workers?

**Answer:** No. Prefetch only changes how many deliveries can remain unacked; actual concurrency is determined by worker/DB/CPU architecture.

**Q7.** If a consumer disconnects while holding unacked messages, can they be redelivered?

**Answer:** Yes. Unacknowledged deliveries can be requeued/redelivered, requiring idempotency.

**Q8.** Does `messages_unacknowledged=20` mean 20 jobs have finished?

**Answer:** No. They have only been delivered and not yet ACKed to the broker.

**Q9.** Is Spring `AcknowledgeMode.AUTO` the same as AMQP `autoAck=true`?

**Answer:** No. Spring AUTO normally ACKs after listener success; AMQP no-ack does not wait for listener outcome.

**Q10.** Does prefetch automatically slow down the publisher when queue backlog builds?

**Answer:** No. You need producer rate limiting, bounded outstanding confirms, and reactions to broker flow control/alarms.

**Q11.** Does `basicNack(tag,false,true)` automatically add a retry delay?

**Answer:** No. The message can be requeued/redelivered almost immediately.

**Q12.** Should `global=true` be used as the default on RabbitMQ 4.3+?

**Answer:** No. Global/per-channel QoS is deprecated and disabled by default since 4.3; prefer per-consumer QoS.

**Q13.** If each consumer has prefetch=5 and there are 4 active consumers, roughly what is the unacked ceiling?

**Answer:** Around 20 deliveries, assuming no other limit and sufficient messages.

**Q14.** Why can a large prefetch make crash recovery harder?

**Answer:** A worker may hold many unacked deliveries; upon crashing, they can all redeliver at once, increasing retry/dedupe work.

## 18. References

Verify feature behavior against your actual RabbitMQ, Java Client, and Spring AMQP versions:

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS, `basic.qos`, `global`, default prefetch, and RabbitMQ 4.3 limits.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): unacked window, ACK/NACK semantics, delivery tags, and publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer registrations, acknowledgement timeout, prefetch, and competing consumers.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle, backlog, durability, and message counts.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, and operational conditions.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms and publisher blocking mechanisms.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): publish throttling and processing rates inside the broker.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, `basicQos`, callbacks, recovery, and channel safety.
- [Spring AMQP Reference — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): simple/direct containers and concurrency.
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, acknowledgement modes, and runtime settings.

## 19. Summary

**Prefetch is a limit on the unacknowledged delivery window**, not a limit on queue length or business execution threads. In RabbitMQ, `basicQos(P)` with `global=false` normally sets **P unacked per consumer**; when ACK/NACK frees a slot, the broker can deliver the next message. `basicQos(0)` is unlimited, while `global=true` should not be used for new systems and is disabled by default starting in RabbitMQ 4.3.

To build stable RabbitMQ systems with Java or Spring AMQP, tune prefetch **together with** consumer count, DB/API pools, processing times, publisher rate limits, and retry policies. Monitor `ready`, `unacked`, ack rate, redelivery, DLQ, memory/disk alarms, and business latency; use **manual ACK after commit**, idempotency, and graceful shutdown. The goal is not "cramming as many messages in-flight as possible," but maintaining **useful throughput, bounded latency, and resilience when consumers or the broker fail**.
