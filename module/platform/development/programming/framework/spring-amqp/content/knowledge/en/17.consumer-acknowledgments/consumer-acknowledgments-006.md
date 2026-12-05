# The `multiple` and `requeue` Parameters and Their Impact on Other Deliveries

In RabbitMQ, a consumer can receive multiple messages before acknowledging any of them. When writing a `@RabbitListener` using **manual acknowledgement** in Spring AMQP, choosing `basicAck(tag, multiple)`, `basicNack(tag, multiple, requeue)`, or `basicReject(tag, requeue)` determines **which deliveries are confirmed, which are returned to the queue, and which can enter a dead-letter exchange (DLX)**. In particular, setting `multiple=true` affects not only the message carrying the current `deliveryTag`, but also **other unacknowledged deliveries on the same channel**.

This lesson belongs to the **Consumer Acknowledgments** chapter of the **SPRING_AMQP** module. We will combine the RabbitMQ Java Client API with `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings, prefetch, retries, dead-lettering, and transactions/idempotency to build reliable asynchronous consumers. The focus is not "how to call ACK fastest," but **ACKing/NACKing with the right scope and at the right time**, avoiding accidentally confirming unfinished work or requeuing unrelated messages as a batch.

## 1. A delivery differs from a business message

RabbitMQ pushes a message to a consumer as a **delivery**. Under manual ACK mode, the broker keeps that delivery in the **unacknowledged** state until it receives an acknowledgment or the channel/connection closes. When a message is requeued and resent, it becomes **a new delivery**, potentially on a different consumer/channel; business fields such as `eventId` remain intact, whereas `deliveryTag` is not a stable message identifier.

| Term | Meaning | Scope |
|---|---|---|
| Message/event | Content and business semantics such as `order.created`, `eventId`. | Defined by the application; may undergo multiple deliveries. |
| Delivery | A single broker dispatch of a message to a consumer. | One specific receipt, eligible for redelivery. |
| `deliveryTag` | Positive integer assigned by the broker, incrementing per delivery on a channel. | **Meaningful only within the receiving channel**. |
| Unacked | Delivered messages for which the broker has not yet received a matching ACK/NACK/Reject. | Set of outstanding deliveries on a broker/channel. |
| `redelivered` | Flag sent by the broker when the message may have been delivered previously. | Per-delivery metadata, not a business retry counter. |
| Prefetch | Cap on unacknowledged deliveries the broker pushes ahead to a consumer. | Depends on QoS settings and RabbitMQ mechanics. |

**Rule #1:** only ACK/NACK a delivery on **the exact channel that received it**. Taking `deliveryTag=12` from channel A and calling `basicAck(12, false)` on channel B is wrong, even if channel B also has a delivery numbered 12. The broker may close the channel with `PRECONDITION_FAILED - unknown delivery tag`.

```mermaid
sequenceDiagram
    participant P as RabbitTemplate / publisher
    participant Q as RabbitMQ queue
    participant C as @RabbitListener / consumer
    P->>Q: Publish order.created(eventId=evt-01)
    Q->>C: Delivery tag=11, redelivered=false
    Note over C: DB processing, not yet ACKed
    C--xQ: Connection drops before basicAck
    Note over Q: Unacked old delivery is requeued
    Q->>C: New delivery, tag may differ, redelivered=true
    C->>Q: basicAck(newTag, false)
```

The second delivery may go to **a different consumer**. If the work already wrote to the DB before the channel failed, reprocessing must be guarded by idempotency; you cannot rely on `deliveryTag` or `redelivered` to tell whether it already committed.

## 2. Three core APIs and parameter meanings

In the RabbitMQ Java Client, there are three primary commands (Spring AMQP invokes them via the listener container or lets application code call them directly in `MANUAL` mode):

```java
channel.basicAck(long deliveryTag, boolean multiple);

channel.basicNack(long deliveryTag, boolean multiple, boolean requeue);

channel.basicReject(long deliveryTag, boolean requeue);
```

| Command | `multiple` parameter | `requeue` parameter | Effect |
|---|---|---|---|
| `basicAck(tag, false)` | `false` | None | Confirms **strictly one delivery**. Broker removes it from the unacked set. |
| `basicAck(tag, true)` | `true` | None | Confirms **all still-unacked deliveries with tag ≤ given value on the same channel**. |
| `basicNack(tag, false, true)` | `false` | `true` | Rejects **one delivery**, asking the broker to **requeue**. |
| `basicNack(tag, false, false)` | `false` | `false` | Rejects **one delivery**, no requeue; dead-letters if queue has a valid DLX, otherwise may drop. |
| `basicNack(tag, true, true)` | `true` | `true` | **NACKs the entire group of unacked deliveries up to tag**, requesting requeue for **all of them**. |
| `basicNack(tag, true, false)` | `true` | `false` | **NACKs the entire group of unacked deliveries up to tag**, no requeue; each message can dead-letter or drop. |
| `basicReject(tag, true)` | Unsupported | `true` | Rejects and requeues **one delivery**. |
| `basicReject(tag, false)` | Unsupported | `false` | Rejects **one delivery**, no requeue. |

`basic.reject` belongs to AMQP 0-9-1 and has no `multiple` parameter. RabbitMQ added `basic.nack` to support **batch negative acknowledgements**. The two negative acknowledgement methods can differ in how the broker counts quorum queue delivery limits in specific versions, analyzed later.

### 2.1. `multiple` is not a message count

`multiple` is a **boolean**:

- `false`: targets only the delivery with that exact `deliveryTag`.
- `true`: targets **every still-outstanding delivery with tag ≤ deliveryTag on the same channel**.

`multiple=3` does not exist to select three messages, nor does `multiple=true` mean "the latest message and one prior message." The broker determines the affected set strictly by **delivery tag and unacked state**, never by body, routing key, event ID, or queue.

## 3. Illustrating with a delivery state table

Suppose on **the same channel** the broker has delivered four deliveries with tags `41`, `42`, `43`, and `44`. Initially all four are unacked.

| Delivery tag | 41 | 42 | 43 | 44 |
|---|---|---|---|---|
| Initial state | Unacked | Unacked | Unacked | Unacked |

These are **independent experiments, each row starting fresh from the initial state**:

| Command sent | Delivery 41 | Delivery 42 | Delivery 43 | Delivery 44 |
|---|---|---|---|---|
| `basicAck(43, false)` | Unacked | Unacked | **ACK** | Unacked |
| `basicAck(43, true)` | **ACK** | **ACK** | **ACK** | Unacked |
| `basicNack(43, false, true)` | Unacked | Unacked | **Requeue** | Unacked |
| `basicNack(43, true, true)` | **Requeue** | **Requeue** | **Requeue** | Unacked |
| `basicNack(43, false, false)` | Unacked | Unacked | **DLX/drop** | Unacked |
| `basicNack(43, true, false)` | **DLX/drop** | **DLX/drop** | **DLX/drop** | Unacked |
| `basicReject(43, true)` | Unacked | Unacked | **Requeue** | Unacked |

Here, "DLX/drop" means the broker dead-letters when validly configured—it **does not create a DLQ automatically**; without a DLX route, the message can be discarded. Delivery tag `44` is unaffected by `basicAck(43, true)` or `basicNack(43, true, ...)` simply because it came **after** tag 43.

```mermaid
flowchart TB
    CH["Channel X: unacked = {41, 42, 43, 44}"]
    CH --> A["basicAck(43, true)"]
    A --> A1["41, 42, 43 → ACK"]
    A --> A2["44 → stays UNACKED"]
    CH --> B["basicNack(43, true, true)"]
    B --> B1["41, 42, 43 → requeue"]
    B --> B2["44 → stays UNACKED"]
```

**Note on "still unacked":** if tag `41` was already ACKed separately beforehand, calling `basicAck(43, true)` settles only **the remaining outstanding deliveries ≤ 43** (i.e., 42 and 43). The point is that **the tag sets an upper boundary**, not an arbitrary ID list. Never send ACK/NACK again for an already-settled tag; you risk a protocol error when the broker no longer recognizes it as valid.

### 3.1. Multiple consumers can share one channel

Imagine channel X has two registered consumers:

```text
Channel X:
  tag=41: queue A / consumer A / not yet processed
  tag=42: queue B / consumer B / processed
  tag=43: queue A / consumer A / processed

Consumer A calls basicAck(43, true)
→ ACKs 41, 42, and 43 if all three remain unacked on channel X.
```

`multiple=true` **does not restrict scope by consumer tag or queue**. If multiple consumers genuinely share a channel, a batch ACK/NACK can impact another consumer's deliveries. Do not assume each `@RabbitListener` always shares—or doesn't share—a channel with another listener; sharing depends on container type, connection factory, and settings. Check the **actual channel topology** before using batch acknowledgements.

## 4. Effect of `multiple` when processing completes out of order

Suppose a consumer hands deliveries from a single channel off to three workers asynchronously:

```text
tag=51  → Worker A: slow API call, NOT YET complete
tag=52  → Worker B: DB write finished
tag=53  → Worker C: DB write finished
```

If Worker C calls:

```java
channel.basicAck(53L, true);
```

then **tag 51 is ACKed too**, even though Worker A is still running. If Worker A subsequently fails or the process dies, the broker already received the ACK and will **not redeliver tag 51**. This is the risk of **losing work** from using `multiple=true` under out-of-order execution.

Conversely:

```java
// Confirm only the deliveries that genuinely finished.
channel.basicAck(52L, false);
channel.basicAck(53L, false);
// Tag 51 stays unacked, settled when Worker A finishes.
```

In this example, individual ACKs are much easier to reason about. If you want batch ACK optimization, the application must track the **highest contiguous completed delivery tag**: only issuing `basicAck(lastSafeTag, true)` when **every unacknowledged delivery up to that watermark has safely completed**. You must also serialize ACK sends on **the same channel** so concurrent callbacks don't race.

### 4.1. Batch NACK also affects already-succeeded deliveries

Suppose `tag=61` processed successfully without yet ACKing, `tag=62` hit a transient error, and `tag=63` is still running. If you call:

```java
channel.basicNack(62L, true, true);
```

then **both tags 61 and 62** (still outstanding) are requeued. Message 61 **may be reprocessed** even though its business work already succeeded. Tag 63 remains untouched, yet that **does not preserve** original business completion order or redelivery order.

If only tag 62 failed, use:

```java
channel.basicNack(62L, false, true); // Requeue only delivery 62.
```

and handle tag 61 separately:

```java
channel.basicAck(61L, false); // Only if 61's business work committed.
```

**Default safety rule:** when handling events individually or using concurrency/async, set `multiple=false`. Only use `multiple=true` when you **intentionally** confirm/reject *all* outstanding deliveries up to a tag after verifying every individual delivery's state.

### 4.2. Special case: `deliveryTag = 0`

AMQP 0-9-1 defines a protocol convention for batch commands:

```java
channel.basicAck(0L, true);         // Acknowledge all outstanding deliveries on the channel.
channel.basicNack(0L, true, true);  // NACK/requeue all outstanding deliveries on the channel.
```

This is a **channel-wide** operation, not scoped to one consumer or queue. Never use these calls as an uncontrolled "cleanup" in regular listeners. They can confirm unprocessed messages or requeue already-completed business work.

## 5. Requeue: what will the broker do with the message?

The `requeue` parameter exists only on **negative acknowledgements**:

- `requeue=true`: asks RabbitMQ to put the message back into the queue so it can be delivered again.
- `requeue=false`: the broker does not return the message to the source queue; if the queue has a matching **dead-letter exchange**, the message routes through the DLX, otherwise it may be discarded.

```mermaid
flowchart TB
    C["Consumer receives delivery"] --> N{"Processing succeeded?"}
    N -->|"Yes"| ACK["basicAck(tag, false)"]
    N -->|"No"| R{"Should it retry?"}
    R -->|"Transient, retryable"| REQ["basicNack(tag, false, true)"]
    R -->|"Permanent error / retries exhausted"| REJ["basicReject(tag, false)<br/>or basicNack(tag, false, false)"]
    REQ --> Q["Source queue"]
    Q -.->|"Redelivery"| C
    REJ --> D{"Queue has DLX?"}
    D -->|"Yes"| DLX["Dead-letter exchange"]
    DLX --> DLQ["Dead-letter queue if binding matches"]
    D -->|"No"| DROP["Message may be discarded"]
```

### 5.1. Requeue does not guarantee preserving order

RabbitMQ tries to restore the message near its original queue position **when possible**. However, when multiple consumers are receiving, ACKing, or requeuing concurrently, the broker may place the message near the head of the queue instead of its exact previous spot. Therefore:

1. `requeue=true` **does not promise** immediate redelivery to **the same consumer**.
2. It does not guarantee preserving processing completion order under prefetch/concurrency.
3. Requeued messages can be redelivered **very rapidly**, creating a tight loop if all consumers keep NACKing with `requeue=true`.
4. `redelivered=true` indicates a delivery may have been sent earlier; it is not a retry counter and does not prove whether a prior attempt committed to the DB.

Suppose a message triggers a schema error causing every consumer to call:

```java
channel.basicNack(tag, false, true);
```

Without fixing the payload, it will **keep redelivering and failing**, burning CPU/network and potentially backing up the queue. This is not a bounded retry strategy.

### 5.2. When to requeue vs. when to dead-letter?

| Error type | Strategy to consider | Why |
|---|---|---|
| Brief DB timeout, external service temporarily unavailable | Bounded retry with backoff or delayed retry; direct requeue only when genuinely appropriate. | Condition can recover; avoid tight hot loops. |
| Corrupt JSON, missing required fields, unsupported schema | Reject/NACK `requeue=false`, send to a monitored DLQ. | Resending verbatim rarely fixes bad data. |
| Valid message yet business resource isn't ready yet | Re-examine ordering contract; consider delay queue / workflow state. | Immediate requeue can loop rapidly and scramble order. |
| Consumer shutdown / connection loss before ACK | Broker automatically requeues outstanding deliveries when channel/connection closes. | The app doesn't always explicitly call `basicNack`. |
| Message detected as already processed | ACK delivery after idempotency check confirms prior completion. | Never requeue merely because an event is duplicate; it creates infinite loops. |

In production systems, retry policies should specify **attempt limits, backoff, abandonment criteria, DLX/DLQ, alerts, and replay procedures**. Consumer ACK/NACK is a delivery-coordination primitive; by itself it **does not** provide a complete business error-handling strategy.

### 5.3. Quorum queues: delivery limits change across RabbitMQ versions

Quorum queues handle poison messages via a **delivery limit**, yet you must pay close attention to differences across RabbitMQ releases:

- RabbitMQ **4.0** introduced a default delivery limit of 20 for quorum queues (configurable).
- Current RabbitMQ docs highlight a change from **4.3**: messages requeued via `basic.nack` **no longer increment the delivery-limit counter**; if an app relies on the limit to dead-letter poison messages, consider `basic.reject(tag, true)` instead of `basic.nack(tag, false, true)`.
- In RabbitMQ **4.2 and earlier**, `basic.nack` delivery counting behaved differently; **do not extrapolate 4.3 rules to every version**.
- Spring AMQP releases also vary in whether containers send single-delivery NACKs vs. batch NACKs. Always verify your **RabbitMQ version, Spring AMQP version, and exact protocol command emitted** before relying on poison-message limits.

This matters especially with `multiple=true`: a batch NACK is not equivalent to "increment each message's failure count once" in quorum queue counters. To reliably prevent infinite loops, add **application-layer retry limits** and DLQ topology rather than trusting a single ACK/NACK flavor alone.

See [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) and [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack) when implementing for a specific version.

## 6. Configuring manual acknowledgement in Spring AMQP

Spring listener containers support these standard ACK modes:

| `AcknowledgeMode` | Meaning | Who sends ACK/NACK? |
|---|---|---|
| `AUTO` (usually default) | Container acknowledges when listener succeeds; on error, container applies reject/requeue/error handler policy. | **Spring container**, not code inside the handler. |
| `MANUAL` | Handler takes responsibility for confirming or rejecting the delivery. | **Application code**, using `Channel` and `deliveryTag`. |
| `NONE` | Broker is told deliveries **need no acknowledgement** (RabbitMQ `autoAck/noAck`). | No consumer ACK; risks losing deliveries if handler fails. |

Note: Spring's `AcknowledgeMode.AUTO` is **not RabbitMQ auto-ack**. Both contain "auto", yet Spring AUTO means **the container sends ACK after processing**, whereas RabbitMQ auto-ack corresponds to `AcknowledgeMode.NONE`.

To call `channel.basicAck`, `basicNack`, or `basicReject` directly inside `@RabbitListener`, you must pick `MANUAL`. Leaving the container on `AUTO` while also sending manual ACKs causes **double acknowledgement**: the broker receives a second ACK for an already-settled tag, returns `unknown delivery tag`, and closes the channel.

### 6.1. Configuring MANUAL directly on `@RabbitListener`

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
        queues = "orders.ack.work.q",
        ackMode = "MANUAL",
        concurrency = "1")
public void onMessage(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    // After executing business processing successfully:
    channel.basicAck(tag, false);
}
```

This snippet illustrates **method syntax only**. The `orders.ack.work.q` queue must exist; add business logic and exception handling so messages aren't ACKed before DB commits. In Spring, `MessageProperties.getDeliveryTag()` holds the delivery metadata; alternatively, inject the tag with `@Header(AmqpHeaders.DELIVERY_TAG)`.

You can also configure the ACK mode on a dedicated factory:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualAckListenerConfig {

    @Bean("manualAckListenerFactory")
    SimpleRabbitListenerContainerFactory manualAckListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(1);
        return factory;
    }
}
```

Setting `containerFactory="manualAckListenerFactory"` on the annotation makes the listener inherit that factory's settings. If `ackMode="MANUAL"` is also set on the annotation, the endpoint setting overrides the factory's ACK mode (in Spring AMQP versions supporting this attribute).

You don't need a custom factory if Spring Boot's auto-configuration suffices and you want a global policy:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

This is an **alternative** to creating a dedicated factory; ensure you know exactly which factory each listener uses. Prefetch bounds how many deliveries can remain outstanding, yet does not configure timeouts, retries, or business transaction guarantees.

## 7. Hands-on topology with a work queue and dead-letter queue

We'll create a direct exchange receiving events, a work queue, a DLX, and a DLQ to observe what happens when `requeue=false`. For readability, everything lives in **the same virtual host**.

```mermaid
flowchart LR
    P["RabbitTemplate"] -->|"order.ack"| E["orders.ack.events<br/>Direct exchange"]
    E --> W["orders.ack.work.q<br/>Work queue"]
    W --> C["@RabbitListener MANUAL"]
    C -->|"basicAck"| OK["Delivery completed"]
    C -->|"basicNack(..., false, true)"| W
    C -->|"basicReject(tag, false) or<br/>basicNack(tag, false, false)"| DX["orders.ack.dlx"]
    DX -->|"order.failed"| DQ["orders.ack.dlq"]
```

### 7.1. Spring beans declaring exchange, queue, and binding

```java
package com.example.ack;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AckTopology {
    public static final String EXCHANGE = "orders.ack.events";
    public static final String WORK_QUEUE = "orders.ack.work.q";
    public static final String WORK_KEY = "order.ack";
    public static final String DLX = "orders.ack.dlx";
    public static final String DLQ = "orders.ack.dlq";
    public static final String DEAD_KEY = "order.failed";

    @Bean
    DirectExchange ackExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange ackDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ackWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue ackDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ackWorkBinding(
            @Qualifier("ackWorkQueue") Queue queue,
            @Qualifier("ackExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(WORK_KEY);
    }

    @Bean
    Binding ackDeadLetterBinding(
            @Qualifier("ackDeadLetterQueue") Queue queue,
            @Qualifier("ackDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

`@Qualifier` is essential here because there are **two `Queue` beans and two `DirectExchange` beans**. Injecting solely by type without qualifiers causes dependency ambiguity in Spring.

With `spring-boot-starter-amqp` in Spring Boot 3.x or the matching RabbitMQ AMQP 0-9-1 starter in newer Spring Boot versions, `RabbitAdmin` declares these beans when a connection is established. Defining beans alone **does not guarantee** topology is live on the broker. If a queue already exists with mismatched arguments, RabbitMQ returns `PRECONDITION_FAILED`; never delete production queues just to retry.

**Operational note:** `x-dead-letter-exchange` and `x-dead-letter-routing-key` can also be managed via RabbitMQ policies, avoiding hardcoding topology in app code when ops manages infrastructure separately. The example uses `QueueBuilder` so learners clearly see the DLX/DLQ link.

### 7.2. Publisher sending test messages

```java
package com.example.ack;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class AckDemoPublisher {
    private final RabbitTemplate rabbitTemplate;

    public AckDemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String eventId, String body) {
        rabbitTemplate.convertAndSend(
                AckTopology.EXCHANGE,
                AckTopology.WORK_KEY,
                body,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setHeader("eventId", eventId);
                    return message;
                });
    }
}
```

The publisher doesn't need to know whether consumers use AUTO or MANUAL ACK; it publishes to the exchange and the broker routes via bindings. Application-supplied `messageId` and `eventId` headers help consumers/ops correlate events across redeliveries, yet they are **not** the `deliveryTag` used for ACKing.

## 8. Spring AMQP consumer: defaulting to per-delivery ACK/NACK

Here is a manual ACK template prioritizing **safety and readability** over batch optimization:

```java
package com.example.ack;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AckDemoConsumer {

    @RabbitListener(
            id = "ackDemoConsumer",
            queues = AckTopology.WORK_QUEUE,
            ackMode = "MANUAL",
            concurrency = "1")
    public void handle(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();
        boolean redelivered = message.getMessageProperties().isRedelivered();
        String body = new String(message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
                "eventId=%s tag=%d redelivered=%s body=%s%n",
                eventId, tag, redelivered, body);

        try {
            processBusiness(body);
        } catch (IllegalArgumentException invalidPayload) {
            // Data error: send to DLX/DLQ (if configured).
            channel.basicReject(tag, false);
            return;
        } catch (RuntimeException processingFailure) {
            // Example: error not immediately recoverable -> route to DLQ
            // for diagnostics / supervised retry, avoiding infinite requeue.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK ONLY when business processing succeeds.
        channel.basicAck(tag, false);
    }

    private void processBusiness(String body) {
        if (body.startsWith("invalid:")) {
            throw new IllegalArgumentException("Unsupported payload");
        }
        if (body.startsWith("failed:")) {
            throw new IllegalStateException("Simulated processing failure");
        }
        // Real app: validate, update DB, and enforce idempotency in a transaction.
    }
}
```

In this example:

1. `ackMode="MANUAL"` lets the application explicitly ACK/NACK; the container does not send a success ACK on the handler's behalf.
2. `basicAck(tag, false)` confirms only the current delivery once `processBusiness` completes.
3. `basicReject(tag, false)` and `basicNack(tag, false, false)` reject **one delivery** and rely on the DLX to retain failures; without a valid DLX on the queue, messages can be discarded.
4. `basicAck` sits **outside the business `try/catch`**, avoiding accidentally calling NACK if `basicAck` itself throws `IOException`.
5. The same `eventId` can appear multiple times if the broker redelivers after a failure; the application must use transactions/idempotency to prevent repeating business work.

This sample uses `System.out.printf` and `startsWith` checks purely for illustration, not production validation or error handling. Real systems need structured logging, schema validation, retry policies, DLQ alerting, and failure handling if reject/NACK itself fails to send.

### 8.1. If you genuinely want to requeue a delivery

In a **recoverable transient error** branch, you can replace the non-requeuing NACK with:

```java
channel.basicNack(tag, false, true);
// tag: current delivery
// multiple=false: does not affect other deliveries
// requeue=true: broker can redeliver the message
```

However, **never use this directly as an infinite retry strategy**. If the same body consistently throws an exception, the consumer will loop receive → NACK → requeue → receive nonstop. In production, use bounded retries with backoff/delays and a DLQ, factoring in quorum queue delivery-limit behavior for your broker version.

## 9. When is `multiple=true` actually safe?

Batch ACKs save `basic.ack` network frames, yet are valid only when **all covered deliveries have been processed and committed successfully**.

A straightforward case: the app explicitly pulls **two** messages from a **fresh channel with no other outstanding deliveries**, processes both **sequentially**, and ACKs up to the second message's tag.

```java
package com.example.ack;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public final class BulkAckProbe {

    public static void consumeTwoForDemo(ConnectionFactory nativeFactory)
            throws Exception {
        try (Connection connection = nativeFactory.newConnection();
             Channel channel = connection.createChannel()) {

            // Run only on a test queue with other @RabbitListeners stopped
            // so at least two messages are guaranteed waiting.
            GetResponse first = channel.basicGet(
                    AckTopology.WORK_QUEUE, false);
            GetResponse second = channel.basicGet(
                    AckTopology.WORK_QUEUE, false);

            if (first == null || second == null) {
                // Closing the channel requeues unacked deliveries.
                throw new IllegalStateException("Need two test messages");
            }

            process(first);
            process(second);

            // Safe only because both finished on this dedicated channel.
            long lastTag = second.getEnvelope().getDeliveryTag();
            channel.basicAck(lastTag, true);
        }
    }

    private static void process(GetResponse delivery) {
        String text = new String(
                delivery.getBody(), StandardCharsets.UTF_8);
        System.out.println("Processed in demo: " + text);
        // Real app needs business commit and idempotency here.
    }
}
```

This uses the **raw RabbitMQ Java Client** so the outstanding delivery set on **one channel** is easy to see. It does not use a Spring listener container, though it consumes from the queue created by Spring's topology. Do not run it concurrently with `AckDemoConsumer` when verifying pulling two messages; another active consumer could grab messages first.

This snippet is not production business code: `process` just prints logs. For real batch ACKs, ensure **every business transaction committed**, track the exact unacked set, and handle failures between steps. If message 1 succeeds yet message 2 throws an exception, closing the channel requeues both; **idempotency** must handle replaying the first message cleanly.

### 9.1. Never use `multiple=true` when async completions arrive out of order

Suppose a listener receives tags `71`, `72`, and `73` and dispatches them to three async tasks. Tags 72 and 73 finish first while 71 is still running:

| Tag | Business state | Safe to call `basicAck(tag, false)`? | Safe to call `basicAck(73, true)`? |
|---|---|---|---|
| 71 | In progress | No | **No** — would wrongly ACK 71 |
| 72 | Committed | Yes | Unsafe while 71 remains outstanding |
| 73 | Committed | Yes | Unsafe while 71 remains outstanding |

If using `CompletableFuture`, Reactor, or worker pools, consider the async ACK mechanisms Spring AMQP supports for your listener type. Never send ACKs from multiple threads on **the same `Channel`** without synchronization; the risk isn't just `multiple`, but also thread safety, channel lifetimes, and whether the handler still owns the delivery when the callback completes.

**Beginner recommendation:** use `multiple=false` one delivery at a time, and optimize only once benchmarks prove ACK frames are a bottleneck. If the Spring container runs in `AUTO` with internal ACK batching, **do not manually issue extra ACKs** to "optimize" outside the framework.

## 10. Prefetch, batch ACK, and impact on remaining deliveries

**Prefetch** limits how many **unacked** deliveries can be pushed ahead to a consumer. In RabbitMQ, QoS can apply per consumer; check queue type and settings when multiple consumers/channels exist.

Suppose a consumer has `prefetch=4` and currently holds unacked tags 81, 82, 83, and 84:

```text
Broker → Consumer: 81, 82, 83, 84
Unacked window = 4/4 (prefetch reached)

basicAck(83, false)
→ only tag 83 is released
→ 81, 82, 84 stay unacked
→ broker can deliver one more message

basicAck(84, true) (later, assuming 81/82/84 all completed)
→ ACKs outstanding tags up to 84
→ broker opens multiple new delivery slots
```

The second call is **valid only** once 81, 82, and 84 have all finished. Batch ACKs free multiple prefetch slots at once, yet ACKing too early trades safety for throughput.

| Setting | Effect | What to avoid |
|---|---|---|
| Low prefetch, e.g., 1 | Few outstanding deliveries; easy to reason about ACK and redelivery. | Can hurt throughput on fast processing over high network latency. |
| Moderate prefetch, e.g., 10–50 | Pipelines multiple deliveries; fits typical moderate workloads. | Account for memory and how many messages redeliver on channel loss. |
| Very high prefetch | Broker pushes many deliveries ahead of ACKs. | Inflates unacked count, consumes memory, hurts fair dispatch, and amplifies channel-loss impact. |
| Batch ACK | Reduces ACK frames. | Never ACK unfinished deliveries or accidentally batch NACK. |

In **SimpleMessageListenerContainer**, `batchSize` can govern how the container groups acknowledgements in `AUTO` depending on mode. In **DirectMessageListenerContainer**, options like `messagesPerAck` / `ackTimeout` can batch ACKs by count or time when supported. These are **container-managed** mechanisms, not an invitation for `MANUAL` handlers to call `basicAck(..., true)` recklessly.

**Distinguish three levels:** (1) prefetch caps unacked deliveries; (2) ACK batching saves frames; (3) batch listeners deliver multiple payloads in one handler call. These three are **not synonymous**. A handler taking a single `String` can run in a container that batches ACKs; conversely, a handler taking a list does not automatically share the transaction/ACK semantics you assume.

## 11. ACK does not mean business transactions are safe

Suppose a consumer receives event `evt-900` and needs to update a database. These two orderings carry very different risks:

### 11.1. ACK first, commit DB later — high risk of losing work

```text
Receive(tag=91)
→ basicAck(91, false)
→ UPDATE database
→ Process crashes before DB commit
```

The broker already received the ACK, so it **will not redeliver delivery 91**. The DB never committed and work is lost. Never ACK before business work completes.

### 11.2. Commit DB first, ACK later — possible duplicate processing

```text
Receive(tag=92)
→ UPDATE database + COMMIT
→ Connection crashes before basicAck
→ Broker requeues unacked delivery
→ Another consumer receives the same eventId again
```

This order guards against **losing work**, at the cost of risking **applying business logic twice** unless the consumer is idempotent. Use a stable event ID:

```sql
-- Illustrative schema: same transaction as business update.
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

-- Within one DB transaction:
-- 1. INSERT event_id (if it already exists, treat event as processed).
-- 2. If INSERT succeeded, update business state.
-- 3. COMMIT transaction.
-- 4. Only then ACK delivery on the exact channel.
```

`eventId` is the business key; `deliveryTag` must **never** serve as an idempotency key because it changes across deliveries and channels. If two consumers receive the same eventId, the unique constraint/transaction must ensure business side effects execute once.

### 11.3. `channelTransacted` and database transactions

Spring AMQP supports channel transactions and integration with Spring transaction managers in appropriate setups. Yet `@Transactional` on the DB **does not automatically combine a DB commit and RabbitMQ ACK into an atomic distributed transaction**. When strict consistency between data and events is required, understand local transaction limits, post-commit ACK, publisher confirms, and/or transactional outbox/inbox patterns.

Specifically, when a channel is transacted, ACK/NACK may need to be **committed on the AMQP channel** alongside the DB transaction for the broker to apply it. Never mix manual `basicAck`/`txCommit` with a container transaction manager unless you know who owns lifecycle and commits.

## 12. Consumer ACK differs from publisher confirm despite similar method names

AMQP 0-9-1 includes both publisher confirms and consumer acknowledgements, both using the protocol method names `basic.ack`/`basic.nack` in distinct contexts:

| Mechanism | Sender of signal | What does it confirm? | Which tag/sequence? |
|---|---|---|---|
| **Consumer ACK** | Consumer → broker | Consumer accepted **a received delivery**. | `deliveryTag` of the **consuming channel**. |
| **Publisher confirm** | Broker → publisher | Broker processed/confirmed the **publish**. | Publish sequence on the **publishing channel**. |
| **Publisher return** | Broker → publisher | Message could not be routed when mandatory/returns apply. | Return info with exchange/routing key/reply code; not a consumer delivery tag. |

A publisher confirm ACK **does not prove consumer ACK**. Nor does a consumer ACK give the publisher confirmation for individual business executions. To build a reliable async system, combine:

- Publisher confirms and returns to verify sending and routing.
- Durable queues with appropriate retry/dead-letter policies.
- Properly scoped consumer ACK/NACK, post-DB-commit settlement, and idempotency.
- Logging/metrics/tracing keyed by stable `eventId` and correlation IDs.

Never copy a consumer's delivery tag into a publisher's `CorrelationData` expecting the broker to treat them as the same ID; they live in **two independent numbering spaces**.

## 13. Observing effects on other deliveries

RabbitMQ Management UI and metrics expose these state transitions:

| Metric/state | How to read it when testing `multiple` or `requeue` |
|---|---|
| `messages_ready` | Messages ready to be delivered. On requeue, this **can rise**, though it drops fast if another consumer picks it up immediately. |
| `messages_unacknowledged` | Deliveries dispatched awaiting ACK/NACK/Reject. `basicAck(tag, true)` can drop **multiple** unacked entries at once. |
| Consumer count | Active registered consumers; explains why requeued messages may jump to a different consumer. |
| Delivery / acknowledgement rate | Tracks delivery and ACK throughput, highlighting changes when batching acknowledgements. |
| Redelivery rate | Rises when messages resend; points to consumer errors or requeue loops. |
| Dead-letter rate / DLQ depth | Shows non-requeued messages entering the error path when DLX/DLQ topology is valid. |
| Channel state and exceptions | Surfaces `PRECONDITION_FAILED - unknown delivery tag` from duplicate or wrong-channel ACKs. |
| Tracing/logs `eventId` + tag + queue | Distinguishes redeliveries of the same event from separate deliveries. |

Example RabbitMQ CLI commands where permitted:

```bash
rabbitmqctl -p / list_queues name consumers messages_ready messages_unacknowledged
rabbitmqctl -p / list_consumers
```

Be sure to specify **the right virtual host**. Supported fields vary across RabbitMQ versions; run `rabbitmqctl help list_queues` or `rabbitmqctl help list_consumers` on the target broker if needed.

**Note:** with fast consumers, `ready` may stay at 0 even after `requeue=true` because the broker immediately dispatches the message again. Don't rely on a single snapshot; check redelivery rates, message IDs, and timestamped logs.

### 13.1. A scenario verifiable through logs

Suppose event `evt-901` is delivered initially:

```text
eventId=evt-901 channel=A deliveryTag=15 redelivered=false
→ basicNack(15, false, true)

eventId=evt-901 channel=B deliveryTag=8 redelivered=true
→ processing succeeds → basicAck(8, false)
```

The second `deliveryTag` **does not have to be larger than the first** because channel B has its own counter. `eventId` remains unchanged as provided by the producer, while delivery tag, consumer tag, and channel can all change. To count actual processing attempts in your application, build dedicated metrics/tracking; the redelivered flag is not a reliable counter for that.

## 14. Troubleshooting: common `multiple` and `requeue` bugs

| Symptom | Possible cause | Resolution |
|---|---|---|
| Message "vanishes" while its handler is still running | Another handler called `basicAck(laterTag, true)` and accidentally ACKed the in-flight delivery. | Use `multiple=false` when completing out of order; batch ACK only after all prior tags commit. |
| Successfully processed messages get redelivered | `basicNack(laterTag, true, true)` swept in unacked successful deliveries. | NACK only the failing delivery (`multiple=false`) and ACK committed ones. |
| Multiple queues affected by one batch command | Two consumers share a channel; `multiple=true` does not filter by queue. | Inspect actual channel sharing; batch operates on channel-wide outstanding tags, not queue names. |
| `PRECONDITION_FAILED - unknown delivery tag` | Double ACK, wrong channel, manual ACK inside AUTO container, or non-outstanding tag. | Pick a single ACK owner, use the right channel, never repeat ACK/NACK. |
| Listener in `MANUAL` mode sees unacked grow endlessly | Code misses ACK/NACK on a branch, or async future/callback never finishes. | Ensure every path settles the delivery; audit exception paths and timeouts. |
| Queue keeps receiving the exact same message nonstop | Permanent error yet consumer keeps calling `NACK requeue=true`. | Cap retries, add backoff, reject without requeue, and configure DLQ. |
| Called `NACK requeue=false` yet DLQ stays empty | Missing DLX, wrong binding, wrong vhost, missing DLQ, or insufficient permissions. | Verify dead-letter exchange/routing key and actual route. |
| Messages redeliver after broker restart | Channel/connection closed while deliveries were unacked. | Expect redelivery, enforce idempotency, commit DB before ACK. |
| Raising prefetch doesn't boost throughput | Downstream DB/API is slow; deliveries simply pile up unacked. | Measure business latency, threads, and DB pool; tune concurrency/prefetch from data. |
| Quorum queue poison message doesn't enter DLQ as expected | Relying on delivery limit with `basic.nack` which doesn't increment in RabbitMQ 4.3+, or using batch nack. | Check version and command semantics; use `basic.reject` where appropriate, bounded retries, and DLQ. |
| Logs show ACK yet DB data is missing | Code ACKed before commit, or transaction rolled back after ACK. | Commit business state before ACK; never assume AMQP ACK and DB transactions are atomic. |
| Broker returns publisher confirm ACK yet consumer hasn't ACKed | Confusing publisher confirm with consumer acknowledgement. | Monitor publish, routing, and consumption as three separate layers. |

For complex incidents, investigate in order: **did the message reach the queue → which consumer received it → is it still unacked → which ACK/NACK command ran on which channel → what happened in DB/DLX**. Switching container types or raising prefetch will not cure an overly broad ACK bug.

## 15. Step-by-step hands-on exercises

**Exercise 1 — Single-delivery ACK.** Create `AckTopology` and run `AckDemoConsumer`. Send two valid events via `AckDemoPublisher`, watching the listener call `basicAck(tag, false)` each time. Explain why `deliveryTag` increases across the two events on one channel yet can reset after the connection is recreated.

**Exercise 2 — Spotting an overly broad ACK.** On an isolated test channel, receive four deliveries (41–44 or their actual tags). Simulate 41 unfinished and 42–43 completed. Before running, predict what `basicAck(43, true)` will do. **Never use production data.** Fix it by individually ACKing 42 and 43 while keeping 41 outstanding until finished.

**Exercise 3 — Batch NACK affecting other deliveries.** Receive three deliveries on a test channel; suppose the first committed to the DB yet hasn't ACKed, and the second errors out. Compare `basicNack(secondTag, true, true)` against `basicNack(secondTag, false, true)` and note which messages the broker can redeliver.

**Exercise 4 — `multiple=false, requeue=true`.** Temporarily adjust the test consumer to call `basicNack(tag, false, true)` once for a `retry-once` message that recovers on the second try. Enforce an attempt cap in app code and ACK on success. Observe `redelivered` and explain why schema-invalid data should never requeue infinitely.

**Exercise 5 — Reject without requeue and DLQ.** Send `invalid:evt-001` to the work queue from section 7. Have the consumer call `basicReject(tag, false)`. Verify `orders.ack.dlq` receives the message when DLX topology is complete; inspect the `x-death` headers on the message in the DLQ. Distinguish dead-lettering from publisher returns.

**Exercise 6 — NACK without requeue.** Send `failed:evt-002`. Have the consumer call `basicNack(tag, false, false)`. Compare with Exercise 5: both can reach the DLQ, yet use different protocol commands. Read your broker version's quorum queue docs before assuming delivery-limit counter behavior.

**Exercise 7 — Verifying the prefetch window.** Set `prefetch=2` on a test listener and block processing of two deliveries before ACKing. Verify the broker stops pushing a third delivery to that consumer until an unacked slot frees up. Try `basicAck(firstTag, false)` and watch another delivery arrive. Never run this on a live business queue.

**Exercise 8 — Double ACK.** On a test broker, intentionally ACK the same tag a second time after already ACKing it. Observe the channel error and `unknown delivery tag`; fix the code so **each delivery has a single settlement owner**, never ACKing in both the listener and an AUTO container.

**Exercise 9 — Channel lost after DB commit.** Insert an `eventId` into `processed_events` inside the same transaction as data updates, then deliberately drop the connection before ACK. Verify the same event ID redelivers, yet the unique constraint/idempotency blocks duplicate business side effects. ACK the new delivery after confirming data committed.

**Exercise 10 — Quorum queue version differences.** On a test broker whose version you know and where you can create quorum queues, configure a delivery limit and DLX. Test retries via individual `basic.nack` and `basic.reject`, then cumulative `basic.nack(multiple=true)`. Compare against **RabbitMQ 4.2/4.3+** docs for your running version; record counters, redeliveries, and when messages move to the DLQ. Never apply results mechanically across different broker versions.

## 16. Self-assessment questions

1. **Does `basicAck(tag, true)` ACK only the message with that tag?** No. It ACKs **all still-unacked deliveries with tags up to and including that tag on the same channel**.
2. **Does `multiple=true` specify how many messages to ACK/NACK?** No. It is a boolean flag selecting a cumulative range by delivery tag.
3. **Does `basicReject` have a `multiple` parameter?** No. It rejects strictly one delivery; `basicNack` supports batching.
4. **Does `basicNack(43, true, true)` affect tag 44?** No, if 44 follows 43 on the same channel; however, all still-unacked tags ≤ 43 are selected.
5. **Can two consumers sharing a channel affect each other during a batch ACK?** Yes. `multiple` does not filter by consumer or queue.
6. **If tag 53 finished while tag 51 is still running, is it safe to call `basicAck(53, true)`?** No. Either ACK individually or wait until every delivery up to 53 completes.
7. **Does `requeue=true` guarantee immediate redelivery to the exact same consumer?** No. Another consumer may receive it, and queue position/ordering can shift.
8. **Does `requeue=false` create a DLQ automatically?** No. The broker routes via DLX only when validly configured; otherwise the message may be dropped.
9. **Why shouldn't you `NACK requeue=true` infinitely for malformed JSON?** Because bad data won't fix itself, creating a resource-draining redelivery loop.
10. **Is Spring `AcknowledgeMode.AUTO` equivalent to RabbitMQ no-ack?** No. The Spring container ACKs after processing; `AcknowledgeMode.NONE` is broker no-ack.
11. **Why does `@RabbitListener(ackMode="MANUAL")` require `Channel`?** To send `basicAck/basicNack/basicReject` on the exact channel that received the delivery.
12. **Can `deliveryTag` be stored in the DB to prevent duplicates?** No. Tags are channel-scoped and change across redeliveries.
13. **Does committing DB before ACK guarantee exactly-once?** No. Redelivery can still happen after commit and before ACK; business IDs and idempotency are needed.
14. **Are publisher confirms and consumer ACKs the same thing?** No. Confirms verify the broker accepted a publish; consumer ACKs verify a consumer settled a delivery.
15. **What is important to watch out for when using `basic.nack` with quorum queues in RabbitMQ 4.3+?** Per current docs, requeuing via `basic.nack` no longer increments the delivery-limit counter as before; you cannot rely solely on it to prevent infinite poison-message loops.
16. **When is `basicAck(lastTag, true)` appropriate?** When all outstanding deliveries up to `lastTag` **on that channel** have safely processed/committed and the app coordinates ACK order.

**Key takeaway:** `multiple` governs **the scope of outstanding deliveries on the same channel**; `requeue` governs **whether a NACKed/Rejected delivery returns to the queue or routes to DLX/discard**. Miscombining these two flags can ACK unfinished work or requeue an entire batch of already-succeeded messages. In Spring AMQP, prefer **`MANUAL` + `multiple=false` for per-event processing**, ACK after business commit, bound retries, configure DLQs, and enforce idempotency. Use cumulative ACKs only when you tightly control the full set of covered deliveries.

### References

- RabbitMQ — [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).
- RabbitMQ — [Negative Acknowledgements](https://www.rabbitmq.com/docs/nack).
- RabbitMQ — [Quorum Queues and Delivery Limit](https://www.rabbitmq.com/docs/quorum-queues).
- RabbitMQ — [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
- RabbitMQ — [Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch).
- Spring AMQP — [Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html).
- Spring AMQP — [Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html).
- Spring AMQP — [Resilience and Recovering From Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html).
