# `basic.ack`, `basic.nack`, and the `multiple` Flag in Publisher Confirms

A publisher sends a message to RabbitMQ via `basic.publish`, yet the Java method returning without exception **does not prove the broker processed that publish**. Publisher confirmations (*publisher confirms*) let the broker report back the outcomes of messages published on an AMQP channel. Two central signals are **`basic.ack`** and **`basic.nack`**; both carry a **delivery tag** and a **`multiple` flag**. Misunderstanding `multiple` can cause an application to falsely mark batches of messages as succeeded, miss retrying events, or trigger hard-to-control duplicates.

This lesson belongs to the **Publisher Confirms** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. It connects publisher confirms with exchange–queue–binding routing, Java/Spring AMQP applications, consumer acknowledgements, retries/dead-lettering, quorum queues, load limiting, security, and RabbitMQ cluster operations.

After this lesson, you can:

- Distinguish **publisher `basic.ack/basic.nack`** from **consumer `basic.ack/basic.nack`**, despite sharing method names.
- Explain **publisher sequence numbers**, **channel** scope, `deliveryTag` meaning, and `multiple=false/true`.
- Accurately calculate which messages are settled when single and cumulative ACKs/NACKs arrive interleaved.
- Write a Java Client using **asynchronous publisher confirms** and a `ConcurrentSkipListMap` to manage unconfirmed publishes.
- Understand how Spring AMQP maps confirms onto `CorrelationData` instead of forcing business code to handle `multiple` manually.
- Separate **confirm ACK**, **mandatory return**, **indeterminate publish outcomes**, **consumer ACK**, and business results.
- Design retry/outbox/idempotency flows, monitor confirm latency, and handle connection/channel failures without losing events.

## 1. Where Do Publisher Confirms Sit in the Message Path?

A publisher calls `basic.publish(exchange, routingKey, ...)`. The exchange routes by exchange type and bindings; a message may reach one queue, multiple queues, or no queue at all. When **confirm mode** is enabled on the channel, the broker uses `basic.ack` or `basic.nack` to report **publish** processing results to the client.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>R: confirm.select
    R-->>P: confirm.select-ok
    P->>R: basic.publish(seq=1)
    R->>Q: Exchange routes message
    R-->>P: basic.ack(tag=1, multiple=false)
    Q->>C: basic.deliver(message)
    C-->>R: basic.ack(consumer delivery tag)
```

**The two `basic.ack` arrows in the diagram do not mean the same thing**:

- **Broker → publisher:** `basic.ack` in confirm mode indicates the broker confirmed one or more publishes on the **publisher channel**.
- **Consumer → broker:** `basic.ack` in manual acknowledgement mode confirms a delivery processed by the consumer on the **consumer channel**.

A publish confirm signal **is not a notification that the consumer read, committed to a DB, or ACKed the message**. The two confirmation streams are independent; never assume a publisher sequence number equals a consumer delivery tag.

### Three Outcome Layers to Keep Separate

| Layer | Mechanism | What Does It Tell You? | What Does It Not Prove? |
| --- | --- | --- | --- |
| **Routing** | Exchange, bindings, `mandatory`, and `basic.return` | Whether the message had a path to a queue per broker rules | Consumer processed it |
| **Publish confirmation** | Publisher confirm `basic.ack/basic.nack` | Broker reports publish processing outcome on the channel | That it was always routed, or that a business transaction succeeded |
| **Delivery confirmation** | Consumer `basic.ack/basic.nack/basic.reject` | A delivery on one queue was acknowledged/rejected by a consumer | Other queues/consumers completed |

A publish **routed to no queue** can still receive a **publisher confirm ACK** once the broker processes the publish according to its rules. If you need to detect this, enable `mandatory=true` and monitor `basic.return` or an alternate routing mechanism such as an alternate exchange, rather than checking ACKs alone.

## 2. Enabling Confirm Mode with `confirm.select`

Publisher confirms are a RabbitMQ extension over AMQP 0-9-1. The client enables them **per channel** using `confirm.select`; RabbitMQ responds with `confirm.select-ok`. In Java Client:

```java
try (Channel channel = connection.createChannel()) {
    channel.confirmSelect();
    channel.basicPublish(
            "orders.events", "orders.created",
            true, properties, body);
    // Next, wait for confirm or use callbacks.
}
```

**Call `confirmSelect()` before publishing messages you want to track.** Each channel with confirms enabled maintains a **publish sequence number series**, starting at 1 and incrementing with each publish on that channel. The client can read **the sequence number of the next publish** before calling `basicPublish`:

```java
long seq = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, mandatory, props, body);
```

`seq` is not sent in the body or properties; it is a sequence counter tracked by client and broker **within confirm mode on that channel**. It is not a global event ID, must not be saved as a business key, and is not stable after opening a different channel.

### The Channel Is a Critical Boundary

Suppose:

```text
Channel A (confirm mode):
    publish sequence: 1, 2, 3, 4 ...

Channel B (confirm mode):
    publish sequence: 1, 2, 3, 4 ...
```

When the broker sends `basic.ack(deliveryTag=3, multiple=true)` **on channel A**, it **only** confirms publishes within channel A's scope. It never touches publishes with seq 1–3 on channel B, even though the sequence numbers overlap.

Therefore, in multi-channel systems, the pending publish lookup key must be **(channel identity, sequence number)**, or each channel must own a separate pending map. Never store all sequences in a single shared map keyed only by `long` across multiple channels.

### `waitForConfirms` Does Not Change ACK/NACK Semantics

The Java Client provides synchronous APIs `waitForConfirms(...)` and `waitForConfirmsOrDie(...)` to wait on unconfirmed publishes on a channel. These APIs **aggregate results** for simpler calling code; at the protocol level, the broker still sends `basic.ack` or `basic.nack` with delivery tags and `multiple`.

For high throughput, avoid waiting for a confirm **after every single publish** unless specifically warranted: waiting one network round-trip per message yields much lower throughput than **batching** or **asynchronous callbacks**.

## 3. What Does a Publisher `basic.ack` Mean?

When the broker emits `basic.ack` in confirm mode, it confirms the publish or set of publishes indicated by `deliveryTag` and `multiple`. The broker has completed the work required to **accept the publish** under the exchange/queue semantics and durability characteristics involved.

For messages routed to durable queues, confirms tie into the queue type's persistence/replication mechanics. For quorum queues, confirmation is tied to quorum/consensus. **Do not infer that every confirm ACK carries identical latency or durability regardless of queue type**, and do not infer that ACK means the consumer finished processing.

Examples:

```text
basic.ack(deliveryTag=7, multiple=false)
=> Confirms the publish with sequence number 7 on that channel.

basic.ack(deliveryTag=7, multiple=true)
=> Confirms all UNCONFIRMED publishes
   with sequence number <= 7 on that channel.
```

With `multiple=true`, the scope is the **prefix of unsettled publishes**, not every number across all channels or messages at consumers. Sequences already settled by earlier confirms **must not be "confirmed a second time" at the application level**.

### `basic.ack` Does Not Confirm Successful Routing

Suppose topic exchange `orders.events` only has binding `orders.created`. A publisher sends `orders.cancelled` to that existing exchange:

- `mandatory=false`: the broker may drop the unroutable message and **still send a confirm ACK**.
- `mandatory=true`: the broker may send `basic.return(312 NO_ROUTE)` and then **confirm ACK** the publish.
- If an alternate exchange routes it to another queue, return behavior depends on the final routing result.

To mark an event "reached at least one queue," you must handle **both returns and confirms**, not ACKs alone.

## 4. What Does a Publisher `basic.nack` Mean?

In confirm mode, `basic.nack` signals that **the broker could not confirm successful processing of the publish**. It is relatively rare in normal operation, but can occur when the broker encounters internal issues in message handling. Publishers should treat NACK as a **negative outcome of a publish attempt**, record the cause/metrics, and retry in a controlled manner.

```text
basic.nack(deliveryTag=12, multiple=false)
=> Publish seq 12 is NACKed.

basic.nack(deliveryTag=12, multiple=true)
=> All publishes still PENDING with seq <= 12 on the channel are NACKed.
```

**Do not confuse with consumer NACK:**

| Aspect | Publisher Confirm NACK | Consumer NACK |
| --- | --- | --- |
| Signal direction | **Broker → publisher** | **Consumer → broker** |
| Target | Publish attempt on publisher channel | Delivery on consumer channel |
| `deliveryTag` | Publish sequence number | Delivery tag of the delivered message |
| `multiple=true` | Applies to pending publishes with seq ≤ tag | Applies to unACKed deliveries on the channel up to tag |
| `requeue` | **No requeue field in publisher NACK** | Can pass `requeue=true/false` |
| Consequence | Publisher must classify/retry/reconcile | Broker requeues or dead-letters/drops delivery per config |

Never write logic assuming "on publisher NACK, the broker automatically moves the message to a DLQ," because dead-lettering typically originates **from a queue** upon dead-letter conditions. If a publisher receives a NACK and the event must be resent, retaining and retrying the **publish intent** is the producer/outbox's responsibility.

## 5. `multiple=false` and `multiple=true`: Mechanical Evaluation

In both publisher `basic.ack` and publisher `basic.nack`, the `multiple` flag defines the sequence number range affected.

| `multiple` | Meaning | Example when `deliveryTag=5` |
| --- | --- | --- |
| `false` | Outcome for **publish seq 5 only** | Mark `pending[5]` as ACK or NACK |
| `true` | Outcome for **all still-pending publishes with seq ≤ 5** on the channel | Settle `pending[1..5]`, skipping previously confirmed seqs |

**Be careful with the word "all":** this means **all unconfirmed publishes within the channel's scope**, not all messages sent by the application, not all queues, and not publishes on any other channel.

### Example 1 — Simple Cumulative ACK

The client sends 5 publishes sequentially on one channel:

```text
Initial:
  seq:       1   2   3   4   5
  pending:   Y   Y   Y   Y   Y

Broker: basic.ack(tag=3, multiple=true)

After callback:
  seq:       1   2   3   4   5
  pending:   N   N   N   Y   Y
  result:   ACK ACK ACK  -   -
```

The client must not remove only `pending[3]`: seqs 1 and 2 were also ACKed. Forgetting to remove them causes pending counters to inflate artificially and triggers false timeouts/retries for events already confirmed by the broker.

### Example 2 — Individual ACK, Followed by Cumulative ACK

```text
Initial pending: {1, 2, 3, 4, 5, 6}

1) basic.ack(tag=4, multiple=false)
   => ACK seq 4 only
   Pending: {1, 2, 3, 5, 6}

2) basic.ack(tag=5, multiple=true)
   => ACK all still-pending seq <= 5
   => ACK seq 1, 2, 3, 5 (do not re-ACK seq 4)
   Pending: {6}

3) basic.ack(tag=6, multiple=false)
   => ACK seq 6
   Pending: {}
```

This is why a `ConcurrentSkipListMap` or suitable ordered map makes clearing prefixes of pending sequences fast and clean.

### Example 3 — Interleaved ACK and NACK

```text
Initial pending: {1, 2, 3, 4, 5, 6, 7}

basic.ack(tag=3, multiple=true)
=> confirmed: {1, 2, 3}
=> pending:   {4, 5, 6, 7}

basic.ack(tag=5, multiple=false)
=> additionally confirmed: {5}
=> pending:                {4, 6, 7}

basic.nack(tag=7, multiple=true)
=> nacked:  {4, 6, 7}
=> pending: {}

Total:
  ACKED = {1, 2, 3, 5}
  NACKED = {4, 6, 7}
```

The application must act strictly on **entries still pending** at callback time. Handling `NACK(tag 7, multiple=true)` by marking all of seq 1–7 as NACKed creates contradictions and resends already-ACKed events.

### Confirms Can Arrive Out of Expected Order

When the broker routes to multiple queues or across write/replication paths with differing latencies, confirms for individual publishes **need not arrive in exact publish order**. For example, seq 5 might be ACKed individually before seq 4 is confirmed. The `multiple=true` flag lets the broker batch confirmations for a ready prefix.

**Never implement a FIFO queue that blindly pops the head on any confirm.** Always read `deliveryTag` and `multiple` to pinpoint the exact pending entries settled.

## 6. Pending Map State Flow Diagram

```mermaid
flowchart TD
    PUB["Publisher calls basic.publish"] --> SEQ["Get seq and store pending[seq]"]
    SEQ --> WAIT["Wait for confirm callback or timeout"]
    WAIT --> ACK{"basic.ack?"}
    ACK -->|"Yes"| MULTI_A{"multiple?"}
    MULTI_A -->|"false"| ONEA["ACK exact pending[tag]"]
    MULTI_A -->|"true"| RANGEA["ACK all pending seq ≤ tag"]
    ACK -->|"No: basic.nack"| MULTI_N{"multiple?"}
    MULTI_N -->|"false"| ONEN["NACK exact pending[tag]"]
    MULTI_N -->|"true"| RANGEN["NACK all pending seq ≤ tag"]
    WAIT -->|"Connection loss / deadline"| UNKNOWN["UNKNOWN for unsettled entries"]
    ONEA --> DONE["Update outbox / metrics"]
    RANGEA --> DONE
    ONEN --> RETRY["Capped retry"]
    RANGEN --> RETRY
    UNKNOWN --> RETRY
```

The diagram intentionally separates **the outcome of one publish attempt** from **business event state**. An event may be resent if the outcome is UNKNOWN, while keeping its **event ID unchanged** so consumers recognize duplicates.

## 7. Java Client: Synchronous Example to Get Started

When throughput is low and you want to understand confirm mode first, you can send **one message** and wait synchronously:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class OneConfirmedPublish {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Demo uses default exchange and a pre-declared queue.
            channel.queueDeclare("publisher.confirm.demo", true, false, false, null);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("evt-1001")
                    .build();

            channel.confirmSelect();

            byte[] body = "{\"eventId\":\"evt-1001\"}"
                    .getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                    "", "publisher.confirm.demo", false, props, body);

            // Waits for all outstanding publishes on the channel, not just
            // one protocol-level publish method.
            channel.waitForConfirmsOrDie(5_000L);
            System.out.println("Broker has confirmed the publish attempt");
        }
    }
}
```

This is a minimal demo: it requires a test broker with an appropriate vhost/credentials. Queue `publisher.confirm.demo` is declared beforehand so routing via the default exchange is clear, yet the code uses `mandatory=false` and does not demonstrate returns. In real systems, use `mandatory=true` and a return callback or equivalent to detect unroutable messages. Confirm outcomes **do not prove a consumer committed**.

### Limitations of Per-Message Synchronous Waiting

Waiting individually after every publish severely limits publishes/second due to network round-trips and broker processing. An intermediate option is to **publish a batch** and call `waitForConfirmsOrDie(timeout)`:

```java
channel.confirmSelect();
for (JobEvent event : eventsInBatch) {
    channel.basicPublish(
            "orders.events", event.routingKey(), true,
            event.properties(), event.body());
}
channel.waitForConfirmsOrDie(5_000L);
```

`JobEvent` is a hypothetical application-defined type. With batch waits, on NACK or timeout, **it is not easy to tell which events succeeded from the aggregate call alone**; you need pending/attempt tracking to retry safely. Never assume retrying the entire batch produces "zero duplicates."

## 8. Java Client: Asynchronous Confirms and Handling `multiple` Properly

In high-throughput applications, track each publish by **sequence number**, register ACK/NACK callbacks, and store unsettled publishes in an ordered map. One option is `ConcurrentSkipListMap<Long, PendingPublish>` because you can iterate `headMap(tag, true)` for `multiple=true`.

The following example focuses cleanly on **confirm ACK/NACK**, running with a RabbitMQ Java Client version supporting `ConfirmCallback`. It keeps retry business logic out of the network callback; the callback only collects results. The goal is illustrating `multiple` accurately.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConfirmCallback;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AsyncPublisherConfirmsDemo {
    private static final class PendingPublish {
        final String eventId;
        PendingPublish(String eventId) { this.eventId = eventId; }
    }

    private static void complete(
            long tag,
            boolean multiple,
            String result,
            ConcurrentNavigableMap<Long, PendingPublish> pending,
            CountDownLatch resolved) {

        if (multiple) {
            // Process only STILL-PENDING entries with seq <= tag.
            ConcurrentNavigableMap<Long, PendingPublish> prefix =
                    pending.headMap(tag, true);

            for (Map.Entry<Long, PendingPublish> e : prefix.entrySet()) {
                // remove(key,value) prevents double-resolving an entry
                // under competing callbacks/races.
                if (pending.remove(e.getKey(), e.getValue())) {
                    System.out.printf("%s seq=%d eventId=%s%n",
                            result, e.getKey(), e.getValue().eventId);
                    resolved.countDown();
                }
            }
        } else {
            PendingPublish item = pending.remove(tag);
            if (item != null) {
                System.out.printf("%s seq=%d eventId=%s%n",
                        result, tag, item.eventId);
                resolved.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("async.confirms.demo", true, false, false, null);
            channel.confirmSelect();

            ConcurrentNavigableMap<Long, PendingPublish> pending =
                    new ConcurrentSkipListMap<>();

            List<String> eventIds = new ArrayList<>();
            for (int i = 1; i <= 10; i++) {
                eventIds.add("evt-demo-" + i);
            }
            CountDownLatch resolved = new CountDownLatch(eventIds.size());

            ConfirmCallback onAck = (tag, multiple) ->
                    complete(tag, multiple, "ACK", pending, resolved);
            ConfirmCallback onNack = (tag, multiple) ->
                    complete(tag, multiple, "NACK", pending, resolved);

            channel.addConfirmListener(onAck, onNack);

            // Demo: ONLY ONE thread publishes on this channel.
            for (String eventId : eventIds) {
                long seq = channel.getNextPublishSeqNo();
                pending.put(seq, new PendingPublish(eventId));

                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .deliveryMode(2)
                                .build();

                channel.basicPublish(
                        "", "async.confirms.demo", false, properties, body);
            }

            boolean allResolved = resolved.await(10, TimeUnit.SECONDS);
            if (!allResolved) {
                System.err.println("UNKNOWN: no result yet for "
                        + pending.size() + " publish(s)");
                // Production: keep unverified events in outbox.
                // Never assert pending events did not reach the broker.
            }
        }
    }
}
```

### Key Details to Note in the Example

1. `channel.confirmSelect()` is called **before publishing**.
2. `getNextPublishSeqNo()` is called **immediately before** `basicPublish` and stored in the `seq → eventId` mapping.
3. `ConfirmCallback` receives `deliveryTag` and `multiple`. When `multiple=false`, code removes only `pending[tag]`; when `true`, it processes all `pending.seq ≤ tag`.
4. `remove(key, value)` ensures each entry is processed once in callbacks even under concurrent operations. Never call `pending.clear()` on a prefix ACK.
5. `CountDownLatch` serves only the **lab**; a `NACK` still counts as "a callback responded," **not a successful publish**. Real code must persist ACK/NACK/UNKNOWN per attempt.
6. The code uses **default exchange + pre-declared queue**, keeping the illustration focused on confirms. Do not assume `mandatory=false` and missing return callbacks suffice for production flows.
7. If `basicPublish` throws or the channel dies mid-loop, unconfirmed mappings may be **UNKNOWN**. The demo has no durable outbox; add one if event loss is unacceptable.
8. Confirm callbacks should not run slow DB transactions, blocking network calls, or **republish directly on the same channel inside the callback**. Hand off state to an internal processing queue/outbox worker to avoid blocking I/O dispatch and deadlocks.

### On `Channel` Thread Safety

A RabbitMQ Java Client `Channel` must not be used concurrently by multiple publishing threads without proper coordination. Doing so can interleave sequence numbers and publish frames, corrupting `seq → event` mappings or causing protocol errors. The example deliberately uses **one publishing thread per channel**, while callbacks update only a concurrent map.

If an application needs multiple publisher threads, design **one channel per worker**, a proper channel pool, or a send queue drained by a single publisher thread. Each channel owns **its own pending map and sequence space**.

## 9. When Callbacks Arrive Out of Order, How Should They Be Handled?

A developer might mistakenly assume every publish receives **one individual ACK** arriving strictly as 1, 2, 3, ... Not necessarily. Example:

```text
Publisher sends:
  seq 1 -> event A
  seq 2 -> event B
  seq 3 -> event C
  seq 4 -> event D
  seq 5 -> event E

Broker callbacks:
  ACK(tag=3, multiple=false)     -> C only
  ACK(tag=2, multiple=true)      -> A, B
  NACK(tag=5, multiple=false)    -> E only
  ACK(tag=4, multiple=false)     -> D only
```

Outcome: A, B, C, D are ACKed; E is NACKed. Never maintain a single `lastAckedSeq=4` variable and assume all seqs ≤ 4 were ACKed if the broker previously sent an individual ACK for seq 3 while 1 and 2 were not yet ACKed. Only when **`multiple=true`** are you allowed to settle the entire pending prefix.

Similarly, upon `NACK(tag=10, multiple=true)`, the client must mark **only still-pending publishes with seq ≤ 10** as NACKed. Previously ACKed seqs keep their outcome.

### Distinguish Metric Counters from Business Data

If a callback reports `basic.ack(tag=100, multiple=true)`, that **does not mean 100 messages were just ACKed**. Perhaps 97 earlier publishes were settled individually beforehand, leaving only three pending sequences ≤ 100. The count of newly acknowledged publishes is **the number of entries successfully removed from the pending map**, never the value of `deliveryTag`.

## 10. `basic.return` and `mandatory`: ACK Yet Message Never Reached a Queue

This is another frequent source of error when marking publishes successful.

Suppose:

```text
Exchange: orders.events (topic)
Queue:    billing.orders
Binding:  orders.created

Publisher:
  routingKey = orders.cancelled
  mandatory  = true
```

No queue matches `orders.cancelled` in this topology. The broker may send:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(mandatory=true, seq=8)
    R->>R: No destination queue
    R-->>P: basic.return(312 NO_ROUTE)
    R-->>P: basic.ack(tag=8, multiple=false)
    Note over P: ACK for publish handling, yet message was returned
```

Therefore:

- **ACK does not replace return.** A publish confirmed as processed by the broker may still fail to route to any queue.
- **Return does not mean publisher NACK.** The broker can return first and still ACK afterward.
- **Mandatory does not auto-create queues, bindings, or exchanges**.
- Publishing to a **non-existent exchange** typically raises channel-level `404 NOT_FOUND`, which is a different situation from `312 NO_ROUTE`.

### Correlating Returns with Individual Publishes

For **a single publish** on a channel, a simple return flag suffices in a demo. With **many outstanding publishes**, you must implement reliable **return-to-publish-attempt correlation**, rather than blindly attaching every `basic.return` to "the latest seq." Message IDs/correlations, channel callback ordering, and framework support all help; Spring AMQP provides `CorrelationData`/returned message tracking to make this easier.

For business flows requiring delivery to **a specific queue**, `mandatory` only catches cases with **no destination queue at all**. If the message routes to a different queue than intended, the broker still considers it routable. Hence, test topology and define routing contracts rather than relying on confirms/returns to prove arrival in a specific business queue.

## 11. Spring AMQP: Confirms Correlated via `CorrelationData`

Spring AMQP typically abstracts away the RabbitMQ Java Client's `deliveryTag` and `multiple` behind callbacks carrying **`CorrelationData`**. The framework tracks mappings between publisher sequences and send attempts. Consequently, business code usually receives a confirm outcome for **a single logical publish** instead of handling `multiple=true` ranges itself.

Illustrative Spring Boot configuration:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Configure TLS, vhost, credentials, secret management, and compatible Spring Boot/Spring AMQP versions properly. `publisher-confirm-type=correlated` enables correlated confirms; `publisher-returns=true` and `mandatory=true` help catch unroutable messages when callbacks are properly registered and inspected.

### Callback Configuration Example

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfirmTemplateConfiguration {
    @Bean
    RabbitTemplate publisherRabbitTemplate(ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setMandatory(true);

        template.setConfirmCallback((correlationData, ack, cause) -> {
            String attemptId = correlationData == null
                    ? "unknown"
                    : correlationData.getId();
            if (ack) {
                // Broker ACK: do not conclude consumer finished processing.
                recordBrokerAck(attemptId);
            } else {
                recordBrokerNack(attemptId, cause);
            }
        });

        template.setReturnsCallback(returned -> {
            // Routing failed: must be tracked separately alongside confirm.
            // Do not log body if it contains sensitive data.
            recordUnroutable(
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode());
        });
        return template;
    }

    // The following methods are illustrative business integration points only:
    private static void recordBrokerAck(String attemptId) {}
    private static void recordBrokerNack(String attemptId, String cause) {}
    private static void recordUnroutable(
            String exchange, String routingKey, int replyCode) {}
}
```

The `record...` methods are placeholders for a real state/outbox system; they **are not durable implementations**. Production code should offload callbacks quickly and apply **idempotent updates** without blocking the callback thread. Never treat a confirm ACK callback as "successfully routed" if a related returned message arrived.

### Example Sending with Same Event ID, Different Attempt ID

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendOneAttempt(
            String eventId, int attemptNo, String validatedJson) throws Exception {

        Message message = MessageBuilder
                .withBody(validatedJson.getBytes(StandardCharsets.UTF_8))
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId) // KEEP UNCHANGED across retries.
                .build();

        CorrelationData cd =
                new CorrelationData(eventId + ":attempt:" + attemptNo);

        rabbitTemplate.send("orders.events", "orders.created", message, cd);

        // Synchronous wait example for illustration.
        // Timeout does NOT make the publish disappear on the broker.
        CorrelationData.Confirm confirm =
                cd.getFuture().get(5, TimeUnit.SECONDS);

        if (cd.getReturned() != null) {
            throw new IllegalStateException("Message was unroutable");
        }
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Broker did not confirm publish: " + confirm.getReason());
        }
    }
}
```

This example uses Spring AMQP's standard correlated confirm API. If `getFuture().get(...)` **times out** or the connection drops, **the outcome may be UNKNOWN**: you cannot conclude the broker never received the message. Keep the event in the outbox, retry with **the same event ID** and **a new attempt ID**, and keep consumers idempotent. `CorrelationData.getReturned()` is only fully meaningful when returns/mandatory/correlation are configured correctly; verify against your Spring version.

### Does Spring Require Handling `multiple` Manually?

Normally **no** at the `RabbitTemplate.ConfirmCallback` layer: Spring manages the broker's ACK/NACK confirm sequences and translates them into per-`CorrelationData` callbacks/futures. When using the **RabbitMQ Java Client directly** or customizing low-level channels, you must still handle `multiple` properly as shown earlier.

Never assume Spring confirms consumer ACKs on behalf of the publisher. Spring `RabbitTemplate` callbacks reflect only the **publisher path**, whereas `@RabbitListener` and listener containers manage the consumer ACK/NACK lifecycle separately.

## 12. Timeouts, Connection Loss, and Indeterminate Publish Outcomes

When a publisher awaits ACK/NACK and **receives no signal**, the outcome is **UNKNOWN**, not automatically NACK.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant N as Network
    participant R as RabbitMQ
    participant Q as Quorum queue
    P->>N: basic.publish(seq=21)
    N->>R: Publish frames reach broker
    R->>Q: Route / commit per queue mechanics
    R-->>N: basic.ack(tag=21)
    Note over N,P: Connection drops before confirm reaches P
    N--xP: Confirm not observed
    P->>P: seq=21 => UNKNOWN
    Note over P,Q: Message may already be in queue
```

When a channel/connection closes:

1. Still-pending entries on that channel must be recorded/marked **UNKNOWN** unless a definitive outcome arrived.
2. **Sequence numbers from the old channel do not carry over to the new channel.** The new channel has its own sequence space.
3. On retry, preserve a stable `eventId` and generate a distinct `attemptId`; consumers must deduplicate.
4. **Never open a new channel and use an old `deliveryTag` to wait for ACK**: old tags apply only to the old channel.
5. If the broker returned `404 NOT_FOUND` or `406 PRECONDITION_FAILED`, fix the exchange name/vhost/topology before repeating the broken command.

A timeout merely means **the client saw no confirm within the wait window**. The broker may have processed the message and sent the confirm while the return path broke, or may not have finished processing yet. Even less should a timeout be treated as "cancel the sent publish."

### Publisher Confirm NACK and UNKNOWN Require Different Policies

NACK is an **explicit negative signal actually sent by the broker** for that publish scope. UNKNOWN means **no evidence was observed**; it may stem from network issues, heavy broker load, shutdown, or app crashes. Both can enter a retry workflow, but reconciliation must accurately record **state origin**, cause, timestamp, and attempt ID.

Do not spin up immediate "hot retries" for thousands of events during broker memory/disk alarms. Backoff, jitter, max attempt caps, and bounded outstanding publishes prevent self-amplifying incidents.

## 13. Transactional Outbox and Handling Duplicates on Retry

For business flows that cannot lose events, the publisher should maintain a **durable publish state store** instead of an in-RAM pending map alone.

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction"]
    TX --> ORDER["orders"]
    TX --> OUTBOX["outbox_events: READY"]
    OUTBOX --> WORKER["Publisher worker"]
    WORKER -->|"basic.publish"| R["RabbitMQ"]
    R --> Q["billing.orders"]
    R -.->|"ACK / NACK / RETURN"| WORKER
    WORKER -.->|"attempt result"| OUTBOX
    Q --> CONS["Idempotent consumer"]
```

A general algorithm:

```text
Inside the order-creation transaction:
    insert order
    insert outbox event(eventId, payload, exchange, routingKey)
    commit

Publisher worker:
    claim event (lease/lock)
    create distinct attemptId
    persist attempt IN_FLIGHT
    publish with messageId = eventId
    monitor confirm / return / timeout

    if RETURNED:
        mark ROUTING_FAILED; fix topology before retry
    if broker ACK and no return:
        mark BROKER_CONFIRMED
    if broker NACK:
        mark NACKED; retry per policy
    if timeout/channel lost:
        mark UNKNOWN; retry per policy

Consumer:
    validate event
    check processed_events(eventId, subscriber)
    commit side effect and processed marker in same transaction
    basic.ack delivery after commit
```

If the publisher crashes **after broker ACK but before saving outbox status**, a recovery worker may resend. This is a standard gap between RabbitMQ and a database. An **idempotent consumer** ensures the same event never causes duplicate side effects despite multiple deliveries or publish attempts.

### Distinguish Three Types of IDs

| ID | Scope | Must Change on Retry? |
| --- | --- | --- |
| Contract `eventId` / `messageId` | Business event | **No**; keep stable |
| `attemptId` / Spring `CorrelationData.id` | One publish attempt | **Yes**; distinct per attempt |
| `publisher sequence number` / confirm `deliveryTag` | One publish **on a specific channel** | Provided by channel, **never reuse as event ID** |

When the broker sends a confirm ACK with `multiple=true`, the outbox worker must apply the status **per attempt ID** across the confirmed range. Never blindly record "all events created in the last minute were processed."

## 14. Durability Guarantees, Quorum Queues, and Clusters

Publisher confirms are a producer-side mechanism. Message durability also depends on **queue type**, message/queue properties, storage reliability, and cluster state.

| Scenario | Key Point to Remember |
| --- | --- |
| Publish to exchange with no target queue | Broker may confirm ACK even though message is dropped/returned |
| Durable queue + persistent message | Helps broker persist per queue semantics; does not guarantee consumer committed |
| Classic queue | Availability/durability depends on data/placement/queue properties; multi-node cluster does not auto-replicate everywhere |
| Quorum queue | Replication/consensus among members; progress requires a **quorum majority** available |
| Broker resource alarm | Publisher may be blocked/flow-controlled, confirm latency increases; does not necessarily NACK right away |
| Publisher connection drops during failover | Unobserved confirms may become **UNKNOWN**, even if broker accepted |
| Consumer ACK lost | Message may be redelivered; prior publisher confirm does not prevent business duplicates |

**Quorum queues do not mean "publisher ACK = all consumers ACKed."** Quorums protect queue data via consensus and corresponding availability, whereas consumer acknowledgement is a separate processing lifecycle.

### When One Publish Routes to Multiple Queues

A publish can route from topic exchange `orders.events` to `billing.orders` and `audit.orders`. A single confirm confirms **the publish attempt** across the broker's processing path and involved queues, not two separate application confirmations from Billing and Audit. To know both groups committed, track **business completion** per subscriber.

## 15. Performance and Bounding Pending Confirms

Publisher confirms are normally fast, yet the count of messages awaiting confirms must never grow unbounded. When a publisher sends faster than the broker can process:

- The pending map grows and retains payloads/metadata in memory.
- False timeouts increase as confirm latency develops a long tail.
- Hot retries after timeouts inject extra traffic, further overloading the broker.
- A single `multiple=true` can release many pending entries at once; poorly optimized callback code can become a bottleneck.

### Choosing a Send Strategy

| Strategy | How It Works | Pros | Limitations |
| --- | --- | --- | --- |
| No confirms | Publish and move on | Simple | No evidence the broker processed the publish |
| Synchronous after each publish | `basicPublish` then `waitForConfirmsOrDie` | Easy to understand and debug | Low throughput, blocks thread waiting |
| Synchronous by batch | Publish N messages, wait for N confirms | Reduces wait overhead | On failure, needs per-message/attempt classification |
| Asynchronous confirms | ACK/NACK callbacks, pending map | High throughput, tracks per-seq/`multiple` | Requires concurrency control, timeouts, outbox, correlation |
| Spring correlated confirms | `CorrelationData` callback/future | Reduces manual sequence/`multiple` code | Still requires return/UNKNOWN/outbox/idempotency handling |

A production model typically bounds:

- **Number of publishes awaiting confirm**, e.g., via a bounded window and metrics.
- **Total payload bytes** held on the client.
- **p95/p99 wait times**, rather than picking an arbitrary timeout.
- **Retry rate/backoff/jitter** during broker incidents.
- **Channel/connection counts** per client recommendations, avoiding unsafe cross-thread channel sharing.

Never assume `multiple=true` gives "free" publisher throughput gains. It is solely a **mechanism for batching acknowledgement frames**, not a substitute for measuring CPU/disk/network, queue ingress, or consumer backlog.

## 16. Observing and Diagnosing Publisher Confirms

### Key Metrics

| Signal | Helps Answer |
| --- | --- |
| Publish attempts/second | How many events the producer is emitting |
| Confirm ACK count/latency | How many publishes the broker confirmed and at what latency |
| Confirm NACK count | How many publish attempts the broker rejected negatively |
| Return/unroutable count | Whether messages hit an exchange without reaching a queue under mandatory |
| Pending confirms and oldest pending age | How many messages the publisher is waiting on and whether any are stuck |
| Timeout/UNKNOWN count | How many attempts have unknown outcomes due to lost confirms |
| Outbox retry attempts and age | Whether event emission is lagging or violating SLAs |
| Queue `messages_ready`/`messages_unacknowledged` | After publishing, whether consumer groups are processing |
| Broker memory/disk alarms, `connection.blocked` | Whether confirms slowed due to flow control or resource exhaustion |
| Quorum health/leader changes | Whether confirm latency stems from quorum loss or failover |

**Counting note:** one `multiple=true` ACK callback can settle 50 publishes at once. Metrics must increment by **the number of entries settled**, not by 1 per callback, and never blindly by the `deliveryTag` value.

### RabbitMQ Inspection Commands

Run when authorized to administer the broker:

```bash
# Check exchanges, exchange types, and bindings in a vhost.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# View queue ingress/backlog and consumers.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Inspect connections/channels when publishes time out or block.
rabbitmqctl list_connections name state channels

# Node/cluster health.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Depending on RabbitMQ release, column names or confirm visibility may differ. You can pair RabbitMQ Management or Prometheus exporter metrics (if enabled) with **publisher application metrics** to observe pending sequences/attempts and business outcomes. Never dump sensitive payloads solely to debug the `multiple` flag.

### Runbook: Abnormal ACK/NACK and Pending Map Behavior

1. **Verify confirm mode was enabled** on the channel before publishing, and that the app uses the right publisher channel.
2. **Inspect callbacks**: `deliveryTag`, `multiple`, ACK vs. NACK, channel identity, timestamp, and count of pending entries settled.
3. **Check `multiple=true` logic**: must settle every pending `seq ≤ tag`, not just the exact tag entry, without re-settling already completed entries.
4. **Check multi-channel isolation**: are pending maps separated per channel? Are post-reconnect seqs colliding with old channel events?
5. **Check routing**: if ACKed yet consumers receive nothing, check `basic.return`, `mandatory`, exchange type, vhost, bindings, and queues.
6. **Check timeouts**: do pending attempts become UNKNOWN after connection loss and remain preserved in the outbox?
7. **Check resource pressure**: `connection.blocked`, disk/memory alarms, queue backlog, quorum majority, and network.
8. **Check retry/deduplication**: is `eventId` stable, is the consumer idempotent, are returns/NACKs retrying too aggressively?
9. **Re-measure after fixing**: confirm latency, pending age, return count, outbox lag, and business-processed counts.

## 17. Common Pitfalls and Fixes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Pending map never hits 0 despite healthy broker confirms | `multiple=true` callback removes only `pending[tag]` | Process `headMap(tag, true)` for unsettled entries |
| `ACK(seq=5)` marks seqs 1–4 as ACKed despite `multiple=false` | Misread `multiple` flag | Remove only seq 5 when `multiple=false` |
| `NACK(tag=10,multiple=true)` overwrites already-ACKed entries | Did not filter against pending map | NACK only seq ≤ 10 **currently pending** |
| Overlapping sequence numbers across two channels mis-assign events | One global map keyed only by seq | Use per-channel maps or include channel identity in key |
| Producer flood-retries after timeouts | Treats UNKNOWN as definitive failure | Outbox + backoff + same `eventId` + idempotent consumer |
| Confirm ACK yet queue has no messages | Unroutable/dropped message, or fast consumer ACK | Check mandatory returns, bindings, and queue metrics |
| Spring ACK callback reports success yet event was returned | Checked confirm only, ignored returned message | Use correlated returns and classify `ROUTING_FAILED` |
| NACK callback republishes on same channel and hangs | Blocking/reentrancy inside client callback | Move retries to a separate worker/outbox |
| Broker failover inflates pending count | Delayed confirms/connections or lost quorum | Monitor cluster, retain UNKNOWN, reconnect cleanly |
| Metrics count one `multiple=true` ACK as one message | Counting callbacks instead of entries | Count actual settled publishes |

## 18. Practice: Tracing Confirm Outcomes by Hand

### Exercise A — Prefix ACK

Pending on channel A is `{1,2,3,4,5,6,7,8}`. Broker sends:

```text
basic.ack(deliveryTag=4, multiple=true)
basic.ack(deliveryTag=7, multiple=false)
basic.nack(deliveryTag=8, multiple=true)
```

List the final ACKED/NACKED sets and explain why seq 7 is not NACKed by the last signal.

### Exercise B — Two Channels with Identical Sequences

Channels A and B both hold pending `{1,2,3,4}`. Broker sends `basic.ack(tag=3,multiple=true)` on channel B. Which publishes on channel A are confirmed? If the program shares a single `Map<Long,Event>` across both channels, what bug occurs?

### Exercise C — Confirm ACK and Return

Publisher sends `orders.cancelled` to a topic exchange that only has binding `orders.created`, with `mandatory=true`. Broker sends `basic.return(312)` then `basic.ack(tag=11,multiple=false)`. What status should the system record for this publish attempt? Should it mark "event reached Billing"?

### Exercise D — Timeout Before Confirm

Publisher sends seq 21, the broker stores the message in a quorum queue, and the connection drops before the confirm reaches the client. What is the status from the publisher's viewpoint? On retry, why must `eventId` stay fixed and consumer idempotency be added?

### Exercise E — Using `ConcurrentSkipListMap`

Write a method accepting `(deliveryTag, multiple, ack)` and a pending map. When `multiple=true`, use `headMap(tag, true)` to settle only entries still pending. Verify with unit tests using the interleaved ACK/NACK sequences from Section 5.

### Exercise F — Spring AMQP

Write a Spring publisher using `CorrelationData(eventId + ":" + attemptNo)`. Enable confirms and mandatory returns, then publish two messages: one matching a binding and one matching none. Distinguish ACK callback, returned message, and consumer ACK. Confirm that the application **does not manually inspect `multiple` at the `RabbitTemplate` callback layer**.

### Exercise G — Benchmarking Three Strategies

On a lab vhost, compare throughput/confirm latency of: (1) per-publish wait, (2) batch publish then wait, (3) asynchronous confirms. Hold payload size, queue type, consumer count, and load constant. Count **confirmed** events, not merely `basicPublish` calls.

### Exercise H — Lost Confirms During Failover

Simulate publisher connection loss in a lab while entries are pending. Check which events have clear confirms, which become UNKNOWN, and how an outbox replays with the same `eventId` and a different `attemptId`. Never induce failover on production.

## 19. Self-Check Questions

1. In publisher confirms, does `basic.ack` travel from broker to client or client to broker?
2. Is `deliveryTag` in a publisher confirm the same as a consumer delivery tag or message ID?
3. What publishes does `multiple=false`, `deliveryTag=9` confirm?
4. What publishes does `multiple=true`, `deliveryTag=9` confirm or reject?
5. Why does a `multiple=true` callback not mean exactly `deliveryTag` messages were just settled?
6. If seq 5 was individually ACKed earlier, does `ACK(tag=7,multiple=true)` "re-ACK" seq 5?
7. On receiving a publisher NACK, does RabbitMQ auto-requeue to a DLQ like a consumer NACK?
8. Why can a publisher confirm ACK still accompany a `basic.return`?
9. Two channels both have publish sequence number 3. Does a confirm on channel A affect channel B?
10. Why should a single `Channel` not be shared uncoordinatedly across multiple publisher threads?
11. In the Java Client, which data structure supports resolving a pending prefix for `multiple=true`?
12. When receiving an async ACK/NACK callback, should you call blocking publish/retry directly on the callback thread?
13. What problem does Spring AMQP solve using `CorrelationData`?
14. On confirm wait timeout, can you assume all pending messages definitely never reached the broker?
15. Why must `eventId`, `attemptId`, and publisher sequence number be kept distinct?
16. Does a publisher ACK prove the Billing consumer committed its database?
17. Which layer does a quorum queue protect that publisher `basic.ack` does not directly replace?
18. Should confirm metrics count callbacks or actually settled publishes?

## 20. Takeaways

**In publisher confirms, `basic.ack` and `basic.nack` are signals sent by the broker back to the publisher channel. `deliveryTag` is the publish sequence number; `multiple=false` settles only the exact sequence matching tag, whereas `multiple=true` settles every still-pending sequence ≤ tag on that same channel.** Consequently, pending maps must be scoped per channel, and previously settled sequences must always be excluded from further handling.

A confirm ACK **does not replace** routing checks via `mandatory`/`basic.return`, does not prove consumer ACK, and does not eliminate duplicates when publishers retry after timeouts. When using the Java Client directly, combine sequence mapping with ACK/NACK callbacks that handle `multiple` properly; with Spring AMQP, use correlated confirms/returns to tie outcomes to individual publish attempts. Pair with an outbox, stable `eventId`, idempotent consumers, bounded outstanding confirms, and quorum/cluster monitoring to build RabbitMQ publishing flows that recover safely from network or broker failures.
