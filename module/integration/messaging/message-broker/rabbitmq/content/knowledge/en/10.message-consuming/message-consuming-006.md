# Competing Consumers and Workload Distribution

**Chapter:** Message Consuming  
**Module:** RabbitMQ — asynchronous messaging systems with exchanges, queues, bindings, routing, and Java/Spring AMQP; connected to publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load control, security, and cluster operations.

An order-processing service has an `orders.work` queue, yet a single consumer instance handles only 50 orders/second. During peak hours, the queue receives 200 orders/second. One way to scale out is to run additional consumers **consuming from the same queue** to split the workload. This pattern is commonly called **competing consumers** or a **work queue**.

The idea sounds simple: three consumers each take a share of messages. However, learners must be able to answer key questions: Are messages **triplicated**? Does RabbitMQ always split them exactly one-third per consumer? Can a slow consumer hoard too many unacked messages? If a consumer dies mid-task, how is the job reprocessed? How do we preserve per-order sequencing and avoid charging cards or sending emails twice?

This lesson progresses from distribution diagrams, `basic.consume`, `prefetch`, and `manual acknowledgement` to Java Client/Spring AMQP, verifying throughput, redelivery, idempotency, and operating multiple consumers safely.

> **Core Principle:** **Multiple consumers on one queue means sharing work**, not delivering a copy to each consumer. **Multiple separate queues** are the standard foundation when independent subscriptions must each process the same event.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **competing consumers** on one queue from **publish-subscribe** using multiple queues.
2. Explain how the broker distributes deliveries to eligible consumers, and why exact even splits or completion order are not promised.
3. Distinguish `Ready`, `Unacked`, `ACK`, `NACK`, and `redelivered`.
4. Use `basicQos(prefetch)` and manual acknowledgement to balance throughput, latency, and in-flight work.
5. Organize **a separate channel per consumer** when running concurrently in Java.
6. Use `@RabbitListener`, `concurrency`, `max-concurrency`, `prefetch`, and Spring AMQP acknowledge modes.
7. Handle consumer crashes before ACK, bounded retries, DLQs, and idempotency in the business database.
8. Analyze the relationship between consumer concurrency, actual throughput, downstream DB/API capacity, and resource limits.
9. Design a lab that verifies **each message is processed once under normal conditions**, then intentionally induces redelivery to demonstrate why applications must deduplicate.
10. Know when to choose **single active consumer**, business-key partitioning, or separate queues instead of adding consumers.

## 2. Two Distribution Patterns Often Confused

### 2.1. Competing Consumers — Multiple Workers Pulling Work from **One Queue**

```mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange"}
    X --> Q[("orders.work<br/>Single queue")]
    Q --> C1["Worker A"]
    Q --> C2["Worker B"]
    Q --> C3["Worker C"]
    C1 --> DB[("Business database")]
    C2 --> DB
    C3 --> DB
```

The exchange routes **one copy** of each publish into `orders.work`. When multiple consumers subscribe to the same queue, RabbitMQ selects an eligible consumer to deliver each message. **One message is not broadcast to A, B, and C merely because three consumers exist.**

The consumers are **peers performing the same kind of job**. For example, all three handle inventory reservations, share one message contract, and apply idempotency to prevent duplicate side effects.

### 2.2. Publish-Subscribe — Each Service Has Its Own Queue

```mermaid
flowchart LR
    P["Publisher OrderCreated"] --> X{"orders.events"}
    X --> Q1[("inventory.events")]
    X --> Q2[("email.events")]
    X --> Q3[("audit.events")]
    Q1 --> A["Inventory consumer"]
    Q2 --> B["Email consumer"]
    Q3 --> C["Audit consumer"]
```

In this model, one publish can create **one queued copy in each distinct target queue**. Inventory, email, and audit each need to process the same event with **independent business semantics**. Three consumers on a single queue **cannot** satisfy "all three services must see every event".

| Characteristic | One queue, multiple consumers | Multiple queues, each with consumers |
|---|---|---|
| Goal | Share the same type of work | Multiple independent subscriptions |
| Queued copies per publish | Usually **1** in the shared queue | One copy per matching target queue |
| Which worker gets a message? | One eligible consumer; may redeliver on error | Each queue independently dispatches to its own consumers |
| Processing order | Completion order hard to preserve across workers | Each queue has independent order and progress, still affected by concurrency |
| Scaling | Add consumers/workers | Add subscriptions/queues or scale consumers within each queue |
| Example | 5 shipping workers | Inventory, email, and audit all receive `OrderCreated` |

**Diagnostic question:** "Do I want to add workers to process faster, or add a **new kind of processing** that also sees every event?" The two intents lead to different topologies.

## 3. How Does RabbitMQ Distribute Work?

For a queue with multiple consumers, RabbitMQ commonly **dispatches round-robin** among consumers **currently eligible to receive deliveries**. This is the familiar intuitive model from the [RabbitMQ Work Queues Tutorial](https://www.rabbitmq.com/tutorials/tutorial-two-java).

However, **do not treat this as a guarantee that every consumer receives exactly 1/N of the messages**. Actual dispatch is influenced by:

- Which consumers are **currently registered** and active when a message becomes deliverable.
- Each consumer's `prefetch` and **Unacked** count.
- Processing/ACK speed, network conditions, failures, and unsubscriptions.
- Consumer priorities or **single active consumer**, if configured.
- Message sizes, callback duration, queue type topology, and arrival timing.
- Whether messages are requeued/redelivered after errors.

### 3.1. Example: 12 Messages, 3 Workers

Suppose three workers A, B, and C are ready, each receives and ACKs very quickly, no priorities exist, and prefetch does not bottleneck.

An intuitive distribution might look like:

| Message | Consumer that may receive it |
|---|---|
| M1 | A |
| M2 | B |
| M3 | C |
| M4 | A |
| M5 | B |
| M6 | C |
| M7 | A |
| M8 | B |
| M9 | C |
| M10 | A |
| M11 | B |
| M12 | C |

This table is **illustrative**, not a mandatory order guaranteed when running a lab. If A takes long and hits its prefetch limit, B or C can receive many more messages.

### 3.2. Slow Consumers and Uneven Distribution

Suppose A takes 2 seconds per message, while B and C take 50 ms:

```mermaid
flowchart TB
    Q[("Queue orders.work")]
    Q --> A["A: slow<br/>2 s/message"]
    Q --> B["B: fast<br/>50 ms/message"]
    Q --> C["C: fast<br/>50 ms/message"]
    A --> U["May hold Unacked<br/>up to prefetch limit"]
    B --> ACK["ACKs quickly<br/>ready for more sooner"]
    C --> ACK
```

If `prefetch=1`, each worker holds at most one Unacked delivery per consumer scope: A holds one message for 2 seconds, while B/C keep ACKing quickly and remain eligible for more. A's total processed messages can be far lower than B/C's.

If `prefetch=20` and A receives 20 messages, they can **sit Unacked at A**, even after B/C have finished their work and have spare capacity. That is why you should never assume "larger prefetch is always better".

### 3.3. Do Not Assume Consumer Count Translates Linearly to Speed

Having 8 consumers **does not mean throughput increases eightfold**. When all 8 write to the same database table, call an API capped at 100 requests/second, or contend on one lock, the bottleneck may lie **downstream of the queue**.

Measure **messages/s**, **processing time**, **ACKs/s**, **queue wait time**, and **downstream capacity**.

## 4. Lifecycle of a Delivery with Manual Acknowledgement

A message moves through observable states:

```mermaid
flowchart LR
    P["Publisher"] --> Q[("Queue Ready")]
    Q --> D["Broker delivers to consumer"]
    D --> U["Unacked"]
    U -->|"Business commit + basicAck"| DONE["Delivery complete"]
    U -->|"basicNack requeue=true<br/>or connection lost"| Q
    U -->|"basicReject/Nack requeue=false"| DL["DLX / discarded<br/>per configuration"]
```

**Ready:** message waiting in the queue.

**Unacked:** broker delivered the message but has not received final confirmation from the consumer.

**ACK:** consumer tells the broker the delivery was processed. Normally sent after business changes commit successfully.

**NACK/reject:** consumer rejects a delivery. With `requeue=true`, the message can return to the queue for redelivery; with `requeue=false`, the broker can dead-letter it if the queue has a matching DLX.

**Consumer crash:** Unacked messages on a closed channel/connection are returned to the queue by the broker for redelivery when appropriate; therefore the system must tolerate **at-least-once** processing.

### 4.1. Broker Auto-Ack vs. Manual Ack

| Mode | When does RabbitMQ consider a delivery acknowledged? | Risk |
|---|---|---|
| Broker auto-ack (`autoAck=true` in `basicConsume`) | When the delivery is sent, per no-ack semantics | Consumer may crash before finishing processing, losing redelivery |
| Manual ack (`autoAck=false`) | When the broker receives `basicAck` or appropriate reject/nack | Code must ACK at the right time/channel; Unacked can accumulate |

**Recommendation for work with side effects:** use manual ack or listener-container ACK performed **after the listener succeeds**, rather than enabling broker auto-ack just to save lines of code.

### 4.2. Spring `acknowledge-mode: auto` Is Not Broker Auto-Ack

Spring AMQP has an `AUTO` acknowledge mode. In this mode, **the listener container manages ACK after the handler finishes successfully** and applies reject/requeue policies on failure. This **is not the same** as `basicConsume(autoAck=true)`.

In the raw RabbitMQ Java client, you call `basicAck` yourself on the receiving channel. In Spring, pick one path: container `AUTO`, or `MANUAL` with full handling. Never let both application code and framework ACK the same delivery.

## 5. Prefetch: Delivered Messages Not Yet ACKed

In RabbitMQ AMQP 0.9.1, a consumer uses `basic.qos` to request a cap on unacknowledged deliveries:

```java
Channel channel = connection.createChannel();
channel.basicQos(5);
channel.basicConsume("orders.work", false, callback, cancelCallback);
```

Per [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), RabbitMQ applies prefetch **per consumer** when calling `basicQos(n)`, rather than splitting one channel-wide cap across all consumers as some AMQP 0-9-1 documents strictly describe. Calling `basicQos(5)` before registering each consumer normally gives each consumer a cap of five Unacked deliveries.

**This is not a thread count or concurrent CPU task count.** Prefetch is a limit on **in-flight deliveries between broker and consumer**, whereas actual concurrency depends on consumer count, thread pools, and business code.

### 5.1. Unacked Limit Example

Suppose:

- One queue `orders.work`.
- Three consumers.
- Prefetch `5` per consumer.
- ACK after business writes.

When all three hit their quota, up to about **15 Unacked deliveries** exist under normal configuration (excluding other combined limits or changes mid-measurement).

```text
Consumer A: 5 Unacked
Consumer B: 5 Unacked
Consumer C: 5 Unacked
-----------------------
Total:     15 Unacked

Additional arriving messages remain Ready until slots open up.
```

If worker A crashes while holding five messages, they can be requeued and delivered to B/C or a recovered consumer. Each message might have already executed **partial side effects** prior to the crash.

### 5.2. `prefetch=1`: Fairer by Completion Rate, Not Absolute

`prefetch=1` is easy to reason about:

- A consumer that has not ACKed will not receive a second delivery.
- Slow workers cannot hoard waiting messages.
- Fast workers get opportunities to take more work sooner.

Conversely, too low a prefetch can hurt throughput if network RTT or broker dispatch latency is significant. Choose based on benchmarks with realistic latency.

### 5.3. Large Prefetch: More Pipelining, With Trade-Offs

`prefetch=100` keeps many messages buffered client-side, reducing delivery fetch waits for fast workers. The trade-offs:

- One slow worker can hold many **Unacked** messages that cannot immediately move to fast workers.
- On worker crash, many messages must be redelivered and potentially reprocessed.
- Client memory usage and tail latency can rise.
- If downstream allows only a few DB connections, large Unacked counts yield no extra throughput.

The choice must balance **throughput, fairness, latency, and crash recovery volume**.

### 5.4. Quorum Queue Prefetch Limits

Quorum queues enforce a maximum prefetch cap in RabbitMQ to protect internal data structures from overload. In RabbitMQ 4.x, quorum queue documentation notes a cap up to **2,000** unacknowledged deliveries per prefetch, while encouraging much lower values in practice.

Never set an absurdly high prefetch expecting to bypass broker limits. Check your exact version and queue type before designing.

### 5.5. Global Prefetch and Multiple Consumers on One Channel

RabbitMQ has specific `basic.qos` scoping rules:

- `basicQos(n)` (`global=false`) typically sets the limit for **each consumer** registered afterward in RabbitMQ.
- You can set a channel-wide coordinated limit using `global=true`, though the broker must coordinate across consumers and throughput may suffer.
- For clean worker design, the simplest approach is **one channel per consumer** with prefetch set on that channel.

Never use one global channel and let arbitrary threads ACK concurrently: delivery tags are channel-scoped, and Java Client channels are not designed for uncoordinated concurrent use by multiple threads.

## 6. Manual ACK, NACK, and Delivery Tags

Java AMQP 0.9.1 provides:

```java
channel.basicAck(deliveryTag, false);
channel.basicNack(deliveryTag, false, true);
channel.basicNack(deliveryTag, false, false);
channel.basicReject(deliveryTag, false);
```

Meaning:

| Call | Meaning |
|---|---|
| `basicAck(tag, false)` | ACK the exact delivery with that tag on the **receiving channel** |
| `basicAck(tag, true)` | ACK all unacked deliveries with tag ≤ tag on the same channel |
| `basicNack(tag, false, true)` | NACK one delivery, request requeue |
| `basicNack(tag, false, false)` | NACK one delivery, do not requeue; DLX if configured |
| `basicReject(tag, false)` | Reject one delivery, do not requeue; DLX if configured |

### 6.1. Delivery Tags Are Scoped to One Channel

A consumer on channel A might receive delivery tag `42`, and another consumer on channel B might also receive tag `42`. Those two tags **do not represent the same message**. Sending `basicAck(42, false)` on **B** to acknowledge A's delivery can trigger `PRECONDITION_FAILED - unknown delivery tag` and close channel B.

### 6.2. Why Avoid `multiple=true` During Parallel Processing?

If one channel receives multiple deliveries and dispatches tasks to worker threads, a thread finishing later might ACK with `multiple=true` and accidentally acknowledge deliveries that **have not finished yet**.

Safe, clear pattern:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
processIdempotently(delivery.getBody());
channel.basicAck(tag, false);
```

**Note:** this shows only the success path; production needs error handling, transient/fatal classification, transaction commits, and handling failures of the ACK call itself. For parallelism, prefer **separate consumers/channels** managed by a container or worker pool.

### 6.3. ACK After Commit Still Leaves a Redelivery Window

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B

    Q->>A: Deliver event E-101
    A->>DB: Write business effect
    DB-->>A: COMMIT succeeded
    A--xQ: basicAck lost due to connection failure
    Note over Q: Broker has not received ACK
    Q->>B: Redeliver E-101
    B->>DB: Check if eventId already processed?
    DB-->>B: Already processed → skip duplicate write
    B->>Q: basicAck on B's channel
```

Manual ack protects against losing jobs when a worker dies before finishing, yet **does not by itself guarantee exactly-once business execution**. Consumers require idempotency.

## 7. Java Hands-On: Three Competing Consumers on One Queue

The following program:

- Uses **one TCP connection** and **three separate consumer channels**.
- Declares a durable queue with a random suffix per run.
- Sets `prefetch=2` and `autoAck=false` on each consumer.
- Simulates A being slower than B/C to observe that distribution need not be equal.
- Sends 24 messages on a separate publisher channel with publisher confirms enabled.
- Logs **which consumer processed** each message, ACKs, then decrements the latch.
- Verifies total successes equal **24**, without **asserting each worker handled exactly eight messages**.

### 7.1. Lab Environment Preparation

Requires RabbitMQ AMQP 0.9.1 at `localhost:5672`, Java 17+, and a compatible Java client. If you do not already have a broker running:

```bash
docker run -d --name rabbitmq-competing-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

If ports are in use, change the host ports and client configuration; never interfere with containers/brokers serving other labs. `labuser/labpass` is appropriate only for isolated lab environments.

Maven dependency for the AMQP 0.9.1 Java Client (an illustrative 5.x version):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 7.2. Complete Java Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicIntegerArray;

public final class CompetingConsumersLab {
    private static final int WORKERS = 3;
    private static final int MESSAGE_COUNT = 24;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.competing."
                + UUID.randomUUID().toString().substring(0, 8);

        CountDownLatch processed = new CountDownLatch(MESSAGE_COUNT);
        AtomicIntegerArray counts = new AtomicIntegerArray(WORKERS);

        try (Connection connection =
                     factory.newConnection("lab-competing-consumers")) {

            List<Channel> consumerChannels = new ArrayList<>();

            try (Channel publisherChannel = connection.createChannel()) {
                publisherChannel.queueDeclare(
                        queue, true, false, false, null);

                for (int i = 0; i < WORKERS; i++) {
                    int workerIndex = i;
                    Channel consumerChannel = connection.createChannel();
                    consumerChannels.add(consumerChannel);

                    // RabbitMQ applies prefetch=2 per consumer
                    // under standard basicQos usage.
                    consumerChannel.basicQos(2);

                    DeliverCallback callback = (consumerTag, delivery) -> {
                        long tag =
                                delivery.getEnvelope().getDeliveryTag();
                        String eventId =
                                delivery.getProperties().getMessageId();

                        try {
                            // Task simulation only: worker 1 is slower.
                            long delayMs = workerIndex == 0 ? 120 : 40;
                            Thread.sleep(delayMs);

                            // Production: ACK only when business logic
                            // and required transactions have committed.
                            System.out.printf(
                                    "worker=%d event=%s redelivered=%s%n",
                                    workerIndex + 1,
                                    eventId,
                                    delivery.getEnvelope().isRedeliver());

                            consumerChannel.basicAck(tag, false);
                            counts.incrementAndGet(workerIndex);
                            processed.countDown();

                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            // Lab: return message for another worker to pick up.
                            consumerChannel.basicNack(tag, false, true);
                        }
                    };

                    // autoAck=false: manual acknowledgement.
                    consumerChannel.basicConsume(
                            queue, false, callback, consumerTag -> { });
                }

                publisherChannel.confirmSelect();

                for (int number = 1;
                     number <= MESSAGE_COUNT;
                     number++) {

                    String eventId = UUID.randomUUID().toString();
                    String payload = "task-" + number;

                    AMQP.BasicProperties properties =
                            new AMQP.BasicProperties.Builder()
                                    .contentType("text/plain")
                                    .contentEncoding("UTF-8")
                                    .deliveryMode(2)
                                    .messageId(eventId)
                                    .build();

                    publisherChannel.basicPublish(
                            "", queue, properties,
                            payload.getBytes(StandardCharsets.UTF_8));
                }

                publisherChannel.waitForConfirmsOrDie(10000);

                if (!processed.await(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Consumers have not ACKed all 24 messages");
                }

                int total = 0;
                for (int i = 0; i < WORKERS; i++) {
                    int count = counts.get(i);
                    total += count;
                    System.out.printf(
                            "Worker %d processed %d messages%n",
                            i + 1, count);
                }

                if (total != MESSAGE_COUNT) {
                    throw new IllegalStateException(
                            "Total successful ACKs != 24");
                }

                System.out.println("PASS: total processed = " + total);
                System.out.println(
                        "Lab queue, delete this exact name when done: " + queue);

            } finally {
                // Close consumer channels before closing connection.
                for (Channel channel : consumerChannels) {
                    try {
                        if (channel.isOpen()) {
                            channel.close();
                        }
                    } catch (Exception closeError) {
                        System.err.println(
                                "Cannot close a consumer channel: "
                                        + closeError.getMessage());
                    }
                }
            }
        }
    }
}
```

**API note:** the example uses `new AMQP.BasicProperties.Builder()` to explicitly specify content type, content encoding, delivery mode, and `messageId`. If your project uses a different client version, check its matching Java API. Do not treat persistent messages and durable queues as replacements for publisher confirms or consumer acknowledgements.

**Why is this competing consumers?**

1. There is only **one queue name** `lab.competing.<suffix>`.
2. Three `basicConsume(queue, false, ...)` registrations run on three channels; the consumers do **not** have separate queues.
3. The publisher performs **24 publishes** to the default exchange with the queue name as routing key—not three copies for three workers.
4. Each consumer ACKs on **the exact channel that received the delivery**, with `multiple=false`.
5. The latch only counts client-side ACK calls in the lab. It does not prove durability across network outages or business commits.
6. Worker A is simulated slower; the counts per worker **can be uneven**.
7. Durable queues and persistent messages serve the demo; RabbitMQ can confirm publishes before consumers process them. This does not replace production replay/idempotency.

**Lab limitations:** `Thread.sleep` only simulates speed differences—**it is not real processing**. There is no database, retry/DLQ, or transaction. If a callback throws an I/O error, the latch can time out; that is a signal to investigate, never something to ignore in a loop that ACKs anyway.

### 7.3. Sample Output

```text
worker=2 event=<uuid-A> redelivered=false
worker=3 event=<uuid-B> redelivered=false
worker=1 event=<uuid-C> redelivered=false
...
Worker 1 processed 5 messages
Worker 2 processed 10 messages
Worker 3 processed 9 messages
PASS: total processed = 24
Lab queue, delete this exact name when done: lab.competing.xxxxxxxx
```

The numbers `5/10/9` are illustrative. Actual results will vary and may even look nearly equal. What must be verified is **total 24** under stable lab conditions and that message IDs are not processed twice when no faults are injected.

### 7.4. What to Observe in the Management UI

In the RabbitMQ Management UI, open `lab.competing.<suffix>` while the program is running:

- **Consumers:** expect three registered consumers.
- **Ready:** queued waiting messages; rises during publish and drops as workers pick them up.
- **Unacked:** total delivered unacked messages, bounded by prefetch.
- **Deliver / Ack rates:** rates of distribution and completion.
- **Consumer tags / channels:** confirms the three consumers do not share one channel.

Because the lab finishes quickly, the UI might not capture every state. To observe clearly, raise `MESSAGE_COUNT` carefully on a **dedicated lab**, increase the delay slightly, and watch time-series metrics; never run this test on a live system's queue.

Read-only CLI:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
rabbitmqctl list_channels connection number consumer_count \
  messages_unacknowledged
```

In Docker, use `docker exec rabbitmq-competing-lab rabbitmqctl ...` (adjust container name). In PowerShell, put the entire command on one line rather than copying Bash line continuations.

## 8. Spring AMQP: Scaling Concurrency Properly

In Spring Boot, multiple consumers are typically managed by a **listener container**, avoiding manual thread/channel setup in each service.

### 8.1. Simple Queue and Listener

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersWorkQueueConfig {
    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable("orders.work").build();
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersWorker {
    private final OrderService service;

    OrdersWorker(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void handle(String orderCommand) {
        // Complete business work inside transaction/idempotency.
        service.processOnce(orderCommand);

        // Container in AUTO mode ACKs after method completes
        // successfully; no manual basicAck needed.
    }
}
```

`OrderService` is your own business component; this code illustrates the listener part. When a JSON contract is needed, configure an appropriate converter and validate versions, required fields, and error handlers.

### 8.2. Configuring `SimpleRabbitListenerContainerFactory`

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password sourced from SPRING_RABBITMQ_PASSWORD
    listener:
      simple:
        concurrency: 2
        max-concurrency: 5
        prefetch: 10
        acknowledge-mode: auto
```

Properties for the default `SimpleRabbitListenerContainerFactory` in matching configurations:

- `concurrency=2`: container starts with **two consumers** for the listener.
- `max-concurrency=5`: container **can scale up** to five consumers per its concurrency-scaling algorithm; **it does not always run five by default**.
- `prefetch=10`: caps unacked deliveries per applicable scope.
- `acknowledge-mode=auto`: Spring container ACKs when the listener succeeds; on exception, it applies the configured error handler and requeue/reject policy.

**Do not blindly set `default-requeue-rejected=false` for all business flows** without a DLX and retry plan: messages hitting transient database errors could be dropped or dead-lettered immediately when the business wanted backoff retries. Classify fatal data errors, business failures, and infrastructure failures.

### 8.3. Actual Concurrency Depends on Container Type

Spring AMQP offers multiple listener container types:

| Container | Concurrency characteristics |
|---|---|
| **SimpleMessageListenerContainer (SMLC)** | Has `concurrentConsumers` and `maxConcurrentConsumers`; can scale up/down based on activity per config |
| **DirectMessageListenerContainer (DMLC)** | Has `consumersPerQueue` and a different thread/client dispatch model; `simple.*` properties do not apply to DMLC |
| **@RabbitListener** | Uses the configured listener container factory; concurrency syntax depends on container type |

When a project selects `spring.rabbitmq.listener.type=direct` or a custom factory, check the **exact property namespace**. Never assume `simple.max-concurrency` controls a direct listener.

### 8.4. Scaling Across Multiple Instances

If an application runs three pods, each with `concurrency=2`, RabbitMQ sees about **six consumers** on the queue. That is the total across **all instances**, not within a single JVM.

```text
orders.work
  Pod A: consumer A1, A2
  Pod B: consumer B1, B2
  Pod C: consumer C1, C2

Total consumers on queue: 6
```

If HPA scales pods from 3 to 10, consumer count jumps from 6 to 20. Never rely solely on HPA to boost throughput while ignoring connection/channel limits, CPU, and database connection pools.

### 8.5. Two Different Listeners on the Same Queue

If two `@RabbitListener(queues="orders.work")` methods subscribe simultaneously, they **compete for messages**. RabbitMQ does not deliver every message to **both methods**.

If each method performs a different business function, each generally needs its **own queue** with matching routing/bindings. Declaring two listeners on the same queue is only valid when they **are interchangeable workers processing any message** under one shared contract.

## 9. Consumer Priorities, Exclusive Consumers, and Single Active Consumer

Adding more consumers is not always right when work requires a primary processor.

### 9.1. Consumer Priority

RabbitMQ supports **consumer priority** via the `x-priority` argument when registering a consumer. With multiple consumers on one queue, the broker prefers higher-priority consumers while they have capacity; when they are blocked by prefetch or unavailable, lower-priority consumers can receive deliveries.

Example argument:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> arguments = new HashMap<>();
arguments.put("x-priority", 10);

channel.basicConsume(
        "orders.work",
        false,
        "preferred-worker",
        false,
        false,
        arguments,
        deliverCallback,
        cancelCallback);
```

Note the Java Client `basicConsume` overload with additional parameters; this snippet assumes `channel`, `deliverCallback`, and `cancelCallback` already exist and illustrates **only the `x-priority` argument**. In the main lab, leave priority disabled to observe standard competing consumers.

**Do not treat priority as weighted load balancing**: it **prefers eligible higher-priority consumers**, rather than guaranteeing a 70/30 split.

### 9.2. Exclusive Consumer

AMQP 0-9-1 allows registering an **exclusive consumer** on a queue for supported scenarios/queue types. While an exclusive consumer is active, other consumers cannot concurrently consume in normal mode.

Quorum queues **do not support classic exclusive consumers**; if you need a single active consumer with failover, evaluate **single active consumer**.

### 9.3. Single Active Consumer (SAC)

RabbitMQ offers `x-single-active-consumer` for queues: multiple consumers can register, yet **only one consumer is active** at a time while the rest wait as standbys. If the active consumer drops, a standby is promoted to continue.

```mermaid
flowchart LR
    Q[("orders.sequential")]
    Q --> A["Active consumer<br/>receiving messages"]
    Q -.-> B["Standby consumer B"]
    Q -.-> C["Standby consumer C"]
    A -.->|"Disconnected"| B
```

Example declaring a new queue in Java:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-single-active-consumer", true);

channel.queueDeclare(
        "orders.sequential", true, false, false, args);
```

In Spring:

```java
@Bean
Queue sequentialOrdersQueue() {
    return QueueBuilder.durable("orders.sequential")
            .singleActiveConsumer()
            .build();
}
```

**Configuration note:** SAC is an argument normally set **at queue declaration time**; you cannot assume it can be toggled arbitrarily via policy on an existing queue. Re-declaring a queue with conflicting settings raises `PRECONDITION_FAILED`; perform controlled topology migrations rather than deleting production queues.

**SAC vs. competing consumers:**

- Competing consumers: multiple active consumers share load.
- SAC: one active consumer, others on standby.
- SAC **does not guarantee business exactly-once**, because failover can redeliver unacked messages.
- SAC eliminates parallelism across consumers, yet if a handler dispatches to a thread pool or sets a large prefetch, **side-effect ordering** still needs design care.

### 9.4. Which Option Fits Which Requirement?

| Requirement | Commonly appropriate choice |
|---|---|
| Higher throughput, independent messages, completion order unimportant | Competing consumers, measured prefetch and concurrency |
| Distinct services must each receive every event | Separate queue per subscription, with competing consumers inside each queue |
| Single active consumer with standby failover | SAC on a supported queue |
| Ordering per `orderId` while keeping parallelism across different orders | Partitioning/sharding by business key or sequential handling per aggregate |
| Strictly one consumer, no standby wanted | Exclusive consumer where queue type supports it, weighing availability |
| Weak consumers and very heavy messages | Lower prefetch, cap concurrent side effects, split queues if appropriate |

## 10. Delivery Order vs. Completion Order

A queue normally exhibits FIFO behavior at enqueue/delivery under certain conditions. Yet **multiple consumers do not guarantee business completion in original order**.

Example:

```text
Queue: M1, M2

Consumer A receives M1, takes 2 seconds to process
Consumer B receives M2, takes only 50 ms

Broker delivery order: M1 → M2
DB commit order:       M2 → M1
```

If M1 is "create order" and M2 is "cancel order", out-of-order execution can produce incorrect state unless business logic enforces version/state checks.

### 10.1. Sources That Alter Observed Ordering

- Multiple consumers finishing in different durations.
- One consumer with large prefetch running tasks asynchronously.
- NACK/requeue and redelivery.
- Multiple publisher channels sending concurrently.
- Consumer priorities, SAC failover, and message priorities (if used).
- Retry queues, DLX, and delayed replay.

**Never promise that `prefetch=1` + multiple consumers = global processing order.** It only caps unacked deliveries per consumer.

### 10.2. Need Ordering per Business Key?

If ordering matters **within a single order**, you can:

1. Attach an `orderId`/aggregate key to messages.
2. Use hashing/consistent routing to route the same key to the same shard queue/worker.
3. Have each shard process sequentially in order, with version/sequence validation.
4. Allow shards for different keys to process in parallel.
5. Be careful when changing shard counts, as key mappings can shift while older messages remain queued.

A queue with SAC suits **global serialization**, though throughput is capped by one active consumer and all work shares one bottleneck.

## 11. Redelivery, Retry, and Dead-Lettering with Multiple Consumers

A worker processing a message can fail due to:

- Transient infrastructure errors (database timeout, API 503).
- Unfixable data errors (bad schema, missing fields).
- Expected business failures (out of stock, order already cancelled).
- Code bugs or database race conditions.
- Pod crash, closed channel, connection timeout.

Do not apply the same policy to every failure.

| Failure | Handling approach | Why |
|---|---|---|
| DB/API temporarily unavailable | Retry **with backoff and cap**, e.g., via retry queue/scheduler | May recover; avoids hot loops |
| Invalid JSON/schema | Reject without requeue, DLQ/quarantine | Replaying the same payload will still fail |
| Insufficient stock (normal business outcome) | Record business state/outcome, then ACK | Not an infrastructure error |
| Consumer dies before ACK | Broker can requeue/redeliver | Requires idempotency to avoid duplicates after ambiguous commits |
| Repeating code bug | Alert, circuit breaker, controlled DLQ/triage | Infinite requeue clogs the queue |
| Duplicate already-processed eventId | Skip side effects, ACK | Achieves idempotent effect |
| Quorum queue exceeds delivery limit | May dead-letter or discard per config | Prevents poison messages spinning forever |

### 11.1. Why Can Immediate Requeue Cause Congestion?

Suppose `M1` always fails parsing. Consumer A gets M1 → `basicNack(requeue=true)` → RabbitMQ puts M1 back → consumer B gets M1 → NACKs → consumer C gets M1.

```mermaid
flowchart LR
    Q[("orders.work")] --> A["Worker A"]
    A -->|"NACK requeue=true"| Q
    Q --> B["Worker B"]
    B -->|"NACK requeue=true"| Q
    Q --> C["Worker C"]
    C -->|"NACK requeue=true"| Q
```

This loop spikes CPU, network, logs, valid-message latency, and delivery counts. **More consumers cannot fix a broken payload.**

Better design: classify errors; send permanent errors to DLQ; for transient errors, use backoff, bounded attempts, and alerts when thresholds trip.

### 11.2. DLX Is Not a Synonym for Backup

When a consumer calls `basicNack(tag, false, false)` or `basicReject(tag, false)`, the message **can be dead-lettered** if the queue has a DLX and valid routing key/binding. Without a valid target, the message can be discarded.

Quorum queues add at-least-once dead-lettering when properly configured and conditions are met; do not assume identical behavior across all queue types and strategies.

### 11.3. Quorum Queues and Poison Messages

Quorum queues track failed delivery attempts via delivery-count metadata and a `delivery-limit` setting. Once exceeded, the message can be dead-lettered or dropped per queue config. This stops a failing message from spinning infinitely, yet **does not replace error classification and deliberate retry/backoff design**.

### 11.4. A Full Queue Will Not Automatically Scale Just by Adding Consumers

If consumers are bottlenecked on the database, adding workers can increase waiting DB connections or Unacked counts without noticeably raising ACKs/s. Always inspect `ready`, `unacked`, and actual processing rates before scaling out.

## 12. Idempotency: Why Multiple Consumers Can Still Cause Duplicate Processing

One logical event can arrive multiple times because of:

- Publisher retries when confirms do not arrive.
- Consumer losing ACK after DB commit.
- Consumer NACK/requeue.
- Retry interceptors / listener container retries.
- DLQ replay or event log replay.
- Two producers mistakenly emitting the same event.

**Having multiple consumers on one queue does not broadcast copies to every worker**, yet that **does not guarantee side effects execute only once**.

### 12.1. Idempotency Key

For subscription `inventory-reserver`, choose the key:

```text
(consumer_name, eventId)
("inventory-reserver", "E-101")
```

If inventory and email have separate queues, **each subscription** needs permission to process E-101 once for its own business function. Never use a single global flag "event E-101 was processed by every service" that blocks other subscriptions.

### 12.2. Unique Constraint + Business Transaction

Database example:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Flow:

1. Receive message, validate schema, extract `eventId`.
2. Begin DB transaction.
3. Insert marker `(consumer_name, eventId)` protected by the unique constraint.
4. If it already exists: event was already processed per policy → skip duplicate effects, ACK delivery.
5. If insert succeeds: apply business updates **inside the same transaction**.
6. Commit successfully, then ACK the broker.
7. If crash occurs after commit but before ACK, the next redelivery hits the unique key and avoids repeating business updates.

If side effects involve external API calls or sending email, a local DB transaction cannot roll back an email already sent; use destination idempotency keys, outbox, state machines, or dedicated workflows.

### 12.3. ACK Does Not Equal a Business Transaction

Publisher confirm, consumer ACK, and DB commit are independent checkpoints:

| Checkpoint | What does it prove? | What does it NOT prove? |
|---|---|---|
| Publisher confirm ACK | Broker processed the publish per queue semantics | Consumer completed business work |
| Consumer `basicAck` | Broker received/is processing delivery confirmation | Code had no bugs or duplicate side effects |
| DB commit | Changes inside DB transaction succeeded | Broker received the ACK |
| Business result event | Matches system's separate outcome contract | Does not automatically give cross-system exactly-once |

Consumer idempotency bridges the gap between commit and ACK.

## 13. Sizing Concurrency, Prefetch, and Throughput

### 13.1. Capacity Estimation

If each worker sustains about `20 messages/second`, five workers can ideally provide up to about `100 messages/second` when **there is no shared bottleneck**.

```text
Theoretical capacity = workers × throughput per worker
                     = 5 × 20 = 100 msg/s
```

When publish rate is 150 msg/s, backlog grows by roughly 50 msg/s assuming steady conditions with no drops/retries. Scaling to 10 workers gives 200 msg/s theoretically, which **is not guaranteed** if the database handles only 120 transactions/s.

### 13.2. Little's Law for Understanding In-Flight Work

A useful approximation:

\[
L \approx \lambda W
\]

where `L` is average items in the observed stage, `λ` is steady throughput, and `W` is average time spent in that stage.

For example, consuming 100 messages/s with an average processing time of 0.1 s implies roughly 10 tasks actively executing concurrently. With total prefetch of 100, the rest may simply sit buffered client-side without making CPU or DB any faster.

**Do not confuse:** `messages_unacknowledged` can include messages waiting in consumer buffers, not all actively burning CPU.

### 13.3. Backlog Planning Formula

```text
Arrival rate = 300 msg/s
Effective ACK rate = 220 msg/s

Net backlog growth ≈ 80 msg/s
After 5 minutes ≈ 24,000 additional messages,
assuming steady rates with no TTL/drops/retries.
```

This formula is for capacity planning, not a substitute for metrics, since arrival rates, processing latency, and worker counts fluctuate. Aim for a **safety margin** to absorb bursts and downstream hiccups.

### 13.4. When to Add Consumers vs. Lower Prefetch

| Symptom | How to reason |
|---|---|
| Ready rising, Unacked low, consumer CPU idle | Add consumers or check why consumers aren't eligible |
| Ready rising, Unacked hitting total prefetch, consumer CPU busy and downstream healthy | Increase concurrency/workers based on measurements |
| Ready rising, DB connection pool full, DB latency rising | Adding consumers may worsen load; optimize/throttle downstream |
| Ready small yet Unacked very high | Prefetch too high or handlers stuck; check timeouts, worker threads, external APIs |
| Low Ready, low throughput, consumers mostly waiting on network | Moderately raise prefetch and concurrency |
| Processing order inverted | Lower concurrency or partition by key; raising prefetch alone won't help |
| High redeliveries, restarts, poison messages | Check ACKs, crashes, retries, DLX/delivery-limit, and idempotency |
| Broker node hits disk/memory alarms | Apply ingress/backpressure controls; never open unbounded workers |

### 13.5. Cost of Creating Many Consumers

Every consumer/channel consumes broker and client resources. Many instances add TCP connections, heartbeats, CPU, GC, database pools, and network traffic. With quorum queues, delivery also depends on leader/replica throughput and durable writes. **Scale-out must target measured bottlenecks**, not the assumption "more consumers always means faster".

## 14. Consumer Resilience and Cluster Operations

### 14.1. Consumer Cancel and Missing Queues

If a queue is deleted or the broker cancels a consumer, the Java client can receive a **consumer cancel notification**. Applications must log the cause, stop operating on invalid channels, and re-subscribe only once topology recovers—rather than sitting silently idle.

Spring listener containers typically recover consumers automatically, yet if a queue is **permanently missing**, the app may fail or retry startup continuously. Manage topology through controlled deployment workflows.

### 14.2. Reconnect and Redelivery

Losing a TCP connection closes its channels and consumers. Unacked messages can be returned to the queue by the broker and delivered to another worker. The RabbitMQ Java client provides automatic recovery where appropriate, yet **does not make business transactions exactly-once**.

Applications should include:

- Health/readiness checks reflecting connection and listener status.
- Bounded retry counts with exponential backoff/jitter.
- Alerts when consumer count drops to 0 or Ready spikes abruptly.
- Idempotency for redelivered messages.
- Graceful shutdown for in-progress workers.

### 14.3. Graceful Shutdown

Recommended flow:

```mermaid
flowchart TD
    A["Receive shutdown signal"] --> B["Stop accepting new messages<br/>/ cancel consumer via API"]
    B --> C["Wait for in-flight tasks to finish<br/>within shutdown deadline"]
    C --> D{"Committed successfully?"}
    D -->|"Yes"| E["ACK on receiving channel"]
    D -->|"No"| F["NACK/requeue or let broker redeliver<br/>per policy"]
    E --> G["Close channel/connection"]
    F --> G
```

In Spring, let the container manage lifecycle and graceful shutdown per your version. Never close connections while workers are still writing to the DB and ACKing, unless you accept redelivery and have idempotency in place.

### 14.4. ACK Time and Consumer Timeout

RabbitMQ enforces a **consumer acknowledgement timeout** to protect resources when consumers hold deliveries Unacked for too long. For tasks running tens of minutes, redesign the workflow: split tasks, track long-running job state in a DB, or adjust timeouts deliberately as required. Never raise timeouts infinitely just to hide hung workers.

### 14.5. Security with Multiple Consumers

- Grant each application only `read` permission on queues it consumes, plus other strictly required rights.
- Do not grant broad `configure`/`write` permissions to every consumer unnecessarily.
- Use TLS and dedicated credentials over untrusted networks.
- Never log full payloads containing sensitive data.
- Never let a perpetually failing consumer explode log/metric cardinality using `eventId`.
- Isolate vhosts or queues when tenant/security boundaries require it; never share one system-wide queue if parties must not see each other's jobs.

## 15. Comprehensive Hands-On Lab

### Experiment A — Three Consumers with `prefetch=2`

1. Start the lab broker and open the Management UI.
2. Run the Java program from Section 7.
3. Record how many messages each worker processes; verify **total is 24**.
4. Observe Ready, Unacked, and consumer count while running.
5. Repeat several times with fresh queues, without assuming identical splits every run.

**Question:** if slow worker A sometimes receives many messages, is RabbitMQ's round-robin broken? No: actual dispatch depends on timing, prefetch, and consumer availability.

### Experiment B — Compare `prefetch=1` and `prefetch=10`

In the lab:

1. Keep three consumers and 60 messages, with fixed simulated processing delays.
2. Run with `prefetch=1`.
3. Run again with a fresh queue and `prefetch=10`.
4. Measure throughput, total batch duration, messages per worker, and peak Unacked.
5. Record RabbitMQ/Java client versions, hardware, and processing times.

**Do not conclude from a single run.** When callbacks only sleep, higher prefetch may not improve much while keeping more messages Unacked on the slow worker.

### Experiment C — Shutting Down One Consumer Before ACK

To observe redelivery:

1. Create a **dedicated** queue with one message carrying a clear `eventId`.
2. Have Consumer A receive it in manual ACK mode and intentionally **not ACK**.
3. In your isolated lab, close A's connection/channel.
4. Have Consumer B subscribe to the same queue and receive the message.
5. Print `redelivered` and `eventId`; compare with the first delivery.
6. Process idempotently and ACK on B's channel.

**Result:** one publish can lead to two deliveries across two workers. This is **not** the exchange placing two copies into the queue.

### Experiment D — Test Immediate Requeue vs. Bounded Retry

1. Publish a schema-invalid JSON message into a lab queue with a DLX.
2. Have a consumer NACK with `requeue=true` and observe the message getting redelivered repeatedly.
3. Stop the experiment promptly; do not run an infinite loop for long.
4. Switch the handler to `requeue=false` for permanent errors and verify the DLQ.
5. For simulated DB errors, design delayed/backoff retry with a max attempt limit.

**Never trigger a poison-message loop on a production queue.**

### Experiment E — Compare Competing Consumers and Pub/Sub

1. Create **one** queue and subscribe three consumers. Publish five messages; count total successful deliveries.
2. Create **three separate queues** bound to a fanout exchange. Publish five messages; count per queue.
3. Explain why Experiment 1 yields about five initial deliveries across the group, whereas Experiment 2 yields about **15 queued copies** across three queues before consumers read them.
4. Add per-subscription idempotency if replaying or testing publisher retries.

### Experiment F — When Ordering Must Be Preserved

1. Publish M1="CREATE" then M2="CANCEL" for the same `orderId`.
2. Let two workers process them with different simulated delays.
3. Observe how M2 can commit before M1.
4. Switch to SAC or a single sequential stream and retest.
5. Discuss what additional guarantees are needed under retries, redelivery, and DB version/state checks.

### Suggested Report Table

| Configuration | Workers | Prefetch | Total ACK | Peak Unacked | Measured Throughput | Notes |
|---|---:|---:|---:|---:|---:|---|
| A | 3 | 2 | ... | ... | ... | ... |
| B1 | 3 | 1 | ... | ... | ... | ... |
| B2 | 3 | 10 | ... | ... | ... | ... |
| E1: 1 queue | 3 | ... | ... | ... | ... | Competing |
| E2: 3 queues | ... | ... | ... | ... | ... | Pub/sub |

Numbers must come from real runs; never fill in predicted values as if measured.

## 16. Self-Check Questions

1. One queue has three consumers. Does a single publish create three queued copies?
2. Why use multiple queues when both inventory and email need to process the same event?
3. Does RabbitMQ guarantee 30 messages split 10/10/10 across three consumers?
4. When one consumer is blocked by prefetch, can another consumer with remaining quota receive the next message?
5. With four consumers and `prefetch=5`, roughly how high can total Unacked go when all hit quota?
6. How does broker `autoAck=true` differ from Spring container `acknowledge-mode=auto`?
7. Why cannot delivery tag 42 from channel A be ACKed on channel B?
8. Why does ACKing before DB commit risk losing work?
9. Why is ACKing after DB commit still insufficient for exactly-once?
10. A worker receives a message and crashes; what can RabbitMQ do with the unacked delivery?
11. With malformed JSON, what problems does continuous `basicNack(requeue=true)` cause?
12. Will adding more consumers always raise throughput if the DB pool is already full?
13. Why does `prefetch=1` not guarantee completion order across multiple consumers?
14. How does single active consumer differ from exclusive consumer and competing consumers?
15. Two Spring `@RabbitListener` methods share one queue: does each method receive every message?
16. When queue Ready is low yet Unacked is very high, what should you inspect?
17. Can a high-priority consumer with spare quota skew workload distribution?
18. In a quorum queue with a delivery limit, how can repeatedly failing messages be handled?
19. Why use a stable `eventId` and scope idempotency per subscription?
20. When scaling pods from 3 to 6 with two consumers per pod, what resources besides consumer count must you check?

## 17. Design and Operations Checklist

- [ ] Determined whether **work sharing on one queue** or **multiple independent subscriptions** is needed.
- [ ] All consumers on the same queue follow a compatible processing contract.
- [ ] Manual ack or Spring container AUTO ack happens after processing succeeds.
- [ ] Never ACK before committing business side effects.
- [ ] ACK/NACK uses the **exact receiving channel** and delivery tag.
- [ ] Never arbitrarily use `multiple=true` when deliveries run concurrently.
- [ ] `prefetch` matches worker capacity; never set huge values blindly just seeking throughput.
- [ ] Consumer concurrency and pod counts are summed globally, not evaluated per instance.
- [ ] Measured Ready, Unacked, ACK rate, processing latency, redelivery rate, and downstream saturation.
- [ ] Transient errors have bounded retry/backoff; permanent data errors go to DLQ/quarantine if needed.
- [ ] Poison messages are never requeued infinitely.
- [ ] Consumers implement idempotency keyed by eventId and subscription.
- [ ] Where ordering is required, evaluated SAC/sharding/aggregate versioning instead of trusting round-robin.
- [ ] Health checks, graceful shutdown, connection recovery, and consumer cancel handling are implemented.
- [ ] For quorum queues, verified prefetch, delivery limit, and dead-lettering behavior.
- [ ] Accounted for DB pool and downstream API impact before scaling workers.
- [ ] Lab queues are isolated; never delete/purge messages in shared environments.
- [ ] Read/consume permissions, credentials, TLS, and sensitive-data logging are properly governed.

## 18. Summary and References

**Key takeaways:**

1. **Competing consumers are multiple workers sharing jobs from one queue.** Each message is normally delivered to one consumer at a time, though it can be **redelivered** if the ACK does not reach the broker.
2. **Round-robin is a mental model, not a strict equal-split guarantee.** Prefetch, ACK speed, slow workers, consumer priorities, and connection states shape observed distribution.
3. **Manual ACK + idempotency are the foundation of reliability.** ACK after business commit; accept that redeliveries happen after crashes/lost ACKs and prevent duplicate business effects.
4. **Adding consumers must be paired with load limits and downstream measurement.** Falling Ready counts only help when ACKs/s, wait times, and business success genuinely improve.
5. **SAC and key partitioning** fit when limiting parallelism or preserving order; **separate queues** fit when each service needs its own independent event copy.

Official references to check for your exact versions:

1. [RabbitMQ Tutorial #2 — Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java): competing consumers, round-robin, acknowledgement, prefetch, and fair dispatch.
2. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, priorities, single active consumer, and acknowledgement timeouts.
3. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): how RabbitMQ applies per-consumer prefetch and limits.
4. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, delivery tags, requeue, and publisher confirms.
5. [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle, Ready/Unacked, and limits.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum delivery-limit, poison message handling, dead-lettering, and limits.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread safety, consumer callbacks, and automatic recovery.
8. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/nack, retries, and dead-letter routing.
9. [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers`, and `consumersPerQueue`.
10. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, acknowledge modes, message converters, and error handlers.

Once you understand accurately **how one queue distributes work across multiple consumers**, you can scale asynchronous processing with RabbitMQ while keeping ACKs, prefetch, retries, dead-lettering, ordering, and business side effects under control—instead of merely spinning up more workers and assuming the system will split evenly and stay safe on its own.
