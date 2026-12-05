# Prefetch and the Number of Unacknowledged Messages

## 1. Why Has Ready Dropped to Zero When Work Is Still Not Done?

In **Spring AMQP** with RabbitMQ, a producer uses `RabbitTemplate` to send messages to an exchange; routing keys and bindings route messages into queues; `@RabbitListener` receives and processes them asynchronously. When inspecting the RabbitMQ Management UI, you may encounter this scenario:

- Initially the queue has **100 Messages Ready**.
- A consumer connects and receives many messages ahead of time.
- **Ready** drops very quickly, while **Unacknowledged** rises.
- The listener method is still processing jobs one by one, and may not have finished even the first job.

That is the effect of **prefetch**: the broker pushes a number of deliveries to a consumer before receiving ACKs for previously delivered messages. Therefore:

> **Prefetch limits how many unacknowledged deliveries RabbitMQ can grant to a consumer within QoS scope. Prefetch is not the number of processing threads, not the queue size, and does not by itself prove messages were processed successfully.**

This article in the **Listener container** chapter analyzes **prefetch**, **Messages Unacknowledged**, ACK modes, consumer counts, `SimpleRabbitListenerContainer`/`DirectMessageListenerContainer`, tuning throughput and fairness, and interactions with retries, dead-lettering, transactions, and observability.

## 2. Ready, Unacknowledged, and ACK: Lifecycle of a Delivery

~~~mermaid
flowchart LR
    P["RabbitTemplate producer"]
    E["Exchange + binding"]
    R["Queue: READY"]
    U["UNACKNOWLEDGED<br/>delivered, not yet ACKed"]
    L["@RabbitListener processing"]
    A["Consumer ACK<br/>delivery complete"]
    RE["Requeue / redelivery"]
    DL["Dead-letter exchange / DLQ"]
    P --> E --> R
    R -->|"Deliver per prefetch credit"| U --> L
    L -->|"ACK"| A
    L -->|"NACK, requeue=true"| RE --> R
    L -->|"Reject, requeue=false"| DL
~~~

| State / metric | Meaning | What NOT to infer |
| --- | --- | --- |
| **Messages Ready** | Messages still in the queue, ready to be delivered to consumers. | That this is the total of all unfinished work. |
| **Messages Unacknowledged** | Messages already delivered; broker has not yet received an ACK/NACK. | That every message is actively on CPU; some may be buffered inside the client/container. |
| **Messages Total** | Sum of ready and unacked per queue metrics. | Historical count of processed messages. |
| **Consumer ACK** | Broker received delivery confirmation per consumer policy. | Publisher confirm ACK; those two ACKs serve different purposes. |
| **Redelivered** | Delivery may have been delivered to a consumer previously. | A complete business retry counter. |

Suppose there are 50 messages, one consumer with prefetch 20 processing sequentially, and no ACKs sent yet:

~~~text
Queue READY:            30
Queue UNACKNOWLEDGED:   20
Method currently running: 1
Messages completed:      0
~~~

Once the consumer ACKs one message, the broker can push the next message to keep the prefetch window filled. Ready decreases while Unacknowledged stays near 20. **Never use Ready dropping to 0 as proof that all business work is complete**; also check Unacked, ACK rate, and consumer transactions.

### 2.1. Unacked Does Not Mean Messages Are Lost

When a consumer uses acknowledgements and the channel/connection closes before ACK, RabbitMQ normally returns unacknowledged deliveries to a redeliverable state. Another consumer can receive them. However:

- Whether data survives restarts or node failures also depends on queue durability, message persistence, replication, and publisher confirms.
- A consumer might have committed to the DB **before** the ACK was lost. Redeliveries must then be handled **idempotently** using a stable event ID / command ID.
- Requeueing can alter delivery order; do not assume every message returns to its exact original position under concurrency.

## 3. Prefetch Operates via Delivery Credit

RabbitMQ supports `basic.qos` with `prefetch_count` in AMQP 0-9-1. Suppose consumer A has a prefetch of 5:

~~~text
Broker -> Consumer A: m1 [unacked]
Broker -> Consumer A: m2 [unacked]
Broker -> Consumer A: m3 [unacked]
Broker -> Consumer A: m4 [unacked]
Broker -> Consumer A: m5 [unacked]

Consumer A has not ACKed any message yet:
  Broker does not deliver m6 to A because A exhausted its credit of 5.

Consumer A -> Broker: ACK m1
Broker -> Consumer A: can now deliver m6
~~~

### 3.1. What Does Prefetch = 0 Mean?

**`prefetch_count=0` in RabbitMQ generally means no QoS limit on unacknowledged deliveries**, not "deliver zero messages" or "deliver one at a time." For slow consumers, setting 0 allows the broker to push vast numbers of deliveries, causing memory pressure and starving other consumers.

If you want to test "one message awaiting ACK per consumer," start with **`prefetch=1`**, not 0.

### 3.2. RabbitMQ Normally Applies QoS per Consumer

AMQP 0-9-1 specifies `basic.qos` at the channel level, but **RabbitMQ with `global=false` applies `prefetch_count` separately to each new consumer on the channel**, rather than sharing one window across all consumers.

~~~text
basic.qos(prefetch_count=10, global=false)

Consumer A: up to 10 unacknowledged deliveries
Consumer B: up to 10 unacknowledged deliveries

Total can approach 20 unacknowledged deliveries.
~~~

With `global=true`, RabbitMQ enforces an additional shared channel-wide limit. When both per-consumer and global limits are active, the broker must satisfy both and incurs extra coordination overhead. This article assumes the common **`global=false`** case by default; do not infer that prefetch is a global cap across every consumer in a JVM.

### 3.3. Estimation Formula

If `P` is prefetch and `C` is the number of active consumers in scope, with per-consumer QoS and ACK-enabled consumers:

\[
\text{Approximate max unacked deliveries} \le P \times C
\]

For example, with **3 consumers per instance**, **2 instances**, and prefetch **20**:

\[
20 \times 3 \times 2 = 120
\]

Total unacked can reach roughly 120 deliveries given enough backlog and no additional limits. This is an **approximate upper bound**, not a guaranteed count the broker must push; it depends on queue state, timing, registered consumers, ACK rate, batching, and QoS settings.

**Note:** if one container listens to multiple queues, enables `global=true`, or uses broker auto-ack, re-evaluate the calculation scope instead of applying this formula mechanically.

## 4. Prefetch Is Not Concurrency or channelCacheSize

| Setting | Applied layer | Role |
| --- | --- | --- |
| `prefetch` | RabbitMQ consumer QoS | Throttles unacked deliveries per consumer/channel. |
| `concurrency` | Spring listener container | Number of consumers processing in parallel. |
| `channelCacheSize` | `CachingConnectionFactory` | Number of idle cached channels; can cap channels when `channelCheckoutTimeout > 0`. |
| `batchSize` / `messagesPerAck` | Listener container | ACK batching policy per container type. |
| `publisher-confirm-type` | Producer | Receives publisher ACK/NACK after publishing, distinct from consumer ACK. |
| `consumer_timeout` on broker | RabbitMQ | Detects deliveries kept unacked for too long. |
| Custom `maxInFlight` on producer | Producer application | Cap on pending publish confirms, not prefetch. |

Examples:

- `concurrency=1, prefetch=100`: one consumer can hold nearly 100 unacked deliveries, yet it does not execute 100 methods concurrently.
- `concurrency=10, prefetch=1`: up to roughly 10 consumers can each hold one delivery, enabling parallel processing up to each consumer's capacity.
- `concurrency=10, prefetch=20`: roughly 200 deliveries can sit unacked, while **concurrent** business invocations still depend on the running consumer count, not 200.

To increase concurrent processing power, evaluate concurrency alongside CPU, DB pools, and downstream services. To reduce buffering ahead, adjust prefetch. **Changing both simultaneously** makes it hard to identify which change caused an improvement or regression.

## 5. ACK Mode Directly Affects Unacked

Spring AMQP has three common modes:

| `AcknowledgeMode` | How does the broker get confirmation? | Does prefetch matter? |
| --- | --- | --- |
| `AUTO` | Container ACKs after listener succeeds; on failure, rejects/requeues per policy. | **Yes**, because the broker waits for ACKs. |
| `MANUAL` | Application code or managed handler sends `basicAck/basicNack/basicReject`. | **Yes**; forgetting to ACK exhausts slots and can halt further deliveries. |
| `NONE` | Broker delivers with auto-ack, without waiting for manual consumer ACKs. | Does not apply unacked backpressure like AUTO/MANUAL. |

**Important:** `spring.rabbitmq.listener.simple.acknowledge-mode: auto` is **Spring container AUTO**, **not** RabbitMQ `autoAck=true`. The Spring container typically ACKs after the method completes normally; `AcknowledgeMode.NONE` is the mode that skips manual broker ACKs.

### 5.1. Forgotten Manual ACK

Suppose prefetch is 10, and a MANUAL listener receives ten deliveries but forgets to send ACKs. RabbitMQ keeps all ten as unacked and generally stops delivering the 11th message to that consumer. Ready can pile up while the consumer receives nothing more.

This is not automatically a broker bug: **QoS is enforcing the limit as configured**. Inspect ACK code paths, processing threads, container cancellations, batch ACKs, and channel logs.

### 5.2. Batch ACK and Prefetch Credit

Some listener configurations can **batch multiple ACKs** (`batchSize` or `messagesPerAck` depending on container/version). Messages already processed whose batched ACK has not been sent yet still count toward Unacked. If prefetch is too low relative to the ACK batch, the framework may adjust it or operators must raise prefetch accordingly.

Do not equate *a listener receiving batch payloads* with *batch acknowledgement*: they are two distinct mechanisms. When tuning prefetch, inspect the running container config and measure ACK rate instead of assuming "as soon as the method returns, Unacked drops immediately in the UI."

## 6. Impact on Throughput, Fairness, and Memory

### 6.1. Small Prefetch: Better Work Distribution

`prefetch=1` is often a sensible starting point for long-running jobs, large payloads, or uneven processing times. While consumer A processes a 5-second job, it cannot hoard dozens of extra messages; faster consumer B can keep pulling subsequent work after each ACK.

Drawback: when messages process very quickly over noticeable network latency, prefetch 1 can leave a consumer briefly idle waiting for the broker round-trip. Throughput then fails to saturate capacity.

### 6.2. Large Prefetch: Better Pipelining, Not More Threads

`prefetch=100` can cut delivery/ACK round-trip idle time when messages are small and fast to process. In return:

- Many messages are pushed ahead, making **Messages Ready** drop even before business work finishes.
- **Messages Unacknowledged** and client-side payload/metadata memory grow.
- Newly connected fast consumers cannot steal messages already buffered on a slow consumer.
- When an instance dies, many unacked deliveries must be requeued/redelivered.
- Waiting latency inside the consumer/client rises; higher throughput does not guarantee better p95/p99 end-to-end latency.

A large prefetch **does not turn a sequential listener into a multi-threaded concurrent listener**. If `handle()` takes two seconds, one consumer remains limited by those two seconds even while holding a hundred deliveries.

### 6.3. Example of Two Consumers with Different Speeds

~~~text
Queue has 40 messages:

Consumer A: 1 job / 3 seconds
Consumer B: 1 job / 0.3 seconds

If prefetch=20, A can buffer many unacked messages ahead.
B cannot "reclaim" messages already pushed to A just because B is faster.

If prefetch=1, A holds few messages; B continuously ACKing gets
more opportunities to take work, yielding more balanced distribution.
~~~

RabbitMQ does not guarantee strict fairness at every instant. Small prefetch simply **reduces the tendency to over-deliver** to slow consumers.

### 6.4. Suggested Prefetch Ranges for Testing

| Workload | Starting range *for benchmarking* | What to observe |
| --- | --- | --- |
| Long-running jobs, uneven duration | `1–5` | Fairness, unacked, redeliveries, p99. |
| Order events with DB transactions | `5–20` | DB pool, commit latency, effective throughput. |
| Small messages, fast listener | `20–100` | ACK rate, throughput, heap, latency. |
| Large payloads | `1–10` | Heap/RSS, GC, message size, recovery time. |
| Many replicas / concurrent consumers | Start small, raise incrementally | Total unacked and DB/broker capacity. |

These are **illustrative ranges, not rigid defaults recommended** by Spring or RabbitMQ. Choose based on workload and actual measurements.

## 7. Spring Boot 3.x: Configuring Simple Listener Container

Dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
~~~

Example `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
~~~

Meaning:

- `prefetch: 10`: per-consumer unacked credit under standard RabbitMQ QoS.
- `concurrency: 2`: starts with two concurrent consumers.
- `max-concurrency: 4`: `SimpleMessageListenerContainer` can scale up to four consumers if scaling conditions are met.
- `acknowledge-mode: auto`: container ACKs when the listener finishes normally.
- `default-requeue-rejected: false`: in the lab, unhandled exceptions can lead to rejection without requeue; **do not copy to production** without classifying transient errors, retries, and DLX.

When consumers scale from two to four, the approximate unacked ceiling for that listener on one instance rises from **20 to 40**. Check actual consumer count on the broker rather than treating max configuration as measured data.

**Default prefetch:** in Spring AMQP 2.x/3.x, listener containers typically default to prefetch **250** (raised from 1 since Spring AMQP 2.0). This is a **Spring container** default, not a channel cache size or a RabbitMQ server default. Verify against your library version and actual factory, especially when overrides exist.

## 8. Direct Listener Container: Different Parameters from Simple

With `DirectMessageListenerContainer`:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        prefetch: 10
        consumers-per-queue: 3
~~~

`consumers-per-queue=3` sets the number of consumers **per queue** in the direct container. Do not assume `simple.concurrency` and `direct.consumers-per-queue` share the same dynamic scaling mechanism. `SimpleMessageListenerContainer` and `DirectMessageListenerContainer` differ in threading/consumer models; prefetch still serves to throttle deliveries to ACK-enabled consumers.

If a custom `RabbitListenerContainerFactory` exists, the YAML settings above may not apply to listeners using that custom factory. To verify, inspect the active container type, consumer count, and effective QoS on RabbitMQ.

## 9. Java Configuration with Explicit Prefetch

Create a dedicated listener container factory for an order-processing queue:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersListenerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
~~~

Listener selecting the factory:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {

    @RabbitListener(
            queues = OrderTopology.QUEUE,
            containerFactory = "ordersListenerFactory")
    public void handle(String eventId) {
        // Production: domain service processes idempotently then commits DB.
        System.out.println("Processed " + eventId);
    }
}
~~~

This dedicated factory does not need to override Spring Boot's default factory. However, if your application uses a JSON converter, Bean Validation, retry advice, or a custom `ErrorHandler`, ensure the custom factory configures those as well; otherwise this listener will behave differently.

## 10. Topology and Producer for Testing

A direct exchange, durable queue, and binding:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.processing.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
~~~

Producer:

~~~java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendOne() {
        String eventId = UUID.randomUUID().toString();
        rabbitTemplate.convertAndSend(
                OrderTopology.EXCHANGE,
                OrderTopology.ROUTING_KEY,
                eventId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                }
        );
    }
}
~~~

`RabbitAdmin` can automatically declare the topology when Spring Boot is appropriately configured. Do not mistake this for a guaranteed-send pattern: `convertAndSend` returning without an exception does not prove the queue safely persisted the message; for publisher guarantees, enable **publisher confirms** and **mandatory returns**, and track `CorrelationData`.

### 10.1. Slow Listener to Observe Unacked

In the lab, replace the simple listener in section 9 with the listener below:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SlowOrdersListener {

    @RabbitListener(
            queues = OrderTopology.QUEUE,
            containerFactory = "ordersListenerFactory")
    public void handle(String eventId) throws InterruptedException {
        Thread.sleep(1_000L); // ONLY for hands-on lab use.
        System.out.println("Done: " + eventId);
    }
}
~~~

**Enable only one of the two sample listeners** on `OrderTopology.QUEUE` when measuring: if both `OrdersListener` and `SlowOrdersListener` run together, they become **competing consumers**, increasing consumer count and skewing measurements.

With `prefetch=10` and two consumers, the broker can show nearly **20 Unacked** while a backlog exists, even though only two method calls are executing. That is precisely why Unacked should not be equated with active threads.

## 11. Manual ACK: Full Control, Must Acknowledge Correctly

If you need `AcknowledgeMode.MANUAL`, configure prefetch and ACK mode on a separate factory:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualFactoryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory manualOrdersFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return factory;
    }
}
~~~

Listener that processes and ACKs each delivery:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class ManualOrdersListener {

    @RabbitListener(
            queues = OrderTopology.QUEUE,
            containerFactory = "manualOrdersFactory")
    public void handle(
            String eventId,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {
        try {
            processIdempotently(eventId); // Commit business state before ACK.
            channel.basicAck(tag, false);
        } catch (RuntimeException businessFailure) {
            channel.basicNack(tag, false, false); // Reject; DLQ if DLX exists.
        }
    }

    private void processIdempotently(String eventId) {
        // Illustrative: replace with a real domain service / DB transaction.
        System.out.println("Processed: " + eventId);
    }
}
~~~

This is a **simplified lab illustration**: add exception classification so transient DB failures are not wrongly dead-lettered. When testing it, disable other listeners sharing the queue. The code does not declare a DLX; to observe the DLQ when `requeue=false`, configure DLX/DLQ properly.

**Safety rules:**

- Delivery tag belongs to a **channel**, not a message ID; it is not stable across redeliveries.
- `basicAck(tag, false)` ACKs a single delivery; `multiple=true` can ACK multiple deliveries and should not be used casually under async processing.
- Never ACK/NACK **twice** for the same delivery; the broker may close the channel due to an invalid delivery tag.
- If an ACK is lost due to a dead connection, neither producer nor consumer can assume the broker received it. The consumer must be idempotent.
- Never share a raw `Channel` carelessly across threads.
- Never use unbounded `basicNack(requeue=true)` on permanently malformed payloads: use bounded retries and dead-lettering.

For ordinary workloads, `AUTO` simplifies the ACK lifecycle and reduces the risk of forgetting to acknowledge.

## 12. When a Consumer Dies, What Happens to Unacked?

Suppose consumer A receives 20 deliveries, ACKs three, and then the process is killed:

~~~mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant B as Consumer B
    Q->>A: Deliver 20 messages
    A-->>Q: ACK 3 messages
    Note over A: Process killed / connection closed
    Q->>Q: Requeue 17 unacked deliveries
    Q->>B: Redeliver when B has capacity
    B->>B: Check if eventId was already processed
    B-->>Q: ACK after transaction
~~~

Unacknowledged messages are normally returned by the broker for another consumer to receive when the channel/connection closes. However:

- Requeue/redelivery can make processing order differ from enqueue order, especially with multiple consumers.
- `redelivered` is not a complete retry counter for a logical event; the producer may also republish a copy as a brand-new delivery.
- For **quorum queues**, delivery limits and poison-message policies depend on version/broker configuration; repeated requeues can lead to dead-lettering or dropping.
- If the DB committed successfully before the ACK was lost, redelivery can trigger duplicate side effects. Use a **stable eventId/commandId** and unique constraints/transactions to prevent duplicates.

### 12.1. ACK Timeout and Prefetch Are Two Different Mechanisms

RabbitMQ can use **consumer delivery acknowledgement timeout** to detect deliveries left unacked for too long. Once exceeded per broker settings, the channel may be closed, causing unacked deliveries to be requeued.

- Prefetch limits the **count** of unacked messages.
- Consumer acknowledgement timeout limits the **duration** of unacked state.

Raising prefetch does not fix jobs that exceed the ACK timeout. For very long tasks, evaluate splitting jobs, ACK/transaction semantics, broker timeouts, and idempotency.

## 13. Interaction with Retry, Dead-Lettering, and Transactions

| Mechanism | Prefetch credit status | What to watch out for |
| --- | --- | --- |
| Synchronous retries **inside the listener** | Message stays unacked during retries. | Ties up slots for a long time; needs backoff and a total time cap. |
| `basicNack(requeue=true)` | Old delivery resolves; broker can redeliver. | Can cause a hot loop on permanent errors. |
| Reject without requeue with DLX | Old delivery ends; broker dead-letters per policy. | Must have valid DLX/binding, otherwise failed messages may be lost. |
| Republish to a retry queue | Becomes a new message along another publish path. | Each queue/consumer has its own prefetch. |
| DB commit done, ACK lost | Broker can redeliver. | Consumer must be idempotent by eventId. |
| Publisher confirm ACK | Does not free consumer prefetch slots. | It only confirms the producer publish stage. |

**Prefetch does not create exactly-once delivery.** Even with prefetch set to 1, a consumer can commit to the DB and crash before ACKing. Afterward, the broker redelivers the same message. For critical business events, producers should use publisher confirms/outbox to avoid missing publishes; consumers use idempotency and transactions to avoid duplicate processing.

### 13.1. Why Raising Prefetch During Heavy Retries Backfires

If each message spends an extra 15 seconds in synchronous retries, a consumer holds its credit throughout that window. With prefetch 100 and multiple consumers, huge numbers of deliveries are pushed but unfinished while Ready drops. The solution is **classifying transient vs. permanent errors**, bounded retries, DLX/DLQ, and measuring ACK duration—not raising prefetch to hide errors.

## 14. Observe Before Tuning Configuration

### 14.1. RabbitMQ Management UI

Key metrics:

| Metric | How to read it |
| --- | --- |
| `messages_ready` | Broker still has work ready to deliver. |
| `messages_unacknowledged` | Broker has delivered, waiting for consumer ACK. |
| `messages` / Total | Sum of ready and unacked in the queue. |
| `consumers` | Actual registered consumers; cross-check against concurrency config. |
| Deliver/get rate | Rate at which the broker delivers messages. |
| ACK rate | Rate at which consumers confirm deliveries. |
| Redeliver rate | Are many deliveries being redelivered? |
| Consumer capacity (if shown) | Whether consumers have capacity or are processing-bound. |
| DLQ depth | Number of dead-lettered failed messages not yet resolved. |
| Client heap/GC/DB pool | Is a large unacked count pressuring memory or pools? |

**Quick diagnostic table:**

| Symptom | Suspect | Check |
| --- | --- | --- |
| Low Ready, high Unacked | Large prefetch, slow listener/DB, or delayed ACK. | Processing latency, ACK rate, batch/manual ACK, consumer count. |
| High Ready, Unacked near `P×C` | Consumers exhausted prefetch credit. | DB/CPU/downstream, consumer count, time waiting to ACK. |
| High Ready, Unacked near 0 | No consumers, consumer cancelled, connection error, no deliveries arriving. | Listener logs, channels, consumer count, QoS. |
| Unacked climbs endlessly with MANUAL | Code skips ACK/NACK or background work fails to finish. | Audit ACK paths and delivery tags. |
| Raising prefetch does not raise throughput | Bottleneck lies outside prefetch. | CPU, DB, network, I/O, retries, p99 latency. |
| High redeliveries after scaling/restart | Consumers didn't ACK or connections closed. | Event ID/idempotency, ACK mode, shutdown grace period. |

### 14.2. CLI Verification

~~~bash
# Queues in virtual host "/".
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Inspect consumer info and prefetch per CLI/RabbitMQ version.
rabbitmqctl list_consumers -p /

# Check connection/channel states when consumers disappear.
rabbitmqctl list_connections -p / name state channels
~~~

These commands require RabbitMQ administrative privileges. Exact column names in `list_consumers` vary by version; run `rabbitmqctl help list_consumers` to check on your running broker. In production, the Management API or Prometheus is usually preferable to repeatedly invoking CLI tools.

### 14.3. Counting Active Consumers Correctly

`concurrency=4` in source code **does not prove four consumers are active**. Account for:

- Number of running application instances.
- Whether the container has started or is recovering connections/queues.
- Whether `SimpleMessageListenerContainer` is scaling dynamically between min and max.
- Whether the listener subscribes to one or multiple queues.
- Whether consumers were cancelled by the broker or use single-active-consumer semantics.
- What `DirectMessageListenerContainer`'s consumers-per-queue setting is.

Read the **actual consumer count** from the broker before comparing Unacked against prefetch.

## 15. Data-Driven Tuning Workflow

1. **Measure baseline**: real throughput, p95/p99 latency, Ready/Unacked, consumer count, ACK rate, redeliveries, heap/GC, and DB pool.
2. **Hold concurrency fixed**, test increasing prefetch steps such as 1 → 5 → 10 → 20.
3. **Test fast and slow jobs**: compare fairness, latency, and local backlog.
4. **Check memory**: large payloads can make high prefetch costly.
5. **Test consumer crash** in the lab: verify redelivery and idempotency.
6. **Only then adjust concurrency** if CPU/DB/downstream still have headroom; re-measure each change.
7. **Monitor production** across peak hours and network/broker load, rather than relying on a few-second benchmark.

### 15.1. Estimating Payload Memory Budget

With `C` consumers, `P` prefetch, and average payload `S` bytes:

\[
\text{Order-of-magnitude in-flight payload size} \approx C \times P \times S
\]

For example, 12 consumers, prefetch 100, average payload 200 KB:

\[
12 \times 100 \times 200\text{ KB} = 240\,000\text{ KB}
\]

This is only a **raw payload budget**; metadata, object allocations, broker/client buffers, GC, and deserialized copies will make actual RAM usage differ. Never treat the formula as verified heap consumption.

## 16. Practice Lab

Practice on a local RabbitMQ instance with Management UI and Spring Boot 3.x; never intentionally sleep or kill consumers in production.

| Step | Action | What to verify |
| --- | --- | --- |
| 1 | Declare the topology from section 10; enable **one** slow listener `SlowOrdersListener`. | Correct queue, consumer count, prefetch. |
| 2 | Set `prefetch=1`, two consumers, publish 30 event IDs. | Unacked stays near max 2 while backlog lasts; remainder Ready. |
| 3 | Controlled restart with `prefetch=10`, still two consumers. | Unacked can rise near 20 and Ready drops faster. |
| 4 | Increase consumers from two to four, keeping prefetch 10. | Unacked ceiling can rise from ~20 to ~40; verify actual consumer count. |
| 5 | Test two consumers at different speeds, comparing prefetch 1 vs. 20. | Measure fairness and completion time. |
| 6 | Stop a consumer holding unacked messages in the lab. | Unacked messages are redelivered; idempotency prevents duplicate side effects. |
| 7 | Enable manual ACK and intentionally hold a few deliveries unacked. | Broker stops delivering once prefetch is reached; remember to clean up after testing. |
| 8 | Create a failing message and test DLQ. | Reject without requeue routes to DLQ if topology is valid. |
| 9 | Enable publisher confirms, stop the consumer, then publish. | Broker can ACK the publish while the message stays Ready with no consumer ACK. |

**Result sheet:**

~~~text
Spring AMQP version / RabbitMQ version:
Queue type:
Listener container: SIMPLE / DIRECT
ACK mode: AUTO / MANUAL / NONE
Configured prefetch:
Actual consumer count:
Payload size / processing time:
Messages Ready:
Messages Unacknowledged:
Deliver rate / ACK rate / redelivery rate:
DLQ depth:
Heap / GC / DB pool:
Publisher confirm behavior:
Consumer crash / recovery:
Idempotency result:
~~~

Measure at multiple timestamps while a backlog remains. A single UI snapshot right after publishing easily creates the illusion that dropping Ready means all work is finished.

## 17. Common Misconceptions

**"Prefetch=10 means the queue holds at most 10 messages."** No. Prefetch only throttles unacknowledged deliveries; the queue can hold many Ready messages.

**"Prefetch=10 means 10 methods execute in parallel."** No. Consumer count and processing model determine concurrency.

**"Prefetch=0 means receive no messages."** No. In RabbitMQ, prefetch 0 usually means unlimited unacked credit under QoS.

**"Messages Ready equal to 0 means processing is finished."** No. Check Unacked, ACK rate, DB commits, and DLQ.

**"Rising Unacked means RabbitMQ lost messages."** No. The broker is waiting for acknowledgements on delivered messages.

**"Spring AUTO means RabbitMQ auto-ack."** No. Spring `AcknowledgeMode.AUTO` normally ACKs after processing; `NONE` is the mode that skips manual ACK.

**"Prefetch=1 guarantees exactly-once."** No. If the DB commits and the ACK is lost, the broker can redeliver.

**"Higher prefetch always increases throughput."** No. When bottlenecked by DB, CPU, or downstream services, raising prefetch only inflates unacked count.

**"Publisher confirm ACK reduces Unacked."** No. Publisher confirm and consumer acknowledgement are two independent stages.

## 18. Self-Check Questions

**Question 1.** A queue has 100 messages, two consumers, each with prefetch 10 and no ACKs sent yet. Roughly how many Unacked messages can exist at most under standard QoS?

**Answer:** Roughly 20 unacked deliveries; the rest stay Ready. This is an approximate ceiling, not a guarantee of immediate delivery.

**Question 2.** Does `prefetch=20`, `concurrency=1` create 20 processing threads?

**Answer:** No. One consumer can hold 20 deliveries, while concurrent method executions depend on concurrency and the processing model.

**Question 3.** Does `acknowledge-mode=NONE` enforce an unacked cap like AUTO?

**Answer:** No. The broker does not wait for manual ACKs; prefetch does not throttle unacked credit in the same way.

**Question 4.** Why might Ready remain high while the consumer receives no more messages?

**Answer:** Prefetch slots may be exhausted by older unacknowledged deliveries, or the consumer/connection has an issue. Check Unacked, consumer count, ACK mode, and logs.

**Question 5.** Why does prefetch 1 still not prevent duplicate processing after a consumer dies?

**Answer:** The DB may have committed before the ACK reached the broker. Unacked messages can be redelivered; you need event IDs, transactions, and idempotency.

**Question 6.** Does raising prefetch replace retry/backoff and DLX?

**Answer:** No. Prefetch is flow control; retry, reject/requeue, DLX, and transactions are separate error-handling policies.

**Question 7.** An app has three replicas, each with four consumers and prefetch 5. What is the estimated unacked ceiling if all are active?

**Answer:** Roughly `3 × 4 × 5 = 60`, assuming standard per-consumer QoS and no other limits.

**Question 8.** Why shouldn't you conclude efficiency solely from the Messages Ready chart?

**Answer:** Ready can drop because the broker *pre-delivered* messages; they may still be Unacked or failing processing. Cross-check ACK rate, redeliveries, and business outcomes.

## 19. References

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`, per-consumer limits, `global`, and differences from the traditional AMQP 0-9-1 specification.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, QoS, publisher confirms, and consumer acknowledgements.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, delivery acknowledgement timeout, and consumer operations.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queues, ready/unacked, requeue, and delivery.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, prefetch, concurrency, and ACK modes.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): comparing Simple/Direct listener containers.
- [Spring AMQP — Annotation-driven Listener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and container factories.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.listener.simple.prefetch` and `spring.rabbitmq.listener.direct.prefetch`.

**Key takeaway:** With **Spring AMQP**, prefetch controls **how many unacknowledged deliveries** RabbitMQ can push to a consumer, rather than determining parallel business invocations. In RabbitMQ's common `global=false` configuration, this limit is typically **per consumer**, causing potential total Unacked to scale by **prefetch × active consumer count**. Evaluate it alongside ACK mode, container type, concurrency, batch ACK, throughput, and Ready/Unacked. Combine publisher confirms, consumer ACKs, retries/dead-lettering, transactions, idempotency, and monitoring for reliable asynchronous processing.
