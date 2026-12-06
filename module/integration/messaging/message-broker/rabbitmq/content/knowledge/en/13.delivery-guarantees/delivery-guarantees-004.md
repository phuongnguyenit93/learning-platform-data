# Combining Durable Queues, Persistent Messages, and Publisher Confirms in RabbitMQ

## 1. Context: "Sent" Is Different from "Safely Stored"

An Order Service creates an order, saves data to its database, and emits an `order.created` event to RabbitMQ. After sending, RabbitMQ may crash or the service may lose connectivity. If the event is no longer in the queue when the system recovers, Inventory Service will not know to reserve stock, even though the publisher called `basicPublish(...)` successfully.

Three configurations commonly appear in answers:

1. **Durable queue**: the queue survives a broker restart.
2. **Persistent message**: the publisher requests the message be stored durably rather than transiently.
3. **Publisher confirms**: the publisher receives broker feedback that the publication was handled per queue semantics, indicating when the event can transition to published.

**All three are needed when the goal is reducing message loss from broker restarts along the publish path**, yet they solve three distinct problems. You cannot toggle a single property and conclude the system is exactly-once.

This lesson belongs to the **Delivery Guarantees** chapter of the RabbitMQ module—covering exchanges, queues, bindings, and routing through Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

### Learning Objectives

After completing this lesson, you can:

- Distinguish the durability of **queue metadata**, **message contents**, and **broker publish confirmation**.
- Explain why a durable queue holding transient messages can still lose messages on restart.
- Declare durable exchanges/queues and publish `deliveryMode=2` using Java Client or Spring AMQP.
- Enable publisher confirms and handle ACK/NACK/timeout as well as `basic.return` on misrouting.
- Build a consumer with manual ACK and idempotency to achieve application-level at-least-once behavior.
- Evaluate safety differences between single-node classic queues and replicated quorum queues.
- Practice restarting the broker, reading queues after restart, and observing confirms before declaring success.
- Design outbox/inbox, capacity limits, DLX, and monitoring for production deployments.

> **Guarantee note:** Durable + persistent + confirms **is not** an atomic transaction across the producer database, broker, consumer database, and external APIs. The practical target is normally **at-least-once delivery + idempotent business processing**.

## 2. Three Components Protecting Three Different Failure Points

~~~mermaid
flowchart LR
    P["Publisher<br/>persistent message"] -->|"basic.publish"| EX["Durable exchange"]
    EX -->|"durable binding"| Q["Durable queue"]
    Q -->|"basic.deliver"| C["Consumer<br/>manual ACK"]
    Q -.->|"publisher confirm"| P
    C --> DB["Business DB<br/>idempotency"]
    C -.->|"consumer ACK after commit"| Q
~~~

The diagram illustrates the ideal send/receive path and **does not** mean RabbitMQ guarantees the database committed.

| Component | AMQP setting | What does it protect? | What does it not protect? |
| --- | --- | --- | --- |
| Durable queue | `queueDeclare(..., durable=true, ...)` | **Queue metadata** is recovered after broker restart | Automatically turning transient messages into persistent ones |
| Persistent message | `BasicProperties.deliveryMode=2` | Message requested for durable storage per queue semantics | Non-durable queues surviving restarts |
| Publisher confirm | `confirmSelect()` and `basic.ack/nack` | Publisher knows broker accepted responsibility for the publication | Whether consumer executed business logic |
| Durable exchange | `exchangeDeclare(..., durable=true)` | Exchange can survive restarts | Auto-creating valid bindings/queues if topology is wrong |
| Consumer manual ACK | `basicConsume(autoAck=false)` | Removes delivery only when consumer confirms | Preventing duplicates when ACK is lost |
| Business idempotency | Unique inbox / business operation key | Blocks duplicate side effects | Putting an unpublished event into a queue |

### 2.1. A Mental Model

~~~text
DURABLE QUEUE:
  Will the "mailbox" still exist after a broker restart?

PERSISTENT MESSAGE:
  Are the contents inside the "mailbox" marked for durable storage?

PUBLISHER CONFIRM:
  Has the broker confirmed taking responsibility for this send?

CONSUMER ACK:
  Has the consumer finished deciding the outcome of this delivery?

IDEMPOTENCY:
  If the same event arrives again, will the business action repeat?
~~~

No single flag answers all five questions.

## 3. Durable Queue Means Durability of the Queue Resource

In RabbitMQ Java Client:

~~~java
channel.queueDeclare(
    "orders.created",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    null    // arguments
);
~~~

`durable=true` tells the broker to persist the queue's metadata so it can be restored on broker restart. It does not guarantee every message inside the queue has been durably written.

### 3.1. Comparing Queue Attributes

| Attribute | Value for critical work queues | Meaning |
| --- | --- | --- |
| `durable` | `true` | Restore queue after restart |
| `exclusive` | `false` | Queue lifecycle is not tied to the declaring connection |
| `autoDelete` | `false` | Do not delete queue when the last consumer leaves |
| `x-queue-type` | `classic` or `quorum` by design | Determines storage, replication, operations |
| TTL/max-length/DLX | Intentional settings | Directly affects message retention |

**Durable does not mean permanent forever:** operators can still delete the queue; TTL/policies can expire messages; an auto-delete queue can be deleted if triggered; lost storage/volumes still lose data.

### 3.2. Why Are Exclusive and Auto-Delete Unsuitable?

An `exclusive=true` queue belongs to one connection and is deleted when that owning connection closes. Even if code sets `durable=true`, expecting it to outlive process/broker restarts contradicts the exclusive lifecycle.

An `autoDelete=true` queue disappears once its last consumer cancels after previously having consumers. That is dangerous if publishers still emit commands into that queue.

For temporary session/RPC reply queues, exclusive/auto-delete can make sense. For `payments.commands`, `billing.events`, or work needing backlog retention while consumers are offline, choose **durable + non-exclusive + non-auto-delete**.

### 3.3. RabbitMQ 4.3 Version Note

RabbitMQ 4.3 deprecates **non-durable, non-exclusive classic queues** and disallows declaring them by default. When needing temporary queues, prefer exclusive server-named queues; for long-lived queues, choose durable queues rather than relying on non-durable non-exclusive queues.

## 4. Durable Exchanges and Bindings Must Also Be Consistent

Messages pass through an **exchange and binding** before reaching a queue. A durable queue can still miss publishes **after a restart** if the publisher sends to an exchange that vanished because it was non-durable or lost its bindings/topology.

~~~java
channel.exchangeDeclare(
    "orders.events",
    BuiltinExchangeType.TOPIC,
    true  // durable exchange
);

channel.queueDeclare(
    "billing.order-created",
    true, false, false, null
);

channel.queueBind(
    "billing.order-created",
    "orders.events",
    "order.created"
);
~~~

Checklist to verify:

1. Target exchange exists with the right type.
2. Exchange has `durable=true` if it must survive restarts.
3. Target queue is durable and exists.
4. Binding key matches routing key (direct/topic/headers/fanout semantics).
5. Topology lives in the **correct virtual host**.
6. Publisher holds `write` permission on the exchange; provisioning component holds `configure` per policy.

**Without valid routing, persistent + confirms can still confirm a publish that entered no queue.** Use `mandatory=true` and handle `basic.return` if an event must reach at least one queue.

### 4.1. Incompatible Queue Redeclaration

If `billing.order-created` already exists as **non-durable**, calling `queueDeclare` with `durable=true` under the same name normally throws `PRECONDITION_FAILED` and closes the channel.

Never change the type/durability of an important queue by deleting and recreating it casually; perform a **migration to a new queue**, preserve backlog, shift routing, and reconcile before cleanup.

## 5. Persistent Message: A Per-Publication Property

In AMQP 0-9-1, `delivery_mode` inside `BasicProperties` typically has two values:

| Delivery mode | Java | Meaning |
| --- | --- | --- |
| `1` | `deliveryMode(1)` | Transient |
| `2` | `deliveryMode(2)` | Persistent |

Example:

~~~java
AMQP.BasicProperties properties =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .contentType("application/json")
        .messageId("evt-123")
        .build();

channel.basicPublish(
    "orders.events",
    "order.created",
    properties,
    "{\"eventId\":\"evt-123\"}".getBytes(StandardCharsets.UTF_8)
);
~~~

Java Client constants can be used:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    body
);
~~~

However, if the body is JSON, set `contentType=application/json` in your properties instead of using `PERSISTENT_TEXT_PLAIN` and mistakenly assuming the content type is JSON.

### 5.1. Persistent Does Not Simply Mean "In RAM vs On Disk at All Times"

RabbitMQ 4.x stores messages using disk-backed structures; even transient messages can be flushed to disk during operation. The key difference lies in **recovery semantics after restart and when the publisher is confirmed**, not a simplistic "transient stays only in RAM" rule.

Per the RabbitMQ Queues guide, a **transient message in a durable queue can be discarded during recovery**, even if it was previously written to disk. Therefore:

> **You must set `deliveryMode=2` on every publication that the business expects to survive a restart.**

### 5.2. Are Quorum Queues Different?

Quorum queues store data on disk using replication/consensus; they do not treat delivery mode identically to classic queues for primary storage. **Nevertheless, publishers should still set persistent mode for critical events**, especially if messages might be **dead-lettered** to another queue: dead-lettering preserves the original delivery mode, and a classic target queue needs persistent mode to recover messages.

Do not treat quorum queues' storage model as an excuse to omit proper publisher contract properties.

## 6. Publisher Confirms: When Does the Broker Accept Responsibility?

Enable confirms:

~~~java
channel.confirmSelect();
~~~

Afterward, the broker sends publisher `basic.ack` or `basic.nack` **on the same publisher channel** for publications.

| What the publisher observes | Meaning |
| --- | --- |
| `basic.ack` | Broker handled the publication per destination semantics |
| `basic.nack` | Broker could not confirm the publication; classify/retry |
| No confirm before timeout | **UNKNOWN**; never assume broker did not receive it |
| `basic.return` then `basic.ack` | Unroutable under mandatory, yet broker processed the publish |

### 6.1. Why Can Persistent Alone Still Lose Messages?

Timeline:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant D as Disk
    P->>B: basic.publish(deliveryMode=2)
    B->>B: Receives publication, pending durable write
    Note over B,D: Broker crashes before durable confirm point
    Note over P: No confirm<br/>outcome must be treated as UNKNOWN
~~~

Without confirms, a publisher may treat a non-throwing `basicPublish` call as done and delete the original event in the application **before the broker actually accepts responsibility**. A broker crash in this window loses the event.

With confirms, the publisher **marks a publish successful only after a valid ACK and routing check**. If no ACK arrives, retain the original event and retry/reconcile with a stable ID.

### 6.2. Classic Queue Durability Caveat on Power Loss

RabbitMQ's publisher confirms documentation describes ACKing persistent messages on durable queues once persisted per the queue's persistence mechanism. Yet RabbitMQ's storage architecture analysis (2025) clarifies that **classic queues do not necessarily `fsync` before every publisher confirm**. Consequently, a **sudden host crash or power loss** can still lose a small amount of already-confirmed data under certain conditions.

Distinguish:

- **Normal broker/application restart**: durable queue + persistent messages is the baseline recovery mechanism.
- **Node process crash / OS crash / power loss**: safety depends on queue type, disk/cache, and sync timing.
- **Quorum queue with proper replica count**: confirmed messages carry stronger guarantees against node/partition failures as long as surviving members maintain majority.

Never promise "classic queue + ACK = zero message loss under any disaster."

### 6.3. Publisher Confirm ACK Still Is Not Consumer ACK

Consumers may be stopped, failing, or ACKing too early. Broker confirmation only answers the status of the **publish**; consumer business commits must be managed independently.

## 7. Combination Matrix: What Happens When One Layer Is Missing?

Assume exchange, binding, and queue are valid, with no TTL, overflow, DLX, or unexpected deletions.

| Queue | Message mode | Confirms | Broker restart | Notes |
| --- | --- | --- | --- | --- |
| **Non-durable** | Persistent `2` | Yes | Queue deleted on restart | Persistent cannot save a non-durable queue |
| **Durable** | Transient `1` | Yes | Queue survives, transient messages discarded in recovery | Confirms do not make transient messages persistent |
| **Durable** | Persistent `2` | **No** | Messages may survive, yet publisher doesn't know when persisted | Pre-persistence data loss window exists |
| **Durable** | Persistent `2` | **Yes** | Target configuration for publish protection across broker restarts | Evaluate classic vs quorum and crash/power-loss limits |
| **Quorum durable** | Persistent `2` | Yes | Confirms tied to quorum replicated acceptance | Stronger guarantee when majority stays healthy |
| **Durable** | Persistent `2` | Yes, **no binding** | No destination queue | Returns/AE must be handled; ACK alone is insufficient |
| **Durable** | Persistent `2` | Yes, consumer `autoAck=true` | Broker stores safely, consumer can still lose business work | Consumer ACK/idempotency is a separate layer |

The table describes **semantics**, not a physical storage test for every version. Never treat a single clean restart as proof the system survives all failures.

## 8. When to Use Classic vs. When to Use Quorum?

| Criterion | Classic queue | Quorum queue |
| --- | --- | --- |
| Queue durability | Supports `durable=true` | Durable by design |
| Storage | Disk-backed with classic semantics | Replicated log / consensus |
| Surviving node loss | A regular classic queue does not replicate for HA automatically | Fault-tolerant with sufficient quorum replicas |
| Confirms | Governed by disk persistence and queue state | After quorum replicas accept the publication |
| Latency / resources | Can be lighter depending on workload | Generally higher disk/network usage and confirm latency |
| Priority & queue features | Varies by version | Specific limitations/characteristics |
| Temporary / exclusive | Better suited for session queues | Not suitable |
| Delivery limit, poison messages | Policy/mechanism dependent | Built-in delivery-count/limit and DLX semantics |

### 8.1. Example Creating a Quorum Queue

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");

channel.queueDeclare(
    "orders.created.quorum",
    true,   // durable
    false,  // non-exclusive
    false,  // non-autoDelete
    args
);
~~~

Import `java.util.Map` and `java.util.HashMap`. Queue type is part of the declaration contract; an existing classic queue cannot be converted in place by redeclaring the same name with different arguments.

### 8.2. Replica Count and Majority

In a 3-member quorum queue cluster, a message receives a publisher confirm once accepted by quorum per queue mechanics. If a **majority of members** retain their data, RabbitMQ designs quorum queues not to lose confirmed messages.

However:

- No equivalent guarantee exists for **unconfirmed** messages.
- Running a single RabbitMQ node does not provide node-failure tolerance just because the queue type is quorum.
- If the cluster loses quorum, publish/consume availability can degrade.
- Replicas and good disks do not replace backups, DR plans, or protection against human deletions.

## 9. Safety Checkpoints of a Publication

~~~mermaid
sequenceDiagram
    participant APP as Order Service
    participant DB as Business DB / outbox
    participant BR as RabbitMQ
    participant Q as Durable queue
    participant C as Consumer

    APP->>DB: Commit order + outbox(evt-101)
    APP->>BR: basic.publish persistent, mandatory
    BR->>Q: Route and store per queue type
    Q-->>BR: Queue accepted
    BR-->>APP: Publisher confirm ACK
    APP->>DB: Mark outbox SENT per policy
    Q-->>C: basic.deliver
    C->>DB: Inbox transaction + business update
    C->>BR: Consumer ACK after commit
~~~

In the normal flow:

1. **DB commit + outbox** prevents losing the event before sending.
2. **Durable exchange/queue and persistent message** establish broker-side storage behavior.
3. **Publisher confirm** indicates the broker accepted responsibility for the publish.
4. **Mandatory return** checks for missing routes (when required).
5. **Consumer manual ACK** avoids deleting deliveries before business execution.
6. **Inbox/idempotency** reduces duplicate-processing risk on publisher retries or consumer redeliveries.

No single AMQP transaction spans all six checkpoints.

## 10. Java Client: Durable + Persistent + Confirms Publisher

The **self-contained** example below uses Java 11+ with Maven artifact `com.rabbitmq:amqp-client`. Lab RabbitMQ runs at `localhost:5672`, with credentials provided via environment variables.

The program:

- Declares a durable direct exchange and durable work queue.
- Binds `order.created`.
- Enables confirm mode and mandatory return callback.
- Sets `deliveryMode=2`.
- Publishes an event with a stable ID.
- Awaits broker confirm within a deadline.
- Does not delete the source event when confirmation is absent.

### 10.1. Java Code

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class DurablePublisherLab {

    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.orders.created";
    private static final String ROUTING_KEY = "order.created";

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");

        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("durable-publisher-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                QUEUE, true, false, false, null);
            channel.queueBind(
                QUEUE, EXCHANGE, ROUTING_KEY);

            // Separate unroutable detection from confirms.
            channel.addReturnListener(returned -> {
                System.err.println(
                    "RETURN code=" + returned.getReplyCode()
                    + " key=" + returned.getRoutingKey()
                    + " messageId=" +
                    returned.getProperties().getMessageId());
            });

            channel.confirmSelect();

            // With a real outbox, ID is generated when creating the logical event
            // and MUST stay identical across retries of the same event.
            String eventId = "evt-" + UUID.randomUUID();

            byte[] body =
                ("{\"eventId\":\"" + eventId + "\"," +
                 "\"orderId\":\"O-1001\"}")
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)  // PERSISTENT
                    .build();

            channel.basicPublish(
                EXCHANGE,
                ROUTING_KEY,
                true,       // mandatory
                properties,
                body
            );

            // Sync confirm in lab for illustration: high-throughput
            // production should use async confirms / batching.
            channel.waitForConfirmsOrDie(10_000);

            System.out.println(
                "BROKER_CONFIRMED eventId=" + eventId);
        }
    }
}
~~~

### 10.2. Line-by-Line Analysis

| Code | Role |
| --- | --- |
| `exchangeDeclare(..., true)` | Durable exchange, needed for routing after restart |
| `queueDeclare(..., true, false, false, null)` | Durable queue, non-exclusive, non-auto-delete |
| `queueBind(...)` | Routing path for key `order.created` |
| `deliveryMode(2)` | Persistent message |
| `confirmSelect()` | Enables confirms on channel |
| `basicPublish(..., true, ...)` | Mandatory detects missing destination queue via return |
| `waitForConfirmsOrDie(10_000)` | Waits for ACK or throws/times out if not confirmed as expected |
| `messageId(eventId)` | Business event ID for tracing/idempotency |

**Limitations:** This program uses one publication and one queue; if topology changed or the exchange has an alternate route, seeing `BROKER_CONFIRMED` alone does not prove the business queue received it. The return callback only logs **for demo purposes**; production must correlate returns/confirms by publication ID and update outbox status reliably.

### 10.3. Why Not Wait for Confirm Per Message in Production?

If every publish waits a full network/disk round-trip, the publisher cannot pipeline. RabbitMQ recommends async confirms or batch confirms, especially with persistent messages where the broker flushes disk in batches.

Distinguish:

- **Safety:** waiting for broker confirm before marking success.
- **Throughput:** sending multiple in-flight publications, recording a pending map, and processing callbacks asynchronously.
- **Durability across publisher crashes:** requires a durable outbox, not merely an in-RAM pending map.

## 11. Java Client: Manual ACK Consumer to Complete the Flow

A publisher-confirmed message **does not mean** Inventory Service processed it. The consumer must ACK after the business transaction completes.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class ManualAckConsumerLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("manual-ack-lab");
             Channel channel = connection.createChannel()) {

            channel.basicQos(5);
            channel.basicConsume(
                "lab.orders.created",
                false, // AMQP manual acknowledgement
                (consumerTag, delivery) -> {
                    long tag =
                        delivery.getEnvelope().getDeliveryTag();

                    try {
                        String json = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);
                        // TODO: validate, process idempotently,
                        // commit business state before ACK.
                        System.out.println("Received: " + json);

                        channel.basicAck(tag, false);
                    } catch (RuntimeException businessError) {
                        // Avoid infinite loop in queue:
                        // DLX must be configured to retain failures.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag -> System.err.println(
                    "Broker cancelled: " + consumerTag)
            );

            // Keep demo process alive. Production uses a
            // lifecycle manager; do not sleep indefinitely like this.
            Thread.sleep(20_000L);
        }
    }
}
~~~

The snippet demonstrates a simple consumer **without transaction/idempotency or DLX implemented yet**. In practice:

- Do not use AMQP `autoAck=true` for tasks needing guarantees.
- ACK **after** business commit or durable handoff of the processing request.
- If the connection dies after commit but before the broker receives ACK, the message may **redeliver**.
- Use `eventId` + unique inbox records or operation idempotency, not `deliveryTag`.
- Never NACK a delivery if `basicAck` was already sent and threw an exception without knowing whether the broker received it.

## 12. Async Publisher Confirms for High Throughput

Java Client supports:

~~~java
channel.confirmSelect();

channel.addConfirmListener(
    (seq, multiple) -> handleConfirm(seq, multiple, true),
    (seq, multiple) -> handleConfirm(seq, multiple, false)
);
~~~

When sending, grab the publisher sequence number beforehand:

~~~java
long seq = channel.getNextPublishSeqNo();
pending.put(seq, eventId);
channel.basicPublish(exchange, key, props, body);
~~~

If `multiple=false`, the confirm applies to a single sequence. If `multiple=true`, it applies to **every pending entry with sequence ≤ seq**, including `seq` itself.

### 12.1. Why Is a Pending Map Needed?

~~~text
Pending:
  seq=100 -> evt-A
  seq=101 -> evt-B
  seq=102 -> evt-C
  seq=103 -> evt-D

Broker confirms: ACK(seq=102, multiple=true)

ACKed:
  evt-A, evt-B, evt-C

Still pending:
  seq=103 -> evt-D
~~~

Use `ConcurrentSkipListMap<Long, Pending>` and `headMap(seq,true)` to clear inclusive ranges. **Never assume a range-based ACK callback confirms only one publication.**

### 12.2. ACK/NACK Callbacks Are Not the Place to Retry

A callback should:

1. Locate the matching publication(s) in the pending map.
2. Record ACK/NACK, duration, attempt ID.
3. Remove the pending entry and release one in-flight slot per publication.
4. Forward the outcome to a retry/outbox coordinator via a bounded handoff.
5. Return promptly; never run blocking DB/network calls or `basicPublish` directly inside the callback.

If a channel disconnects with unconfirmed pending entries, the outcome is **UNKNOWN**; the broker may already have received the message while the confirm was lost. Retries must keep the logical event ID, and consumers must be idempotent.

### 12.3. Do Not Use a Global Sequence

Publisher sequence numbers are **channel-scoped**, so two channels can both have `seq=1`. Pending maps must be bound to channel identity/generation. With Spring `RabbitTemplate`, use `CorrelationData` so you do not manage cached channel sequences manually.

## 13. Spring Boot: Configuring Persistence and Correlated Confirms

With `spring-boot-starter-amqp`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

Meanings:

- `publisher-confirm-type=correlated`: enables publisher confirms bound to `CorrelationData`.
- `publisher-returns=true`: enables callbacks for returned messages.
- `template.mandatory=true`: requests returns when no queue route matches (where applicable).
- Spring listener container's `acknowledge-mode=auto`: ACKs **after handler succeeds** per policy; **differs** from AMQP `autoAck=true`.
- `prefetch=5`: caps deliveries awaiting ACK per consumer and broker semantics.

**Never commit real passwords to Git.** Lab configs use sample credentials; production needs secrets, TLS, and least-privilege permissions per virtual host.

## 14. Spring AMQP: Declaring Durable Topology

Example durable exchange and queue via Spring configuration:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DurableOrderTopology {

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(
            "lab.orders.events", true, false);
    }

    @Bean
    Queue orderQueue() {
        return new Queue(
            "lab.orders.created", true, false, false);
    }

    @Bean
    Binding orderCreatedBinding(
            DirectExchange orderExchange, Queue orderQueue) {
        return BindingBuilder.bind(orderQueue)
            .to(orderExchange)
            .with("order.created");
    }
}
~~~

`new Queue(name, true, false, false)` specifies `durable`, `exclusive`, `autoDelete` in order. Never redeclare an existing queue name with a different type/arguments; RabbitMQ may return `PRECONDITION_FAILED`.

In Spring Boot, `RabbitAdmin` can auto-declare topology beans when the app holds a connection and proper permissions. In production, standardize **one topology owner** (IaC or controlled `RabbitAdmin`) so different services do not diverge.

## 15. Spring AMQP: Persistent Messages and Confirm Outcomes

A `RabbitTemplate` can send persistent messages with `CorrelationData` per publication.

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

@Service
public class ReliableOrderEventPublisher {

    private final RabbitTemplate rabbit;

    public ReliableOrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public String publish(String eventId, String json) {
        String attemptId = UUID.randomUUID().toString();

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader("attempt-id", attemptId);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation =
            new CorrelationData(attemptId);

        // Register callback before send.
        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.println(
                    "UNKNOWN event=" + eventId
                    + " attempt=" + attemptId);
                return;
            }

            if (!confirm.isAck()) {
                System.err.println(
                    "NACK event=" + eventId
                    + " reason=" + confirm.getReason());
                return;
            }

            if (correlation.getReturn() != null) {
                System.err.println(
                    "RETURNED+ACK event=" + eventId
                    + " code=" +
                    correlation.getReturn().getReplyCode());
            } else {
                System.out.println(
                    "ACK_NO_RETURN event=" + eventId);
            }
        });

        rabbit.send(
            "lab.orders.events",
            "order.created",
            message,
            correlation
        );

        return attemptId;
    }
}
~~~

### 15.1. What the Code Proves — and Does Not Prove

- The message carries `deliveryMode=PERSISTENT`.
- A `CorrelationData` exists per publish attempt with a `CompletableFuture` receiving ACK/NACK.
- When mandatory returns are correlated by the framework, `getReturn()` holds the returned message.
- `eventId` is the logical event ID; `attemptId` differentiates individual send attempts for the same event.
- `publish(...)` **does not wait synchronously for the confirm**; returning `attemptId` only indicates `send` was called, **not** that the broker ACKed.
- The callback only logs and does not update a durable outbox. Production must retain the original event and manage outcomes/retries durably.
- `getReturn()==null` does not prove the intended business queue received it, especially if an alternate exchange exists.
- If `rabbit.send(...)` throws, broker receipt may still be uncertain; use `UNKNOWN`/reconciliation whenever non-receipt cannot be proven.

### 15.2. Spring Listener ACK Is a Separate Mechanism

~~~java
@RabbitListener(queues = "lab.orders.created")
public void handle(String json) {
    orderService.applyIdempotently(json);
    // Spring AUTO ACKs when handler succeeds per policy.
}
~~~

This is a skeleton requiring valid components/services. If the listener offloads work to a thread pool and returns immediately, Spring can ACK **before the async work completes** unless proper framework async listener semantics are used. Process synchronously inside the transaction or configure appropriate manual/async acknowledgements.

## 16. Mandatory Returns: Confirmed Does Not Mean Inside a Queue

Even with durable queues, persistent messages, and confirms configured, a publication can still **reach zero queues** if exchange/routing key/bindings mismatch.

~~~text
Exchange: orders.events (direct)
Binding:  order.created -> lab.orders.created

Publisher sends key: order.created.v2
=> No matching binding.
=> Broker may publisher-confirm ACK because it processed the publish.
=> Yet no message exists in the business queue.
~~~

When routing is mandatory, set `mandatory=true`:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created.v2",
    true, // mandatory
    persistentProperties,
    body
);
~~~

Register a return callback to receive `basic.return`, commonly with `replyCode=312, replyText=NO_ROUTE`. For unroutable mandatory publishes, RabbitMQ sends the return **before** the publisher confirm. One publication can receive **RETURNED + confirm ACK** together; the two signals do not contradict each other.

### 16.1. Alternate Exchanges Are a Special Case

If the primary exchange has an **alternate exchange**, messages failing primary bindings may route to a fallback queue without triggering a return. That **does not prove the message entered the business queue**. Monitor alternate queues, enforce routing contracts, and establish a replay procedure.

### 16.2. Distinguishing "Queue Exists" from "Consumer Exists"

A durable queue existing with a matching binding yet **no active consumer** is still a valid routing target. Publisher confirms and mandatory returns do not care whether any consumer is currently online. Messages can sit `Ready` in the queue until a consumer starts.

## 17. TTL, Max-Length, and Policies Can Evict Already-Confirmed Messages

Durability does not mean messages live forever. The broker enforces multiple retention rules:

| Mechanism | What can happen? | Action needed |
| --- | --- | --- |
| Message TTL | Message expires before consumer reads it | Choose retention aligned with business SLA |
| Queue TTL | Unused queue is deleted | Review durable queue expiry policies |
| Max-length / max-length-bytes | Messages dropped or publishes rejected | Monitor queue depth/bytes |
| Overflow `drop-head` | Older messages dropped despite prior confirms | Assess event-loss risk |
| Overflow `reject-publish` | Broker may send publisher NACK | Handle NACKs and backpressure |
| Consumer ACK | Delivery deleted after ACK | ACK only after business commit |
| DLX | Failed/expired messages routed to another exchange | Verify destination topology and retention |
| Admin purge/delete | Messages or queue deleted | Access control, auditing, backups |

**Confirm ACK means the broker accepted responsibility at confirmation time; it does not override TTL, overflow policies, administrator deletions, or consumer ACK behavior.**

RabbitMQ policies/operator policies can be applied outside code arguments. When debugging missing messages in production, check the **effective policy** on the vhost/queue, not just `queueDeclare` in source code.

## 18. Retries and Dead-Lettering Also Need Durability Protection

~~~mermaid
flowchart LR
    P["Publisher persistent + confirm"] --> E["Durable exchange"]
    E --> Q["Durable work queue"]
    Q --> C["Manual-ACK consumer"]
    C -->|"NACK requeue=false"| DX["Dead-letter exchange"]
    DX --> DQ["Durable DLQ"]
~~~

When a consumer rejects, a message expires via TTL, or relevant limits are exceeded, RabbitMQ can forward the message via a dead-letter exchange if the queue has a DLX configured.

If a DLQ is used to investigate or replay critical failures:

- DLX and DLQ must exist, with valid bindings and stable lifecycles.
- DLQ should be durable; retry/DLQ must have suitable retention.
- Messages must carry an appropriate delivery mode if expected to survive restarts in target queues.
- Preserve event ID, schema version, retry metadata, and source info.
- Monitor failure queues; do not assume a DLQ has an active consumer automatically.
- Retry rules must cap attempts and include backoff.

### 18.1. Hot Requeue Is Not Safe Retry

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

`requeue=true` can put a message back into the queue immediately, creating a tight loop when consumers fail consistently. Never use infinite requeue for poison messages; use bounded retry queues/DLX/delayed retries and a DLQ.

### 18.2. Quorum Dead-Lettering and Delivery Mode

Quorum queues support at-least-once dead-lettering under appropriate configurations, yet can still create **duplicates in the target DLX queue** on publish/confirm retries. RabbitMQ also preserves message delivery mode when dead-lettering; if a classic target queue must recover messages after a restart, the original publisher should set `deliveryMode=2`.

## 19. Consumer Manual ACK and Idempotency: The Layer After the Broker

Publisher confirms do not prove the consumer's business transaction completed.

~~~text
T0 Publisher receives confirm ACK.
T1 Consumer receives delivery.
T2 Consumer writes DB, COMMIT succeeds.
T3 Consumer sends ACK, yet connection drops.
T4 Broker sees no ACK and redelivers message.
T5 New consumer must avoid repeating side effects.
~~~

Therefore:

1. Use `autoAck=false` in Java Client or an appropriate Spring ACK mode.
2. Execute business logic and commit before consumer ACK.
3. If an ACK is lost, tolerate broker redelivery.
4. Dedupe by **business event ID** or operation ID, never by delivery tag.
5. Separate transient failures from data errors; use retries/DLQ per policy.

### 19.1. `redelivered` Is Also Insufficient

A message resent by a publisher may be delivered by the broker **for the first time** with `redelivered=false`, even though the same logical event was already processed. This flag only reflects broker message delivery history; it does not replace an inbox table or idempotent business operations.

## 20. Transactional Outbox: Protecting Producer DB to RabbitMQ

The three broker-side settings do not fix **DB committed yet producer died before publishing**.

~~~text
Order API:
  BEGIN TRANSACTION
    INSERT order
    INSERT outbox(eventId=evt-42, status=NEW)
  COMMIT

Outbox dispatcher:
  reads NEW/RETRYABLE events
  publishes persistent to durable topology
  tracks publisher confirm and basic.return
  if ACK + routing policy met -> mark SENT
  if NACK -> retry with backoff
  if timeout/connection lost -> UNKNOWN and reconcile
~~~

Example schema:

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

### 20.1. Why Can an Outbox Still Publish Duplicates?

If the broker receives an event and sends a publisher ACK yet the process dies **before marking the outbox row `SENT`**, another dispatcher can republish the same event after restart. This is normal in at-least-once systems.

**Keep the same `eventId` for the same logical event across retries**, while optionally generating a new `attemptId` per send attempt. Consumers must dedupe by the stable event ID, not the attempt ID or `redelivered` flag.

## 21. Transactional Inbox: Preventing Duplicates on the Consumer

A simple mechanism with a relational database:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside **one DB transaction**:

1. Attempt to insert `(consumer_name, event_id)` protected by a unique constraint.
2. If it already exists, skip the business side effect.
3. If it is new, update business state.
4. COMMIT the transaction.
5. ACK the RabbitMQ delivery **after** commit.

Never do `SELECT exists` and perform side effects before inserting without a transaction/unique constraint; two consumers can race past the check. `consumer_name` and tenant scoping must be accurate: Billing and Audit can both legitimately process the same event from separate queues.

If the side effect calls an external **payment gateway / email API** outside the DB, a transactional inbox does not span that API. API-supported idempotency keys, operation state, and reconciliation are needed.

## 22. Practical Failure Matrix When Combining All Three Components

| Failure | Likely outcome | Mitigation |
| --- | --- | --- |
| Normal broker restart | Durable queues and unACKed persistent messages restored per queue semantics | Durable + persistent |
| Non-durable queue + persistent message | Queue disappears on restart | Choose durable queue |
| Durable queue + transient message | Queue survives, message dropped during recovery | Set `deliveryMode=2` |
| Publisher called publish, no confirm yet | Unknown whether broker received | Confirms + outbox |
| Confirm ACK lost | Broker may already have received the event | `UNKNOWN` + idempotent retry |
| Broker ACKs unroutable publication | Message misses business queue | Mandatory returns / AE monitoring |
| Consumer crashes before ACK | Message can redeliver | Manual ACK + idempotency |
| Consumer commits, ACK lost | Side effect may repeat | Inbox / operation ID |
| Queue TTL / overflow | Messages removed per policy | Retention, DLX, backpressure |
| Classic host power loss | Some confirmed messages may be lost depending on sync/storage | Quorum, DR/replay |
| Quorum loses majority | Publisher confirms may slow down or stall | Majority health, retry/unknown |
| Docker volume deleted | Broker data lost | Persistent volumes, backups |
| Admin purge / delete | Messages/queues wiped | RBAC, auditing, recovery |
| Publisher retries same event | Two publications may both enter the queue | Stable event ID + inbox |

Guarantees are always tied to a **specific failure model**, not a slogan like "enable durable and nothing is ever lost."

## 23. Lab with RabbitMQ Docker Compose Using a Volume

Example `compose.yaml` for a **local** environment:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: lab-password-change
    volumes:
      - rabbitmq-data:/var/lib/rabbitmq

volumes:
  rabbitmq-data:
~~~

Use an image/tag verified in your environment; these credentials are lab examples only, never for production. The `rabbitmq-data` volume ensures broker data does not vanish merely because the container is recreated while the volume remains.

Start up:

~~~bash
docker compose up -d rabbitmq
docker compose ps
~~~

Set environment variables for the Java program:

~~~bash
export RABBITMQ_USER=labuser
export RABBITMQ_PASSWORD=lab-password-change
~~~

On Windows PowerShell, use the corresponding environment-variable assignment syntax. Never place real passwords in code or logs.

**Do not run `docker compose down -v` when you want to keep data**, as that command deletes the Compose project's named volumes. Run fault-injection experiments only on disposable vhosts/brokers.

## 24. Lab A: Verifying Durable + Persistent + Confirms Across Restarts

### 24.1. Steps

1. Start the broker with Compose.
2. Run `DurablePublisherLab` from Section 10 to create the durable exchange, queue, binding, and publish a persistent message.
3. Verify the publisher received a confirm ACK.
4. **Do not start the consumer yet** so the message remains `Ready`.
5. Record the `messageId` and `Ready` count before restart.
6. Restart the broker.
7. Verify the queue is still present and the unACKed message remains.
8. Start `ManualAckConsumerLab`, process, and ACK the message.

Reference commands:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged
docker compose restart rabbitmq
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged
~~~

Check the correct virtual host. If leftover messages exist from earlier runs, verify by message ID rather than assuming the `Ready` count must equal 1.

### 24.2. Expectations and Limitations

- The durable queue is restored after broker restart.
- The confirmed, unACKed persistent message is expected to survive a normal restart per queue semantics.
- When the consumer runs, the message is delivered and can be ACKed.

A single `docker compose restart` **does not prove** safety against power loss, OS crashes, disk failure, volume deletion, or loss of quorum majority. Never draw disaster-recovery conclusions from a clean restart lab alone.

## 25. Lab B: Proving Transient Messages Are Not Protected by a Durable Queue

Create a **separate durable lab queue** with no consumer. Publish two messages:

~~~java
AMQP.BasicProperties transientProps =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(1)
        .messageId("evt-transient")
        .build();

AMQP.BasicProperties persistentProps =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .messageId("evt-persistent")
        .build();
~~~

Both use the same valid exchange/binding with publisher confirms enabled. Run:

1. Publish the transient event and wait for confirm.
2. Publish the persistent event and wait for confirm.
3. Record the queue `Ready` count and message IDs.
4. Restart the broker with no consumer running.
5. Read the remaining messages in the queue.

Under RabbitMQ queue recovery semantics, **the transient message is discarded during recovery**, while the confirmed persistent message can be recovered if storage/queue conditions are met. That a transient message may occasionally be paged to disk before restart **does not** make it persistent.

If results differ, check TTL/overflow policies, queue type, DLX, vhost, volume, and consumer ACK timing rather than assuming a broker bug from a single run.

## 26. Lab C: Lost Confirm and Republishing with a Stable Event ID

To demonstrate the uncertainty window:

1. Use a durable queue with persistent messages and confirms.
2. Publish `evt-unknown`, then simulate connection loss before the confirm callback arrives.
3. Outbox keeps the event in `UNKNOWN` state—**never concluding the broker definitely did not receive it**.
4. Open a new connection/channel and retry the same `eventId` per policy.
5. The test consumer uses an inbox with unique event IDs to block duplicate side effects.
6. Correlate publisher attempts, consumer deliveries, and inbox conflict logs.

Network confirm loss depends on timing; unit tests on the outbox state machine simulate this deterministically far better than trying to sever a connection within a millisecond.

### 26.1. Lab D: Bad Binding and Mandatory Return

1. Direct exchange bound to `order.created`.
2. Publisher sends `order.created.v2` with `mandatory=true`.
3. Observe `basic.return` and publisher confirm ACK appearing together.
4. Verify the message did not enter the business queue.
5. Add a valid binding and republish with the same logical event ID.
6. If an AE exists, inspect the alternate queue before claiming no destination received it.

## 27. Performance: Async Confirms and Pending Limits

Publisher confirms do not require waiting synchronously after **every single message**. Under high throughput, the broker batches disk operations; asynchronous confirms allow the publisher to keep multiple publications in flight.

| Strategy | Advantage | Trade-off |
| --- | --- | --- |
| `waitForConfirmsOrDie` after each publish | Simple to understand and lab | Low throughput due to per-message round-trips |
| Publish batch then wait for confirms | Fewer round-trips | Must manage batches and per-event errors |
| Async confirm listeners | High throughput | Pending map / correlation and concurrency |
| Spring `CorrelationData` future | Framework manages cached channels | Must manage outcomes/outbox |
| Outbox + async confirms | Durable event source across publisher crashes | Higher complexity, much higher reliability |

For instance, if a publisher sends 8,000 messages/second while the broker confirms only 5,000 messages/second for one minute, pending entries could grow by roughly **180,000 entries** if uncapped.

Configure:

- A `maxInflightMessages` cap.
- An in-RAM payload/reference byte cap.
- Timeout / `UNKNOWN` handling and backoff.
- Lightweight callbacks that never run DB queries or immediate retries.
- Metrics for p95/p99 confirm latency, pending count, blocked connections, and memory/disk alarms.
- Inspection of quorum replica/leader health and disk I/O if confirm latency spikes.

**Never raise pending limits indefinitely** to mask a slow broker/consumer; apply backpressure and capacity planning.

## 28. Security and Cluster Operations

### 28.1. Permissions and Accounts

- Publishers hold `write` permission on required exchanges; never use default admin accounts.
- Consumers hold `read` permission on required queues.
- Provisioners/topology owners hold `configure` within explicit scopes.
- Separate virtual hosts when isolation is needed.
- Use TLS outside trusted environments.
- Never log full message bodies, tokens, PII, or secrets inside return/NACK callbacks.
- Audit queue/exchange purges, deletions, and changes to bindings/policies/DLX.

### 28.2. Multi-Node Clusters Do Not Replicate Every Classic Queue Automatically

A multi-node RabbitMQ cluster **does not automatically replicate regular classic queues to every node**. For node-fault tolerance, select an appropriate replicated queue type/topology, normally quorum queues with proper replica counts and majority.

### 28.3. Disk, Backups, and RPO

Durable/persistent/confirms do not replace:

- Durable disks/volumes with verified storage behavior.
- Monitoring disk alarms, free space, I/O latency, and blocked connections.
- Backups/recovery and replay from outbox/source of truth.
- Testing failovers, network partitions, and node losses per queue type.
- Business RPO/RTO analysis.

If surviving **sudden power loss** or simultaneous multi-node failures is required, design beyond a single-node classic queue with confirms.

## 29. Symptom-Based Troubleshooting

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Queue missing after restart | Non-durable, exclusive/auto-delete, lost volume | Queue flags, container volume |
| Queue exists, messages gone | Transient mode, TTL, overflow, ACK, purge | Delivery mode, policies, consumer logs |
| Publisher ACKed, yet no message in business queue | Unroutable/AE, already ACKed by consumer, TTL | Routing, returns, queue metrics |
| Publisher receives no ACK | Slow broker, connection loss, quorum unavailable | Confirms latency, cluster/disk logs |
| Publish fails with `PRECONDITION_FAILED` | Incompatible topology redeclaration | Queue type/durable/arguments |
| `312 NO_ROUTE` | Binding mismatch | Exchange/routing key/vhost |
| Consumer processes duplicates | Lost consumer ACK or publisher retry | Event IDs, inbox, outbox |
| Quorum queue stops confirming | Lost majority or leader issues | Replica status, partitions |
| DLQ does not keep messages | Wrong DLX route, TTL, transient delivery mode | DLX/queue config |
| Confirmed classic message lost after host crash | Fsync/storage guarantee differs from quorum | Queue type, disk, recovery plan |
| Disk full, publisher blocked | Resource alarms | Free space, memory, flows |
| Event in outbox yet unpublished | Dispatcher/retry/outbox state stalled | Outbox oldest age, worker logs |

### 29.1. Investigation Runbook

1. Locate the business event ID at source/outbox.
2. Check publisher exchange, routing key, delivery mode, and attempt IDs.
3. Check confirm ACK/NACK/UNKNOWN and mandatory returns.
4. Verify vhost, bindings, and alternate exchanges.
5. Check queue durability/type, Ready/Unacked, TTL/max-length/DLX.
6. Check consumer manual ACK, redeliveries, and inbox records.
7. Check cluster replicas, disk/memory alarms, and recent restarts.
8. Replay from durable sources only after verifying idempotency and duplicate impact.

## 30. Review Questions

1. What metadata does a durable queue preserve across a broker restart?
2. Why is a persistent message in a non-durable queue insufficient?
3. Why does a durable queue holding transient messages still risk losing messages after restart?
4. Does `deliveryMode=2` live in queue arguments or `BasicProperties`?
5. Why must exchanges also be declared durable?
6. Is a publisher confirm ACK confirmation from the broker or from the consumer?
7. When can the broker ACK an unroutable publication?
8. What flag/callback is needed to detect unroutable publishes?
9. How does an alternate exchange affect observing `basic.return`?
10. Why can RabbitMQ 4.x write transient messages to disk and still discard them during recovery?
11. Why is a confirmed classic message not a total guarantee against power loss?
12. What majority does a 3-replica quorum queue require?
13. If a publisher loses connection before ACK, what outcome should it record?
14. How can retrying after UNKNOWN create duplicates?
15. What happens when a consumer commits DB yet loses its ACK?
16. Why can `redelivered=false` still be a duplicate business event?
17. How do TTL and overflow affect already-confirmed messages?
18. Why does a durable DLQ still depend on message delivery mode?
19. Which failure window does a transactional outbox close?
20. Why does a transactional inbox need a unique constraint?
21. Why does Spring `publisher-confirm-type=correlated` pair with `CorrelationData`?
22. When should batch/async confirms be used instead of per-message sync confirms?
23. Does a multi-node cluster automatically replicate classic queues?
24. Why does a clean restart lab not prove power-loss resilience?
25. For a "missing event" incident, which data sources must be reconciled?

## 31. Production Checklist

- [ ] Critical exchanges and queues are declared durable.
- [ ] Queues are not unintentionally exclusive or auto-delete.
- [ ] Every critical event carries `deliveryMode=PERSISTENT`.
- [ ] Publisher confirms enabled; ACK/NACK/UNKNOWN outcomes are handled.
- [ ] Unroutable mandatory returns / alternate queues are monitored when routing is required.
- [ ] Outbox is never marked `SENT` merely because `basicPublish` did not throw.
- [ ] Outbox is never marked `SENT` when a return shows the contract queue was missed.
- [ ] Business event ID stays stable across retries; distinct attempt ID per send.
- [ ] Transactional outbox or equivalent durable event source exists.
- [ ] Consumer ACKs only after commit; idempotency/inbox is present.
- [ ] Retry/backoff/DLQ and poison-message limits are configured.
- [ ] TTL, max-length, overflow, and retention are explicitly evaluated.
- [ ] Limits exist for in-flight confirm counts/bytes.
- [ ] Monitoring tracks pending counts, confirm latency, NACKs, returns, and outbox age.
- [ ] Broker data resides on persistent volumes with a backup/recovery plan.
- [ ] Quorum replica counts and cluster majority fit the failure model.
- [ ] Least-privilege configure/write/read permissions; TLS and secrets used.
- [ ] Practiced persistent vs transient, restarts, lost confirms, and duplicates.
- [ ] Verified RabbitMQ and Spring AMQP docs/APIs for exact versions in use.
- [ ] Documented guarantee limits regarding power loss and operator errors.

## 32. Summary

**Durable queue + persistent message + publisher confirms** is the foundational trio that reduces message loss across RabbitMQ restarts:

1. **Durable queue**: configured so the queue survives broker restarts.
2. **Persistent message**: marks messages for recovery per queue semantics; `deliveryMode=2` must be set per publication.
3. **Publisher confirms**: broker signals the publisher when it accepts responsibility; missing confirms are **UNKNOWN**, never assumed failed.
4. **Durable exchange, bindings, and mandatory returns**: correct routing paths are required, not just durable storage.
5. **Consumer manual ACK and idempotency**: protect business logic on consumer redeliveries or publisher retries.
6. **Outbox/inbox, DLX, quorum queues, backpressure, monitoring, and disaster recovery**: turn AMQP primitives into an end-to-end reliable system.

You cannot claim "enable all three and messages are never lost." You must state conditions around broker version, queue type, storage/fsync, routing, TTL/overflow, cluster majority, source data, and consumer ACK timing. A reliable design always knows **which failure windows remain open and how to recover from them**.

### Official References

- [RabbitMQ — Queues and Durability](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-To-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — How Are The Messages Stored? Not in Memory! (2025)](https://www.rabbitmq.com/blog/2025/01/17/how-are-the-messages-stored)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliable Publishing with Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [Spring AMQP — RabbitTemplate Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Connection and Publisher Confirm Settings](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
