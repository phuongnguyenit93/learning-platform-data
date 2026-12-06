# How Queues Store Messages and When Messages Are Removed

> **Chapter:** Queues  
> **Topic:** How queues store messages and when messages are removed  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ; practicing exchanges, queues, bindings, routing, Java or Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the role of a queue in AMQP 0-9-1, from when an exchange routes a message into a queue until the message leaves the queue.
2. Explain the three metrics `Ready`, `Unacked`, `Total` and the impact of consumer acknowledgement, closed connections, and requeueing.
3. Distinguish between **durable queue**, **persistent message**, **classic queue**, **quorum queue**, and the limitations of each mechanism regarding data durability.
4. Identify the cases in which a message is removed from a queue: ACK, auto-ack, TTL expiration, reject/nack without requeue, capacity limits, delivery limit, purge, and delete.
5. Distinguish between **deleting a message**, **redelivering a message**, and **dead-lettering a message**; understand that a DLX must be configured and may carry forwarding risks.
6. Observe behavior using the RabbitMQ Management UI, CLI, RabbitMQ Java Client, and relate it to Spring AMQP.
7. Design queues with proper control over backlog, retention, publisher confirms, idempotency, retry, authorization, and resources.

## 2. Where Does a Queue Sit in the Message Path?

In RabbitMQ, a publisher publishes a message to an **exchange**. The exchange uses **bindings** and its routing type (`direct`, `fanout`, `topic`, `headers`) to decide which **queues** receive the message. Each queue maintains its own message stream until the broker delivers messages to a consumer and applies acknowledgement or removal rules.

```mermaid
flowchart LR
    P["Publisher\nJava / Spring AMQP"] -->|"basic.publish"| E{"Exchange"}
    E -->|"Routing via binding"| Q[("Queue\nReady / Unacked")]
    Q -->|"basic.deliver / basic.get"| C["Consumer"]
    C -->|"basic.ack"| DONE["Processing complete"]
    C -->|"basic.nack / reject"| D{"requeue?"}
    D -->|"true"| Q
    D -->|"false"| DLX{"Dead-letter exchange\nif configured"}
    DLX --> DLQ[("Dead-letter queue\nif routable")]
```

**A queue does not keep messages forever just because there is no consumer.** Messages can expire, be dropped due to load limits, the queue can be deleted, or the broker may no longer retain data after a failure depending on durability/persistence configuration and queue type.

### 2.1 Exchanges Do Not Store Queue Backlogs

If a producer sends an `orders.paid` event to an exchange but there is no target queue and no alternate routing mechanism, the broker does not store it in the exchange waiting for a queue to be created later. If a message is routed to two different queues, each queue has an independent processing state and retention policy.

For example:

- `billing.paid.q` is bound for the Billing service to generate an invoice.
- `shipping.paid.q` is bound for the Shipping service to prepare delivery.

After a single publish, Billing can ACK the message and empty its queue, while Shipping still holds a copy. **An ACK on one queue does not acknowledge on behalf of the other queue.**

### 2.2 General Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Ready: Exchange routes into queue
    Ready --> Unacked: basic.consume / basic.get with manual ack
    Ready --> Gone: TTL, overflow, or purge / delete
    Unacked --> Gone: basic.ack
    Unacked --> Gone: basic.reject / basic.nack with requeue=false
    Unacked --> Ready: basic.nack / basic.reject with requeue=true
    Unacked --> Ready: Channel / connection closes before ACK
    Gone --> [*]
```

The diagram simplifies internal operations. When a message is **dead-lettered**, it leaves the source queue according to dead-lettering rules and is published to the DLX; it **only appears in another queue if the DLX has a valid route** and the forwarding mechanism succeeds. Without a DLX, some removal paths cause the message to disappear from the queue.

## 3. What Are Ready, Unacked, and Total Really?

| State | Name in Management UI | Common Metric/CLI Name | Meaning |
|---|---|---|---|
| Waiting to be delivered | `Ready` | `messages_ready` | Messages in the queue currently available for delivery to a consumer. |
| Delivered but not ACKed | `Unacked` | `messages_unacknowledged` | Messages the broker has delivered, where a consumer using manual ack has not yet confirmed/settled the delivery. |
| Total backlog | `Total` | `messages` | Total messages currently in the two states above (within a consistent snapshot). |

In a lab with only **one queue, one publisher, one consumer** and no special TTL/limits:

| Point in Time | Ready | Unacked | Total | Notes |
|---|---:|---:|---:|---|
| New queue, no messages yet | 0 | 0 | 0 | Queue is empty. |
| Publish exactly one message, no consumer yet | 1 | 0 | 1 | Message waiting to be processed. |
| Consumer receives with `autoAck=false` | 0 | 1 | 1 | Message is being processed / awaiting ACK. |
| Consumer sends a valid ACK | 0 | 0 | 0 | Message has left the queue. |
| Instead of ACK, consumer disconnects | 1 | 0 | 1 | Broker can requeue the unacked message for redelivery. |

**Reading metrics properly:**

- `Total` is the number currently present, **not** the cumulative number of messages ever published.
- When a consumer receives and ACKs very quickly, you may not catch `Unacked=1` in time.
- The UI polls periodically, so metrics across screens do not necessarily update simultaneously; use the CLI or API to cross-check.
- `Consumers` is the number of consumer subscriptions, not the number of messages currently being processed; a `basic.get` call can create an unacked delivery without incrementing `Consumers`.

### 3.1 `basic.consume` vs. `basic.get` Mechanism

- `basic.consume` registers a long-lived consumer; the broker pushes deliveries whenever messages are available and prefetch/credit allows.
- `basic.get` fetches **one** message on demand; useful for labs and small administrative tasks, unsuitable as a high-throughput polling loop.
- With manual acknowledgement, both can cause a message to transition from Ready to Unacked until ACK/NACK or channel/connection termination.

### 3.2 What If Multiple Consumers Share the Same Queue?

In the **competing consumers** model, each delivery of a message is typically sent to **one** consumer, rather than broadcasting copies to all consumers on the same queue. If consumer A has not ACKed and crashes, the message can return to the queue and later be delivered to B. This is a **redelivery** of the same message, not the exchange broadcasting an extra copy.

FIFO ordering also does not mean business processing always completes in order: multiple consumers, prefetch, priorities, requeue/redelivery, and varying processing times can alter the order of receipt or completion.

## 4. How Does the Broker Store Messages in Memory and on Disk?

The storage implementation depends on the **queue type**, memory pressure, disk capacity, RabbitMQ version, and node configuration. Applications should rely on the **durability and acknowledgement semantics** documented by RabbitMQ, rather than assuming every message always stays in RAM or is always fsynced immediately upon publish.

### 4.1 Two Easily Confused Concepts: Durable Queue and Persistent Message

| Configuration | Meaning | What It Does Not Automatically Guarantee |
|---|---|---|
| `queueDeclare(..., durable=true, ...)` | Queue definition designed to survive broker restarts according to the queue type's semantics. | That every message inside is persistent or that the queue is replicated across nodes. |
| `deliveryMode=2` (persistent) | Marks a message for persistent storage according to AMQP/queue semantics. | That a publish has definitely been stored/replicated if the publisher has not yet received a confirm. |
| Publisher confirms | Broker confirms it has processed/accepted the publish according to the queue type and relevant conditions. | That a consumer has successfully processed the business operation. |
| Consumer manual ACK | Broker receives the consumer's confirmation after processing. | Business-level exactly-once processing if a network error occurs between DB commit and ACK. |

Java example declaring a durable queue and publishing a persistent message:

```java
channel.queueDeclare("orders.processing.q", true, false, false, null);

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .deliveryMode(2) // persistent
        .messageId("evt-001")
        .build();

channel.confirmSelect();
channel.basicPublish("", "orders.processing.q", props, payload);
channel.waitForConfirmsOrDie(5_000);
```

**A durable setup must be designed from the start:** the queue must be durable, messages must have appropriate persistent properties, and the publisher must track confirms. When an application finishes publishing but the connection drops **before the confirm**, the publish outcome may be unknown; retrying can lead to duplicate messages. Consumers must be idempotent.

### 4.2 Classic Queue vs. Quorum Queue

| Criterion | Classic Queue | Quorum Queue |
|---|---|---|
| Model | Traditional RabbitMQ queue | Replicated queue based on Raft consensus |
| Protection against node failure | A classic queue on a single node does not automatically have HA replicas on other nodes | Can tolerate some node failures as long as a majority of replicas/quorum remains active |
| Queue type configuration | Usually the vhost/broker default or `x-queue-type=classic` if valid | `x-queue-type=quorum` at declaration time |
| Conditions and overhead | Depends on storage config, generally simpler for ordinary workloads | Incurs replication and I/O overhead; requires sufficient quorum and resources |
| Expectation on broker restart | Depends on durability/persistence and disk/node state | Messages accepted/replicated under quorum semantics can recover when quorum conditions are met |
| Dead-letter / delivery limit | Depends on policy and queue type support | Has delivery-limit/poison-message handling and corresponding dead-lettering mechanisms |

You cannot change a queue with the same name from `classic` to `quorum` by redeclaring it with different arguments when the queue already exists; doing so can trigger a `PRECONDITION_FAILED` error. Changing queue types requires a migration plan and topology management.

**A cluster does not automatically mean HA for every queue.** A multi-node cluster using non-replicated classic queues can still leave a queue unavailable if the node hosting that queue fails. Quorum queues help address part of this problem, but they do not replace backups, monitoring, publisher confirms, and deduplication mechanisms.

## 5. When Does a Message Leave a Queue?

The most common paths:

| Cause | Where Is the Message Before the Event? | Result | Automatic Dead-Lettering? |
|---|---|---|---|
| Consumer sends `basic.ack` | Unacked | Delivery is acknowledged and leaves the queue | **No**. ACK is normal completion. |
| Consumer uses `autoAck=true` | Ready before delivery | Broker considers the message acknowledged upon delivery; does not wait for business completion | **No**. Easy to lose work if the consumer crashes mid-processing. |
| `basic.reject(requeue=false)` / `basic.nack(..., requeue=false)` | Unacked | Message is rejected and leaves the source queue | **Possibly**, if the queue has a DLX configured with a valid route. |
| Reject/NACK with `requeue=true` | Unacked | Message is placed back to be received again, eligible for redelivery | **No** on this requeue. |
| Channel/connection lost before ACK | Unacked | Broker handles the unacked delivery for redelivery according to queue mechanics | **No** by default, because this is a redelivery, not a rejection. |
| Message TTL expires | Waiting in queue | Message is removed due to expiration | **Possibly**, if a DLX is configured. |
| Queue length/size limit and overflow | Usually Ready messages or a new publish | Broker drops old messages or rejects new publishes depending on policy | **Depends** on overflow mode and DLX configuration. |
| Quorum queue reaches delivery limit | Message redelivered multiple times | Message is dropped/dead-lettered according to queue configuration | **Possibly**, if a suitable DLX is configured. |
| `queue.purge` | Ready messages | Deletes waiting messages in the queue | **No**; purge is not dead-lettering. |
| `queue.delete`, auto-delete queue, or expires | The queue and its messages | Queue is deleted along with remaining messages | **No** automatic forwarding of all messages to DLX. |

**Do not equate "removed from queue" with "data loss":** ACK is intentional deletion upon successful processing; dead-lettering moves a message to another processing flow if successful; whereas purge or queue delete can remove data from RabbitMQ entirely.

### 5.1 When Does Consumer ACK Remove a Message?

With `autoAck=false`, RabbitMQ delivers a message with an incrementing **delivery tag** scoped to the **receiving channel**. After successful processing, the consumer calls:

```java
channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
```

The ACK must be sent **on the exact channel that received the delivery**. Sending an invalid tag or sending on a different channel can cause a protocol error and close the channel. Do not call ACK **before** completing critical business work such as DB writes or side-effecting API calls.

The `multiple=true` flag acknowledges multiple unacked deliveries up to that tag; misusing it can accidentally ACK unprocessed messages. In simple examples, use `multiple=false`.

### 5.2 Auto-Ack: Messages Can Disappear Before Business Processing Finishes

```java
channel.basicConsume("orders.processing.q", true, deliverCallback,
                     cancelCallback);
```

`autoAck=true` gives the broker permission to consider the delivery complete as soon as it is handed to the client. If the application receives the message and crashes before writing to the DB, the queue may have already deleted the message and will not redeliver it. This mode can suit low-importance data or loss-tolerant workloads, but should not be the default for payments, orders, or critical business tasks.

### 5.3 Manual ACK and Redelivery

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer A
    participant DB as Database
    participant D as Consumer B
    B->>C: deliver(eventId=evt-42, deliveryTag=7)
    C->>DB: Commit business transaction
    DB-->>C: Commit succeeded
    Note over C,B: Connection drops before ACK
    B->>B: Requeue unacked delivery
    B->>D: Redeliver(eventId=evt-42)
    D->>DB: Check if eventId was processed
    DB-->>D: Already processed, skip side effects
    D-->>B: basic.ack
```

In this case, the message is redelivered even though the business operation **already committed**. RabbitMQ supports **at-least-once** behavior when applications use ACK/retry properly, meaning applications may receive duplicate deliveries. You should store `eventId` with a unique constraint/transaction when executing side effects, then ACK after commit.

The `redelivered` flag is a hint that the broker previously attempted delivery; it does not replace durable deduplication at the business layer.

## 6. Message TTL: Messages Expiring While Waiting

**TTL (Time To Live)** limits how long a message is allowed to stay in a queue. RabbitMQ can dead-letter or discard a message when it expires. A message already delivered to a consumer and currently **Unacked** is not treated as a newly expired Ready message simply because its TTL just elapsed.

There are two common ways to set message TTL:

1. **Per-queue TTL:** `x-message-ttl` (milliseconds) or policy `message-ttl`. Affects messages in the queue.
2. **Per-message TTL:** AMQP property `expiration` as a **string representing milliseconds**, e.g., `"5000"`. Applies only to that message.

When both are in effect, the shorter limit governs the lifetime.

### 6.1 Per-Queue TTL

```java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5000); // 5 seconds

channel.queueDeclare("lab.ttl.q", true, false, false, args);
```

Consequence: if the queue has no consumers and messages remain longer than the TTL, the broker can drop/dead-letter them. **The exact moment the Ready count drops is not necessarily accurate to the millisecond.** Detection/handling of expired messages depends on queue type, internal activity, and the message's position in the queue; expired messages may still briefly appear in statistics before being cleaned up.

### 6.2 Per-Message TTL

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .expiration("5000") // AMQP property is a string, not an integer
        .build();

channel.basicPublish("", "lab.ttl.q", props, payload);
```

Message TTL is not a precise timer for executing business logic. If you need delayed retry processing, you must design a retry/delay flow and cap retry attempts; do not assume setting `expiration` will make a consumer receive the message again at exactly the fifth second.

### 6.3 Message TTL vs. Queue Expiration

| Concept | Parameter | What Expires? |
|---|---|---|
| **Message TTL** | `x-message-ttl`/policy `message-ttl`, or property `expiration` | **Individual messages** waiting in the queue. |
| **Queue expiration** | `x-expires`/policy `expires` | **The queue itself** when unused for the configured duration. |
| **Auto-delete** | `autoDelete=true` at declare | The queue can be deleted after having had consumers and the last consumer unsubscribes. |
| **Exclusive queue** | `exclusive=true` | A queue bound to one connection and typically deleted when its owning connection closes/drops. |

Queue expiration/auto-delete/exclusive can delete both the queue and the messages inside it. This is **not** a "send every message to the DLQ" event.

### 6.4 Why You Should Not Set TTL Too Low

- Messages waiting because a consumer is temporarily slow can expire before being processed.
- A single queue holding multiple task types with different SLAs can cause critical tasks to be dropped early.
- If a DLX is not configured or cannot route, expired messages can be lost from the processing flow.
- When using TTL for retries, remember that expiration/dead-lettering can be delayed and depends on queue type; do not treat it as a scheduler with absolute timing guarantees.

## 7. Queue Length Limits, Size, and Overflow

RabbitMQ allows limiting backlog to prevent a slow consumer from causing unbounded queue growth. Common parameters:

| Parameter | Meaning |
|---|---|
| `x-max-length` or policy `max-length` | Limits the number of **Ready** messages in the queue according to the applicable semantics. |
| `x-max-length-bytes` / policy `max-length-bytes` | Limits the total payload size of messages according to how the queue measures it. |
| `x-overflow=drop-head` | When the limit is exceeded, drops older messages from the head of the queue to allow new messages in. |
| `x-overflow=reject-publish` | When full, rejects new publishes instead of evicting older messages; the publisher must handle the confirmation result. |
| `x-overflow=reject-publish-dlx` | A behavioral variant involving dead-lettering upon rejection; only use when supported by your version/queue type. |

**Do not miscount:** standard queue length limits bound **Ready** messages; messages already delivered to consumers that are currently Unacked are not part of the same Ready count. Total `messages` can exceed `x-max-length` when many deliveries are unacked. Size limits have their own measurement rules and should not be inferred from the serialized size of an entire JSON message envelope alone.

### 7.1 Example: A Queue Holding At Most Three Waiting Messages

```java
Map<String, Object> args = new HashMap<>();
args.put("x-max-length", 3);
args.put("x-overflow", "drop-head");

channel.queueDeclare("lab.length.q", true, false, false, args);
```

If there is no consumer and messages M1, M2, M3, M4 are sent sequentially, the queue may keep **M2, M3, M4** in the Ready state; M1 is evicted from the source queue due to overflow. If a DLX is configured, M1 may be dead-lettered; otherwise, it is no longer available for processing in the source queue.

This illustrates `drop-head` semantics and does not mean RabbitMQ strictly guarantees exact FIFO order in every scenario involving priorities, requeues, or multiple consumers.

### 7.2 When Should You Choose `reject-publish`?

For business messages where dropping old messages to keep new ones is unacceptable, consider **rejecting the publisher** instead of `drop-head`. When the threshold is reached, the producer must detect the rejection via **publisher confirms** and corresponding logic; it can pause sending, retry with backoff, write to an outbox, or throttle throughput.

**Do not assume:** a `basic.publish` call on the client returning without an exception means the message entered the queue. With `reject-publish`, you must monitor confirms; if a publish routes to multiple queues and at least one destination rejects, you must understand confirm semantics in multi-queue scenarios.

**Operational tip:** prefer **RabbitMQ policies** for limits/TTL/DLX when you need updates without redeclaring queues. Arguments like `x-queue-type`, `exclusive`, `auto-delete`, and certain structural properties cannot be replaced solely by policies.

## 8. Dead-Lettering: Where Do Messages Removed from a Source Queue Go?

A **Dead-letter exchange (DLX)** is an ordinary exchange that a source queue can use as a target when messages are dead-lettered. The broker republishes the message from the source queue to the DLX, and the DLX then routes it to one or more other queues according to bindings.

```mermaid
flowchart LR
    X["orders.events"] --> Q[("orders.processing.q")]
    Q --> C["Order consumer"]
    C -->|"Successful ACK"| OK["Complete"]
    C -->|"Reject / NACK requeue=false"| D{"orders.dlx"}
    Q -.->|"TTL expired / overflow / delivery limit"| D
    D -->|"routingKey=failed.order"| DLQ[("orders.failed.dlq")]
    DLQ --> OPS["Investigate / fix / controlled replay"]
```

### 8.1 Common Dead-Letter Causes

- Consumer sends `basic.reject` or `basic.nack` with `requeue=false`.
- Message exceeds its TTL while sitting in the queue.
- Queue exceeds its length limit and the overflow mode allows dead-lettering dropped/rejected messages.
- Quorum queue determines a message has exceeded its **delivery limit**, according to configuration and version behavior.

Dead-lettering **does not mean deleting the queue**. `queue.purge` and `queue.delete` do not automatically republish all data to the DLQ.

### 8.2 Configuring a Source Queue and DLQ in Java

Topology example using a **direct DLX** with a fixed routing key:

```java
channel.exchangeDeclare(
        "lab.orders.dlx", BuiltinExchangeType.DIRECT, true);

channel.queueDeclare(
        "lab.orders.dead.q", true, false, false, null);

channel.queueBind(
        "lab.orders.dead.q", "lab.orders.dlx", "failed.order");

Map<String, Object> sourceArgs = new HashMap<>();
sourceArgs.put("x-dead-letter-exchange", "lab.orders.dlx");
sourceArgs.put("x-dead-letter-routing-key", "failed.order");

channel.queueDeclare(
        "lab.orders.source.q", true, false, false, sourceArgs);
```

When a consumer rejects a message on `lab.orders.source.q` with `requeue=false`, RabbitMQ can dead-letter it to `lab.orders.dlx` and route it to `lab.orders.dead.q`.

**Two conditions to remember:** the source queue **must have a DLX configured**, and **the DLX must have a routing target** for the message to appear in the DLQ. If either is missing, do not claim failed messages are safely stored. Dead-letter variants depending on configuration can have different forwarding guarantees; if high protection is needed with quorum queues, look into **at-least-once dead-lettering** mode and its supported conditions rather than assuming DLX is an atomic transaction between two queues.

### 8.3 Headers Indicating the Dead-Letter Reason

RabbitMQ can append headers such as `x-death` with information about the dead-letter event (source queue, reason, occurrence count, exchange, and related data). Common reasons are `rejected`, `expired`, `maxlen`, and `delivery_limit` (depending on queue type/version).

When building a retry flow, reading dead-letter metadata helps observe the reason, but you must verify **broker version, header schema, and actual counting semantics**. Do not take a delivery count from an unsuitable field and conclude the total number of business retries.

### 8.4 DLX Does Not Automatically Create Backoff Retries

A dead-letter queue does not automatically wait 5 seconds and return messages to the processing queue. To implement delayed retries, you can design:

1. The consumer classifies transient errors and sends the message into a retry queue with an appropriate TTL.
2. The retry queue expires → dead-letters back to the processing exchange/queue.
3. The application counts attempts, attaches a stable ID, caps retries, and sends permanent failures to a DLQ for investigation.

Be mindful of **dead-letter loop** risks if routing between the retry queue and source queue lacks a stopping mechanism. Risks of data loss or altered processing order must also be considered.

## 9. Quorum Queues and Redelivery Limits

For critical workloads requiring replication/HA, quorum queues support limiting how many times a message can be redelivered before being treated as a poison message:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");

// delivery-limit can be managed via policy in appropriate environments.
channel.queueDeclare(
        "orders.quorum.q", true, false, false, args);
```

A message repeatedly NACKed/requeued by consumers or dropped when consumers die before ACK can increment the redelivery count. When a quorum queue's **delivery limit** is exceeded, RabbitMQ can drop/dead-letter the message instead of letting a failing message block processing indefinitely. Default values and configuration details vary by version, so check the configuration of the **broker you are using** rather than assuming one universal default across all systems.

Separate two policies:

- **Transient business errors:** retry with backoff and attempt counts managed by the application.
- **Broker-level delivery limit:** a guardrail to curb uncontrolled redelivery loops, not a replacement for error classification and business retry strategy.

In some quorum queue configurations, when the delivery limit is exceeded and multiple unacked messages are affected together, multiple messages may be dropped/dead-lettered. Tune prefetch and the number of in-flight deliveries appropriately.

## 10. Queues Can Be Deleted When No Longer Used

Queue lifecycle parameters differ from per-message expiration.

### 10.1 Auto-Delete

A queue declared with `autoDelete=true` is designed to delete itself when its last consumer unsubscribes **after the queue has had at least one consumer**. It fits temporary subscriptions, but is unsuitable if you need to retain a backlog while no consumers are connected.

### 10.2 Exclusive

An `exclusive=true` queue belongs exclusively to the connection that declared it; it is typically deleted when that connection closes or drops. Useful for temporary reply queues/subscriptions, not for long-term storage of critical work.

### 10.3 Queue Expiration

`x-expires` or policy `expires` sets an **unused queue** expiration time. In RabbitMQ, "being used" involves activities like active consumer subscriptions, redeclarations, and `basic.get` operations; a queue left unused long enough can be deleted along with its stored data. Deletion may occur slightly after the threshold due to periodic checks.

**Warning:** queue expiration is completely different from `x-message-ttl`; to limit individual message age, configure **message TTL**, not queue expiration.

### 10.4 Purge and Delete Are Administrative Operations

- `queue.purge`: deletes **Ready messages** from the queue; does not directly revoke deliveries currently Unacked at consumers.
- `queue.delete`: deletes **the entire queue** along with its messages according to server state and semantics; can terminate consumers.
- Do not use purge/delete for testing on production queues or queues holding real messages.
- Deleting or purging a queue is not a request to RabbitMQ to "send every message to the dead-letter queue."

If you want to clean up a lab queue, verify **queue name, vhost, and data ownership**; capture evidence before executing.

## 11. Lab 1 — Send a Message, Hold It Unacked, Then ACK

The lab below lets you observe the actual lifecycle. Use **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) with Java 17+, a running RabbitMQ instance, and the Management Plugin enabled.

Assumptions: broker at `127.0.0.1:5672`, Management UI at `http://127.0.0.1:15672`, vhost `/`. For Docker or remote hosts, configure host/user/password for your environment. Avoid using `guest` outside loopback due to default security restrictions.

### 11.1 Lab Model

```text
Java send → default exchange ("") → lab.queue.lifecycle.q
                                          │
                      GET with autoAck=false
                                          │
                              Java receive waiting for Enter
                                          │
                                  basicAck(tag, false)
```

Queue `lab.queue.lifecycle.q` is a **dedicated queue for the lab**. Do not share queues with a real system.

### 11.2 Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-queue-lifecycle</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Use dependency/software versions appropriate for your real project; the example only illustrates RabbitMQ Java Client 5.x methods.

### 11.3 Code `src/main/java/demo/QueueLifecycleLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class QueueLifecycleLab {
    private static final String QUEUE = "lab.queue.lifecycle.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!"send".equals(args[0])
                && !"receive".equals(args[0]))) {
            System.err.println("Usage: QueueLifecycleLab send|receive");
            System.exit(2);
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // Durable queue, non-exclusive, non-auto-delete.
            channel.queueDeclare(QUEUE, true, false, false, null);

            if ("send".equals(args[0])) {
                String text = "First message " + UUID.randomUUID();

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2)
                                .messageId(UUID.randomUUID().toString())
                                .build();

                channel.confirmSelect();
                channel.basicPublish(
                        "", QUEUE, properties,
                        text.getBytes(StandardCharsets.UTF_8));
                channel.waitForConfirmsOrDie(5000);
                System.out.println("Published: " + text);

            } else {
                GetResponse response = channel.basicGet(QUEUE, false);
                if (response == null) {
                    System.out.println("Queue empty.");
                    return;
                }

                long tag = response.getEnvelope().getDeliveryTag();
                String text = new String(
                        response.getBody(), StandardCharsets.UTF_8);

                System.out.println("Received: " + text);
                System.out.println("Redelivered: "
                        + response.getEnvelope().isRedeliver());
                System.out.println("Message now UNACKED.");
                System.out.println(
                        "Observe queue in Management UI; press Enter to ACK...");
                System.in.read();

                channel.basicAck(tag, false);
                System.out.println("ACK sent.");
            }
        }
    }
}
```

**Why use `basicGet`?** The program intentionally receives exactly one message and holds the connection/channel open while waiting for Enter so you can observe `Unacked=1`. Production systems should use `basicConsume`, Spring `@RabbitListener`, and appropriate manual acknowledgement/framework policies for continuous processing.

### 11.4 Step-by-Step Execution

1. Ensure the lab queue is empty and has no other consumers; do not purge unless you are sure about the data.
2. From the directory containing `pom.xml`, run send mode:

   ```bash
   mvn -q compile exec:java -Dexec.mainClass=demo.QueueLifecycleLab -Dexec.args=send
   ```

3. Open Management UI → **Queues and Streams** → `lab.queue.lifecycle.q`; observe `Ready=1, Unacked=0, Total=1`.
4. Run receive mode in another terminal:

   ```bash
   mvn -q compile exec:java -Dexec.mainClass=demo.QueueLifecycleLab -Dexec.args=receive
   ```

5. **Do not press Enter yet.** Refresh the queue: `Ready=0, Unacked=1, Total=1`.
6. Return to the terminal and press Enter. After a stats refresh interval, the queue returns to `Ready=0, Unacked=0, Total=0`.

In Windows PowerShell, quote Maven properties such as:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueLifecycleLab" "-Dexec.args=send"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueLifecycleLab" "-Dexec.args=receive"
```

**Try redelivery (optional):** send a new message, run `receive`, then **terminate the process before pressing Enter**. Once the connection closes and the broker handles the unacked delivery, the message can return to `Ready`. Run `receive` again and observe `Redelivered: true` in typical cases. Complete the ACK to return the queue to empty.

## 12. Lab 2 — Message TTL and Dead-Lettering

Use a **dedicated lab queue**; do not alter policies or arguments of queues serving a real application. The following example creates a source queue with a 5-second TTL and a DLQ:

```java
// Code snippet inside an open Channel.
channel.exchangeDeclare(
        "lab.queue.dlx", BuiltinExchangeType.DIRECT, true);

channel.queueDeclare(
        "lab.queue.dead.q", true, false, false, null);

channel.queueBind(
        "lab.queue.dead.q", "lab.queue.dlx", "expired.msg");

Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5000);
args.put("x-dead-letter-exchange", "lab.queue.dlx");
args.put("x-dead-letter-routing-key", "expired.msg");

channel.queueDeclare(
        "lab.queue.ttl.source.q", true, false, false, args);

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .contentType("text/plain")
        .deliveryMode(2)
        .build();

channel.confirmSelect();
channel.basicPublish(
        "", "lab.queue.ttl.source.q", props,
        "This message should expire".getBytes(StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5000);
```

This snippet requires importing `java.util.Map`, `java.util.HashMap`, `java.nio.charset.StandardCharsets`, `com.rabbitmq.client.AMQP`, and `com.rabbitmq.client.BuiltinExchangeType`; it illustrates channel operations and can be placed in a separate lab method in the Java project above.

**Observation sequence:**

1. Verify both `lab.queue.ttl.source.q` and `lab.queue.dead.q` are empty, with **no consumers reading the source**.
2. Send one message. The source queue should show `Ready=1`.
3. Once the TTL and expiry processing take effect, the source queue drops to 0.
4. The DLQ increases by one message if the DLX routed successfully.
5. Use UI Get messages on the DLQ to inspect the payload and headers such as `x-death` if present.

**Do not treat "after exactly 5,000 ms" as a processing SLA:** RabbitMQ may process expiration asynchronously, and expired messages behind other messages may not be cleaned up immediately in the way you might expect. Verify against the actual state of the source/DLQ.

**If the source queue previously existed with different arguments**, `queueDeclare` can fail and close the channel. Use a fresh lab queue or manage topology intentionally; do not alter production queue declarations just to run an experiment.

## 13. Observing via CLI and Management HTTP API

### 13.1 RabbitMQ CLI

On the RabbitMQ node:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

If running a Docker container named `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

While waiting for Enter in Lab 1:

```text
name                  messages_ready messages_unacknowledged messages consumers durable
lab.queue.lifecycle.q 0              1                       1        0         true
```

`consumers=0` still makes sense because `basicGet` does not register a long-lived consumer. If using `basicConsume`, the queue can show active consumer subscriptions.

### 13.2 HTTP API

The vhost `/` in the URL must be encoded as `%2F`. Use an account granted permission to access the Management HTTP API:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.lifecycle.q"
```

Read the fields `messages`, `messages_ready`, `messages_unacknowledged`, `consumers`, and `arguments`. This is a snapshot; metric synchronization depends on the stats collection interval. If the user lacks permissions or the password is wrong, a `401`/`403` response does not mean the queue was deleted.

Useful Management UI sections:

| Page | What to Observe |
|---|---|
| **Queues and Streams** → specific queue | Ready, Unacked, Total, consumer count, queue type, arguments/policy, status, and rates. |
| **Exchanges** | Paths to DLX, source exchanges, and bindings. |
| **Connections / Channels** | Active connections/consumers; identify channels when there are many Unacked messages. |
| **Overview / Nodes** | Memory/disk alarms, node status, and cluster information. |

### 13.3 When Numbers Do Not Match Expectations

| Symptom | Possibility | Verification Step |
|---|---|---|
| Ready drops to 0 very quickly after publish | A consumer received/ACKed it, or TTL/limit removed the message. | Check Unacked, DLQ, consumers, TTL/overflow policies. |
| Total stays 1 even though consumer printed "Received" | Consumer has not ACKed, ACK failed, or UI updated slowly. | Check `messages_unacknowledged` and channel/connection. |
| Message redelivered after consumer restart | Old delivery was not ACKed when connection/channel dropped. | Check the redelivered flag, logs, and implement idempotency. |
| Expired TTL message not seen in DLQ | No DLX, wrong binding, dead-letter policy not applied, or forwarding failed. | Check `x-dead-letter-*` / policy, exchange, routing key, logs. |
| Queue empty right after publish | Publisher published to a different exchange/routing key, no binding existed, or queue was deleted. | Check vhost/exchange/binding, publisher confirms, and returns. |
| Queue did not expire as expected | Confused `x-expires` with `x-message-ttl`, or queue is still being used. | Check arguments/policy and timestamps of queue activity. |
| Deleted queue and messages did not enter DLQ | Deleting a queue does not dead-letter individual messages. | Use reject/TTL/limits if intentional dead-lettering is desired. |
| Broker reports disk/memory alarm | Backlog exceeded storage capacity, many queues/replicas, slow consumers. | Check alarms, rates, disk free, queue depth, and load-limiting policies. |

## 14. Connecting with Spring AMQP

In Spring Boot, `RabbitTemplate` is the publisher and `@RabbitListener` is typically managed by a container to receive messages. Ready/Unacked/ACK states still belong to RabbitMQ; Spring only orchestrates connections, payload mapping, and lifecycle.

### 14.1 Declaring a Queue and DLX

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueTopologyConfig {

    @Bean
    public DirectExchange deadLetterExchange() {
        return new DirectExchange("lab.spring.dlx", true, false);
    }

    @Bean
    public Queue deadLetterQueue() {
        return QueueBuilder.durable("lab.spring.dead.q").build();
    }

    @Bean
    public Binding deadLetterBinding() {
        return BindingBuilder.bind(deadLetterQueue())
                .to(deadLetterExchange())
                .with("failed");
    }

    @Bean
    public Queue processingQueue() {
        return QueueBuilder.durable("lab.spring.processing.q")
                .withArgument("x-message-ttl", 60000)
                .deadLetterExchange("lab.spring.dlx")
                .deadLetterRoutingKey("failed")
                .build();
    }
}
```

Use RabbitMQ policies instead of hardcoded arguments in real systems when you need to tune TTL/DLX; clearly define which component owns topology declaration to avoid queue attribute conflicts.

### 14.2 Listener and ACK

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class OrderQueueConsumer {

    @RabbitListener(queues = "lab.spring.processing.q")
    public void handle(String payload) {
        // Parse and validate message; handle idempotently.
        // Commit business work successfully before letting listener complete.
        System.out.println("Handled: " + payload);
    }
}
```

With the listener container's common `AUTO` acknowledge mode, Spring ACKs after the listener completes successfully. If the listener throws an exception, requeue/reject behavior depends on retry advice, error handlers, and container configuration. With `MANUAL`, the application sends ACK/NACK on the right channel and delivery tag.

**Do not assume every exception goes to the DLQ:** if the container defaults to requeueing failing messages repeatedly, a poison message can cause a tight loop. Configure error handling, retry backoff, DLX, and load limits according to the real problem.

### 14.3 When You Need to Reduce Unacked or Increase Throughput

- Cap `prefetch` according to processing capacity to avoid too many in-flight messages.
- Choose listener container concurrency based on processing speed and required ordering.
- Measure `messages_ready`/`messages_unacknowledged`, publish/ack rates, and processing duration.
- Avoid optimizing by enabling autoAck for critical business messages just to lower Unacked.
- If HA is needed, consider quorum queues with sufficient replicas and capacity; consumers must still be idempotent.

## 15. Retention and Reliability Decisions in Real Systems

**Example:** the Order service publishes messages into the Payment queue. The Payment consumer calls an external payment service. Occasionally downstream is slow or down for an hour.

Without policies, the Ready backlog can grow, the broker can run out of disk, publishers can get blocked by alarms, and multiple services can suffer cascading impact. Solutions must be decided based on business requirements:

| Question | Example Decision | Trade-off |
|---|---|---|
| How long may a message wait at most? | TTL per SLA, or no TTL for tasks that must not be dropped | TTL protects backlog size but can remove unprocessed messages. |
| When the queue is full, favor old or new? | For critical transactions, avoid default `drop-head`; consider `reject-publish` | Requires flow control in the publisher/outbox. |
| Need to survive losing one node? | Quorum queue with suitable replication | Costs I/O, storage, and requires quorum. |
| What if the consumer has transient errors? | Retry with backoff and max attempts | Increases latency; requires retry/DLX management. |
| What if a message fails permanently? | DLQ/quarantine with alerts and replay procedures | Requires security/retention and operational handling. |
| Publisher loses connection before confirm? | Controlled retry, preserving `eventId`, idempotent consumer | Can produce duplicate deliveries. |
| When does the consumer ACK? | After committing business work | Can cause redelivery if ACK is lost. |
| What to observe? | Ready, Unacked, age, redeliveries, DLQ depth, alarms | Requires dashboards and appropriate thresholds. |

**Load limiting** is not just `x-max-length`. Also manage publisher rate, consumer concurrency, prefetch, processing latency, disk/memory alarms, vhost/user quotas, and post-incident recovery capability.

### 15.1 Do Not Use a Queue as an Unbounded Long-Term Data Store

Queues serve for task distribution and buffering between components. If you need to store full event history or replay from an offset, consider log/stream solutions or storing data in a dedicated system as needed. Removal via TTL/overflow, ACK, and queue lifecycle are core properties of queues and are unsuitable if permanent retention is required without another storage system.

### 15.2 Security and Operations

- Grant `configure`/`write`/`read` permissions per vhost and per role; do not share a single admin account across all services.
- Use TLS for AMQP over remote connections; protect the Management UI and HTTP API.
- Do not include unnecessary sensitive data in message bodies or headers because DLQs, logs, and management screens may expose payloads.
- Establish separate retention and access controls for DLQs; avoid letting failed data accumulate unmonitored.
- Monitor nodes/cluster, quorum status, resource alarms, and backup/restore according to the system's RPO/RTO.

## 16. Common Design Mistakes

| Mistake | Why It Is Dangerous | Correct Approach |
|---|---|---|
| "Durable queue is enough; no message will be lost" | Queue survival does not prove persistent messages and successful confirms. | Design durability + persistence + confirms + monitoring per queue type. |
| "Messages stay completely in RAM" | Incorrectly simplifies storage mechanics, making disk pressure hard to predict. | Understand queue type semantics and monitor RAM/disk, paging, and backlog. |
| "Total always increases after every publish" | ACK, TTL, and multiple consumers can reduce Total immediately. | Distinguish backlog from publish rate. |
| "Unacked means the broker lost the message" | The broker is still tracking the unacknowledged delivery. | Inspect the channel; wait for ACK or redelivery on failure. |
| "ACK first and process later for speed" | Work can be lost if the application crashes. | ACK after business logic succeeds, with idempotency. |
| "Infinite `requeue=true` for all errors" | Poison messages burn CPU with no wait time. | Classify errors; use retry with backoff/limits and DLQ. |
| "NACK false definitely lands in the DLQ" | Missing DLX/binding or failed forwarding can lose messages. | Verify dead-letter routing/reliability and monitor the DLQ. |
| "TTL is an exact scheduler" | Expiry may be processed late or constrained by queue order. | Use proper delay/retry mechanisms without millisecond guarantees. |
| "Deleting a queue moves all data to the DLQ" | Purge/delete are not normal dead-letter triggers. | Drain/process data procedurally before deleting a queue. |
| "Having a cluster means all queues are replicated" | Queue type and actual replication determine HA. | Choose quorum queues and inspect leader/replicas/quorum. |
| "Max-length=100 means Total never exceeds 100" | Unacked messages can sit outside the Ready limit count. | Distinguish ready backlog, in-flight deliveries, and limit types. |
| "Publisher confirm means the consumer processed it" | Confirm belongs to the publish phase, not consumer ACK. | Monitor publisher confirms, returns, and consumer processing together. |

## 17. Self-Check Exercises

1. An exchange routes a message into a queue, but there is no consumer yet. What state is the message typically in?
2. A message is delivered to a consumer with `autoAck=false`, not yet ACKed. How do `Ready`, `Unacked`, and `Total` change?
3. If a consumer commits to the DB but loses connection before ACK, what can RabbitMQ do? What solution does the application need?
4. How do `durable=true` on a queue and `deliveryMode=2` on a message differ?
5. A three-node RabbitMQ cluster uses a non-replicated classic queue. Can it tolerate losing one node by default?
6. Why is `x-message-ttl` not the same as `x-expires`?
7. A consumer rejects a message with `requeue=false` when the queue has no DLX: will the message automatically reach a DLQ?
8. With `x-max-length=3`, `drop-head`, and no consumer, sending M1..M4 typically retains which messages?
9. If you choose `reject-publish` for a full queue, which mechanism must the publisher monitor?
10. Does purge remove deliveries currently Unacked? Is deleting a queue the same as purging?
11. A persistent message is published, but the publisher has not received a confirm when the connection drops: can you conclude the message never reached the broker?
12. What situation does a quorum queue's delivery limit address? Does it replace business retries?
13. Why does TTL expiration not guarantee a message appears in the DLQ at the exact configured time?
14. When a Spring AMQP listener throws an exception, is the message guaranteed to be removed from the queue?
15. To decide retention for critical orders, which metrics/scenarios should be monitored?

**Suggested answers:** (1) Ready. (2) Ready decreases by one, Unacked increases by one, Total generally remains unchanged. (3) Requeue/redeliver; idempotency via `eventId`. (4) One concerns the queue definition, the other message persistence. (5) No; you must consider queue type/replication. (6) One is message TTL, the other is queue unused expiration time. (7) No. (8) M2, M3, M4 in the simple example. (9) Publisher confirms and rejection status. (10) Purge mainly removes Ready messages; delete removes the entire queue. (11) No, the outcome is unknown. (12) Prevents poison/infinite redeliveries; does not replace backoff retries. (13) Expiry processing is not necessarily synchronous or accurate to the millisecond. (14) Depends on acknowledge mode/error handler/requeue policy. (15) Backlog, age, Ready/Unacked, rates, TTL/limits/DLX, alarms, SLA, and HA.

## 18. References

Official documentation to explore storage and message removal mechanisms further:

- [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues) — queue lifecycle, durable, auto-delete, exclusive, and queue properties.
- [RabbitMQ Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl) — per-message/per-queue TTL and queue expiration.
- [RabbitMQ Queue Length Limits](https://www.rabbitmq.com/docs/maxlength) — queue limits and overflow.
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — dead-letter causes, configuration, and reading dead-letter metadata.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — ACK/NACK, publisher confirms, and redelivery.
- [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limit, and dead-lettering.
- [RabbitMQ Reliability Guide](https://www.rabbitmq.com/docs/reliability) — failure scenarios and delivery guarantees.
- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring) — Ready/Unacked, rates, memory/disk alarms.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publish, consume, and queue declaration APIs.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — queue builder, RabbitTemplate, listener containers, and acknowledgement.

> **Takeaway:** Queues store messages according to **queue type**, **durability/persistence**, and **lifecycle policies**. A message leaves a queue when it is ACKed, expires, is rejected without requeue, exceeds limits, is purged, or when the queue is deleted; in certain cases, it is dead-lettered to another flow if configured and successfully routed. Reliable RabbitMQ design must combine publisher confirms, consumer acknowledgements, idempotency, retry/DLQ, backlog control, and resource monitoring.
