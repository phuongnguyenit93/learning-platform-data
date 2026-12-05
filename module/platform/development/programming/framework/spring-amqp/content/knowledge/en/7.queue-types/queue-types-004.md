# Choosing a queue type by reliability, retention, and consumption pattern

## 1. Why choosing the right queue type matters

In the **Queue Types** chapter of the **SPRING_AMQP** module, we can already use `RabbitTemplate` to publish, `@RabbitListener` to consume, and Spring AMQP to declare exchanges, queues, and bindings. However, when taking an asynchronous workflow into a real environment, the **queue type** directly affects these questions:

- If a broker or node fails, can messages still be recovered?
- If a consumer pauses for hours, will messages remain available for continued processing?
- Once a message is processed, does the system need to retain it for other consumers to replay?
- Does the system need one worker pool sharing jobs or multiple independent groups reading the same event history?
- What are the constraints on latency, throughput, disk usage, and operational cost?

RabbitMQ provides three core queue types to distinguish:

1. **Classic queue:** traditional queue, suitable for many general-purpose job workflows.
2. **Quorum queue:** consensus-replicated queue aimed at durability and availability in a cluster.
3. **Stream:** append-only message log prioritizing retained history and offset-based replay.

**There is no single optimal queue type for every application.** Choose based on business requirements first, then optimize configuration. For example, sending background emails, processing payment commands, and publishing events for analytics replay have very different requirements.

Goal after this lesson: interpret the comparison matrix, select a queue type for a given use case, declare queues using Spring AMQP, and verify reliability, retention, and consumption semantics.

## 2. First, distinguish 5 commonly confused concepts

| Concept | Meaning | Question to ask |
| --- | --- | --- |
| **Durable queue** | The queue definition persists across broker restarts per the queue type's mechanism. | Does the queue still exist after a broker restart? |
| **Persistent message** | Message published with the appropriate delivery mode for durable persistence on supporting queues. | Is the message content persisted by the broker as requested? |
| **Replication / HA** | Queue data has copies across multiple nodes, with synchronization and failover rules. | If one node fails, can the service keep running? |
| **Retention / TTL / length limits** | Governs how long or up to what size data is kept, depending on queue type. | When do old messages stay, expire, or get evicted? |
| **Acknowledgement / offset** | Tracks consumer delivery completion or read position in a log. | After being read, does the message remain and can it be replayed? |

Three misconceptions to avoid:

- **Durable does not mean replicated.** A durable classic queue can still depend on the single node hosting it.
- **Publisher confirm does not mean consumer ack.** A confirm reports that the broker confirmed the publish under its rules; an ack reports that a consumer delivery was confirmed.
- **Retention does not mean retry.** Stream retention keeps data for replay; work-queue retry mechanisms must handle delivery errors and side effects under different rules.

A reliable design combines **queue type + message durability + publisher confirms + ack/redelivery handling + idempotency**, rather than merely choosing "quorum" or "stream."

## 3. Comparison table: Classic, Quorum, and Stream

| Criterion | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| **Data model** | Traditional work queue | Work queue with replicated log and consensus | Append-only log, read by position |
| **Built-in replication** | No under the modern classic queue model | Yes, via **Raft** with members across multiple nodes | Configurable replication per stream setup |
| **Primary orientation** | General work queue, flexible configuration | Work queue needing data-loss protection on single-node failure and failover | Event log, replay, multiple independent reader groups, huge backlogs |
| **After consumer processing** | Ack lets broker remove message from queue | Ack completes delivery, removing message per queue semantics | Reading/storing offset does not immediately delete log entries |
| **Replay completed messages** | Generally no, once removed after ack | Generally no, once acked | Yes, while log entries remain within retention |
| **Retention duration** | Kept until consumed/evicted or per TTL/length/policy | Similar to work queue, with appropriate limits and policies | Age/size-based retention; independent of a single consumer ack |
| **Multiple consumers** | Competing consumers share work from the same queue | Competing consumers share work from the same queue | Multiple consumers/groups can read the same log at independent offsets |
| **Typical publisher/consumer** | Spring AMQP `RabbitTemplate`, `@RabbitListener` | Spring AMQP `RabbitTemplate`, `@RabbitListener` | Stream client or Spring `RabbitStreamTemplate` / stream listener |
| **Exchange/binding** | Can be routed through exchanges | Can be routed through exchanges | Can receive publishes via exchanges; native Stream protocol has its own access path |
| **Retry / dead-letter** | Familiar AMQP mechanisms | Similar mechanisms, plus quorum-specific safety policies | Does not treat DLX, TTL, or per-message ack/delete like classic/quorum |
| **Changing from one type to another** | Cannot change an existing queue's type just by redeclaring in code | Requires suitable migration/data/topology plan | Also requires adapting consumer/offset models |

In RabbitMQ 4.x, **classic mirrored queues were removed**. Here "classic queue" does not mean "mirrored classic queue for failover"; if you need a replicated work queue, evaluate quorum queues. Streams have a different structure and are generally not a drop-in replacement for a traditional work queue.

**Performance has no fixed leaderboard:** throughput and latency depend on message size, disk, batching, consumer count, prefetch, replication, RabbitMQ version, and network. Benchmark with workloads close to real demand.

## 4. Classic queue: background tasks with traditional consumption

### 4.1. How messages flow through a classic queue

```mermaid
flowchart LR
    P["Producer"] --> E["Exchange"]
    E --> Q["Classic queue"]
    Q --> C1["Worker 1"]
    Q --> C2["Worker 2"]
    C1 -.->|"ack"| Q
    C2 -.->|"ack"| Q
```

Classic queues fit **work queues**:

1. The producer publishes a job (e.g., send an email).
2. The exchange routes the message into a classic queue.
3. One of the workers subscribed to the queue receives the delivery.
4. The worker processes it and sends an acknowledgement.
5. Once the delivery is acked, the broker can remove that message from the queue.

Two workers listening to the same queue does **not** mean both receive a copy. This is the **competing consumers** pattern: multiple workers share the load across a set of jobs.

### 4.2. When is Classic a good fit?

- Jobs that can be safely re-executed or reconstructed from source data after a major outage.
- Small systems or single-node RabbitMQ setups not requiring cross-node failover for a queue.
- Workloads that do not need replay after successful processing.
- Need traditional work-queue features with simple operational overhead.

Example **reminder emails**: an API creates a request and the publisher sends jobs to `emails.send.q`; multiple workers pull jobs, send emails, and ack upon completion. Even with classic queues, **idempotency** is still required to avoid sending duplicate emails if a message is redelivered.

### 4.3. Reliability boundary of classic queues

Declaring a **durable** classic queue with **persistent** messages equips the broker to persist across appropriate restarts, yet a traditional queue remains tied to its hosting node. An outage making that node unreachable renders the queue unavailable; severe infrastructure failure can still lead to data loss.

If the business requires processing to continue when a RabbitMQ node fails, a durable classic queue alone should not be considered sufficient.

## 5. Quorum queue: replicated work queue using Raft

### 5.1. The quorum model

Quorum queues use **Raft** to maintain a set of members with a **leader** and replicas. State changes follow group consensus rules; the queue can continue operating when some nodes fail, provided a **majority** of members remains and system conditions are met.

```mermaid
flowchart TB
    P["Producer + publisher confirms"] --> L["Quorum queue leader<br/>Node A"]
    L <-->|"Raft replication"| F1["Follower<br/>Node B"]
    L <-->|"Raft replication"| F2["Follower<br/>Node C"]
    L --> C["Consumer<br/>@RabbitListener"]
    C -.->|"ack after processing"| L
```

For example, a queue with **3 members** on **3 independent nodes** can tolerate **1 member/node** failure while keeping a 2/3 majority. Losing 2/3 members leaves the queue without quorum to process consensus operations. Running a quorum queue on **a single RabbitMQ node** provides no single-node fault tolerance.

Replication has a cost: writes require consistent handling across members, consuming extra network and disk I/O. That cost buys fault tolerance, not free throughput.

### 5.2. When should you choose Quorum?

- Critical business commands—such as **payment requests**, **order placement**, or **reliable state updates**—where losing a job has severe impact.
- Systems running a RabbitMQ cluster with multiple independent nodes wanting per-queue failover.
- Consumption remains a **work queue**: each message is normally processed successfully once by a worker and does not need retention for replay.
- Need clear dead-letter/retry strategies and protection against repeatedly failing messages.

Quorum queues do **not** automatically provide end-to-end exactly-once processing. After a worker commits to the DB and loses connection before acking, the broker can redeliver the message. Therefore implement **idempotency**, such as storing processed event IDs/command IDs in the DB.

### 5.3. Operational considerations for Quorum

- **Majority membership is required to operate.** Three replicas on the same physical host are not equivalent to three independent fault-tolerant nodes.
- **Publisher confirms remain essential.** Publishers must handle cases where the broker does not confirm a publish, rather than assuming a returning send call guarantees safety.
- **Quorum queues include poison-message/redelivery controls**; delivery-limit policies vary by version and configuration. Know whether a message retries forever or gets dropped/dead-lettered at a threshold.
- **Dead-lettering has different guarantee levels.** Quorum queues support safer dead-letter strategies when properly configured; do not assume every dead-letter path is at-least-once by default.
- **Resources must be sufficient:** monitor queue membership, replica health, disk, network, queue count, backlog size, and capacity when a node leaves the cluster.

Quorum queues are an excellent choice for many **critical HA workloads**, yet they still do not replace business-level safeguards and monitoring.

## 6. Stream: storing an event log and replaying by offset

### 6.1. How storage and consumption differ from work queues

A RabbitMQ stream stores messages as an **append-only log**: new messages are appended to the log while consumers read from an **offset**. When a consumer finishes processing, the message **is not immediately deleted by an acknowledgement**; data is kept according to retention settings.

```text
Stream "orders.events"
Offset:    0        1        2        3        4
Message:  [A]      [B]      [C]      [D]      [E]     ...
             \                  \
              \                  -> Analytics consumer starts at offset 2
               -> Audit consumer starts at offset 0

Both consumers can read the same events while data remains within retention.
```

Key difference:

- **Classic/quorum queue:** consumer receives a job, acks, and the message is completed and can be removed from the queue.
- **Stream:** consumer reads the log by offset; read progress and storage lifecycle are **two independent concerns**.

A new consumer can start from the earliest retained log entry, a specific offset, the end of the log, or another client-supported position. This enables **replay**: fix analytics logic and re-read past data without requiring producers to republish every event.

### 6.2. Stream retention

Streams use **time-based or size-based retention** (depending on settings)—for instance, keeping roughly 7 days or capping log size. This is a **data lifecycle management target**, not a promise that every message vanishes at the exact millisecond it expires; retention reclaims storage by stream segments.

Examples:

| Requirement | Suitable mechanism |
| --- | --- |
| Retain events for 7 days of analytics reprocessing | Time-based stream retention |
| Cap disk cost for an event log | Size-based stream retention |
| Once a worker finishes a job, it no longer needs to be stored | Classic/quorum + ack |
| Expire a job from a work queue if unprocessed after 10 minutes | TTL or policy suited to classic/quorum |
| Re-read historical events after deploying updated code | Stream + offsets with sufficient retention |

**Account for consumer lag risk:** if a consumer stays offline longer than the retention window, its target offset may point to evicted data. Streams do not guarantee infinite replay; define a **retention window** and alert on lagging consumers.

### 6.3. Streams with multiple independent consumers

Suppose three services are interested in `orders.created` events:

- Email Service consumes the latest messages to send notifications.
- Analytics Service computes metrics over time.
- Audit Service needs to replay history when regenerating reports.

With work queues, you typically **create three separate queues bound to the same exchange** so each service gets a copy. With a stream, **consumer groups can read the same log from independent offsets** as long as data remains within retention. If throughput is high, evaluate **super streams** (partitioned streams) and distribute data by partition key.

**Message ordering** must be understood in scope: a stream preserves order within each log/partition; partitioned super streams do not automatically guarantee global ordering across partitions. With classic/quorum queues, multiple competing consumers or redeliveries can also make **completion order** differ from publish order.

### 6.4. Stream protocol and queue type are two distinct concepts

- **Stream queue type** is declared on the broker, e.g., via argument `x-queue-type=stream`.
- **RabbitMQ Stream protocol** is a dedicated protocol used by the RabbitMQ Stream client/Spring Rabbit Stream, offering offset tracking, batching, and stream-optimized publish/consume capabilities.
- RabbitMQ can also allow accessing streams via AMQP 0-9-1/AMQP 1.0 within their supported feature sets.

In Spring AMQP, standard `RabbitTemplate` and `@RabbitListener` use **AMQP 0-9-1**. To leverage the native Stream protocol, use the **RabbitMQ Stream Java client**, or the Spring Rabbit Stream module with `RabbitStreamTemplate` and `StreamListenerContainer`/a stream listener factory.

**Do not try to bolt classic-queue DLQ, TTL, message priority, or destructive per-delivery ACK mechanics onto a stream.** For failing messages, stream consumers need a dedicated strategy: error classification, bounded retry, routing bad events to a separate error store, quarantine/skip, and offset management that avoids losing valid work.

## 7. Decision flowchart for selecting a queue

```mermaid
flowchart TD
    A["New message flow"] --> B{"Need retained history for<br/>multiple reader groups / replay?"}
    B -->|"Yes"| S["Evaluate STREAM<br/>retention + offset"]
    B -->|"No"| C{"Work queue needs<br/>broker node fault tolerance?"}
    C -->|"Yes"| Q["Evaluate QUORUM<br/>Raft + cluster majority"]
    C -->|"No or lower SLA"| K["Evaluate CLASSIC<br/>general work queue"]
    S --> V["Verify retention, lag,<br/>throughput, client API"]
    Q --> W["Verify replication, confirms,<br/>ack, retry, DLQ"]
    K --> X["Verify durability, persistence,<br/>confirms, ack, TTL"]
```

The flowchart helps pick a **first candidate**, not replace testing. Sometimes a system needs **both stream and quorum**: a stream retains order history for analytics, while a quorum queue executes critical commands derived from those events.

### Scenario-based selection matrix

| Scenario | Candidate to consider | Why? |
| --- | --- | --- |
| Thousands of reminder emails; jobs can be regenerated, no multi-node failover required | **Classic** | Simple task queue model, straightforward to deploy and operate. |
| Order processing commands that must survive losing one RabbitMQ node in a 3-node cluster | **Quorum** | Replication/consensus supports availability while majority holds. |
| Broadcast events to Analytics, Fraud, and Audit; each group may replay 30 days of data | **Stream** | Append-only log, retention, and independent offsets. |
| An API must execute a critical job and also keep an auditable history | **Quorum + stream** | Work queue executes the command; stream holds history/replay; design consistency when emitting both. |
| Small Spring Boot app, single RabbitMQ node, no replay needed | **Classic**, or **quorum** if specifically justified | Quorum on one node provides no node fault tolerance. |
| High-volume event ingestion, multiple consumers, needs batching and replay | **Stream** | Log structure and Stream protocol suit it better than traditional work queues. |

**Warning on the word "reliable":** if the business requires a payment command *never to be executed twice*, the queue type protects only part of the pipeline. You must also inspect DB constraints, idempotency keys, and application transaction/outbox boundaries.

## 8. Hands-on: declaring all three queue types in Spring AMQP

This exercise demonstrates **how to declare the topology and pair consumers with each queue type**. To run it, you need a RabbitMQ version supporting these queue types, a Spring Boot application with `spring-boot-starter-amqp`, and broker connectivity.

### 8.1. Dependency and local connection

Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

`application.yml` for a local development RabbitMQ broker:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

You can start a broker with Docker for the routing lab:

```bash
docker run -d --name rabbitmq-queue-types -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

A **single-node** exercise lets you observe classic, quorum, and stream functionally; **it does not verify quorum failover or stream replication**. Measuring HA requires a cluster with independent nodes and controlled failure testing.

Settings `publisher-confirm-type`, `publisher-returns`, and `mandatory` **enable receiving signals**, yet the application still must process confirms/returns via callbacks or equivalent mechanisms to act on failed publishes. They do not turn a `convertAndSend` call into exactly-once delivery.

### 8.2. Declaring classic, quorum, and stream with QueueBuilder

Create `QueueTypesConfig.java`:

```java
package com.example.queuetypes;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueTypesConfig {

    public static final String EXCHANGE = "business.events";
    public static final String EMAIL_QUEUE = "emails.send.classic.q";
    public static final String PAYMENT_QUEUE = "payments.capture.quorum.q";
    public static final String EVENTS_STREAM = "orders.events.stream";

    @Bean
    DirectExchange businessExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue emailClassicQueue() {
        return QueueBuilder.durable(EMAIL_QUEUE)
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Queue paymentQuorumQueue() {
        return QueueBuilder.durable(PAYMENT_QUEUE)
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    Queue ordersEventStream() {
        return QueueBuilder.durable(EVENTS_STREAM)
                .withArgument("x-queue-type", "stream")
                .withArgument("x-max-age", "7D")
                .build();
    }

    @Bean
    Binding bindEmail(
            @Qualifier("emailClassicQueue") Queue queue,
            DirectExchange businessExchange) {

        return BindingBuilder.bind(queue)
                .to(businessExchange)
                .with("emails.send");
    }

    @Bean
    Binding bindPayment(
            @Qualifier("paymentQuorumQueue") Queue queue,
            DirectExchange businessExchange) {

        return BindingBuilder.bind(queue)
                .to(businessExchange)
                .with("payments.capture");
    }

    @Bean
    Binding bindEvents(
            @Qualifier("ordersEventStream") Queue queue,
            DirectExchange businessExchange) {

        return BindingBuilder.bind(queue)
                .to(businessExchange)
                .with("orders.changed");
    }
}
```

Meaning of **`x-queue-type`**:

- `classic`: traditional work queue.
- `quorum`: Raft-replicated queue when deployed on a cluster with sufficient nodes.
- `stream`: log with offsets/retention; `x-max-age=7D` sets a seven-day retention target.

`QueueBuilder.durable(...)` is used consistently to represent durable declarations; each queue type has its own constraints. In production, consider RabbitMQ **policies** for retention/lifecycle so operators can adjust them without modifying code or redeclaring queues. Some queue arguments specified in code are declaration-time settings that cannot be changed arbitrarily once the queue exists.

**You cannot convert an existing queue from classic to quorum or stream merely by editing `x-queue-type` and restarting the application.** The broker validates queue arguments and will return `PRECONDITION_FAILED`. Migration requires creating a new queue, shifting topology/producers/consumers, and draining or planning for in-flight data.

When Spring Boot runs an active `RabbitAdmin`, `Queue`/`Exchange`/`Binding` beans are registered on the broker via the AMQP connection. If an application uses only the Stream protocol without AMQP declaration, provision the stream via broker management or a stream admin tool.

### 8.3. Publishing to different queue types via an exchange

Create `BusinessPublisher.java`:

```java
package com.example.queuetypes;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BusinessPublisher {

    private final RabbitTemplate rabbitTemplate;

    public BusinessPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendEmailJob(String notificationId) {
        rabbitTemplate.convertAndSend(
                QueueTypesConfig.EXCHANGE,
                "emails.send",
                notificationId
        );
    }

    public void sendPaymentJob(String paymentId) {
        rabbitTemplate.convertAndSend(
                QueueTypesConfig.EXCHANGE,
                "payments.capture",
                paymentId
        );
    }

    public void publishOrderEvent(String eventId) {
        rabbitTemplate.convertAndSend(
                QueueTypesConfig.EXCHANGE,
                "orders.changed",
                eventId
        );
    }
}
```

All three calls publish over **AMQP 0-9-1** to a direct exchange, yet the broker routes the messages into **three different queue types** based on bindings.

Publishing via AMQP 0-9-1 to a stream queue shows that queue type and client protocol are separate choices; when deploying streams at large scale, evaluate the **RabbitMQ Stream protocol and Stream Java client/Spring Rabbit Stream** to leverage batching, deduplication, and stream optimizations.

### 8.4. Consuming classic/quorum with @RabbitListener

Create `WorkQueueListeners.java`:

```java
package com.example.queuetypes;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class WorkQueueListeners {

    @RabbitListener(queues = QueueTypesConfig.EMAIL_QUEUE)
    public void handleEmail(String notificationId) {
        System.out.println("Send email for " + notificationId);
        // Real handling: control retries and prevent duplicate sends.
    }

    @RabbitListener(queues = QueueTypesConfig.PAYMENT_QUEUE)
    public void handlePayment(String paymentId) {
        System.out.println("Process payment " + paymentId);
        // Real handling: idempotency key, DB transaction, transient errors.
    }
}
```

Both use the familiar `@RabbitListener`, because classic and quorum queues follow the **work queue with consumer acknowledgement** model. In Spring listener container `AUTO` mode, the framework acks after the handler method succeeds; on failure, check your retry/requeue/error-handler policy to see how the broker handles the delivery.

**Do not copy this listener pattern to consume a stream natively and assume you are using full offset/replay semantics.** While a stream can be accessed over AMQP within supported bounds, native stream consumption requires its own listener container and offset strategy.

### 8.5. Streams have a dedicated API when using the native protocol

In Spring AMQP, add the `spring-rabbit-stream` module matching your Spring AMQP version along with the required RabbitMQ Stream Java client. A native stream application uses these components:

```text
RabbitMQ Stream client Environment
    -> RabbitStreamTemplate      : publish to stream
    -> StreamListenerContainer   : consume from offset
    -> consumer offset tracking  : record read progress
```

Illustrative template bean declaration (assuming a stream client `Environment` is configured and the stream exists):

```java
@Bean
RabbitStreamTemplate orderStreamTemplate(
        com.rabbitmq.stream.Environment environment) {
    return new RabbitStreamTemplate(
            environment,
            "orders.events.stream"
    );
}
```

This is an **illustrative snippet**; add Spring imports and an `Environment` bean to make a runnable project. In addition, the consumer must choose a starting offset, decide when to store progress after processing, and handle cases where the previous offset has expired past retention.

## 9. Reliability: choosing the queue type is the first step, not the last

### 9.1. Three distinct confirmation stages

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ Broker
    participant C as Consumer
    P->>B: Publish message
    B-->>P: Publisher confirm (if enabled)
    B->>C: Deliver message
    C->>C: Process business logic
    C-->>B: Consumer ack (on success)
```

**Publisher confirm** tells the producer that the broker confirmed the publish under its rules; **consumer ack** relates to a delivery processed by the consumer. Never use a publish confirm to infer that the recipient sent an email or wrote to a database.

If a message cannot be routed to a queue, the broker can return it when `mandatory`/returns are enabled. **Publisher return is distinct from publisher confirm.** A confirmed publish does not prove the message reached the right queue unless routing is verified.

### 9.2. The same failure, three queue types reacting differently

Suppose a consumer receives a message, writes to the DB, and **loses connection before sending the acknowledgement**:

- **Classic/quorum:** the broker can redeliver the unacked delivery; the consumer must handle duplicates safely. Quorum replication improves resilience against broker node loss, **not eliminate duplicate deliveries**.
- **Stream:** the consumer can re-read the log from its stored offset; if progress was not saved properly, an event can be reprocessed. While data stays in retention, replay works, yet **offset tracking still does not turn side effects into exactly-once automatically**.

A shared technique is **idempotency**: use a unique `eventId`/`commandId`, check and record completion in a DB transaction with a unique constraint. When the message arrives again, the system detects it and avoids duplicating side effects.

### 9.3. Database transactions

Suppose a system saves an order and then publishes `OrderCreated`. If the DB commit succeeds while the publish fails, consumers never receive the event. If publishing happens before the DB commit and the DB then rolls back, consumers receive an invalid event. Choosing a quorum queue does not automatically merge these two actions into **one distributed transaction**.

A common approach is the **transactional outbox**: in the same DB transaction, persist both the order and an outbox record; another process publishes outbox records to RabbitMQ and tracks confirmations. Consumers must still be idempotent because the outbox publisher may resend after a crash.

## 10. Can TTL, DLQ, retry, and retention replace each other?

No. They solve different problems.

| Mechanism | Classic/quorum work queue | Stream |
| --- | --- | --- |
| **Message TTL** | Can bound wait time or message lifetime via compatible policies/arguments. | Does not handle per-message work-queue TTL semantics; uses log retention. |
| **Queue length limit** | Can cap backlog with an appropriate overflow behavior. | Size/time retention for the log data. |
| **Dead-letter exchange** | Supported per queue type features; routes rejected/expired/overflowed messages. | Does not use work-queue DLX/TTL/priority; design a separate error flow. |
| **Retry** | Consumers can requeue or use bounded retries before routing to a DLQ. | Consumers decide where to re-read, handle bad events, control offsets, and quarantine. |
| **Completion** | Ack completes delivery; message is removed per queue mechanics. | Stores offset progress; events are only reclaimed by retention. |
| **Replay after successful processing** | Not a natural goal of a work queue. | A central use case within retention bounds. |

### Example: handling payment failures

With `payments.capture.quorum.q`, if an external payment gateway returns 503:

1. The consumer throws an error or applies bounded retries with backoff.
2. If still failing after allowed attempts, route the message to an appropriate DLQ for investigation/compensation.
3. Alert on DLQ backlog and message age.
4. When replaying, pass an idempotency key so the customer is not charged twice.

**Avoid immediate infinite requeues.** A poison message can create a tight CPU-burning loop and delay healthy jobs. On quorum queues, inspect actual broker delivery-limit and dead-letter policies so failing messages are not accidentally dropped.

### Example: malformed event schema in a stream

With `orders.events.stream`, Analytics Service encounters an unparseable event:

1. Log full `eventId`, offset, schema error, and consumer version.
2. Choose a strategy: halt at the offset requiring a fix, route the bad event to a quarantine stream/table, or record and skip per business policy.
3. Update offset progress after the chosen valid step.
4. Once the consumer is fixed, replay from the earlier offset if the event is still within retention.

With a stream, a bad event does not need to be "deleted from the queue" for the consumer to proceed; the application itself governs progress and reprocessing.

## 11. Monitoring the right queue type in RabbitMQ

A one-size-fits-all dashboard can obscure the difference between a job backlog and stream lag.

| Metric to track | Classic | Quorum | Stream |
| --- | --- | --- | --- |
| Ready message count | Crucial for backlog | Crucial for backlog | Insufficient to show how far each consumer has read |
| Unacked count | Shows deliveries currently in flight | Shows deliveries currently in flight | Native streams track offsets/state differently |
| Publish/deliver/ack rates | Helps spot bottlenecks | Helps spot bottlenecks | Tracks append/read rates and offset progression |
| Durability/HA | Hosting node and disk | Quorum members, leader, replica health | Stream leader/replicas per configuration |
| Disk usage | Must bound backlog and queue limits | Must account for replication and Raft overhead | Crucial because retention/segments retain data longer |
| Consumer lag | Typically ready count/message age | Similar, plus quorum alerts | **Offset lag and time lag** are critical |

With Spring AMQP, alongside the RabbitMQ Management UI and broker metrics, collect:

- Messages sent by producers, confirms/returns, and publish failure rates.
- Listener successes/failures, processing latency, retries, and DLQ rates.
- Backlog age, consumer counts, and prefetch/concurrency levels.
- For streams: read position per group, offset distance behind log tail, event emission rate, retention utilization, and risk of retention evicting unread data.

**Track reliability via business outcomes:** a broker dashboard showing successful acks does not prove the email reached the right user or that a payment was recorded only once. Combine correlation IDs, event IDs, and application logs/metrics.

## 12. Mini lab: verify your decision hands-on

Use the same exchange, three routing keys, and three queue types from the Java example above.

### Experiment A — Work queue and consumer ack

1. Send `emails.send` to the classic queue while the consumer is running.
2. Observe the message being processed; the queue empties after ack.
3. Stop the consumer, publish more jobs, and watch **Ready** count increase.
4. Restart the consumer and verify queued jobs are picked up.

Takeaway: **work queues do not retain acked messages for offset replay**. Stopping the consumer mainly grows the waiting backlog.

### Experiment B — Quorum and HA

1. On a cluster with at least three independent nodes, create a quorum queue with properly distributed members.
2. Publish jobs and check publisher confirms and member/leader counts.
3. In a **controlled test environment**, stop the leader node and observe leader election/failover while the cluster still retains a majority.
4. Verify consumers continue and unacked jobs are redelivered if needed.

Takeaway: replication brings fault tolerance under **majority membership**, but does not eliminate redeliveries. If you only have a single-node Docker broker, **skip** the failover test because it cannot prove HA.

### Experiment C — Stream and replay

1. Create `orders.events.stream` with retention long enough for the lab.
2. Publish events `event-001`, `event-002`, and `event-003`.
3. Use a native stream consumer to read from the first retained offset.
4. Stop the consumer, start another consumer also reading from the beginning.
5. Verify the second consumer still sees the events already read by the first consumer.

Takeaway: **streams retain data per retention rules rather than deleting when one consumer finishes**. Offset design and progress tracking are core client responsibilities.

### Experiment D — Choose by SLA

Specify requirements for three systems:

| Requirement | Recommended queue type | Factors to verify |
| --- | --- | --- |
| Jobs can be regenerated, no multi-node failover required | Classic | Durable/persistent, confirms, ack, retry, rebuildability |
| Jobs must not be lost if one cluster node fails | Quorum | Member count, majority, confirms, idempotency, DLQ |
| Events must be re-read by multiple groups over 14 days | Stream | Retention ≥ requirement, offset lag, replay, disk capacity |

After selecting, write out a **failure scenario** and how the system responds. A choice is only validated once its behavior under realistic failures is verified.

## 13. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A durable classic queue is equivalent to a quorum queue." | Durable preserves the queue definition across restarts; quorum provides consensus/replication across members. |
| "Running a quorum queue on a single broker gives HA." | A single node cannot tolerate its own failure; you need a cluster and an active majority. |
| "Quorum guarantees every message is processed exactly once." | Redelivery can still occur; implement idempotency in consumers. |
| "A stream is just a bigger queue that auto-deletes after processing." | A stream is an append-only log; data expires by retention and is read by offset. |
| "Once one stream consumer finishes reading, others cannot read it." | Multiple consumers can read the same history as long as data remains retained. |
| "A 7-day retention guarantees consumers can always replay." | If a consumer falls further behind than retention, old data may be evicted; monitor lag. |
| "Changing `x-queue-type` on an existing queue completes migration." | Type is a declaration attribute requiring topology and data migration. |
| "Publisher confirm means the consumer succeeded." | Confirm and consumer ack are two separate stages. |
| "Stream protocol and stream queue type are the same thing." | Protocol is how clients connect; queue type is the broker storage structure. |
| "The highest-throughput queue is always the best." | Must balance SLA, data-loss tolerance, replay, operations, and client capabilities. |

## 14. Production readiness checklist

You can use these questions during a design review:

1. **What does the message represent?** A *command that must be executed* or a *historical event that may be replayed*?
2. **What are the target RPO/RTO?** Can jobs be lost in a major failure? Must processing continue when a broker node fails?
3. **What are the retention and backlog bounds?** Should messages survive only until processed, or for days of history? How much disk is estimated?
4. **Do consumers share work or read independently?** One competing-consumer group or multiple groups replaying from different offsets?
5. **How does the publisher verify success?** Are confirms, returns, retry/backoff, and outbox designed?
6. **When does the consumer acknowledge?** Is ack/offset stored before or after side effects? Is there an idempotency key?
7. **Where do unprocessable failures go?** Are DLQ, quarantine, alerts, runbooks, and replay procedures defined?
8. **What does operations monitor?** Queue depth, unacked, quorum health, stream offset lag, retention, business metrics, and alerts.
9. **Have failure scenarios been tested?** Connection drops, leader failover, consumer crashes, publisher retries, bad schemas, and retention expiration.

### Key takeaways

- **Classic:** general-purpose work queue; suitable when built-in per-queue replication is not needed.
- **Quorum:** critical work queue needing replication and resilience across node failures while cluster majority holds.
- **Stream:** durable event log with retention, independent reader groups, and offset-based replay.

In Spring AMQP, use `QueueBuilder` with `x-queue-type` to declare the queue type. Use standard `RabbitTemplate` and `@RabbitListener` for classic/quorum work queues; consider `RabbitStreamTemplate` and stream listeners when you need the native Stream protocol.

**The queue type determines how the broker stores and delivers data; business reliability is achieved only by combining publish confirms, ack/offset handling, retries, idempotency, and operational observability.**

### Official references

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Stream Protocol](https://www.rabbitmq.com/docs/stream)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html)
