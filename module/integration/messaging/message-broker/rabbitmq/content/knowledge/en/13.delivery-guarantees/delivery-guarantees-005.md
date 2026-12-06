# How Does Exchange Durability Differ from Queue Durability and Body Persistence?

When building asynchronous messaging systems with RabbitMQ, developers often see the same word **`durable`** on exchanges and queues alongside **persistent messages**, and assume flipping a single flag ensures messages can never be lost. In reality, these are **three distinct layers of guarantees**:

1. **Durable exchange**: the **exchange definition** is persisted so it can survive a broker restart. An exchange **routes** messages; it is not a store holding pending messages.
2. **Durable queue**: the **queue's definition and existence** persist across broker restarts per the queue type's mechanism, which does not automatically mean every message inside the queue was stored durably.
3. **Persistent message**: a message delivery-mode property requesting the broker to treat the message as data requiring durable storage once routed into a capable queue. It does not turn a transient exchange or queue into a durable one.

These three choices work together with **bindings, queue types, publisher confirms, consumer acknowledgements, TTL/retention, and cluster fault tolerance** to form practical delivery guarantees. This lesson belongs to the **Delivery Guarantees** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, following the exchange–queue–binding–routing architecture and Java client / Spring AMQP examples.

> **Quick takeaway:** A durable exchange preserves **the routing entry point**, a durable queue preserves **the queue structure**, and a persistent message supports **storing message contents**. **None of the three flags alone proves a consumer succeeded**, and none replaces publisher confirms or error handling.

## 1. Routing and Storage Are Two Different Jobs

```mermaid
flowchart LR
    P["Publisher<br/>basic.publish"] --> X["Exchange orders.events<br/>durable=true"]
    X -->|"Binding: order.paid"| Q["Queue billing.jobs<br/>durable=true"]
    X -->|"Binding: order.#"| A["Queue audit.jobs<br/>durable=true"]
    Q --> B["Billing consumer"]
    A --> C["Audit consumer"]
```

A publisher sends a message—say with routing key `order.paid`—**to an exchange**. The exchange inspects bindings to find **destination queues**. When two queues have matching routes, each receives **a copy of the publication** and maintains an independent backlog, consumers, ACKs, and retries.

### What Does an Exchange Do?

An exchange decides **where to route messages**. In AMQP 0-9-1, `direct`, `topic`, `fanout`, and `headers` exchanges follow distinct routing rules. Standard exchanges **do not hold a waiting list of messages for consumers** the way queues do. So when seeing `exchangeDeclare(..., durable=true)`, understand it as a **lifecycle property of the exchange**, not an instruction to "save every message body passing through here to disk."

### What Does a Queue Do?

A queue receives routed messages, stores them, and distributes deliveries to consumers per the queue's capabilities and type. Declaring `durable=true` asks for the **queue to survive broker restarts**. However, messages inside may:

- Have been published with **non-persistent** delivery mode.
- Hit TTL, length limits, or overflow policies.
- Already be ACKed and removed from the queue.
- Be rejected/dead-lettered, or the queue deleted operationally.
- Be affected by queue type, node count, replication, and infrastructure failures.

A durable queue **does not mean an immutable backlog**.

### What Is the Body?

In a `basic.publish` call, a message consists of a **body** (payload bytes) and **properties**, such as `deliveryMode`, `contentType`, `messageId`, `correlationId`, headers, and expiration. **Persistence is message metadata**, **not a data field inside the body**:

```text
Message:
  properties:
    deliveryMode: 2   # persistent
    contentType: application/json
    messageId: evt-42
  body:
    {"eventId":"evt-42","orderId":"ord-123","type":"ORDER_PAID"}
```

There is no separate `durable` field inside a JSON body that RabbitMQ interprets as durable storage. Including `"durable": true` in payload JSON **does not** alter delivery mode; the broker relies only on protocol metadata and resource configuration.

## 2. Comparison Table of the Three Durability Layers

| Criterion | Durable exchange | Durable queue | Persistent message/body |
| --- | --- | --- | --- |
| Target entity | **Exchange** definition | **Queue** definition | Message (body + properties) |
| Declared at | `exchangeDeclare(..., durable=true)` | `queueDeclare(..., durable=true, ...)` | AMQP `deliveryMode=2` |
| Main purpose | Exchange remains available for routing after restart | Queue still exists after restart | Routed messages can be stored/recovered per queue mechanics |
| Holds pending messages? | **No**, exchanges are not queues | Queue holds messages, yet durability alone does not guarantee bodies | Message attribute needing queue + confirms |
| Determines routing key? | Exchange **type** + bindings decide routing, not the durable flag | No | No; delivery mode does not alter bindings |
| Relation to publisher confirms? | Check whether broker accepted the publish | Target queue affects confirmation conditions | Persistence affects confirm timing/durability per queue type |
| Proves consumer completion? | No | No | No |
| Additional dependencies | Exchange type, bindings, vhost, policies | Queue type, TTL, queue deletion, replication | Target queue, confirms, TTL, retention, fault tolerance |

**Specifically:** `durable=true` **does not imply** `exclusive=false`, `autoDelete=false`, or `persistent=true` on messages. These are separate attributes, even though production queue designs commonly combine them in a standard configuration.

## 3. Durable Exchange: Preserves Routing Metadata, Not Backlog

Example declaration:

```java
channel.exchangeDeclare(
        "orders.events",
        com.rabbitmq.client.BuiltinExchangeType.TOPIC,
        true,   // durable exchange
        false,  // autoDelete
        null);
```

After a clean broker restart, a durable exchange is expected to be restored to keep routing **newly published messages**. Exchange metadata includes name, type, durable flag, auto-delete, internal, and optional arguments.

### 3.1. Transient Exchanges

With a `durable=false` exchange, the exchange definition **is not guaranteed to survive a broker restart**. After restart, publishers may fail if they continue sending to an exchange name that no longer exists. Hence:

- Do not use transient exchanges for production topologies expected to operate cleanly across restarts unless an explicit redeclaration mechanism exists.
- Never assume "publisher reconnected successfully" equals "all exchanges and bindings were properly restored."
- If auto-declaration/recovery is used, verify **who owns topology**, when redeclaration occurs, and whether publishers can send before topology is ready.

### 3.2. A Durable Exchange Does Not Store Unroutable Messages

Suppose:

```text
Exchange: orders.events   type=topic, durable=true
Queue:    billing.jobs    durable=true
Binding:  order.paid

Publisher sends routingKey=order.unknown
```

If no other queue has a matching binding and no alternate exchange applies, the message **enters no queue**. Even with a durable exchange and persistent message, RabbitMQ **does not hold bodies in the exchange waiting for future bindings**.

With `mandatory=true`, RabbitMQ can return **`basic.return`** when a message fails to route to any queue. A **publisher confirm ACK** can still accompany an unroutable publish; check both returns and confirms, not just ACKs.

### 3.3. Do Bindings Survive Restarts?

Bindings are also part of **topology**. Under normal setups, **bindings between a durable exchange and a durable queue** persist alongside the durable topology; avoid assuming bindings remain if either endpoint exchange/queue is transient, auto-delete, exclusive, or deleted.

No `deliveryMode` flag on a message **protects bindings** from changes. When using Infrastructure as Code or `RabbitAdmin`, verify **exchange + queue + binding**, not merely the two endpoint entities.

### 3.4. Default Exchange and Alternate Exchanges

The **default exchange**, named `""`, is a special RabbitMQ direct exchange with automatic queue-name bindings. It is broker-predefined rather than an arbitrary app-created exchange. When publishing to the default exchange, `routingKey` is normally the **queue name**; whether data persists still depends on the queue's existence and message persistence.

An **alternate exchange (AE)** can route messages unmatched on the primary exchange to a fallback queue instead of leaving them unroutable. The AE **also needs valid topology**, and messages can still be lost if no final target exists. An AE does not turn a durable exchange into universal message storage.

## 4. Durable Queue: Queue Survives Restart, Messages Might Not

Common classic queue declaration:

```java
channel.queueDeclare(
        "billing.jobs",
        true,   // durable queue
        false,  // exclusive
        false,  // autoDelete
        null);
```

**Meaning:** the broker retains the queue definition across restarts per queue-type behavior. It does not say **every newly published message is persistent**. If a publisher sends transient messages into a durable queue, those messages may not be recovered after a broker restart.

### 4.1. Transient Queues

```java
channel.queueDeclare("lab.temporary", false, false, false, null);
```

A `durable=false` queue normally does not survive broker restarts. Publishing a **persistent message** (`deliveryMode=2`) into such a queue **does not make the queue durable**. When the queue disappears during restart, the messages it held are gone from that queue as well.

### 4.2. Durable Does Not Mean Replicated

A **durable classic queue** does not automatically replicate data across multiple RabbitMQ nodes simply because the broker runs as a **cluster**. If the queue's data resides on a single node, losing that node/disk can prevent the queue from recovering as expected. Distinguish:

- **Durability:** surviving restarts per resource contract.
- **Replication / high availability:** multiple copies tolerating certain node failures.
- **Acknowledgement:** broker/consumer confirming publish and delivery milestones.

When stronger node-failure tolerance is needed, consider **quorum queues** with sufficient members/quorum. Quorum queues still require publisher confirms, consumer ACKs, monitoring, and application-level data protection.

### 4.3. Auto-Delete, Exclusive, and TTL Are Different Lifecycle Rules

| Flag / mechanism | Effect | Equivalent to `durable`? |
| --- | --- | --- |
| `durable=true` | Retains queue definition across restarts | It is the queue durability flag |
| `exclusive=true` | Queue bound to declaring connection, deleted when connection terminates | **No**, typically for temporary queues |
| `autoDelete=true` | Queue deleted by broker after last consumer cancels **after having had consumers** | **No** |
| `x-expires` | Queue may be deleted after unused period per queue expiration semantics | **No** |
| Message TTL | Messages expire after configured duration | **No** |
| Max-length / overflow | Limits message count/bytes; may drop/dead-letter/reject per policy | **No** |

A `durable=true` queue can still be **manually deleted**, or affected by expiration/retention; durability does not lock a queue against topology changes.

## 5. Persistent Message: Delivery Mode Governs Body Storage

AMQP 0-9-1 defines the **`deliveryMode`** message property:

```text
deliveryMode = 1  → non-persistent / transient
deliveryMode = 2  → persistent
```

In RabbitMQ Java client, you can use:

```java
import com.rabbitmq.client.MessageProperties;

channel.basicPublish(
        "orders.events",
        "order.paid",
        true, // mandatory: detect completely unroutable messages
        MessageProperties.PERSISTENT_TEXT_PLAIN,
        bodyBytes);
```

`MessageProperties.PERSISTENT_TEXT_PLAIN` sets delivery mode `2` and a plain-text content type. For JSON, build explicit properties:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .deliveryMode(2) // persistent
        .contentType("application/json")
        .contentEncoding("utf-8")
        .messageId(eventId)
        .build();

channel.basicPublish(
        "orders.events",
        "order.paid",
        true,
        props,
        jsonBody.getBytes(StandardCharsets.UTF_8));
```

`eventId` and `jsonBody` are application-generated business data. Whether the body is **UTF-8 encoded JSON** or another binary payload **does not decide persistence**; only the relevant properties and queue determine that behavior.

### Are Persistent Messages Guaranteed Never to Be Lost?

**No.** Persistence must be evaluated alongside:

- **A suitable destination queue**, normally a durable classic queue or quorum queue.
- **Publisher confirms** so the publisher knows the broker confirmed the publish per semantics.
- **Queue type / cluster:** a single-node classic queue does not equal quorum replication.
- **TTL, overflow, deletion, DLX, policies:** messages can leave a queue by contract.
- **Consumer acknowledgement:** a message may be ACKed before business completion.
- **Infrastructure failures outside assumptions** such as physical data loss, misconfiguration, or accidental resource deletion.

Never turn `deliveryMode=2` into a promise of **exactly-once processing**, **forever body storage**, or **recoverability of every message ever sent**. If long-term replayable history is needed, maintain a source/retention mechanism such as a database outbox or a stream with appropriate retention.

## 6. Configuration Matrix: Enabling Which Flags Keeps What Alive?

For analysis, assume the broker uses a **classic queue**, with no TTL, auto-delete, max-length, manual deletion, alternate exchange, or physical disk failure. The publisher sends **once**, the routing key matches a binding, and no consumer has ACKed yet. The table describes the expected state after a **broker restart**; it is reasoning from configuration, not a substitute for testing or publisher confirms.

| Exchange `durable` | Queue `durable` | Message `deliveryMode` | Exchange after restart | Queue after restart | Pending body after restart |
| :---: | :---: | :---: | --- | --- | --- |
| `false` | `false` | `1` (transient) | Not guaranteed | Not guaranteed | **Not guaranteed** |
| `false` | `false` | `2` (persistent) | Not guaranteed | Not guaranteed | **Not guaranteed** |
| `false` | `true` | `1` (transient) | Not guaranteed | Expected present | **Not guaranteed** |
| `false` | `true` | `2` (persistent) | Not guaranteed | Expected present | May be stored per queue, yet **routing topology is missing** |
| `true` | `false` | `1` (transient) | Expected present | Not guaranteed | **Not guaranteed** |
| `true` | `false` | `2` (persistent) | Expected present | Not guaranteed | **Not guaranteed** |
| `true` | `true` | `1` (transient) | Expected present | Expected present | **Not guaranteed** |
| `true` | `true` | `2` (persistent) | Expected present | Expected present | **Target durable storage setup**; requires publisher confirms and sound ops |

**Reading this properly:**

- Rows with a transient exchange and durable queue **are not a deployment recommendation**. This is an inconsistent topology durability setup; associated bindings may not recover as expected. Old messages remaining in the queue (if saved) **do not restore the source exchange** for future messages.
- The last row is the **common baseline** for classic queues needing to survive broker restarts, yet it does not guard against **queue deletion, TTL, overflow, disk loss, or early ACK**.
- **Quorum queues have distinct durability/replication semantics**; do not apply the classic-queue matrix blindly to all queue types.
- The table does not imply a message definitely reaches the queue: a publisher can still send with a **non-matching** routing key. That is an independent condition.

### Do Not Multiply Three Flags into One Magic Feature

```mermaid
flowchart TD
    P["Publisher: body + deliveryMode=2"] --> X{"Exchange exists<br/>and routing valid?"}
    X -->|No| U["Never reaches intended queue<br/>Return/AE per topology"]
    X -->|Yes| Q{"Target queue<br/>exists?"}
    Q -->|No| U
    Q -->|Yes| D{"Queue has required<br/>storage semantics?"}
    D -->|No| R["No body recovery guarantee<br/>across restarts"]
    D -->|Yes| CF["Await publisher confirm<br/>per queue semantics"]
    CF --> C["Consumer processes / ACKs separately"]
```

Durable exchanges and queues **do not mean** the publisher can skip verifying **bindings**. Conversely, persistent messages do not mean all consumers receive copies if the topology omits a needed queue.

## 7. Publisher Confirms Bridge Sending to Broker Acceptance

In RabbitMQ Java client, returning from `basicPublish()` **does not** mean the broker stored the message. Enable publisher confirms:

```java
channel.confirmSelect();

channel.basicPublish(
        "orders.events",
        "order.paid",
        true, // mandatory
        persistentProperties,
        jsonBodyBytes);

channel.waitForConfirmsOrDie(10_000);
```

Here `persistentProperties` must include `deliveryMode=2`; `jsonBodyBytes` is the encoded payload. `waitForConfirmsOrDie` waits for confirm outcomes of publishes within the wait window on the **publisher channel**. For high-volume async publishing, use confirm listeners/sequences or future/callback APIs.

### Three Outcomes to Separate

| Publisher observation | Valid conclusion | Invalid conclusion |
| --- | --- | --- |
| **Confirm ACK** with no unexpected return | Broker confirmed publish per actual target queue(s) | All consumers finished; data guaranteed permanent forever |
| **Confirm NACK** | Broker did not confirm publish success | Guaranteed nobody received it; guaranteed business failure |
| **Timeout or lost connection** | Outcome is **unknown** from publisher side | Definitely never reached broker |

Publisher confirms are emitted according to the guarantee level of the queue(s) actually receiving the message. For classic durable queues and persistent messages, the broker must satisfy the corresponding persistence semantics before confirming; for quorum queues, confirmation ties to quorum replication/commit. **Confirm latency can spike** due to disk I/O, missing quorum, or resource alarms.

### `mandatory=true` and `basic.return` Form Another Dimension

Suppose exchange `orders.events` is durable, queue `billing.jobs` is durable, and the publisher sends a persistent message with routing key `order.paid`. If the **binding is deleted**, the message reaches no queue, even though the broker still sends **confirm ACK** for handling the publish.

- **`mandatory=false`**: unroutable messages may be dropped while the publisher still receives confirm ACK.
- **`mandatory=true`**: the broker sends **`basic.return` before confirm** when the message has no route under routing/AE semantics.
- **Routed to Billing yet missing Audit**: the publisher will not necessarily receive a return. **Routing contract tests** are needed to detect a missing required queue.

**Publisher confirms do not verify every business queue received the message**, let alone that consumers ACKed. Verify intended topology, returned messages, and confirm outcomes together.

## 8. Consumer Acknowledgements Are a Completely Separate Layer

Once a queue holds a message, RabbitMQ pushes deliveries to consumers. With **manual consumer acknowledgement**, the handler processes and then calls:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

processIdempotently(delivery.getBody());

channel.basicAck(tag, false);
```

`deliveryTag` is valid only on the **receiving channel**. It **is not** a publisher sequence number or `messageId`. If the channel drops before ACK, unacknowledged messages can be **requeued/redelivered** if the queue and message still exist. To avoid repeated business effects, the consumer needs idempotency keyed by `eventId`/business key.

### How Dangerous Is ACKing Before DB Commit?

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Consumer
    participant DB as Database
    Q->>C: Delivery evt-42
    C->>Q: basic.ack immediately on receipt
    C->>DB: Begin creating invoice
    Note over C,DB: JVM crashes before DB commit
    Note over Q: Broker already considers delivery complete
    Note over DB: Invoice never created
```

Durable exchange + durable queue + persistent message **cannot rescue an early-ACK bug**. The broker already had the right to discard the delivery because the consumer acknowledged it.

### Committing DB Before ACK Also Requires Idempotency

```text
Consumer receives evt-42
    ↓
DB commit succeeds
    ↓
Channel drops before broker receives basic.ack
    ↓
Broker may redeliver evt-42
    ↓
New consumer checks eventId, sees already processed, skips creating second invoice
```

Broker durability lets messages be redelivered after recoverable failures; **business correctness** must be protected by transactions/idempotency and ACK ordering. Never call this end-to-end exactly-once simply because three persistence layers are enabled.

## 9. How Do Classic Queues and Quorum Queues Differ?

RabbitMQ provides multiple queue types. **Classic queues** and **quorum queues** have different storage/replication mechanics and operational constraints.

| Criterion | Classic queue | Quorum queue |
| --- | --- | --- |
| Primary characteristics | General-purpose queue, durable or transient per supported config | Raft-based replicated queue for quorum fault tolerance |
| Definition durability | `durable=true` for queues surviving restarts | **Durable**; never use quorum queues as temporary exclusive/auto-delete queues |
| Message persistence | Classic distinguishes persistent vs non-persistent via delivery mode | Quorum write/replication uses its own semantics; do not mechanically apply the classic matrix |
| Replication | Durable **does not imply** multi-node replicas | Multiple members; availability depends on **quorum majority** |
| Publisher confirms | Needed so publisher knows broker accepted publish | Needed; confirmation tied to quorum commit/availability |
| Consumer ACK | Still must process successfully before ACK | Still required; replication does not replace processing confirmation |
| Failure behavior | Single-node classic risks loss if its node/disk dies | Without a majority of members, queue may stop serving normal publish/consume |

Never promise "quorum queues can never lose messages": they improve fault tolerance **within architectural and configuration bounds**, and do not protect against queue deletion, operator mistakes, losing too many members at once, policy-driven deletion, or business bugs.

### A Three-Node Cluster Does Not Triplicate Every Classic Queue

```text
RabbitMQ cluster:
  node A  ← classic durable queue billing.jobs hosted here
  node B
  node C

Publisher sends to cluster → routed to queue on A.
```

If node A suffers physical data loss, the **durable flag** does not mean node B or C holds a full copy of that queue. With quorum queues, members participate in replication under a different model; quorum sizing and resources must be configured and monitored.

### Why Can a Persistent Message Still Be Lost When a Node Dies?

Ask: **Did the broker confirm the message?** **Which node hosted the queue?** **Were replicas present?** **Was it just a restart or disk loss?** **Did quorum keep a majority?**

Physical disk loss on a single-node classic queue differs from a **clean restart with intact disks**. Never equate every "node down" event with the same guarantee level just because `durable=true`.

## 10. Java Client: Declaring Exchange, Queue, Binding, and Persistent Body

The following example uses RabbitMQ Java client against an **isolated test topology**. A JSON message with `deliveryMode=2` is published to a **durable direct exchange**, routed via a binding to a **durable classic queue**; the publisher enables confirms and `mandatory=true`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public class DurablePublishLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("/durability-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        String exchange = "lab.orders.events";
        String queue = "lab.billing.jobs";
        String routingKey = "order.paid";
        String eventId = UUID.randomUUID().toString();

        try (Connection connection = factory.newConnection("durability-lab-pub");
             Channel channel = connection.createChannel()) {

            // Durable exchange definition (metadata).
            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);

            // Durable classic queue definition (same vhost).
            channel.queueDeclare(
                    queue, true, false, false, null);

            // Binding routing messages to the intended queue.
            channel.queueBind(queue, exchange, routingKey);

            // Each publish sets deliveryMode=2 to request persistence.
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .deliveryMode(2)
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId(eventId)
                            .build();
            String json = "{\"eventId\":\"" + eventId
                    + "\",\"type\":\"ORDER_PAID\"}";

            var returns = ConcurrentHashMap.<String>newKeySet();
            channel.addReturnListener(
                    (replyCode, replyText, ex, key, props, body) -> {
                        returns.add(props.getMessageId());
                        System.err.println("Returned: " + replyText);
                    });
            channel.confirmSelect();
            channel.basicPublish(
                    exchange,
                    routingKey,
                    true, // mandatory: helps detect unroutable messages
                    properties,
                    json.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);
            if (returns.contains(eventId)) {
                throw new IllegalStateException(
                        "Message was not routed to any queue");
            }
            System.out.println("Broker confirmed eventId=" + eventId);
            System.out.println("Queue to inspect after restart: " + queue);
        }
    }
}
```

**Setup:** create vhost `/durability-lab` on development/test RabbitMQ, grant proper permissions, and install a matching RabbitMQ Java client; never run against a production vhost. For real systems, add TLS where required, a secret manager, structured logging, and explicit retry/timeout policies.

### Line-by-Line Analysis

| Conceptual line | Guarantee provided | If omitted |
| --- | --- | --- |
| `exchangeDeclare(..., true)` | Durable exchange definition | App-created exchange may disappear across restarts if transient |
| `queueDeclare(..., true, false, false, null)` | Durable classic queue, non-exclusive, non-auto-delete | Transient queue is not guaranteed to survive restarts |
| `queueBind(...)` | Routing path from exchange to queue | Persistent message may reach no queue without binding |
| `.deliveryMode(2)` | Persistent message | Transient message in classic durable queue is not guaranteed to recover |
| `.messageId(eventId)` | App ID for tracing/idempotency | Does not increase durability; must be generated stably |
| `mandatory=true` + return callback | Detects completely unroutable cases | Confirm ACK can succeed even if zero queues received it |
| `confirmSelect` + `waitForConfirmsOrDie` | Publisher observes broker confirm | Returning from `basicPublish` does not ensure broker processed publish |

**Lab limitations:** if a message receives a `mandatory` return, the publish failed the routing contract despite broker confirm ACK. `waitForConfirmsOrDie` does not wait for consumer processing and does not prove resilience to every failure mode. The `returns` set lives only in demo-process RAM; real apps must persist send status by `eventId` in durable storage.

### Flag-Variation Experiment

In your test environment, vary flags on **newly named resources** rather than redeclaring the same name from `durable=true` to `durable=false`, because an incompatible exchange/queue definition is rejected with **`406 PRECONDITION_FAILED`**.

```text
Run A:
  exchange=lab.orders.dur.01  durable=true
  queue=lab.billing.dur.01    durable=true
  message deliveryMode=2

Run B:
  exchange=lab.orders.dur.02  durable=true
  queue=lab.billing.tmp.02    durable=false
  message deliveryMode=2

Run C:
  exchange=lab.orders.dur.03  durable=true
  queue=lab.billing.dur.03    durable=true
  message deliveryMode=1
```

Keep consumers **stopped** so messages remain in queues before restart; perform a controlled test broker restart and verify which queues/messages recover. Never wipe the lab's disk volume/container when simulating a **restart with intact storage**: wiping the volume is a different failure class.

## 11. Java Consumer: ACK After Business Execution

This is the **receiving side**, independent from the publisher in Section 10. In a test environment, it can verify messages surviving a restart. Never use `basicGet` to inspect production queues serving real consumers.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class DurableConsumeLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/durability-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("durability-lab-con");
             Channel channel = connection.createChannel()) {
            // Do not create a queue with mismatched attributes just to consume.
            channel.queueDeclarePassive("lab.billing.jobs");
            GetResponse response = channel.basicGet("lab.billing.jobs", false);
            if (response == null) {
                System.out.println("No ready message in test queue");
                return;
            }

            long deliveryTag = response.getEnvelope().getDeliveryTag();
            String id = response.getProps().getMessageId();
            String body = new String(
                    response.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received eventId=" + id + " body=" + body);

            // LAB: simulate a successful business transaction.
            // Production: processIdempotently(...) and commit DB before ACK.
            channel.basicAck(deliveryTag, false);
            System.out.println("ACKed delivery on consuming channel");
        }
    }
}
```

**Meaning:** `basicAck` confirms only the **delivery** matching that tag on that channel. Even when queue and message are durable/persistent, consumer ACK before business completion still loses redelivery protection. This example only logs to teach the mechanism and **is not** a production idempotent handler.

When testing message survival across a broker restart, **do not run the consume step before restarting**, as it will ACK and remove the message. Run `DurableConsumeLab` **after** the test broker comes back up; if the message is missing, check configuration, confirms, TTL, and environment before blaming the broker.

## 12. Spring AMQP: Defining Topology and Message Persistence

In Spring Boot / Spring AMQP, exchanges, queues, and bindings are commonly declared as Spring beans and provisioned via `RabbitAdmin` when configured. These beans still represent **broker resources** and do not replace managing message persistence.

### 12.1. Configuring Durable Exchange and Queue

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopologyConfig {
    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.jobs").build();
    }

    @Bean
    Binding billingBinding(
            Queue billingQueue,
            DirectExchange billingExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(billingExchange)
                .with("order.paid");
    }
}
```

The code shows a **direct exchange**. It declares **durable exchange and queue** plus binding, yet **does not force external publishers to send persistent messages** if another client publishes with `deliveryMode=1`. When using Spring AMQP, verify `RabbitAdmin` uses the right `ConnectionFactory`, vhost, permissions, and declaration timing.

### 12.2. Explicitly Setting Delivery Mode When Publishing

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DurableBillingPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DurableBillingPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CorrelationData sendOrderPaid(String eventId, Object event) {
        CorrelationData correlation = new CorrelationData(eventId);
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.paid",
                event,
                message -> {
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                correlation);
        return correlation; // Future/callback confirms the publish.
    }
}
```

This is a **publisher skeleton**, not a complete outbox or wait/retry implementation. It requires `publisher-confirm-type=correlated`, confirm/return handling, a valid message converter, and a durably sourced `eventId`. Although some converters default to persistent mode, **setting it explicitly** when contracts demand persistence avoids depending on defaults or post-processors accidentally altering the property.

### 12.3. Configuring Confirms and Returns

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Property names and behavior must be verified against your actual Spring Boot / Spring AMQP version and `ConnectionFactory`. `CorrelationData.getFuture()` or its callback reports **publisher confirm**, not consumer business success.

Example response logic:

```java
CorrelationData correlation = publisher.sendOrderPaid(eventId, event);

correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null || confirm == null) {
        markUnknown(eventId);           // Unknown whether broker received it.
    } else if (!confirm.isAck()) {
        markNeedsRetry(eventId);        // Broker did not confirm success.
    } else if (correlation.getReturned() != null) {
        markRoutingFailed(eventId);     // Confirm ACK yet unroutable.
    } else {
        markBrokerConfirmed(eventId);   // Not yet BUSINESS_COMPLETED.
    }
});
```

`publisher`, `eventId`, `event`, and `mark...` are application-specific methods to implement. **DB writes inside callbacks can fail**, so pair with outbox/reconciliation; never delete in-RAM pending state assuming the result already committed.

### 12.4. Spring Consumer Side

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.jobs")
    public void onOrderPaid(OrderPaidEvent event) {
        // Execute transaction and dedupe eventId.
        service.createInvoiceOnce(event.eventId(), event.orderId());
        // With Spring AcknowledgeMode.AUTO, container ACKs after
        // the listener completes normally.
    }
}
```

`OrderPaidEvent` and `BillingService` are application types; this assumes a compatible message converter and `AcknowledgeMode.AUTO`. **Spring `AUTO` differs from AMQP `autoAck=true`**: the container ACKs after the handler succeeds; never call `channel.basicAck` manually under container `AUTO`.

A confirmed publish may wait in a Billing backlog for a long time. If an API needs to report `invoiceStatus=CREATED`, consume a **completion event or query the business database** instead of treating `CorrelationData` ACK as invoice completion.

## 13. Why Do Three Durability Layers Still Not Yield Exactly-Once?

Suppose `orders-api` wrote `PAID` to the database and then published `order.paid` to a durable exchange bound to a durable queue, with persistent messages and publisher confirms all enabled. Two **failure windows remain unsolved by RabbitMQ alone**.

### 13.1. DB Commits Before Publisher Sends

```mermaid
sequenceDiagram
    participant API as Orders API
    participant DB as Orders DB
    participant MQ as RabbitMQ
    API->>DB: Commit order=PAID
    DB-->>API: COMMIT OK
    Note over API: Process crashes before basic.publish
    Note over MQ: No message exists to store
```

No durable exchange or queue can conjure up a message the publisher **never sent**. To guarantee committed events are never forgotten, use a **transactional outbox**.

### 13.2. Broker Receives, Yet Publisher Loses Confirm

```mermaid
sequenceDiagram
    participant R as Outbox relay
    participant MQ as RabbitMQ
    participant Q as Durable queue
    R->>MQ: publish evt-42, persistent
    MQ->>Q: Store per queue semantics
    MQ-->>R: confirm ACK (lost on network)
    Note over R: Timeout, outcome unknown
    R->>MQ: Retry evt-42 after reconnect
    MQ->>Q: New copy of same eventId
```

A publisher timeout does not prove the message never entered the queue. Retrying can create **two message copies** carrying the same `eventId`. Message persistence and durable queues do not deduplicate two **separate publishes**.

### 13.3. Transactional Outbox + Idempotent Consumer

```text
Orders DB transaction:
  - update order status
  - insert outbox(eventId=evt-42, status=PENDING)
  -> commit together

Outbox relay:
  - claim evt-42
  - publish deliveryMode=2 to durable/quorum queue
  - await confirm ACK + verify routing
  - update outbox=CONFIRMED

Consumer:
  - read delivery evt-42
  - inside transaction:
      check whether eventId was already processed
      apply business effect if not
      save processed marker
    -> commit
  - basicAck(deliveryTag) on exact consuming channel
```

The relay may republish a record if it crashes before setting `CONFIRMED`; therefore, the consumer needs **idempotency by business key or event ID**. A condensed PostgreSQL pattern:

```sql
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', 'evt-42')
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Create invoice only if INSERT actually added one new row.
-- Creating the invoice and marking processed must share the same transaction.
-- Requires unique constraint (consumer_group, event_id).

COMMIT;
-- Afterward, consumer ACKs the delivery on the source channel.
```

**Never** write `processed_events` in a separate transaction and create the invoice later: crashing in between marks the event done even though no invoice was created. For side effects outside the database (email/payment gateway), target-system idempotency keys or reconciliation are required.

### When Business Completion Notification Is Needed

**Publisher confirm ACK is not a completion event.** For tasks like invoicing, an API can return `202 Accepted` after persisting intent, then advance state:

```text
ACCEPTED → PUBLISH_PENDING → BROKER_CONFIRMED
                            → BUSINESS_PROCESSING → BUSINESS_COMPLETED
```

These states belong to the **application model**, not RabbitMQ fields. Consumers must emit **business evidence** (DB record, completion event, query API) to conclude `BUSINESS_COMPLETED`. With multiple consumer groups such as Billing and Audit, track **each group's** state independently rather than sharing one publisher confirm for all.

## 14. Retention, TTL, Overflow, and DLX: Why Can Confirmed Messages Still Vanish?

Durability answers **whether state can recover across certain failures**. It does not govern **how long messages are kept** or **where they go after failures**.

### 14.1. Message TTL

Messages can expire due to **queue-policy/argument TTL** or per-message expiration (where applicable). Even with durable queues and persistent messages, if TTL expires before a consumer reads it, the message is deleted or dead-lettered per configuration.

```text
T0  Persistent evt-42 enters durable queue, publisher confirm ACK.
T1  Consumer offline for an extended period.
T2  TTL expires, queue processes expiration.
T3  Consumer returns: evt-42 may no longer be in main queue.
```

There is no contradiction: the broker **confirmed the publish at T0**, and the message later followed **lifecycle policy**.

### 14.2. Queue Limits

`max-length` and `max-length-bytes`/overflow policies can trigger:

- **Drop-head**: older messages are dropped per policy, possibly dead-lettered if configured.
- **Reject-publish** or alternative rejection behaviors: publisher confirms/errors reflect the corresponding queue-type semantics.
- **Backpressure** and ingress rate limiting to stop unbounded queue growth.

Never assume "broker confirmed message X, so X stays in the queue regardless of queue length limits." Read effective policies and monitor overflow metrics.

### 14.3. Dead-Letter Exchange Is a Separate Path

A DLX activates when a message leaves a queue due to a **supported dead-letter condition** such as reject/nack without requeue, TTL, or certain queue limits. A DLX **is not** an automatic backup copy of every message from the primary exchange at publish time.

```mermaid
flowchart LR
    P["Publisher persistent"] --> X["Durable exchange"]
    X --> Q["Durable queue"]
    Q -->|"NACK requeue=false, TTL, ... per policy"| DLX["Dead-letter exchange"]
    DLX --> DQ["Dead-letter queue"]
```

If the **DLX/binding/destination queue is wrong or missing**, forwarding to fallback storage may fail. For critical data, inspect DLX paths, DLQ retention, and reliable dead-lettering options for your queue type; never treat DLX as proof messages can never be lost.

### 14.4. Queue Deletion and Binding Changes

- **Deleting a binding:** does not delete messages already in the queue; causes **new publishes** to miss the queue.
- **Deleting an exchange:** does not delete independent queues, though new publishes to that exchange fail.
- **Deleting a queue:** loses messages inside; recreating a queue with the same name does not restore old messages.
- **Auto-delete/exclusive/queue-expiration:** can delete the queue per lifecycle rules, regardless of past publisher confirms.

To replay long-term history, design a **source of truth with appropriate retention**; never treat a durable queue as an infinite archive.

## 15. Inspecting Metadata and Backlog in RabbitMQ

When investigating "durable is enabled, yet messages are missing," examine **exchanges, queues, bindings, message mode, and the send/receive timeline**.

### 15.1. RabbitMQ Management UI

In **RabbitMQ Management**, pick the right vhost and:

1. Open **Exchanges**, find the exchange, check `type`, `durable`, `auto_delete`, `arguments`, and bindings.
2. Open **Queues and Streams**, find the queue, check `type`, `durable`, `auto_delete`, TTL/length limits, consumers, and leader/members if applicable.
3. Inspect `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rates, and linked DLQs.
4. Cross-check publisher logs for `deliveryMode`, `mandatory return`, confirm ACK/NACK, and `eventId`.
5. Cross-check consumer logs for business processing/commits, ACK/NACK, retries, and redeliveries.

`messages_ready=0` does not prove "no message was routed": consumers may have ACKed rapidly, or messages may be unacked, expired, or dead-lettered. **Never judge durability from a single queue-depth snapshot.**

### 15.2. CLI Status Commands

In vhost `/durability-lab`:

```bash
rabbitmqctl list_exchanges -p /durability-lab \
  name type durable auto_delete arguments

rabbitmqctl list_queues -p /durability-lab \
  name type durable auto_delete consumers \
  messages_ready messages_unacknowledged

rabbitmqctl list_bindings -p /durability-lab \
  source_name destination_name destination_kind routing_key arguments

rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

`\` continues lines in POSIX shells; in PowerShell, place commands on one line. Output columns can vary across RabbitMQ versions. **The CLI commands above do not directly show whether queued messages have delivery mode 1 or 2**; check properties at publish time or inspect a message on a test queue.

### 15.3. Management HTTP API

Example Management API calls:

```http
GET /api/exchanges/%2Fdurability-lab
GET /api/queues/%2Fdurability-lab
GET /api/bindings/%2Fdurability-lab
GET /api/queues/%2Fdurability-lab/lab.billing.jobs
```

`%2Fdurability-lab` is the URL-encoded `/durability-lab` vhost. Use read-only endpoints with appropriate credentials, TLS, and compliance with environment policies. When API/CLI output differs across releases, consult the docs for your **running RabbitMQ version**.

### 15.4. Do Not Use `basicGet` to "Inspect" Production Queues

`basicGet` consumes a delivery from the queue. With `autoAck=true` or manual ACK, inspection modifies live data; with manual ACK mishandled, it causes unwanted redeliveries. Read bodies/properties only on **isolated test queues**, relying on tracing/metrics/logs in production. Never purge or delete real queues just to test "what survives a restart."

## 16. Failure Matrix: Which Failure Does Each Flag Protect Against?

| Failure / scenario | Durable exchange | Durable queue | Persistent message | What else is required? |
| --- | --- | --- | --- | --- |
| Broker restart, disk intact | Preserves exchange definition | Preserves queue | Helps store/recover messages in capable queues | Publisher confirms, binding checks, proper ops |
| Broker restart, transient message in classic durable queue | Preserves exchange | Preserves queue | **Not set** | Cannot rely on queue durability to retain bodies |
| Broker restart, transient queue | Exchange may survive | **Not** guaranteed to survive | Cannot save a transient queue | Use durable queue to preserve backlog |
| Unroutable message | Does not buffer waiting for bindings | Receives nothing | Cannot save messages never routed to a queue | Mandatory returns, alternate routes, topology tests |
| Consumer offline | Exchange still routes | Can hold backlog | Supports content storage per queue | Monitor backlog/SLOs and consumer recovery |
| Consumer ACK before DB commit | Does not help | Does not help | Does not help | Fix ACK placement, durable handoff |
| Consumer commits then loses ACK | Does not dedupe | Can redeliver | Can redeliver | Idempotency by `eventId` |
| Publisher loses confirm | Publish outcome unknown | May already be stored | May already be stored | Outbox, idempotent retry/reconciliation |
| Classic queue node loses disk | Does not replicate queue | Does not replicate | Does not replicate | Consider quorum/backups per requirements |
| Quorum queue loses majority | Exchange may survive | Queue metadata may survive | Does not overcome missing quorum | Restore members/quorum, timeout/backpressure |
| Queue deleted by operator | Exchange may survive | Does not block delete | Does not block delete | Permissions, alerts, outbox/source of truth |
| Message TTL / overflow | Does not block expiration | Does not block expiration | Does not block expiration | Retention/length policies and DLQ |

**Read the table stage by stage:** durability covers **metadata**, message persistence covers **contents**, confirms cover **publisher ↔ broker**, ACKs cover **consumer ↔ broker**, and business completion sits in **database/downstream**. Each stage has distinct failures and remedies.

## 17. Hands-On: Observing Restarts and Layered Durability

**Run only on dedicated dev/test RabbitMQ instances with isolated vhosts, resources, and permissions.** Restart exercises require a dedicated instance; **never restart production nodes, delete queues, fill disks, or break production quorum**. Before each exercise, use fresh resource names or clean allowed lab state so old messages do not pollute results.

### Exercise 1 — Durable Exchange, Transient Queue

1. Create direct exchange `lab.ex.durable.1` with `durable=true`.
2. Create classic queue `lab.q.transient.1` with `durable=false`, `exclusive=false`, `autoDelete=false`.
3. Bind queue to exchange with key `test.one`.
4. Publish a persistent message with `messageId=lab-1` and publisher confirms enabled.
5. Verify the message routed into the queue; **do not** start a consumer to ACK.
6. Restart the **test broker preserving its disk volume**.
7. Check whether the exchange, queue, and message survived.

**Expected:** the exchange may survive restart, whereas the transient queue **has no survival guarantee**; persistent messages cannot rescue a lost queue. Setting `deliveryMode=2` does not keep the body stored independently elsewhere.

### Exercise 2 — Durable Queue, Transient Message

1. Create durable direct exchange `lab.ex.durable.2`.
2. Create classic durable queue `lab.q.durable.2`, bound to `test.two`.
3. Publish a message with **`deliveryMode=1`** (non-persistent) and confirms enabled.
4. Wait for publisher confirm and observe the queue holding the message.
5. Restart the test broker as in Exercise 1.
6. Check whether the queue recovered and whether the message survived.

**Expected:** the durable queue definition should still exist, while **transient messages are not guaranteed to recover**. If a specific run happens to still show the message, **never** conclude RabbitMQ guarantees persistence for transient messages.

### Exercise 3 — Exchange, Queue, and Message All Configured Durable/Persistent

1. Create durable direct exchange `lab.ex.durable.3`.
2. Create classic durable queue `lab.q.durable.3`, bound to `test.three`.
3. Publish a persistent message (`deliveryMode=2`) with `messageId=lab-3`.
4. **Wait for publisher confirm ACK**, and verify no unexpected return occurred.
5. With no consumer running, restart the test broker with an **intact disk volume**.
6. Verify exchange, binding, and queue; use a **test consumer** to read the message and ACK after verifying its ID.
7. Clean up lab resources afterward.

**Expected:** all layers are properly configured to survive a normal restart. This **demonstrates durability**, not immunity against physical disk failure, accidental queue deletion, network partitions, or exactly-once processing.

### Exercise 4 — Transient Exchange, Durable Queue

1. Create exchange `lab.ex.transient.4` with `durable=false`.
2. Create classic durable queue `lab.q.durable.4`, bound with routing key `test.four`.
3. Publish a persistent message and await confirm.
4. Restart the test broker.
5. Inspect **queue**, **exchange**, **binding**, and a fresh publish independently.

**Expected:** the old queue surviving (if recovered) does not ensure the **transient exchange** or prior binding still routes new messages. Record each resource's state individually instead of collapsing "everything survived/disappeared" into one boolean.

### Exercise 5 — Persistent Body, No Binding

1. Create durable exchange `lab.ex.noroute.5`, with **no queue bound** to key `missing.key`.
2. Publish a persistent message with `mandatory=true` and confirms enabled.
3. Record the returned message and publisher confirm per protocol.
4. Add the binding **after** the first publish.
5. Check whether the earlier message appears in the queue.

**Expected:** durable exchanges and persistent bodies **do not buffer unroutable messages waiting for future bindings**. The publisher may receive confirm ACK even though the message had no target queue.

### Exercise 6 — Consumer ACK Before vs. After Processing

1. Create a durable queue receiving persistent message `lab-6a`.
2. Run a test consumer that **ACKs first**, then simulates crashing before the business transaction finishes.
3. Observe the broker already considers the delivery settled, making queue-level recovery impossible.
4. With a new message `lab-6b`, **commit business work first, then ACK**.
5. Simulate closing the channel between commit and ACK; observe redelivery if the queue still holds it.
6. Add idempotency by `eventId` and verify the side effect runs once.

**Expected:** the three durability layers do not replace **proper ACK placement** and **idempotency**.

### Exercise 7 — Publisher Confirm Lost After Broker Receipt

1. Store `eventId=lab-7` in a test outbox table.
2. Start publishing a persistent message to a durable queue with publisher confirms.
3. Simulate connection loss before the confirm reaches the publisher (on a test broker; never kill production nodes).
4. Record outbox status `UNKNOWN`; do not mark definite failure.
5. Retry the same `eventId` after reconnecting.
6. Verify the idempotent consumer prevents a second business effect if the broker accepted the initial publish.

**Expected:** publisher confirms cover the client–broker hop, **not duplicate publishes during network failures**.

### Exercise 8 — Comparing Classic and Quorum Queues in the Lab

1. On a **test RabbitMQ cluster** with valid quorum setup, create a durable quorum queue with appropriate member count.
2. Publish messages with confirm ACK; observe confirm latency and member/leader state.
3. Perform a controlled node failure **while keeping quorum majority**, per authorized test procedures.
4. Observe continued processing / data retention under quorum queue rules.
5. Test losing quorum **only in an isolated lab**, observing publish/confirm disruption without **deleting the queue** to "fix" it.
6. Compare against a classic durable queue lacking equivalent replication.

**Expected:** quorum queue replication is **distinct** from the durable flag. Quorum adds node-fault tolerance, yet **requires a majority** and still relies on consumer ACKs and idempotency.

### Exercise 9 — TTL and DLX After Publisher Confirm

1. Create a durable test queue with short TTL and valid DLX/binding to a DLQ.
2. Publish a persistent message and wait for publisher confirm ACK.
3. Leave consumers stopped past TTL, then verify expiration/dead-lettering per configuration.
4. Read from the test DLQ to inspect routing and preserved properties.
5. Remove the DLX binding **in the lab** to observe the loss risk when a dead-letter path is broken.

**Expected:** broker-confirmed messages can still leave a queue due to policies. DLX must itself be designed and tested, not assumed to guarantee infinite retention.

## 18. Runbook: "Durable Was Enabled, Yet Messages Vanished" — What to Check?

Never conclude "RabbitMQ is not durable" merely because consumers report missing messages. Classify whether it was **lost pre-routing**, **lost queue definition**, **lost body**, **validly left the queue**, or **business error after ACK**.

### Step 1 — Identify the Exact Message and Publish Attempt

Record `eventId`, `messageId`, exchange, routing key, vhost, publish timestamp, application instance, `deliveryMode`, `mandatory`, confirm outcome, and correlation ID. When retries occurred for the same `eventId`, separate **publish attempts** from the **business event**.

### Step 2 — Verify Topology at Time of Failure

Check whether the exchange exists with `durable=true` and right type; whether the queue has the right name/vhost/type/durability; whether bindings match the routing key; and whether an alternate exchange exists. A durable exchange with **no matching target queue** never holds messages.

### Step 3 — Check Properties of the Actual Publish

Inspect the `deliveryMode` of the emitted message—not just code comments or a variable named `persistentMessage`. Systems often have multiple publisher libraries, converters, and message post-processors where one path still emits transient mode.

### Step 4 — Reconcile Publisher Confirms, Returns, and Timeline

- Was there a **confirm ACK**?
- Was there a **`basic.return`** due to unroutability?
- Did the publisher time out or disconnect before confirm?
- Did the broker hit resource alarms or queue unavailability?
- Were multiple destination queues required while one binding was missing?

If no confirm arrived, mark **`UNKNOWN`**, never claiming the message wasn't saved. If returned, fix routing for that `eventId` rather than retrying blindly.

### Step 5 — Check Queue and Policies

`messages_ready=0` can mean consumers ACKed, TTL expired, DLX forwarded, or overflow dropped messages. Check `messages_unacknowledged`, consumers, queue type, retention, DLQ, and queue-deletion logs. For quorum queues, inspect leader/members and quorum availability.

### Step 6 — Check Consumer and Business Layer

Inspect consumer DB/tracing: did it commit, was ACK sent prematurely, were messages rejected/requeued/dead-lettered, and did redeliveries and idempotency operate properly? This is the **business completion** layer, not an exchange/queue attribute.

### Step 7 — Cause-Specific Recovery

| Actual cause | Action |
| --- | --- |
| Transient exchange/queue/binding lost on restart | Redeclare per contract, fix IaC/Spring config; recover affected messages from source data |
| Publisher sent transient messages to classic durable queue | Fix message properties, enable confirms; replay from outbox if records exist |
| Persistent message failed to route to queue | Fix bindings, enable mandatory returns / routing checks; controlled replay |
| Publisher timed out, broker receipt unknown | Keep `eventId`, idempotent retry, and reconcile |
| Queue was deleted | Identify owner/deletion event, recreate proper topology; **old messages do not return automatically** |
| Message expired / overflowed | Review retention/length policies and DLQ, tune to SLA |
| Consumer ACKed early | Fix transaction → ACK ordering; recover work from source of truth |
| Consumer committed then lost ACK | Idempotency and redelivery handling |
| Classic queue lost disk/node | Restore from backup/outbox and adopt appropriate queue type/replication |
| Quorum queue lost majority | Restore nodes/members/quorum; never delete/redeclare to "clear errors" |

### Operational Rule

**Never purge/delete a production queue** to test a persistence hypothesis. Never alter `durable` or queue type on an existing name hoping the broker migrates data automatically: incompatible redeclarations throw **`406 PRECONDITION_FAILED`**. Plan topology migrations/renames and backlog drainage deliberately.

## 19. Common Pitfalls

| Misconception | Reality |
| --- | --- |
| "A durable exchange persists every message published through it" | Exchanges route; **queues** receive and store backlogs |
| "Durable queue alone ensures transient messages survive restarts" | Classic queues provide no persistence guarantee for transient messages |
| "Persistent messages keep bodies alive across restarts inside transient queues" | Transient queues are not guaranteed to survive; bodies are not stored separately from queues |
| "JSON containing `durable=true` makes RabbitMQ store it durably" | Delivery mode is an **AMQP message property**, not a JSON field |
| "`contentType=application/json` makes messages persistent" | Content type only describes payload format; it does not control durability |
| "A 3-node cluster gives every classic queue three replicas" | Durability and replication are independent properties |
| "Quorum queues mean messages can never be lost" | Still subject to quorum limits, deletion, retention, and business bugs |
| "Publisher confirm ACK means the consumer finished processing" | Confirms are broker → publisher; consumer ACK and business completion are separate layers |
| "Empty queue after restart proves disk loss" | Messages may have been ACKed, expired, dead-lettered, dropped, or misrouted/wrong vhost |
| "`mandatory=true` guarantees every intended queue received the message" | Only detects **completely unroutable** publishes per semantics; topology checks are still needed |
| "Confirmed persistent messages cannot be expired by TTL or deleted" | Persistence does not override lifecycle policies |
| "Publisher retry after timeout never creates duplicates" | Broker may have received the first attempt; idempotency is required |
| "Consumer manual ACK proves business logic succeeded" | ACK could have been sent before transaction; verify business state |
| "Deleting and recreating a queue restores its old backlog" | A new queue does not bring back messages lost to deletion |

## 20. Design Exercises and Review Questions

### Question 1 — Three Durability Layers

Explain why `exchangeDeclare("orders.events", durable=true)` is **not** equivalent to `queueDeclare("billing.jobs", durable=true)` and **not** equivalent to `.deliveryMode(2)`.

**Hint:** identify the **object preserved across restarts**: exchange metadata, queue metadata, or message payload.

### Question 2 — Durable Queue, Transient Body

A classic durable queue receives a `deliveryMode=1` message. The publisher receives a confirm ACK, and the broker undergoes a controlled restart. Should the message be guaranteed to remain? What is still expected for the queue?

**Hint:** durable queues preserve the queue definition; non-persistent messages have no restart-recovery guarantee.

### Question 3 — Persistent Body, Transient Queue

A publisher sets `deliveryMode=2`, yet the queue was declared `durable=false`. Why can you not rely on the persistent message to survive a broker restart?

### Question 4 — Durable Exchange with No Binding

A persistent `order.shipped` message is published to a durable topic exchange, but no queue binds that routing key. What happens when `mandatory=false`? How does `mandatory=true` change observability? Will the exchange hold the message until a binding appears?

### Question 5 — Multi-Node Cluster

A three-node cluster hosts a classic durable queue on node A only. If node A's disk fails, why can you not say "nodes B and C are still up, so the data is safe"? Suggest a better queue type if node-fault tolerance is required.

### Question 6 — Publisher Confirm Timeout

A producer sends persistent `evt-42` to a durable queue and loses its connection before receiving the publisher confirm. Can you conclude the broker did not receive the message? If retrying, what must the consumer do?

### Question 7 — Premature ACK

A consumer receives `evt-42`, calls `basicAck` immediately, then starts writing to the DB when the process crashes mid-way. Can durable exchanges, durable queues, and persistent messages recover the ACKed task? Propose the fixed processing order.

### Question 8 — TTL After Confirm

A message is confirmed by the broker upon publishing into a durable queue. One hour later its TTL expires before any consumer reads it. Is this a durability bug or policy-driven behavior? If the data must always be processed, what must be revisited?

### Question 9 — Quorum Queues

Explain the difference between **durability** and **replication / quorum availability**. Why do quorum queues still require publisher confirms, consumer acknowledgements, and load limits?

### Question 10 — Reading a Test Matrix

Complete the expected outcomes (for a **classic queue**, no consumer yet, restart keeping disk intact):

| Exchange | Queue | Message | Exchange survives? | Queue survives? | Body survives? |
| --- | --- | --- | --- | --- | --- |
| Durable | Durable | Persistent | ? | ? | ? |
| Durable | Transient | Persistent | ? | ? | ? |
| Durable | Durable | Transient | ? | ? | ? |
| Transient | Durable | Persistent | ? | ? | ? |

**Hint:** evaluate what is **guaranteed**, not merely what happens to succeed by luck in one run. Also consider **bindings** if publishers expect to keep sending after restart.

### Question 11 — Spring AMQP

In Spring Boot, a project declares a durable `DirectExchange` and `QueueBuilder.durable(...)`. Another Java client publishes with `deliveryMode=1`. Do the Spring beans automatically force that other client's messages to be persistent? Where must you inspect?

### Question 12 — DLQ and Persistence

A persistent message is rejected by a consumer via `basicNack(requeue=false)`. Without a proper DLX or DLQ binding, is the message guaranteed to move into another durable queue? Which conditions must be verified?

### Question 13 — Business Completion Level

A publisher gets a confirm ACK, `billing.jobs` holds the message ready, and the Billing consumer is offline. Should the API return `INVOICE_CREATED` or an intermediate status? How should it transition to `INVOICE_CREATED` at the right time?

### Question 14 — Reconciling Lost Messages

A durable queue was accidentally deleted during a deployment. You have yesterday's publisher confirm ACK logs. Can you reconstruct the message bodies from those ACKs? Propose an architecture storing source data to support replay.

**Summary answers:** (1) three distinct entities; (2) body not guaranteed, durable queue survives; (3) transient queue is not guaranteed to survive; (4) message may be unroutable/discarded, use mandatory return; (5) classic durable does not replicate automatically, consider quorum; (6) outcome unknown, idempotent retry; (7) no, commit before ACK; (8) retention/TTL; (9) replication handles certain node failures rather than replacing ACKs; (10) assess exchange/queue/body/bindings separately; (11) no, check each publisher's message properties; (12) no, check DLX/routing/queue/policies; (13) pending status until consumer commits; (14) no, need an outbox/source of truth or proper backups.

## 21. Pre-Deployment RabbitMQ Durability Checklist

| Question | Acceptance criterion |
| --- | --- |
| Does the exchange need to survive broker restarts? | Durable exchange with managed type and arguments |
| Does the queue need to hold backlog while consumers are offline/restarting? | Suitable durable queue, never accidentally temporary |
| Do publishers set persistence in **message properties**? | `deliveryMode=2` or Spring `PERSISTENT` verified on actual send paths |
| Does queue type fit node-failure requirements? | Classic vs quorum chosen based on RPO/RTO, throughput, and HA |
| Are bindings and vhost verified on deployment? | Routing contract tests exist with a clear owner |
| Do publishers enable confirms and track NACKs/timeouts? | Yes, distinguishing ACK / NACK / UNKNOWN |
| Do publishers handle `mandatory` returns where needed? | Yes, never treating confirm ACK as proof of every target queue |
| Is backpressure in place when the broker is slow/blocked? | Caps on in-flight messages, buffers, retries, and alarms |
| Do message TTL/expiration/overflow match SLOs? | Yes, critical messages never expire unexpectedly |
| Are DLX/DLQ declared, bound, and tested? | Yes, with clear policies and retention windows |
| Do consumers process idempotently before ACKing? | Yes, business transactions and stable event IDs |
| Are ACKs sent on the exact consuming channel? | Yes, no premature ACKs or mismatched tags |
| Is there an outbox for events that must never be forgotten after DB commit? | Yes, replayable if the publisher crashes |
| Is there recovery if a queue is deleted or disk fails? | Backups / outbox / source of truth and runbooks exist |
| Are publisher, broker/queue, and business metrics tracked separately? | Confirm latency, returns, backlog, DLQ, completion rate monitored |
| Have disk-preserving broker restarts been tested? | Durability matrix and readback verified |
| Have disconnects, lost ACKs, and offline queues/consumers been tested? | Yes, proving retries and idempotency |
| Are deletion/configuration permissions protected? | Least privilege enforced, preventing accidental production edits |

## 22. Summary

Durability in RabbitMQ must be understood **layer by layer independently**:

1. **Durable exchange** keeps the **exchange definition** across broker restarts so routing continues. It **does not buffer message bodies** waiting for consumers.
2. **Durable queue** keeps the **queue alive** across restarts per queue-type semantics. It **does not force transient messages to become persistent**, does not automatically replicate classic queues across nodes, and does not block manual deletion or TTL expiration.
3. **Persistent message (`deliveryMode=2`)** is a **message** property supporting durable body storage inside an appropriate queue. A persistent message cannot rescue a transient queue, broken routing, premature ACK, or policy-driven removal.

To build reliable asynchronous messaging with Java / Spring AMQP, combine **correct exchanges/queues/bindings**, persistence properties, **publisher confirms + mandatory returns**, **post-commit consumer ACKs**, **idempotency/outbox**, appropriate queue types/replication, and sound load/TTL/DLQ policies. Together these form a practical, testable contract; **no single `durable=true` flag creates an end-to-end delivery guarantee**.

### References

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, durable exchanges, bindings, and routing.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue durability, classic/temporary queues, and queue lifecycles.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): publisher behavior, mandatory returns, delivery modes, and confirms.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): the two confirmation stages and their limits.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated durability and quorum requirements.
- [RabbitMQ – Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message/queue expiration.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers and DLQ routing.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): resilience across connection, publish, consumer, and recovery failures.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): declarations, message properties, confirms, and acknowledgements.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): Spring exchange/queue/binding beans and `RabbitAdmin`.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): message properties, confirms/returns, and publishing template.
