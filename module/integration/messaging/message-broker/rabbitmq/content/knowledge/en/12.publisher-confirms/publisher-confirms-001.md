# Publisher Confirms and Broker Confirmation Boundaries

## Learning Objectives

After this lesson, you can:

- Explain **publisher confirms** in RabbitMQ (AMQP 0-9-1), and distinguish broker ACK/NACK signals from **consumer acknowledgement**.
- Determine the **guarantee boundary** of a broker-ACKed publish: exchange, queue/stream, and message durability; as well as what is **not** guaranteed, such as consumer processing completion or delivery to a specific set of services.
- Enable **confirm mode** with `confirm.select` / `channel.confirmSelect()` and read the **publish sequence number**, `multiple`, and ACK/NACK on the **publisher channel**.
- Use `mandatory=true` and `basic.return` to detect an **unroutable message**, and understand why a returned message can still be ACKed by the broker.
- Practice with the Java Client using **synchronous**, **batch**, and **asynchronous callback** confirmations; apply Spring AMQP with `RabbitTemplate`, `CorrelationData`, confirms, and returns.
- Design handling for **timeouts/connection loss**, unknown publish states, safe retries, idempotency, outbox persistence, load limiting, and observability.

## 1. The Problem: Calling `basic.publish` Does Not Mean the Broker Safely Received the Message

Suppose the Order Service successfully writes order `ord-9001` and wants to publish the event:

```json
{
  "eventId": "evt-1001",
  "eventType": "commerce.order.created.v1",
  "orderId": "ord-9001",
  "schemaVersion": 1
}
```

A Java producer might call:

```java
channel.basicPublish(
        "lab.confirm.events",
        "commerce.order.created.v1",
        properties,
        payload);
```

The Java call may return after the client writes the frames to the socket, but it **does not prove** that the broker successfully processed the message. Between the client and RabbitMQ, any of the following can happen:

- Connection loss before the broker receives the full message.
- The broker receives the message, but the node/queue fails before recording it safely.
- The exchange exists, but there is **no matching binding**, so the message reaches no queue.
- The broker accepted the message and sent a confirmation, but the confirmation packet **does not reach the publisher**.

If the application marks `PUBLISHED` immediately after calling `basicPublish` without waiting for a broker signal, it can silently drop messages. If the application blindly retries after a timeout, the message may be published **twice**.

**Publisher confirms** is a RabbitMQ broker-side signaling mechanism that lets the publisher know which publish attempts were **accepted under the broker's conditions**, or NACKed. It is the foundation for building reliable publishing, but **it is not an end-to-end exactly-once guarantee**.

## 2. Four Boundaries of the Message Flow

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"1. basic.publish"| E{"RabbitMQ<br/>Exchange"}
    E -->|"2. binding/routing"| Q[("Queue / Stream")]
    Q -->|"3. basic.deliver"| C["Billing Consumer"]
    C -->|"4. commit"| DB[("Billing DB")]
    E -.->|"Publisher confirm<br/>ACK/NACK"| P
    C -.->|"Consumer ACK"| Q
```

| Boundary | Observation Mechanism | What Does It Confirm? | What Does It Not Prove? |
|---|---|---|---|
| **Publisher → broker** | Publisher confirm `basic.ack`/`basic.nack` on the publisher channel | The broker processed the publish according to confirm semantics or could not take responsibility | The consumer has finished running |
| **Exchange → queue** | Binding, `mandatory`, `basic.return`, topology management | Whether the message has a **valid routing destination** under the applied mechanism | That every expected service has a receiving queue |
| **Queue → consumer** | Delivery, `messages_unacknowledged`, consumer acknowledgement | The delivery was acknowledged by a consumer on the corresponding queue | That a DB transaction in another system committed properly |
| **Consumer → business logic** | Transaction, unique constraint, idempotency, tracing | Business side effects completed per the application contract | That the publisher never sent a duplicate copy |

**The two types of ACK do not know about each other**:

- **Publisher confirm ACK**: **sent by the broker to the publisher** to confirm one or more publish attempts on the publisher-side channel.
- **Consumer ACK**: **sent by the consumer to the broker** to acknowledge one or more deliveries processed on the consumer-side channel.

AMQP uses the name `basic.ack` in both cases, but the **signal direction and sequence number scope differ**. Do not call a publisher ACK a "consumer acknowledgement", and do not infer from a producer receiving an ACK that Billing has generated an invoice.

### 2.1. Ideal Timeline

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant E as RabbitMQ Exchange
    participant Q as Durable Queue
    participant C as Billing Consumer
    participant DB as Billing DB
    P->>E: basic.publish(seqNo=1, eventId=evt-1001)
    E->>Q: Route by binding
    Note over Q: Queue accepts per queue type / durability
    E-->>P: Publisher basic.ack(seqNo=1)
    Q-->>C: basic.deliver(deliveryTag=8)
    C->>DB: Transaction + idempotency
    DB-->>C: Commit
    C->>Q: Consumer basic.ack(deliveryTag=8)
```

This timeline illustrates independent signals; it **does not require the broker to deliver the message only after the publisher receives the confirm**. A consumer may receive and ACK very quickly while the publisher confirm is still in transit back to the publisher.

## 3. Enabling Confirm Mode with `confirm.select`

In AMQP 0-9-1, publisher confirms are a RabbitMQ extension. The application must enable them **per channel**:

```java
Channel publishChannel = connection.createChannel();
publishChannel.confirmSelect();
```

At the protocol level, the client sends `confirm.select`; the broker may respond with `confirm.select-ok` depending on `no-wait` usage. From that point on, the channel is in **confirm mode**, and subsequent published messages are confirmed asynchronously by the broker using `basic.ack` or `basic.nack`.

**Usage rules:**

1. Call `confirmSelect()` on **every publisher channel that needs confirms**, before sending messages to be tracked.
2. You do not need to re-enable it per message; a channel in confirm mode stays in that mode for its lifetime.
3. Confirm sequence numbers start at **1** when the channel enters confirm mode and increment with each publish on the channel.
4. **A publisher sequence number is only meaningful on that publisher channel**; two channels can both have seqNo 1, 2, 3.
5. A channel using AMQP transactions (`tx.select`) **cannot simultaneously enter confirm mode**. Choose the appropriate mechanism; confirms are usually preferable for maintaining throughput.

### 3.1. What Does a Broker ACK/NACK Look Like?

Suppose a publisher sends 4 messages in order:

```text
Channel P
  Publish event A → seqNo 1
  Publish event B → seqNo 2
  Publish event C → seqNo 3
  Publish event D → seqNo 4
```

The broker may respond with:

| Signal | Meaning |
|---|---|
| `basic.ack(deliveryTag=2, multiple=false)` | Only **publish seqNo 2** is ACKed |
| `basic.ack(deliveryTag=3, multiple=true)` | Outstanding publishes with seqNo ≤ 3 are ACKed |
| `basic.nack(deliveryTag=4, multiple=false)` | The broker could not take responsibility for publish seqNo 4 |

Here the protocol field is named `delivery-tag`, but **it serves as the publish sequence number in confirm mode**. Do not confuse it with the `deliveryTag` of a delivery fetched by a consumer from a queue on another channel.

RabbitMQ may send ACKs/NACKs in an **order that does not strictly match publish order**, and may batch them using `multiple=true`. Applications must not assume "ACK 4 always arrives after ACK 3"; they must **correlate by sequence number**.

### 3.2. What Is a NACK?

On the publisher side, `basic.nack` is a signal from the broker that **the message was not processed successfully under confirm semantics**, usually in rare internal error scenarios. On a NACK, the publisher can consider a **controlled republish**; the `requeue` field of `basic.nack` **does not carry consumer requeue semantics** in the context of confirms.

**Do not confuse NACK with `basic.return`**:

- NACK indicates that the broker did not take responsibility for the publish attempt.
- Return indicates that the message **was not routed to any queue** under the applied mechanism when `mandatory` is enabled.
- A returned publish can still be **ACKed** because the broker successfully processed the "no destination" decision.

## 4. Practical Boundaries of Publisher Confirm ACK

**An ACK from the broker does not mean "the system completed everything I wanted."** It depends on where the message was routed and which queue type is used.

### 4.1. Message Routed to a Queue

For routed messages, RabbitMQ sends a confirm ACK once the message has been **accepted by the destination queues** under their conditions. For common cases:

- **Persistent message + durable queue:** confirmed after storage aligned with the queue's persistence mechanism (e.g., durably written to disk per its semantics).
- **Quorum queue:** confirmed when a **quorum of replicas** has accepted/confirmed the message with the leader according to replication semantics.
- **Transient message or non-durable queue:** post-ACK guarantees differ; **you cannot infer the data will survive a broker restart**.

If a message is routed to **multiple queues**, a publisher-side ACK reflects that all destination queues accepted it under the broker's respective semantics, **not that all consumers have ACKed**.

### 4.2. An Unroutable Message Can Still Receive an ACK

If the exchange exists but no binding matches, the broker can confirm an **empty routing decision**. Even when the publisher does not use `mandatory`, a confirm ACK can still appear after the message is dropped or routed through an alternate exchange if configured.

If a producer only checks:

```text
Publisher confirm ACK = true
⇒ "Billing received the message"  // WRONG CONCLUSION
```

it may report false success when no queue received the message.

### 4.3. Message Routed to at Least One Queue, Missing an Expected Queue

Suppose an exchange sends events to Notification and Analytics, but **Billing's binding was deleted**. The message still has valid destination queues; the publisher may receive an ACK and **no `basic.return`**.

In that case, confirms/returns alone cannot prove *"Billing, Notification, and Analytics all received a copy."* You must have **topology tests, binding management, separate queue monitoring**, and consumer group contracts.

### 4.4. Confirm Does Not Replace Consumer Acknowledgement

Once a queue accepts a message, the consumer might still:

- Not be running or have lost its connection.
- Be backlogged due to a slow DB/API, prefetch, or resource limits.
- Receive a delivery and crash before committing.
- Receive and process duplicates due to redelivery.
- Reject the message because of an unsupported schema version and dead-letter it.

Therefore, publisher confirm ends **responsibility at the broker boundary**, while consumer ACK and business transactions belong to separate lifecycles.

## 5. Combining Publisher Confirms with `mandatory` and `basic.return`

When a publisher wants to know whether a message reached **at least one queue**, it can publish with `mandatory=true`:

```java
channel.basicPublish(
        "lab.confirm.events",
        "commerce.order.created.v1",
        true, // mandatory
        properties,
        payload);
```

If no matching queue is routed and the message is not handled by an alternate path, the broker sends **`basic.return`** (typically with code `312 NO_ROUTE`) to the publisher, including the exchange, routing key, reply code/text, and original message. When a message is both **mandatory and unroutable**, the broker sends the **return before the publisher confirm ACK/NACK** on the channel.

### 5.1. Signal Interpretation Matrix

| Scenario | `basic.return` with mandatory | Publisher confirm | Correct Interpretation |
|---|---|---|---|
| Exchange has matching binding, queue accepts | Usually none | **ACK** | Broker accepted per confirm semantics |
| Exchange exists, **no queue receives** | **Yes** (if no valid alternate path) | May still **ACK** | Broker processed publish, but **no destination queue** |
| Exchange exists, route missing, `mandatory=false` | No corresponding return | May still **ACK** | No proof the message entered a queue |
| Notification queue exists, Billing binding missing | No return just because Billing is missing | May **ACK** | Does not guarantee Billing received it |
| Broker hits an error and cannot take responsibility | May depend on routing | **NACK** or connection error | Record failure/unknown and handle retry |
| Publisher receives no confirm before timeout | Not necessarily | **Unknown** | Must not conclude the message was definitely lost |
| Publish to a **non-existent exchange** | Not a `NO_ROUTE` case on a valid exchange | Channel may close with **`404 NOT_FOUND`** | Fix topology, do not just wait for return |

### 5.2. Why Two Handling Flows Are Needed

The publisher should combine:

1. **Returns:** record that a message had **no route**, potentially raising alerts/parking/outbox updates and fixing routing.
2. **Confirms:** record the broker **ACK/NACK** for the publish attempt and update delivery-to-broker status.
3. **Timeout/connection shutdown:** mark status as **unknown** for safe inspection/retry.

A message that is **returned and then ACKed** must not transition directly to `DELIVERED_TO_BILLING`. Similarly, an ACKed message missing a specific business queue still needs topology error reporting if the contract requires it.

### 5.3. Alternate Exchange Is a Special Case

RabbitMQ can be configured with an **alternate exchange** to handle messages unrouted by the primary exchange. When the alternate exchange receives and routes a message to a queue, `basic.return`/`mandatory` behavior depends on the actual routing path.

Do not assume "no binding on the primary exchange guarantees a `basic.return`" if the topology has an alternate exchange. You must observe **final destinations** and the policy for messages routed to the alternate exchange.

## 6. Three Strategies for Waiting on Publisher Confirms

Confirms are emitted **asynchronously** by the broker. The Java Client provides synchronous wait APIs to simplify code, or the application can handle confirms using callbacks.

| Strategy | How It Works | Pros | Trade-offs |
|---|---|---|---|
| **Per-message, wait for ACK** | Publish one message then `waitForConfirmsOrDie` | Simple, easy to trace errors | Low throughput because each publish waits for a round-trip/confirm |
| **Batch, wait per batch** | Publish N messages then wait for outstanding confirms | Better throughput, easy to implement | On batch timeout/NACK, hard to identify which exact message failed without separate tracking |
| **Async callbacks** | Publish continuously, store seqNo → message; handle ACK/NACK | Effective under high load, identifies individual sends | Must manage in-flight state, correlation, concurrency, timeouts, and recovery |

### 6.1. Waiting Per Publish

```java
channel.confirmSelect();

channel.basicPublish(exchange, routingKey,
        true, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

`waitForConfirmsOrDie(5_000)` waits for outstanding confirms on the channel; if any NACK occurs or no confirmation arrives within the timeout, the method can throw an exception. **A timeout only means the publisher did not receive the signal in time**, not that the message was definitely lost.

### 6.2. Waiting by Batch

```java
channel.confirmSelect();
int batchSize = 100;
int pendingCount = 0;

for (byte[] body : messagesToSend) {
    channel.basicPublish(
            exchange, routingKey, true, properties, body);
    pendingCount++;

    if (pendingCount == batchSize) {
        channel.waitForConfirmsOrDie(10_000);
        pendingCount = 0;
    }
}
if (pendingCount > 0) {
    channel.waitForConfirmsOrDie(10_000);
}
```

The `messagesToSend` variable is an application `byte[]` collection. This example assumes the exchange, queue, and return callback are already configured; in production, do not rely solely on `waitForConfirmsOrDie` and ignore unroutable errors.

**Limitation of batching:** if a confirm NACKs or times out, the batch may contain many publishes already ACKed by the broker. Retrying the entire batch can create **duplicates**, so a stable `eventId` and an idempotent consumer are required. To know individual publish outcomes, use async confirmations or track correlation by sequence number.

### 6.3. Async Callbacks: Correlation by Sequence Number

In confirm mode, the Java Client supports:

```java
channel.confirmSelect();
channel.addConfirmListener(
        (sequenceNumber, multiple) -> {
            // Broker ACKed one or more publishes.
        },
        (sequenceNumber, multiple) -> {
            // Broker NACKed one or more publishes.
        });
```

The publisher captures the seqNo **before sending**:

```java
long seqNo = channel.getNextPublishSeqNo();
outstanding.put(seqNo, eventId);
channel.basicPublish(exchange, routingKey,
        true, properties, body);
```

With `multiple=true`, the callback confirms **all outstanding seqNos ≤ sequenceNumber** on the same channel. Do not remove only the single seqNo passed to the callback, nor remove entries belonging to another channel.

**Threading note:** RabbitMQ Java Client may dispatch confirm callbacks on an I/O thread. Avoid republishing directly from the confirm callback, and avoid long DB/HTTP calls or blocking RPCs there. Instead, **enqueue failure details to an internal queue/retry worker**; an appropriate publishing thread decides when to resend. A `ConcurrentNavigableMap` is suitable for sharing seqNo state between the publishing thread and callbacks.

## 7. Java Client — A Confirmed Publish with Route Checking

The example uses Java 17+ with the `com.rabbitmq:amqp-client` dependency and a lab RabbitMQ broker:

- Host `localhost`, AMQP 0-9-1 port `5672`, vhost `rabbitmq_lab`.
- User `lab_student` with permissions to declare and publish to exchanges/queues prefixed with `lab.`.
- Password passed via the `RABBITMQ_PASSWORD` environment variable.
- Exchange `lab.confirm.events` of type **topic**, queue `lab.confirm.billing`, and binding `commerce.order.created.v1`.

The code sends **two messages sequentially** so the return callback can track via a simple flag: the first has valid routing; the second does not match a binding. Do not use this flag variable for multiple concurrent publishes.

### 7.1. Standalone Runnable Example

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public class PublisherConfirmLab {
    private static final String EXCHANGE = "lab.confirm.events";
    private static final String QUEUE = "lab.confirm.billing";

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
            // Prepare topology before publishing.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(
                    QUEUE, EXCHANGE, "commerce.order.created.v1");

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        returned.set(true);
                        System.err.printf(
                                "basic.return code=%d reason=%s"
                                + " exchange=%s key=%s%n",
                                replyCode, replyText, exchange, routingKey);
                    });

            // Enable confirm mode BEFORE publishing.
            channel.confirmSelect();

            publishAndCheck(channel, returned,
                    "commerce.order.created.v1", "evt-1001");
            publishAndCheck(channel, returned,
                    "warehouse.stock.low.v1", "evt-1002");
        }
    }

    private static void publishAndCheck(
            Channel channel, AtomicBoolean returned,
            String routingKey, String eventId) throws Exception {

        // Runs sequentially: reset flag after the previous confirm wait.
        returned.set(false);

        String json = """
                {"eventId":"%s","schemaVersion":1,"orderId":"ord-9001"}
                """.formatted(eventId);
        byte[] body = json.getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .messageId(eventId)
                        .deliveryMode(2) // Persistent
                        .build();

        long seqNo = channel.getNextPublishSeqNo();
        channel.basicPublish(
                EXCHANGE, routingKey,
                true, properties, body); // mandatory=true

        // Broker ACKs/NACKs outstanding publishes; timeout => unknown.
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            System.out.printf(
                    "seqNo=%d eventId=%s BROKER_ACK_BUT_UNROUTABLE%n",
                    seqNo, eventId);
        } else {
            System.out.printf(
                    "seqNo=%d eventId=%s BROKER_ACK_ROUTE_OK%n",
                    seqNo, eventId);
        }
    }
}
```

### 7.2. Predicted Results

When the queue and binding match the example, there is no alternate exchange, and the callback works normally:

| Publish | Routing key | Matching queue? | Return? | Confirm? |
|---|---|:---:|:---:|:---:|
| `evt-1001` | `commerce.order.created.v1` | Yes, `lab.confirm.billing` | No | Typically ACK |
| `evt-1002` | `warehouse.stock.low.v1` | No | Yes (`NO_ROUTE`) | **Can still ACK** |

If the queue already had older messages or a consumer is running, `messages_ready` will not necessarily equal 1; that does not alter the routing rules.

**Reading the results accurately:** `BROKER_ACK_ROUTE_OK` means the broker ACKed and the program observed no return for this publish; it is **not a log saying "Billing generated the invoice."** Moreover, the lab has a single simple binding; in production, when an exchange feeds multiple queues, having no return does not prove every critical queue received the message.

If waiting for confirm throws an exception (timeout/NACK/connection failure), the program must not print success; the delivery status may be **unknown** and requires a retry/reconciliation mechanism. Do not merely add a catch block and continuously loop-publish without idempotency.

### 7.3. Inspecting with RabbitMQ CLI

If the lab broker runs in a container named `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type messages_ready messages_unacknowledged
```

Observe that exchange `lab.confirm.events` has type `topic`, queue `lab.confirm.billing`, and the exact binding. Distinguish:

- **Queue depth** reflects current state (and can drop quickly as consumers ACK).
- **Confirm ACK** is a publisher-side event; it does not mean the message count in the queue will remain unchanged when you open the management UI.
- **Return** indicates there was no route for a `mandatory` publish, not that a queue consumed the message.

### 7.4. Limitations of the Demo

The example uses a single publisher channel and waits for confirmation **one by one**, making it easy to verify but low in throughput. It does not persist publish state to recover from process crashes, has no retry scheduler/outbox, and implements no consumer. In production, design those layers along with **quorum queues, backpressure, access control, and monitoring** as required.

## 8. Java Client — Tracking Confirms Asynchronously by Sequence Number

When a publisher has hundreds or thousands of messages to send, waiting for a confirm after every message usually lacks sufficient throughput. We can **publish multiple messages on a channel**, store each attempt's state, and receive callbacks from the broker.

### 8.1. Correlation Rules

```text
Publisher Channel P, confirm mode

seqNo=1  -> eventId=evt-201   -> inFlight[1]
seqNo=2  -> eventId=evt-202   -> inFlight[2]
seqNo=3  -> eventId=evt-203   -> inFlight[3]

Broker basic.ack(deliveryTag=2,multiple=true)
  => Remove inFlight[1] and inFlight[2] if still outstanding

Broker basic.nack(deliveryTag=3,multiple=false)
  => Mark inFlight[3] for failure/retry handling
```

**Critical constraint:** capture `channel.getNextPublishSeqNo()` **before `basicPublish`**, store the `seqNo → eventId/body/routingKey` mapping in the map, and then send. Do not let multiple threads call publish on the same channel without synchronization, as it can corrupt the relationship between seqNo and message; assign a channel per publishing worker or serialize publishes.

### 8.2. Example Illustrating ACK/NACK and Return Callbacks

The example below assumes the `lab.confirm.events` exchange/queue/binding were declared as in Section 7. It uses **one publishing thread** to send three messages, handles confirms in callbacks, and uses a separate collection to record returned messages:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AsyncPublisherConfirmLab {
    record Pending(String eventId, String routingKey, byte[] body) {}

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

        ConcurrentNavigableMap<Long, Pending> outstanding =
                new ConcurrentSkipListMap<>();
        ConcurrentLinkedQueue<Pending> nacked =
                new ConcurrentLinkedQueue<>();
        Set<String> returnedEventIds =
                ConcurrentHashMap.newKeySet();
        CountDownLatch resolved = new CountDownLatch(3);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            // ACK/NACK callbacks may run on an I/O thread:
            // update lightweight state only, do NOT republish here.
            channel.addConfirmListener(
                    (seqNo, multiple) ->
                            settle(outstanding, nacked, resolved,
                                    seqNo, multiple, true),
                    (seqNo, multiple) ->
                            settle(outstanding, nacked, resolved,
                                    seqNo, multiple, false)
            );

            channel.addReturnListener(
                    (code, reason, exchange, routingKey, props, body) -> {
                        if (props.getMessageId() != null) {
                            returnedEventIds.add(props.getMessageId());
                        }
                        System.err.println(
                                "RETURN " + reason + " key=" + routingKey);
                    }
            );

            for (int i = 1; i <= 3; i++) {
                String eventId = "evt-20" + i;
                String routingKey = i < 3
                        ? "commerce.order.created.v1"
                        : "warehouse.stock.low.v1"; // No matching binding

                byte[] body = (
                        "{\"eventId\":\"" + eventId
                        + "\",\"schemaVersion\":1}"
                ).getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .contentEncoding("utf-8")
                                .deliveryMode(2)
                                .build();

                long seqNo = channel.getNextPublishSeqNo();
                outstanding.put(
                        seqNo, new Pending(eventId, routingKey, body));
                channel.basicPublish(
                        "lab.confirm.events", routingKey,
                        true, props, body);
            }

            boolean allResolved = resolved.await(10, TimeUnit.SECONDS);
            System.out.println("All confirms resolved: " + allResolved);
            System.out.println("Still outstanding: " + outstanding.keySet());
            System.out.println("NACK count: " + nacked.size());
            System.out.println("Returned event IDs: " + returnedEventIds);
        }
    }

    private static void settle(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            ConcurrentLinkedQueue<Pending> nacked,
            CountDownLatch resolved,
            long seqNo, boolean multiple, boolean ack) {

        List<Long> affected = multiple
                ? new ArrayList<>(
                        outstanding.headMap(seqNo, true).keySet())
                : List.of(seqNo);

        for (Long id : affected) {
            Pending pending = outstanding.remove(id);
            if (pending != null) {
                if (!ack) {
                    nacked.add(pending);
                }
                System.out.printf(
                        "confirm=%s seqNo=%d eventId=%s%n",
                        ack ? "ACK" : "NACK",
                        id, pending.eventId());
                resolved.countDown();
            }
        }
    }
}
```

**Correctness explanation:**

- `ConcurrentSkipListMap` holds **unconfirmed seqNos**. When ACK/NACK has `multiple=true`, it retrieves keys **≤ seqNo**, without removing seqNos from another channel.
- `returnedEventIds` is an independent signal: `evt-203` can be **both returned and receive a confirm ACK**.
- `nacked` only stores entries for the publisher worker to **process later**, not republishing inside the I/O callback. To retry automatically, use a separate retry scheduler with a retry limit.
- If `resolved.await` times out and keys remain in the map, they are **publishes with unknown outcomes**. Do not automatically call them "definitely lost" or "stored by the broker."
- If `basicPublish` throws an exception, it is unknown whether the publish reached the broker; the example exits rather than self-confirming. Production systems must move indeterminate records into outbox/recovery while preventing duplicate sends.
- The demo holds state **in RAM**, so the map is lost on process crash. This is insufficient for critical transactions.

### 8.3. Bounded In-Flight Is a Production Requirement

When a producer sends faster than the broker ACKs, the outstanding map grows. You must set an **in-flight publish limit**, e.g., using a semaphore, bounded queue, or byte limit:

```text
MAX_IN_FLIGHT = 1000

publisher:
  before publish → acquire 1 permit
  store seqNo → publish

confirm callback:
  ACK/NACK → remove exact seqNo state
  release permit and hand off retry if needed

timeout/shutdown:
  transition outstanding to UNKNOWN state
  release resources after safely persisting state
```

This limit must **align with** the memory budget, RabbitMQ disk alarms/flow control, and downstream requirements. Do not raise outstanding bounds indefinitely simply because async confirms achieved high throughput in a small benchmark.

## 9. Spring AMQP — `RabbitTemplate`, `CorrelationData`, and Returns

In Spring Boot with the `spring-boot-starter-amqp` dependency, the framework provides `RabbitTemplate` for publishing and `CorrelationData` to **correlate confirm/return outcomes with a specific message**.

### 9.1. Spring Boot Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}

    publisher-confirm-type: correlated
    publisher-returns: true

    template:
      mandatory: true
```

| Property | Purpose |
|---|---|
| `publisher-confirm-type: correlated` | Enables confirms that can correlate each send with `CorrelationData` |
| `publisher-returns: true` | Enables handling of returned messages |
| `template.mandatory: true` | Instructs the broker to return messages that cannot be routed under the applied mechanism |

These are configuration prerequisites; **they do not mean the application automatically handles every failure**. Code must still inspect confirm/returned message outcomes and timeout states. Property names may differ if not using Spring Boot auto-configuration or on specific framework versions; verify the actual connection factory `ConfirmType.CORRELATED` and `publisherReturns` settings.

### 9.2. Spring Declaring Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConfirmPublishTopology {
    @Bean
    Declarables confirmTopology() {
        TopicExchange exchange =
                new TopicExchange("lab.confirm.events", true, false);
        Queue billing =
                QueueBuilder.durable("lab.confirm.billing").build();

        return new Declarables(
                exchange, billing,
                BindingBuilder.bind(billing).to(exchange)
                        .with("commerce.order.created.v1"));
    }
}
```

RabbitMQ can return `PRECONDITION_FAILED` if an exchange/queue with the same name already exists with mismatched properties. In production, agree on topology ownership; do not delete a queue holding data to "fix" a declaration error.

### 9.3. Publisher Waiting for Each Message's Outcome

This example uses `CorrelationData` with an ID equal to `eventId` and returns an outcome distinguishing `ACK_ROUTED`, `ACK_RETURNED`, and `NACK`. The code illustrates only the publish layer; JSON should be generated by a serializer from a DTO at the caller layer.

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class ConfirmedOrderPublisher {
    private final RabbitTemplate template;

    ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    enum Outcome { ACK_ROUTED, ACK_RETURNED, NACK }

    record PublishResult(Outcome outcome, String detail) {}

    PublishResult publish(
            String eventId, String routingKey, String json)
            throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props);

        // Correlation ID must be unique per publish to be tracked.
        CorrelationData correlation = new CorrelationData(eventId);

        template.send(
                "lab.confirm.events", routingKey,
                message, correlation);

        // Blocks thread for demo only; timeout/connection error => UNKNOWN.
        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            return new PublishResult(
                    Outcome.NACK, confirm.getReason());
        }

        // CorrelationData.getReturned() holds basic.return metadata.
        // With confirms + returns configured properly, Spring provides
        // the return before the future completes.
        ReturnedMessage returned = correlation.getReturned();
        if (returned != null) {
            return new PublishResult(
                    Outcome.ACK_RETURNED,
                    returned.getReplyText());
        }
        return new PublishResult(
                Outcome.ACK_ROUTED,
                "Broker ack; no return");
    }
}
```

**Interpreting outcomes accurately:**

- `ACK_ROUTED`: broker ACKed and the framework recorded no return for this publish; **does not prove Billing committed to its DB**.
- `ACK_RETURNED`: broker ACKed, but the message was returned under `mandatory`; do not mark it "arrived at the business queue."
- `NACK`: broker/framework reported a negative result; classify the cause and handle controlled retry/investigation.
- **Exception or timeout:** outcome is indeterminate; **do not return success**; place in `UNKNOWN` state and handle according to the recovery plan.

A `RabbitTemplate` can register `setConfirmCallback(...)` and `setReturnsCallback(...)` for application-level asynchronous tracking. **Only one owner should set callbacks on a shared template**, so multiple beans do not overwrite each other's callbacks. When per-message correlation without blocking threads is needed, use `correlation.getFuture().whenComplete(...)` and handle lightweight results in an appropriate callback/worker.

### 9.4. Spring `AUTO` Listener Is Unrelated to Publisher Confirms

`@RabbitListener` by default uses container-managed ACKs in Spring `AUTO` mode, which is distinct from **`RabbitTemplate` publisher confirms**. An application that both publishes and consumes may need both mechanisms simultaneously, but they operate on **different channels and scopes**.

Do not enable `spring.rabbitmq.publisher-confirm-type=correlated` and infer that consumers have ACKed messages; determining business outcomes requires tracking listeners, the database, and event processing state.

## 10. Timeouts, Connection Loss, and Indeterminate Publish States

In distributed systems, the hardest case is usually **not receiving an explicit NACK**, but not knowing what happened:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant Q as Queue
    P->>R: basic.publish(eventId=evt-1001)
    R->>Q: Queue accepts / stores message
    R--xP: basic.ack(seqNo=41) lost due to network
    Note over P: Timeout: outcome UNKNOWN
    P->>R: Retry same eventId=evt-1001
    R->>Q: May receive message a second time
    Note over Q: Consumer needs idempotency
```

If an application has only two states `SENT`/`FAILED`, timeouts are easily misclassified. A solid design should have **at least three logical states**:

| State | Condition | Action |
|---|---|---|
| **CONFIRMED** | Broker ACKed and routing meets minimum verified conditions | Update publish status in outbox |
| **FAILED/RETURNED** | NACK or return with clear reason | Fix topology/payload error or retry per policy |
| **UNKNOWN** | Timeout, connection/channel loss before knowing outcome | Retain event ID, controlled retry/reconciliation, accept possible duplicates |

These are **application states**, not statuses automatically written by the broker into a producer table.

### 10.1. Timeout Does Not Prove the Broker Dropped the Message

`waitForConfirmsOrDie(5_000)` expiring only proves the application received no confirm within the wait limit. The message might:

- Not have reached the broker yet.
- Have reached the exchange but not yet been accepted/persisted by the queue per confirm conditions.
- Have been accepted by the queue while the confirm is delayed.
- Have been ACKed, with the ACK packet lost on the return path.

**Do not delete the source record in the database solely due to a timeout**, and do not generate a new event ID on each retry of the same business event. At minimum, log correlation, control retries, and deduplicate.

### 10.2. After Reconnect, Are Old seqNos Still Usable?

A publish sequence number belongs to a **channel confirm mode session**. When opening a new channel after a connection failure, the application starts a new number sequence. Never use `(seqNo=41)` from an old channel to assert the publish result of `(seqNo=41)` on a new channel.

Outstanding entries from the old channel must transition to **UNKNOWN/recovering**, retaining sufficient `eventId` and payload data to republish if policy requires. Even if the client automatically recovers topology/channels, do not treat automatic recovery as proof that in-flight messages were processed exactly once by the broker.

### 10.3. Non-Existent Exchange Case

Publishing to a named exchange that does not exist typically triggers a **channel-level `404 NOT_FOUND` exception**. This is not simply a `basic.return(NO_ROUTE)`, because `basic.return` applies when the exchange exists but has no receiving queue.

When the channel closes, outstanding publishes may have unknown outcomes; Spring AMQP can also surface channel close causes through framework callbacks. You must **fix the exchange name/topology**, avoiding continuous retries against the wrong name and unbounded channel creation.

### 10.4. Do Not Mix NACK and Timeout in the Same Uncontrolled Branch

- **NACK:** negative signal explicitly received; the broker did not take responsibility for that publish under confirm semantics.
- **Return + ACK:** the broker confirmed processing, but did not route to a queue under `mandatory`; resolve routing rather than blindly retrying.
- **Timeout:** outcome **unknown**; if resending, accept the possibility that the old message already entered the queue.

Each condition needs its own metric rather than collapsing everything into a single `publishFailed` counter that loses the original signal.

## 11. Transactional Outbox: Preserving Publish Data Across Process Failures

In Order Service, a transaction typically involves:

1. Writing the order to the database.
2. Publishing an `order.created` event via RabbitMQ.

If executed sequentially without extra mechanisms, a failure can occur between the two steps:

```text
Order DB COMMIT succeeds
           |
           X  process dies before publish
           |
RabbitMQ never received the event
```

**Publisher confirms only protect/observe the publish phase after the application actually sends.** They do not automatically bridge the gap between committing the order and initiating the publish.

### 11.1. The Outbox Pattern

```mermaid
flowchart LR
    O["Order Service"] --> TX["DB transaction:<br/>write order + outbox event"]
    TX --> DB[("Order DB / Outbox")]
    DB --> W["Outbox publisher<br/>reads PENDING"]
    W -->|"basic.publish"| R{"RabbitMQ"}
    R -.->|"confirm ACK/NACK<br/>return"| W
    W -->|"mark SENT upon proper confirm"| DB
    R --> Q[("Billing queue")]
    Q --> C["Billing consumer<br/>idempotent"]
```

Example outbox table:

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(120) PRIMARY KEY,
    event_type VARCHAR(160) NOT NULL,
    exchange_name VARCHAR(180) NOT NULL,
    routing_key VARCHAR(180) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Within **the same DB transaction**:

```sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES ('ord-9001', 'CREATED');

INSERT INTO outbox_events (
    event_id, event_type, exchange_name, routing_key, payload_json)
VALUES (
    'evt-1001',
    'commerce.order.created.v1',
    'lab.confirm.events',
    'commerce.order.created.v1',
    '{"eventId":"evt-1001","orderId":"ord-9001","schemaVersion":1}'
);

COMMIT;
```

**Assumption:** the `orders` table exists with illustrative columns; this is a transactional SQL example, not a complete application migration. Another outbox worker reads `PENDING` records, publishes them, and updates status after checking **confirm + returned-message** outcomes appropriately.

### 11.2. Duplicate Publications Can Still Occur, Without Silent Drops

```text
Outbox PENDING
    → publish eventId=evt-1001
    → broker receives + ACKs
    → worker dies before updating outbox to SENT
    → new worker reads PENDING and republishes evt-1001
```

Thus, an outbox converts the problem from **uncontrolled event loss** to **at-least-once publication with possible duplicates**. Consumers must be idempotent by `eventId` or business key:

```sql
CREATE TABLE processed_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    PRIMARY KEY (consumer_group, event_id)
);
```

Billing records `(billing, evt-1001)` and the invoice-creation side effect in **the same DB transaction** whenever feasible. Upon receiving the same event again, Billing skips the duplicate side effect and ACKs the delivery.

**Do not share a single processed-event marker across all consumer groups** if doing so causes Billing's completion to mark Notification as already processed. Each group has independent business responsibilities.

### 11.3. State Machine for an Outbox Publisher

| State | Meaning | Next Step |
|---|---|---|
| `PENDING` | Committed with business data, not yet confirmed published | Worker picks up to send |
| `IN_FLIGHT` | Publish attempt/seqNo assigned, awaiting result | Wait for confirm with timeout |
| `CONFIRMED` or `SENT` | Broker ACKed with no return violating the contract | Record timestamp, complete broker phase |
| `UNROUTABLE` | Message was returned | Alert and fix topology, optionally park |
| `RETRY_SCHEDULED` | NACK or UNKNOWN requiring retry | Backoff, attempt cap, stable event ID |
| `DEAD_LETTERED/FAILED` | Threshold exceeded or permanent failure | Operator investigation, controlled manual replay |

**Do not update to `SENT` before proper confirmation.** For a message that receives `basic.return` alongside a broker ACK, never record `SENT_TO_BILLING` when Billing's queue never received it. Record status based on concrete routing criteria.

### 11.4. Concurrent Outbox Workers

When running multiple outbox publisher instances, use a claim/lease mechanism (such as `SELECT ... FOR UPDATE SKIP LOCKED` in PostgreSQL within an appropriate transaction) to prevent multiple instances from routinely publishing the same event concurrently. However, lease expiration or worker crashes **can still cause republishing**; idempotency cannot be omitted.

Persist complete **routing key, exchange, payload/schema version, event ID, and attempt count** so debugging/replaying remains possible when a release changes topology.

## 12. Durability, Performance, and Load Limits

### 12.1. Confirm ACK Can Be Delayed by Persistence

For persistent messages routed to a durable queue, confirm timing depends on the storage mechanism. The broker may **batch disk writes** to optimize I/O, so confirm latency can rise to hundreds of milliseconds under load or slow disks. With quorum queues, replication/quorum overhead also contributes.

Do not set timeouts too low and treat every timeout as a broker failure. Measure actual latency under production load and topology, and bound the number of outstanding publishes.

### 12.2. Classic, Quorum, and Stream Differ in Data Guarantees

| Queue/Destination Type | Relation to Publisher Confirms | Notes |
|---|---|---|
| **Classic queue** | ACK reflects acceptance by the queue per its configured durability/persistence | A classic queue does not provide node-failure replication on its own like quorum |
| **Quorum queue** | ACK follows quorum acceptance/confirmation with the leader | Requires adequate replicas and a healthy cluster; does not create an exactly-once consumer |
| **RabbitMQ stream** | Has stream storage/offset/replication mechanics, confirms per applicable protocol/client | Do not equate with classic work queues; check client/protocol and retention |
| **Transient/non-durable** | Broker can ACK without persistence guarantees across restarts | Do not use ACK to infer long-term storage |

**A single-node quorum queue** does not prove node fault tolerance; provision an appropriate node/replica count. Do not enable quorum merely to fix publishing to the wrong exchange/routing key.

### 12.3. Confirm Throughput and the In-Flight Window

For example, if each publisher waits individually for one message taking 25 ms on average, the theoretical throughput of a **single sequential waiting thread** is severely bounded (ignoring other variables). With batch or async, multiple publishes can remain in flight and utilize the network more efficiently.

Factors to measure rather than guess:

- Inbound publish rate and confirm rate.
- **Confirm latency** p50/p95/p99, timeouts, NACK count, and return count.
- **Outstanding** publish count, total pending bytes, and retry rate.
- Queue depth, consumer ack rate, quorum health, and disk/memory alarms.
- Connection/channel churn, broker flow control, and network RTT.
- Disk saturation and replication impact.

**Principle:** cap in-flight message count/bytes, throttle down when the broker exhibits flow control/alarms, and avoid retry storms when the broker is overloaded.

### 12.4. Timeouts and Backoff

A minimal retry policy needs:

1. Maximum retry count and total duration caps.
2. Exponential backoff with jitter so multiple publishers do not retry simultaneously.
3. Unchanged `eventId` for the same business event.
4. Separation of **NACK**, **RETURN**, **UNKNOWN**, and **topology errors**.
5. Persistent queue/DB storage for unresolved publishes.
6. Alerting and manual intervention when thresholds are exceeded.

Do not republish directly from the Java Client I/O confirm callback; delegate that to a throttled publishing worker.

## 13. Security and Observability of Publisher Confirms

### 13.1. Least Privilege and Virtual Hosts

An application publisher typically needs:

- **Write** permission on the named exchanges it is authorized to publish to.
- Corresponding permissions only when it actually must **declare exchanges/queues/bindings** (do not grant broad `configure` rights if infrastructure owns topology).
- The exact virtual host matching the queues/bindings; an exchange with the same name in another vhost is a separate resource.
- TLS when traversing untrusted networks, with credentials/secrets managed externally.

Never hardcode passwords in Java or `application.yml` committed to Git. Never place tokens, passwords, or sensitive data into routing keys or tracing headers.

### 13.2. Correlated Logging, Not Just "Send OK"

A meaningful log entry:

```json
{
  "service": "order-service",
  "eventId": "evt-1001",
  "exchange": "lab.confirm.events",
  "routingKey": "commerce.order.created.v1",
  "publisherChannel": "publisher-1",
  "publishSeqNo": 41,
  "confirm": "ACK",
  "returned": false,
  "outcome": "BROKER_CONFIRMED",
  "confirmLatencyMs": 37
}
```

### 13.3. Signals and Actions Table

| Elevated Signal | Hypothesis | Investigation |
|---|---|---|
| Confirm timeout | Slow broker, network, disk, quorum/recovery | Confirm latency, channel/connection, node health |
| Broker NACK | Internal error processing publish | Broker logs, queue/cluster status |
| `NO_ROUTE` / returns | Misconfigured binding, missing queue, routing key version change | Exchange, queue, binding, alternate exchange |
| Channel `NOT_FOUND` error | Publisher used a non-existent exchange | Check deployed topology and names/vhost |
| Growing outstanding map | Publisher faster than broker/queue | In-flight limit, backpressure, publish rate |
| Increasing retry rate | Timeouts/returns/NACKs, flaky network | Isolate cause and prevent retry storm |
| Consumer duplicates | Publish retry or redelivery before consumer ACK | Event ID, processed-events table, DB transaction |
| Broker ACKed but Billing sees no event | Missing Billing binding while other queues receive | Check all expected subscriptions |

**Do not generate metrics from sensitive body contents.** Restrict access to logs and DLQs because failed messages may contain customer data.

## 14. Confirmation Boundary Test Matrix

| ID | Condition | Result to Verify |
|---|---|---|
| T1 | Send persistent message to a routed durable queue | Broker ACKs after queue accepts per appropriate semantics; do not infer consumer processed it |
| T2 | Named exchange exists, routing key mismatches, `mandatory=true` | `basic.return` before confirm; broker **may still ACK** |
| T3 | Also no route, but `mandatory=false` | No return; broker may still ACK, message may be dropped |
| T4 | Exchange exists, one of three queues is bound | No return merely because the other two queues are missing; must test topology |
| T5 | Publish to a misspelled/non-existent exchange | Channel error `NOT_FOUND`, not normal `NO_ROUTE` |
| T6 | Broker NACKs a seqNo | Publisher marks NACK and delegates to separate retry/investigation |
| T7 | Broker ACKs `seqNo=9, multiple=true` | All in-flight seqNos ≤ 9 on that channel are confirmed |
| T8 | Broker ACKs `seqNo=9, multiple=false` | Only publish seqNo=9 is confirmed |
| T9 | Two publisher channels both have seqNo=1 | Correlate each publish with its respective channel |
| T10 | Confirms arrive out of publish order | seqNo map handles correctly without relying on callback order |
| T11 | Connection lost after broker accepts, before confirm arrives | Publisher treats state as UNKNOWN; retry may duplicate |
| T12 | Outbox worker crashes after confirm, before status update | Next worker may resend; consumer is idempotent |
| T13 | Consumer ACKs, then Billing DB fails due to poor design | Publisher confirm does not detect downstream business failures |
| T14 | Quorum queue loses a node while quorum remains active | Verify confirms and cluster status per replica config |
| T15 | Quorum loses ability to satisfy confirm condition | Observe timeout/NACK/flow control; do not assume timely broker ACK |
| T16 | Publisher sends the same `eventId` twice with confirms | RabbitMQ does not automatically deduplicate publishes by `messageId` |
| T17 | `return` and confirm correlated by Spring with proper ID | `CorrelationData.getReturned()` is populated before ACK future under proper config |
| T18 | Publisher sends too fast, growing outstanding | In-flight cap/backpressure prevents unbounded memory growth |

**How to organize the lab:** use only test vhosts/queues; never intentionally kill a production broker, delete queues holding live data, or break quorum on a cluster serving real applications. Node/connection failure cases should be tested in an **isolated lab cluster** or via controlled simulation.

### 14.1. Inspecting with RabbitMQ CLI

With container `rabbitmq-lab` and vhost `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type messages_ready messages_unacknowledged consumers
docker exec rabbitmq-lab rabbitmqctl list_channels connection number confirm consumer_count
```

`list_channels` can help verify whether a channel has enabled confirm mode, depending on fields/RabbitMQ version. `messages_ready` can be 0 if consumers received/ACKed quickly; do not rely on a queue depth snapshot as sole proof that the publisher did not send.

## 15. Hands-On Exercises

### Exercise 1 — Distinguish Broker ACK from Consumer ACK

Draw two signal arrows:

1. Broker ACKs publish `evt-1001` back to Order Service.
2. Billing Service ACKs delivery `evt-1001` back to RabbitMQ.

**Question:** Must the two tag numbers match? Why does Order Service receiving a confirm not prove the invoice was written?

**Suggested Answer:** No. The publish sequence number belongs to the publisher channel and the delivery tag belongs to the consumer channel; the two signals are independent. The broker does not inspect the Billing database.

### Exercise 2 — Compute In-Flight Record States

A publisher channel sends seqNos `1, 2, 3, 4, 5`. The broker responds sequentially:

```text
basic.ack(2, multiple=false)
basic.ack(4, multiple=true)
basic.nack(5, multiple=false)
```

**Answer:** after the first ACK, `{1,3,4,5}` remain; after the `multiple=true` ACK up to 4, `{5}` remains; after NACK on seqNo 5, it is no longer in-flight, and the corresponding message must be routed to error/retry handling.

### Exercise 3 — Unroutable Publish Still Gets ACKed

Create a topic exchange with binding `commerce.order.created.v1`. Publish `warehouse.stock.low.v1` with `mandatory=true`, enabling return and confirm callbacks.

**Expected Observation:** the broker may send `basic.return(NO_ROUTE)` before the confirm ACK. **Do not** print "message reached Billing" simply because of the ACK.

### Exercise 4 — Simulate Publisher Timeout

In an isolated lab, simulate the publisher losing its connection after sending a message but before receiving a confirm. Upon restart, the outbox worker resends the same `eventId`. The consumer stores `(consumer_group,eventId)` with a unique key.

**Expected Result:** the message may be published/consumed twice, but **the invoice is created only once**. Note the exact point at which the publisher cannot know the true outcome.

### Exercise 5 — Compare Three Confirm Strategies

Publish N messages with distinct `eventId` values:

- Wait for confirm after **each** message.
- Send in **batches** of 50 or 100 messages, then wait.
- Use **async callbacks** with bounded in-flight.

Measure total publish time, ACK latency, outstanding count, and error count. **Do not treat a small benchmark as production performance data** because results depend on disk, network, queue type, and broker configuration.

### Exercise 6 — Spring `CorrelationData`

With `publisher-confirm-type=correlated`, `publisher-returns=true`, and `template.mandatory=true`, send two distinct event IDs:

1. An event with a valid binding.
2. An event with no matching binding.

**Suggested Answer:** the first receives a confirm ACK with `getReturned()==null`; the second may receive an ACK with `getReturned()!=null`. Ensure each `CorrelationData` has a unique ID to capture the exact per-send result.

### Exercise 7 — Billing Subscription Lost Individually

A named topic exchange routes to Notification and Analytics queues; Billing's binding is removed.

**Question:** are confirms + mandatory returns alone enough to detect that Billing missed the message?

**Answer:** No. Because other queues still receive it, the broker can ACK without returning. You need topology testing, binding/queue monitoring, and consumer group contracts.

## 16. Quick Review Questions

**Q1.** Does calling `basicPublish` without throwing an exception prove the broker durably persisted the message?

**Answer:** No. You must handle publisher confirms and ensure appropriate queue/message durability configuration.

**Q2.** Are publisher confirms enabled at the connection or channel level?

**Answer:** **Channel**. Call `confirmSelect()` on every publisher channel to be tracked.

**Q3.** Does the broker sending `basic.ack` to the publisher mean Billing has ACKed the delivery?

**Answer:** No. The two acknowledgement mechanisms are independent.

**Q4.** What does `multiple=true` mean in a publisher confirm?

**Answer:** It ACKs/NACKs all outstanding publishes with a seqNo not exceeding the marker on **the same publisher channel**.

**Q5.** Can an unroutable message with `mandatory=true` still receive a confirm ACK?

**Answer:** Yes. The broker processed the decision that there is no destination queue; `basic.return` is what reports the unroutable status.

**Q6.** Does `basic.return` prove the message reached **no** queue at all?

**Answer:** It is a signal that it was unroutable under `mandatory` and the applied handling path. If an alternate exchange/other route exists, evaluate the actual topology.

**Q7.** Does a publish timeout mean the broker did not receive the message?

**Answer:** No. The outcome may be UNKNOWN; retries must tolerate potential duplicates.

**Q8.** Can a publisher seqNo serve as the `eventId` across reconnects?

**Answer:** No. SeqNo is scoped only to a publisher channel; the event ID must be stably generated by the application contract.

**Q9.** Do confirms guarantee every consumer group received the message?

**Answer:** No. If only a subset of queues were routed to, confirms/returns do not indicate which group is missing.

**Q10.** Why does an outbox still need an idempotent consumer?

**Answer:** A worker may send and receive a broker ACK, then crash before writing `SENT`, and subsequently resend.

**Q11.** Should you republish directly inside the Java Client confirm callback?

**Answer:** No. Callbacks may run on an I/O thread; offload retries to a controlled publishing worker.

**Q12.** When should you use async confirms instead of waiting per message?

**Answer:** When high throughput or multiple in-flight messages are required; in exchange, you must manage sequence correlation, pending state, timeouts, and backpressure.

## 17. References

Verify against your exact RabbitMQ and library versions, especially when using quorum queues, Spring AMQP, and callback mechanisms:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK boundaries, confirm ordering, `mandatory`/return, persistence, and quorum.
- [RabbitMQ — Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): `confirmSelect`, individual, batch, asynchronous confirms, sequence numbers.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): channel errors, mandatory returns, and behavior when an exchange does not exist.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): message safety, retry/retransmit, and deduplication.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, confirmations, and availability during node failures.
- [Spring AMQP — RabbitTemplate and Correlated Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, confirm callbacks, returns, and scoped operations.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory` and publisher confirms/returns.

## 18. Summary

**Publisher confirms** verify the **boundary from the publisher to RabbitMQ**, not downstream consumer business processing. When a publisher enables `confirm.select` on a channel, the broker uses `basic.ack` or `basic.nack` along with a publish sequence number and `multiple` flag to respond to send attempts. For persistent messages in durable or quorum queues, ACK timing depends on queue acceptance and corresponding storage/replication guarantees; meanwhile, an unroutable message **can still receive an ACK**.

To publish messages reliably, combine **publisher confirms with `mandatory`/`basic.return`, proper exchange–queue–binding configuration, UNKNOWN state handling, retry/backoff, transactional outbox, and consumer idempotency**. With Java Client or Spring AMQP, choose synchronous/batch/async confirms based on throughput and operational capability; monitor confirm latency, returns, NACKs, in-flight counts, queue backlog, quorum health, permissions, and resource limits. The goal is to know precisely **what the broker has confirmed** and never mistake that signal for **the entire system having completed business processing**.
