# Delivery Guarantees When a Node, Network, or Application Fails

A publisher sends a `payment.authorized` event to RabbitMQ. The broker records the message, yet the network drops before the publisher receives a **publisher confirm**. The publisher retries and creates **two copies**. On the consumption side, a consumer writes to the database successfully and is then stopped before **ACKing the delivery**; RabbitMQ redelivers the unacknowledged message. Meanwhile, a node hosting a queue loses its disk, or the cluster loses majority, changing both availability and data durability.

All three failures can happen at the same time, yet **no single configuration flag solves all of them**. A reliable system must understand *who knows how far a message got, where the evidence resides, and how to recover when a step yields an uncertain outcome*.

This lesson belongs to the **Delivery Guarantees** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. The scope is RabbitMQ **AMQP 0-9-1** asynchronous messaging using exchanges, queues, bindings, routing, and Java or Spring AMQP—combining **publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations**. Direct goal: **delivery guarantees when nodes, networks, or applications fail**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **at-most-once**, **at-least-once**, and "**business-level effectively-once**" under real failures.
2. Identify where messages can be lost or duplicated when **publishers, brokers, consumers, or databases** fail.
3. Explain the roles and limits of **durable exchanges/queues, persistent messages, publisher confirms, and quorum replication**.
4. Handle the **UNKNOWN** state when connections drop or publisher confirms / consumer ACKs are unobserved.
5. Design **transactional outbox + consumer idempotency + manual ACK** in the proper order.
6. Distinguish **client–broker network disconnects** from **network partitions between RabbitMQ nodes**.
7. Build Java Client / Spring AMQP examples and a **safe lab fault-injection plan**.
8. Interpret metrics, operate clusters, and assemble a periodic recovery/testing checklist.

## 2. First, Which Stage Does a "Delivery Guarantee" Cover?

An event crosses multiple independent stages:

~~~mermaid
flowchart LR
    A["Order DB + Outbox"] -->|"Publisher"| P["AMQP Client"]
    P -->|"basic.publish"| E{"RabbitMQ Exchange"}
    E -->|"Binding / routing"| Q[("Durable / Quorum Queue")]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"Transaction"| DB[("Business DB")]
    E -.->|"Publisher confirm<br/>ACK/NACK"| P
    C -.->|"Consumer ACK/NACK"| Q
~~~

In practice, publisher confirms and consumer acknowledgements are frames between **client and broker**, not direct calls to an exchange or queue. Dashed arrows represent logical meaning.

| Stage | Common signal | Valid conclusion | **Invalid conclusion** |
| --- | --- | --- | --- |
| App → client library | `basicPublish` returns | Call threw no synchronous error | Broker received it |
| Broker confirms publish | **Publisher confirm ACK** | Broker accepted responsibility for the publish per confirm semantics | Consumer completed business work |
| Exchange → queue | Topology and `mandatory`/returns | Valid route existed or did not | Every intended queue received it (if checking confirm alone) |
| Queue → consumer | Delivery, `deliveryTag` | A delivery attempt occurred | Consumer committed |
| Consumer → broker | **Consumer ACK** after processing | Broker can end delivery upon receipt | Duplicate side effects can never occur |
| Consumer → database/API | DB commit, API receipt, reconciliation | Contracted business effect achieved | RabbitMQ automatically guarantees exactly-once |

**End-to-end guarantees must assemble multiple mechanisms.** Seeing "ACK" without distinguishing publisher vs consumer is a common design mistake.

## 3. At-Most-Once, At-Least-Once, and Exactly-Once: Choosing by Semantics

| Target | Meaning | Typical approach | Consequence |
| --- | --- | --- | --- |
| **At-most-once** | Work is processed **at most once**, yet may be lost | Auto acknowledgement or drop on failure; no retry | Simple, unsuitable for critical work |
| **At-least-once** | Aims to deliver/process **at least once** under availability and storage assumptions | Durable storage + confirms + retry + manual ack | **Duplicates can occur** |
| **Effectively-once** | Multiple deliveries/attempts, yet **business effect applied once** per key/contract | At-least-once + transactional consumer idempotency | Depends on side-effect scope and idempotency key |
| **End-to-end exactly-once** | Every effect across multiple systems happens once | Requires strict protocols/transactions/bounds beyond basic ACKs | **Not provided by RabbitMQ AMQP ACKs alone** |

Never claim "RabbitMQ guarantees exactly-once" just because queues are durable, confirms are on, and manual ACK is used. Those tools help **detect and recover from** many failures, yet they themselves leave windows of uncertain state.

### Two Architectural Principles

1. **Never lose source events:** business transaction + transactional outbox, plus retry/resume capability.
2. **Never repeat business effects:** stable event IDs, consumer unique constraints/transactions, and downstream idempotency keys where supported.

If the entire cluster and outbox source are permanently lost, those mechanisms alone cannot recover; backups/restores, replicas, retention, DR, and explicit RPO/RTO assumptions are required.

## 4. Component Failure Matrix

| Failing component | Critical window for loss/duplication | What broker/app can do | Remaining risk |
| --- | --- | --- | --- |
| **Publisher crashes before sending** | DB committed, not yet published | Outbox relay sends after app restarts | Without an outbox, the event may never be emitted |
| **Publisher crashes after sending, before confirm** | Broker may have received it | Retry from outbox with same `eventId` | Two message copies |
| **Publisher–broker network drops** | Confirm lost in transit | Reconnect and controlled retry | Cannot distinguish lost ACK from unreceived message |
| **Broker node restarts** | Queue temporarily unavailable | Durable/persistent storage, recovery; replicas/quorum if designed | Downtime; loss under failures exceeding guarantees |
| **Broker node lost permanently / disk fails** | Single copy of queue lived only on that node | Quorum queue with surviving majority of replicas | Unrecoverable if majority or required storage is lost |
| **Network partition between nodes** | Quorum lost, or client connects to side lacking leader | Majority replicas continue per availability; minority must not confirm arbitrarily | Degraded availability, timeouts, backlog |
| **Consumer crashes before processing** | Delivery unACKed | Broker can redeliver after channel/connection closes | Work delayed |
| **Consumer crashes after DB commit, before ACK** | Broker does not know DB committed | Redelivery + dedupe by `eventId` | Duplicate side effects without idempotency |
| **Consumer ACKs too early** | Broker drops responsibility before DB commit | No RabbitMQ mechanism recovers an already-ACKed message | **Lost business processing** |
| **Consumer hits permanent error** | Poison message triggers requeue loop | Bounded retry + DLX/DLQ/quarantine | Lost if DLX has no route or policy drops |
| **Consumer database temporarily down** | Cannot commit | Do not ACK; retry with backoff | Long latency, growing queue |

This is a **risk matrix**, not a promise that RabbitMQ fixes every failure automatically. Actual guarantees depend on configuration, queue type, version, infrastructure, and operations.

## 5. RabbitMQ Node Failure: Durable Does Not Mean Replicated

**Durable** and **replicated** solve two different problems:

- **Durable exchange**: exchange definition survives restarts per RabbitMQ semantics.
- **Durable queue**: queue definition recovers on broker/node restart under valid storage conditions.
- **Persistent message** (`deliveryMode=2`): requests durable storage on supporting queues.
- **Publisher confirm ACK**: proof the broker accepted publish responsibility for the target queue/topology.
- **Replication**: tolerates failure of one or more nodes/disks within configured bounds.

A **single classic queue** on one node survives a restart if its volume stays intact, yet **cannot survive losing that disk/node permanently**. A durable queue with one copy remains a single point of failure.

~~~mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange"}
    X --> Q[("Classic queue on Node A")]
    Q --> D[("Volume A")]
    D -.->|"Volume permanently lost"| L["No replica to recover messages"]
~~~

**Never confuse "broker runs a cluster" with "every message is copied onto every node."** A RabbitMQ cluster shares topology metadata, while **queue placement and queue type** dictate how queue data survives node failures.

### Assumptions to Verify When Defining SLAs

| Condition | Verification questions |
| --- | --- |
| Node restart | Is the volume preserved? Are durable queues and persistent messages configured? |
| Permanent node loss | Does the queue have enough replicas to keep serving? |
| Availability Zone (AZ) loss | Does the quorum queue retain majority? Where are replicas placed? |
| Restore from backup | What does the backup contain, what are RPO/RTO, and how does outbox replay work? |
| Disk resources | Is the queue affected by TTL, max-length, overflow, or disk alarms? |
| Producer timeouts | Does the outbox retain data to retry? Do consumers deduplicate? |

## 6. Quorum Queues and the Majority Requirement on Node Failure

RabbitMQ **quorum queues** use **Raft** consensus/replication. A quorum queue has a leader and replica members; a publish is confirmed under quorum semantics once replication/commit conditions are met. The goal is surviving loss of some members **provided an appropriate majority and required storage remain**.

~~~mermaid
flowchart TB
    P["Publisher"] --> LB["Broker endpoint"]
    LB --> L[("Node A: quorum leader")]
    L <-.-> F1[("Node B: replica")]
    L <-.-> F2[("Node C: replica")]
    F1 --> MAJ["Majority remains: can elect/commit"]
    F2 --> MAJ
~~~

Example **three-member quorum queue**:

| State | Majority intact? | Operational meaning |
| --- | --- | --- |
| All 3 nodes healthy | Yes | Can accept and confirm publishes per queue semantics |
| 1 node failed, 2 alive and communicating | **Yes** | Cluster can normally keep serving after failover/election if needed |
| 2 nodes failed, only 1 alive | **No** | Cannot commit new entries by majority; queue lacks normal serving conditions |
| Network splits 2 nodes vs 1 node | Group of 2 has majority | Minority cannot independently confirm commits like the majority |

**There is no "zero downtime" by default.** On leader failure, election, failure detection, network routing, and client reconnects can cause temporary publish/consume interruptions or timeouts. Publishers must handle **UNKNOWN** outcomes rather than assuming messages were definitely lost.

### Limits That Cannot Be Ignored

- **Majority does not mean immortal**: losing majority or a disaster hitting all replicas still causes unavailability or data loss.
- **Quorum queues do not automatically deduplicate `messageId` across arbitrary publisher retries.**
- **Publisher confirms are not consumer ACKs**; quorum commits do not prove consumer DB side effects.
- Place replicas across separate failure domains (nodes/AZs); never put three members on three VMs sharing one physical disk and call it disaster-tolerant.
- Quorum queues carry I/O, disk, and network costs plus delivery-limit/poison-message policies that must be evaluated per version.

## 7. What Does the Application Observe During Node Restarts or Leader Failover?

A possible timeline when the active queue leader fails:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant N as RabbitMQ Node / Queue Leader
    participant R as Quorum Replicas
    P->>N: basic.publish(E1)
    N->>R: Replicate / commit under quorum
    Note over N,R: Leader node disconnects
    N--xP: Confirm may not arrive
    Note over P: PENDING → UNKNOWN
    R->>R: Election if majority remains
    P->>R: Reconnect + retry E1 from outbox
    Note over R: E1 may already have committed earlier
~~~

If E1 committed yet the ACK never reached the client, republishing after failover **can add a second copy of E1**. That is why **queue replication and consumer idempotency must be designed together**, not as substitutes.

If a queue is unavailable while lacking quorum, publishers may observe timeouts, channel errors, or stage-dependent responses. Never hardcode logic assuming *every node failure returns `basic.nack`*; **missing confirm** is a distinct state that must be handled explicitly.

## 8. Publisher–Broker Network: Lost ACK Differs from Lost Message

Analyze the case where the broker accepts a message and the publisher disconnects **before receiving the confirm**:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: Publish E1 (attempt A)
    B->>Q: Accept E1
    B--xP: Publisher confirm ACK lost
    Note over P: UNKNOWN, unsure if attempt A arrived
    P->>B: Publish E1 (attempt B)
    B->>Q: May accept another E1 copy
~~~

**A timeout does not prove failure.** Retrying to avoid losing the event means accepting the possibility of two messages representing the same event.

### Errors That Must Not Be Conflated

| What publisher observes | Safe conclusion |
| --- | --- |
| `basicPublish` returns normally | Only know local client call had no synchronous error |
| Confirm ACK | Broker confirmed the attempt |
| Confirm NACK | Broker did not confirm attempt success |
| No confirm before deadline | **UNKNOWN** |
| Socket exception, connection/channel closed after publish | **Potentially UNKNOWN**, timing-dependent |
| `basic.return` with `mandatory=true` | No destination queue under supported routing |
| `NOT_FOUND` for missing exchange | Topology/protocol error, not an ordinary timeout |

RabbitMQ Java Client offers **automatic connection recovery**, yet it does not replay every publish that was awaiting confirmation. A durable event source and application **reconcile/retry** workflow are required.

### Retries Must Keep `eventId` Stable

~~~text
eventId = E1                 (one business event)

Attempt A:
  publishing channel #1, sequence=42, publishAttemptId=A
  result=UNKNOWN

Attempt B:
  publishing channel #2, sequence=1, publishAttemptId=B
  result=BROKER_CONFIRMED

Consumer may receive both A and B.
~~~

Never use **sequence numbers** or **consumer delivery tags** as `eventId`: those are meaningful only per channel. Generate `eventId` before sending, e.g., as the unique key of the outbox record.

## 9. Broker-Node Network Partitions Differ from Client Disconnects

There are at least **two kinds of network failure**:

1. **Client ↔ broker**: publisher/consumer cannot reach a node; the cluster may still be healthy and the queue still have a leader.
2. **Broker node ↔ broker node**: the cluster partitions, nodes cannot see each other, and a quorum queue may lose majority on one side.

| Scenario | Typical consequence | What the application must do |
| --- | --- | --- |
| Publisher loses route to connected node | Channel/connection fails, confirm missing | Reconnect to a healthy endpoint; keep outstanding `UNKNOWN` |
| Consumer loses route to broker | UnACKed deliveries may redeliver once connection closes | Process idempotently by `eventId` |
| Quorum queue retains majority on one side | Can keep serving after failover/election on majority side | Client must reach valid endpoint/leader and tolerate brief pause |
| Quorum queue **loses majority** | Cannot continue majority commits | Throttle/pause, backoff, alert, wait for recovery/DR |
| Load balancer shifts nodes | Opens new channel, new confirm sequences | Never carry old-channel sequence trackers to a new channel |

**Never try to "fix" a minority by forcing both sides to confirm for one queue.** Quorum rules prevent split-brain state; prioritize restoring connectivity and respecting the chosen consistency model.

### Heartbeats and Detection Are Not Receipts

Heartbeats detect dead connections, yet **they do not replace publisher confirms or consumer acknowledgements**. A socket can appear open briefly even after the network path dropped; heartbeat/timeout settings affect detection speed, not the existence of the `UNKNOWN` window.

## 10. Consumer Crashes and the Gap Between DB Commit and ACK

On the consumer side, the failure sequence mirrors the publisher:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C1 as Consumer A
    participant DB as Business DB
    participant C2 as Consumer B
    B->>C1: Deliver E1, tag=7, redelivered=false
    C1->>DB: COMMIT business effect E1
    DB-->>C1: COMMIT OK
    Note over C1,B: Consumer A crashes before ACK reaches broker
    B->>C2: Redeliver E1, tag=2, redelivered=true
    C2->>DB: Check whether E1 completed
    DB-->>C2: E1 already handled, skip duplicate effect
    C2->>B: basic.ack(tag=2)
~~~

If the broker has not received a consumer ACK, it can return unacknowledged deliveries to the queue after channel/connection close and deliver to another consumer. **A DB commit does not automatically inform RabbitMQ the message was processed.**

### Operation Ordering Table

| Pattern | Risk |
| --- | --- |
| **ACK before DB commit** | Consumer crash after ACK can **lose processing** because broker will not redeliver |
| **DB commit then ACK** | Can **process twice** if ACK is lost |
| **Idempotent DB commit then ACK** | Redelivery can still happen, yet same `eventId` creates no duplicate effect within transaction scope |
| **ACK inside `finally` regardless of error** | Swallows business errors and destroys recovery |

**Consumer ACK is a one-way command** with no per-ACK confirmation in AMQP 0-9-1. If the connection drops right after `basicAck`, the client cannot always know whether the broker received the frame. The defense is **idempotency + tolerating redelivery**, not blindly resending ACKs on a new channel.

## 11. Manual Ack, Auto Ack, Nack, and Redelivery

A Java Client consumer can subscribe via:

~~~java
// Manual acknowledgement:
channel.basicConsume(queue, false, deliverCallback, cancelCallback);

// Auto acknowledgement (skips manual consumer ack):
channel.basicConsume(queue, true, deliverCallback, cancelCallback);
~~~

| Mode | Advantage | Disadvantage when app fails |
| --- | --- | --- |
| `autoAck=true` | Less code, lower latency | Message may be considered delivered **before business completes** |
| `autoAck=false` + ACK after commit | Can redeliver unACKed deliveries | Must manage ack/nack, retries, and idempotency |

These actions are **mutually exclusive**, never called back-to-back for the same delivery:

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// On success:
channel.basicAck(tag, false);

// Or transient error: request requeue (risks hot loop).
// channel.basicNack(tag, false, true);

// Or permanent error without requeue: may dead-letter if DLX exists.
// channel.basicNack(tag, false, false);
~~~

### Tags Are Valid Only on the Consuming Channel

`deliveryTag` is not a global ID. `basicAck(tag,false)` must be sent on the **exact channel that received** the delivery. Duplicate ACKs, wrong channels, or uncoordinated `multiple=true` can trigger **`PRECONDITION_FAILED - unknown delivery tag`**, closing the channel and causing other unacked messages to redeliver.

`redelivered=true` only means the broker has evidence the **delivery/message** was dispatched before; it **does not prove** business work committed. Conversely, **two publisher-retry copies** can both arrive for the first time with `redelivered=false`.

## 12. Transactional Outbox Preserves Events Across Publisher Crashes

If an application merely does:

~~~text
COMMIT order to database
basicPublish(order.created)
~~~

crashing between those two lines leaves the order saved with **no event emitted**. A `transactional outbox` writes both the business change and the outbound event **in the same database transaction**:

~~~mermaid
flowchart LR
    API["Order API"] --> DB[("Orders + Outbox<br/>same DB transaction")]
    DB --> R["Outbox Relay"]
    R -->|"Publish + confirm"| E{"RabbitMQ Exchange"}
    E --> Q[("Quorum/Durable Queue")]
    Q --> C["Idempotent Consumer"]
~~~

**PostgreSQL** schema example:

~~~sql
CREATE TABLE outbox_event (
    event_id           VARCHAR(128) PRIMARY KEY,
    event_type         VARCHAR(128) NOT NULL,
    routing_key        VARCHAR(255) NOT NULL,
    payload            JSONB NOT NULL,
    state              VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until        TIMESTAMPTZ,
    last_error         TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_due
    ON outbox_event(state, next_attempt_at);
~~~

An outbox relay must:

1. **Claim** due events using locks/leases when multiple workers run, preventing two relays from actively publishing one row together.
2. Generate a new `publishAttemptId` while keeping `eventId` stable.
3. Send with persistent messages, publisher confirms, and `mandatory`/returns if routing needs verification.
4. **Mark broker-confirmed only** after receiving confirm ACK **and** verifying returns/routing per contract.
5. Record `NACK`, `UNROUTABLE`, or `UNKNOWN` distinctly instead of collapsing into a single `sent` boolean.
6. Retry with backoff, jitter, attempt caps, and outcome auditing; once a lease expires, another relay can resume.

An outbox **does not eliminate duplicates**: a relay can crash **after broker ACK but before updating the outbox table**, causing the next run to republish. Consumer idempotency remains mandatory.

## 13. Consumer Inbox/Idempotency: Blocking Duplicates in the Same Transaction

Both publisher retries and consumer redeliveries can bring the **same `eventId`** to a consumer multiple times. One solution uses a `processed_message` table:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Transaction flow:

~~~text
BEGIN DB TRANSACTION
    INSERT processed_message(consumer_name, event_id)
        ON CONFLICT DO NOTHING
    IF row was just inserted:
        APPLY business mutation in the SAME transaction
    ELSE:
        Skip side effect because eventId already committed earlier
COMMIT

After commit succeeds or duplicate is verified:
    Consumer ACKs delivery on the exact channel
~~~

**Why share the same transaction?** If the "processed" flag is saved in transaction A and the order is updated in transaction B, crashing between them makes the event look like a duplicate **even though business work never finished**.

### Idempotency Key Scoped by Consumer

If an exchange routes one event to both **`billing.q`** and **`analytics.q`**, each consumer must process it once for its **own role**. Never use a global `eventId` alone that would block analytics just because billing already processed it; use `(consumer_name,event_id)` or an equivalent business key.

### Side Effects Outside the DB

HTTP requests, sending emails, or calling payment gateways **do not live inside the consumer's DB transaction**. Use a downstream `idempotencyKey` when supported, an outbox to drive follow-up work, or reconciliation/compensation. "Exactly once in `processed_message`" does not magically make calls to external systems exactly-once.

## 14. Java Client: Publisher Checking Confirm and Routing

Java 11+ example with **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Assume vhost `guarantees-lab` exists, broker runs at `localhost:5672`, permissions are set, and `RABBITMQ_USER`/`RABBITMQ_PASSWORD` environment variables are provided.

In the lab, we use a **durable direct exchange**, a **durable queue**, and **persistent** messages; switch to a quorum queue in a separate lab when testing multi-node failover.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class ConfirmedPublisherLab {
    private static final String EXCHANGE = "guarantees.events";
    private static final String QUEUE = "guarantees.orders.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("guarantees-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            channel.addReturnListener(returned ->
                System.err.printf(
                    "RETURN exchange=%s key=%s messageId=%s%n",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getProperties().getMessageId()
                )
            );
            channel.confirmSelect();

            String eventId = "evt-order-1001";
            String json = "{\"eventId\":\"" + eventId + "\","
                + "\"orderId\":\"ORD-1001\"}";
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .deliveryMode(2)
                    .headers(Map.of("eventId", eventId))
                    .build();

            channel.basicPublish(
                EXCHANGE, "order.created", true, props,
                json.getBytes(StandardCharsets.UTF_8));
            System.out.println("Client publish returned");

            // Broker confirmation known only after this completes cleanly.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish attempt");
        }
    }
}
~~~

**Scope of example:** publisher confirm proves RabbitMQ confirmed the attempt per queue/topology semantics; it **does not prove the consumer updated its DB**. The return listener only logs for the lab; production must persist `UNROUTABLE` state on returns. Never treat returning from `waitForConfirmsOrDie` as proof of **routing to the right queue**, because publisher confirm ACKs can still occur for unroutable messages.

If a timeout or connection close hits during publish, **never delete the outbox record or create a new `eventId`**. Create a new attempt with the same `eventId`, knowing the previous message may already have entered the queue.

## 15. Java Client: Manual ACK Consumer After Successful Processing

The lab sample below reads from the publisher's queue using `autoAck=false`, `basicQos(5)`, and per-delivery ACK. `processBusiness` is illustrative only, not a real idempotent transaction:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public final class SafeConsumerLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("guarantees-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(5);

            DeliverCallback handler = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                String messageId = delivery.getProperties().getMessageId();

                System.out.printf(
                    "tag=%d redelivered=%s messageId=%s%n",
                    tag,
                    delivery.getEnvelope().isRedeliver(),
                    messageId);

                try {
                    processBusiness(body); // Replace with idempotent DB tx.
                } catch (IllegalArgumentException invalidEvent) {
                    // Use only when permanent errors are classified.
                    // Without DLX, message may be dropped.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // ACK single delivery after business conditions succeed.
                channel.basicAck(tag, false);
            };

            channel.basicConsume(
                "guarantees.orders.q", false, handler, tag -> { });

            System.out.println("Consumer running; press Enter to stop...");
            System.in.read();
        }
    }

    private static void processBusiness(String jsonText) {
        if (jsonText.isBlank()) {
            throw new IllegalArgumentException("Empty body");
        }
        System.out.println("Lab handled: " + jsonText);
    }
}
~~~

To make this production-ready:

- Parse and validate JSON/schema; never treat `body.isBlank()` as sufficient business validation.
- Run **`eventId` + idempotent DB transaction** before ACKing, instead of merely logging.
- Implement transient-error policies with backoff retry / DLX / DLQ; **never `nack(requeue=true)` infinitely**.
- If `basicAck` throws a transport error after commit, treat ACK state as uncertain; the broker may redeliver and the consumer relies on idempotency.
- Never share a `Channel` concurrently across workers for uncoordinated ACK/NACK calls.
- If the queue does not exist yet, the consumer fails; run topology setup or the publisher lab first.

## 16. Spring AMQP: Confirm, Routing, and Post-Commit ACK

In Spring Boot, you can enable publisher confirms and returns while running listener containers in **`AUTO`** mode so the framework ACKs once the listener finishes normally per configuration.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: guarantees-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

Credentials come only from environment variables/secrets. `publisher-confirm-type: correlated` binds confirms to `CorrelationData`, while `publisher-returns: true` and `mandatory: true` surface cases where the broker fails to route to a destination queue.

### Spring Publisher: Inspecting ACK/NACK and Returns Separately

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendOnce(String eventId, String json) throws Exception {
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            "guarantees.events", "order.created", json,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(eventId);
                p.setContentType("application/json");
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setHeader("eventId", eventId);
                return message;
            },
            attempt
        );

        var confirm = attempt.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: " +
                attempt.getReturned().getReplyText());
        }
        System.out.println("Broker confirmed publish attempt");
    }
}
~~~

This code **demonstrates the signals**, without a real outbox or retry loop. If `Future.get` times out or loses connection, record the attempt as **UNKNOWN** rather than assuming "broker definitely didn't receive it"; do not lump permission/topology exceptions together with transient network failures.

### Spring Consumer: Idempotent Business Service, Listener ACKs After Commit

Example using **Spring JDBC + PostgreSQL**. For clarity, transaction handling and listener live in separate classes.

~~~sql
CREATE TABLE IF NOT EXISTS processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(consumer_name, event_id)
);
CREATE TABLE IF NOT EXISTS order_projection (
    order_id VARCHAR(128) PRIMARY KEY,
    state VARCHAR(32) NOT NULL
);
~~~

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_message(consumer_name,event_id) "
            + "VALUES(?,?) ON CONFLICT DO NOTHING",
            "order-projection", eventId);
        if (inserted == 0) {
            return; // Same event committed previously.
        }
        jdbc.update(
            "INSERT INTO order_projection(order_id,state) "
            + "VALUES(?, 'CREATED') "
            + "ON CONFLICT(order_id) DO UPDATE "
            + "SET state=EXCLUDED.state",
            orderId);
    }
}
~~~

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class IdempotentOrderListener {
    private final OrderProjectionService service;
    private final ObjectMapper json = new ObjectMapper();

    public IdempotentOrderListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "guarantees.orders.q")
    public void receive(Message message) {
        var body = new String(
            message.getBody(), StandardCharsets.UTF_8);
        try {
            JsonNode event = json.readTree(body);
            if (event == null || !event.isObject()
                || !event.path("eventId").isTextual()
                || !event.path("orderId").isTextual()
                || event.path("eventId").asText().isBlank()
                || event.path("orderId").asText().isBlank()) {
                throw new AmqpRejectAndDontRequeueException(
                    "Invalid event schema");
            }
            service.processOnce(
                event.path("eventId").asText(),
                event.path("orderId").asText());
            // Spring AUTO ACKs after method completes normally.
            // @Transactional service already committed on return.
        } catch (JsonProcessingException badJson) {
            throw new AmqpRejectAndDontRequeueException(
                "Malformed event JSON", badJson);
        }
    }
}
~~~

**Never confuse Spring `AUTO` with AMQP `autoAck=true`**. Spring listener `AUTO` normally lets the container send ACK after the listener finishes per policy; Java Client `autoAck` means the broker never waits for a consumer ACK. With Spring `MANUAL`, explicitly ACK the right delivery tag on the consuming channel **after DB commit**.

The Spring sample also needs topology declaration, JDBC/Jackson dependencies, data source config, retry error classification, DLX/DLQ, and real-system monitoring. `AmqpRejectAndDontRequeueException` for bad payloads does not auto-create a DLQ: you must declare a DLX and binding if failures must be retained.

## 17. Retries and Dead-Lettering: Recovering Errors Without Infinite Loops

When a publisher hits **UNKNOWN**, retries must start from the **outbox**, not wait for a DLQ. DLX/DLQ handles messages **already inside a queue** that encounter dead-letter triggers during storage or consumption.

| Issue | Mechanism to consider |
| --- | --- |
| Publisher unsure whether broker received | Outbox retry + confirms + stable `eventId` |
| Message has no target queue | `mandatory`/returns; alternate exchange with fallback queue |
| Consumer hits transient error | Backoff retry, bounded attempts, optionally via delay/DLX queue |
| Consumer hits permanent error | Reject/nack without requeue + DLX/DLQ/quarantine |
| Quorum queue sees poison message | Version/policy delivery limit, valid DLX |
| Consumer crashes between processing and ACK | Broker redelivery + idempotency |

~~~mermaid
flowchart TD
    Q[("orders.q")] --> C{"Consumer processing"}
    C -->|"Success"| ACK["ACK after commit"]
    C -->|"Transient error"| RET["Bounded retry / backoff"]
    C -->|"Permanent error"| DLX{"DLX"}
    RET -->|"Due"| Q
    RET -->|"Budget exhausted"| DLX
    DLX --> DLQ[("orders.failed.q")]
~~~

**Warning:** `basicNack(tag,false,true)` can redeliver immediately, causing a **hot requeue loop**. Retries with delay/backoff require suitable topology/workflow design; never assume the broker automatically waits longer on each requeue.

### When Dead-Lettering Also Needs Durability

Do not assume every DLX transfer is confirmed durably at the destination the same way as a publisher confirm. Dead-letter reliability depends on configuration, queue type, and strategy (such as **at-least-once dead-lettering** supported by RabbitMQ on certain quorum queue setups). Test DLX paths, verify target bindings/queues, and alert if failure forwarding breaks.

## 18. Backpressure and Load Limits When the Broker Suffers an Outage

If a cluster temporarily lacks quorum or the consumer DB slows down, both ends must **shed load instead of retrying aggressively**:

- **Publisher:** cap outstanding confirms; prevent outbox relays from opening unbounded connections/attempts; use exponential backoff + jitter.
- **Consumer:** set appropriate `prefetch`; avoid holding excessive unACKed deliveries; cap concurrency to match DB/CPU capacity.
- **Queue:** monitor `messages_ready`, `messages_unacknowledged`, message age, and backlog growth rate.
- **Storage:** monitor memory/disk alarms, flow control, free disk, and TTL/max-length/overflow policies.
- **DLQ/fallback:** isolate failure traffic and avoid turning DLQs into unbounded, unmonitored dumps.

### Bounded Retry Schedule Example

\[
\text{delay}_n=\min(D_{\max},\,D_0 \times 2^{n-1})
\]

With `D0=1s`, `Dmax=30s`:

| Retry attempt | Base delay | Continuation condition |
| --- | --- | --- |
| 1 | 1 second | Recoverable error |
| 2 | 2 seconds | Under `maxAttempts` |
| 3 | 4 seconds | Outbox source still exists |
| 4 | 8 seconds | Broker/DB still recovering |
| 5 | 16 seconds | Consider alerting |
| 6 onward | Max 30 seconds | Must have deadline/budget, never retry forever |

**Jitter** prevents publishers from slamming the broker simultaneously the instant a node recovers. Once the retry budget is exhausted, retain an `EXHAUSTED` record for operators; never silently discard events.

## 19. Lab A: Durable Queue on Broker Restart and Limits of the Test

**Run only in an isolated RabbitMQ lab environment**, never stop production. Requires a broker with a persistent volume and vhost `guarantees-lab`.

1. Run `ConfirmedPublisherLab` to create the durable exchange/queue and publish a persistent message.
2. Verify the publisher received confirm ACK. Keep consumers stopped so the message stays `Ready`.
3. Inspect the message via Management UI or `rabbitmqctl`.
4. **Perform a controlled restart of the lab RabbitMQ app/node**, keeping the storage volume intact.
5. Wait for the broker to recover; reconnect and inspect the queue/message.

~~~bash
rabbitmqctl list_queues -p guarantees-lab name durable messages_ready messages_unacknowledged consumers
~~~

**Expected:** with persistent messages, durable queues, intact storage, and confirmed publish, messages can recover across restarts per RabbitMQ semantics. This **is not a test of total volume loss** and **does not prove a single-node queue survives permanent node loss**.

Never delete queues/volumes to test durability where real data lives. If a consumer is running on the queue, `messages_ready` may be 0 because it already delivered or ACKed; always correlate logs and metrics.

## 20. Lab B: Three-Member Quorum Queue Failover

**Prerequisite:** a three-node lab RabbitMQ cluster with independent storage and a quorum queue configured for proper replication. Never test on a production cluster. Administrators should verify version, quorum queue placement, leader, and members beforehand.

### Step 1 — Create Test Queue

On a lab channel, declare a **quorum queue** using `x-queue-type`:

~~~java
channel.queueDeclare(
    "lab.guarantees.quorum.q",
    true, false, false,
    java.util.Map.of("x-queue-type", "quorum")
);
~~~

To test **single-node** fault tolerance, confirm the queue genuinely has **three members across three nodes** per cluster/policy settings. Setting `x-queue-type=quorum` alone does not verify replica placement.

### Step 2 — Publish and Observe

1. Publish several persistent messages to the queue via the default exchange with confirms enabled, recording each `eventId`.
2. Record ACK counts and queue state before the fault.
3. Stop **one lab node** per authorized procedure while keeping the other two nodes alive and connected.
4. Observe quorum status / leader election, brief client pauses or timeouts, and service resumption after failover.
5. Reconnect; check all previously confirmed `eventId`s and queue state.
6. Run an idempotent consumer; verify no events were lost within test scope and no duplicate side effects occurred.

### Step 3 — Testing Loss of Majority (Lab Only)

In a recoverable isolated lab, simulate **only one of three members remaining online**. Expect the queue to stop accepting new majority commits. Never try to "force a minority to keep accepting publishes"; the goal is to **observe reduced availability, timeouts, and application backoff**.

### Step 4 — Recovery

Restore nodes, wait for cluster/queue health to return, and reconcile backlogs, `UNKNOWN` publisher attempts, and consumer duplicates. Record actual recovery time; never claim zero downtime if the lab experienced pauses.

**Do not create or alter clusters outside authorized worker scope; this is a lesson guide, not an executed command.**

## 21. Lab C: Publisher Network Cut While Waiting for Confirm

Goal: prove **unknown outcome** differs from **broker did not receive**.

1. Publisher stores `eventId=E-2` in the lab outbox and prepares `publishAttemptId=A`.
2. Send attempt A with publisher confirms; simulate disconnect / kill client before observing the ACK.
3. Mark A as **UNKNOWN** since no confirm evidence arrived.
4. Open a new connection/channel and publish attempt B with the **same `eventId`** and a different `publishAttemptId`.
5. Inspect queue: **one or two copies** may exist because attempt A's fate was unknown.
6. Run an idempotent consumer; delivery count can differ from business side-effect count.

~~~text
Attempt A:  eventId=E-2, confirm=UNKNOWN
Attempt B:  eventId=E-2, confirm=ACK

Possibility 1: broker never got A -> queue holds B.
Possibility 2: broker got A -> queue holds A and B.
~~~

**Never hardcode an assertion that cutting the network always produces two copies.** The defining property of this failure is lacking enough information to know what occurred before the disconnect.

## 22. Lab D: Consumer Crashes After Commit, Before ACK

This lab requires a **lab DB** to observe idempotency, not just stdout logs.

1. Use `processed_message` keyed by `(consumer_name,event_id)` and the business table from Sections 13/16.
2. Publish event `E-3`; manual-ack consumer receives it and commits the DB.
3. **In an isolated lab run**, stop the consumer after commit but before `basicAck` (or simulate a lost ACK).
4. Let the broker detect the closed channel/connection and redeliver to a new consumer.
5. The new consumer attempts to insert the same `eventId`; the unique constraint signals it was already handled, skipping the side effect.
6. ACK the new delivery after verifying the duplicate.

| Observation | Expectation |
| --- | --- |
| Message may redeliver | Yes, because the prior attempt was never broker-ACKed |
| New delivery tag | Belongs to new channel, may differ |
| `redelivered` | Usually `true` on broker redelivery |
| Consumer callback invocations | Can be greater than 1 |
| DB side effects for same `eventId` | **1** when transactional idempotency is right |

Switching to AMQP `autoAck=true` or ACKing before commit risks the broker finalizing delivery before business work completes. Run that comparison **only on lab data**, never on real payments or emails.

## 23. Lab E: Misrouting and Messages Entering the DLQ

These two failures are completely distinct:

| Scenario | Test objective | Observation mechanism |
| --- | --- | --- |
| Publish to valid exchange with no matching binding | Message is **unroutable** | `mandatory=true` + publisher return; or alternate exchange |
| Message entered queue, consumer rejects without requeue | Message is **dead-lettered** | DLX/DLQ when configured properly |
| Broker confirms ACK yet business queue does not grow | May have routed to fallback or already ACKed by consumer | Inspect topology, fallback queues, logs, and metrics |
| Consumer calls `basicNack(tag,false,true)` repeatedly | Requeue loop | Redelivery rate, CPU, backlog, prefetch |

In the lab topology, trigger a bad binding to observe publisher returns, then configure a DLX and failure queue and feed a poison message to the consumer. Log **publish failures** and **processing failures** separately; never merge both into a generic `FAILED` status.

## 24. End-to-End Monitoring and Operational Diagnostics

A dashboard tracking only **queue length** is inadequate. Combine publisher, broker, and consumer signals:

| Metric / event | Question answered |
| --- | --- |
| Publish attempts, confirm ACK/NACK, confirm latency | At what rate is the broker confirming publishes? |
| Confirm timeouts and `UNKNOWN` outbox states | How many events need reconciliation/retry? |
| Publisher returns and fallback-queue ingress | Are routing keys/bindings wrong or unexpectedly hitting fallbacks? |
| Outbox pending, overdue leased/in-flight, `EXHAUSTED` | Are events at risk of stalling? |
| `messages_ready`, `messages_unacknowledged` | Is backlog sitting in the queue or held by consumers? |
| Consumer redelivery rate, processing latency, DB error rate | Are consumers crashing, retry-looping, or facing slow downstreams? |
| Blocked duplicate `eventId` count | How often do publisher/consumer retries occur? |
| DLQ ingress/age, poison-message count | Are failing messages accumulating for investigation? |
| Quorum member/leader health and network partitions | Are majority and healthy replicas intact? |
| Memory/disk alarms, flow control, free storage | Is the broker under resource pressure? |

### Structured Log Per Event and Attempt

~~~json
{
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-B",
  "exchange": "orders.events",
  "routingKey": "order.created",
  "publishConfirm": "ACK",
  "publisherReturn": "NOT_OBSERVED",
  "consumerQueue": "orders.created.q",
  "consumerResult": "DUPLICATE_SKIPPED",
  "consumerAck": "ACK_REQUESTED",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

This is an **illustrative application log**, not JSON emitted by RabbitMQ itself. `ACK_REQUESTED` does not prove the broker received the consumer ACK during network faults; `NOT_OBSERVED` does not guarantee every target queue received the message.

**Never use `eventId`, `messageId`, or `deliveryTag` as per-message Prometheus labels** due to extreme cardinality growth. Keep IDs in logs/traces and aggregate metrics by service, queue, error type, and environment.

## 25. Security, Configuration, and Recovery Procedures

A system with strong retries yet weak security still carries risk:

- **Vhosts and least-privilege ACLs:** publishers need `write` on exchanges, consumers need `read` on queues; separate deploy accounts holding `configure` where operations allow.
- **TLS and secret managers:** protect client–broker links; never hardcode credentials in code or deployment Markdown.
- **Replay/DLQ permissions:** only approved operators/workflows may republish critical events, maintaining an audit trail of who replayed, when, and why.
- **Malicious-payload guards:** validate schema, size, content type, and origin; never log full payloads containing PII/tokens/financial data.
- **Retention and backups:** understand TTL, max-length/overflow, queue lifecycles, storage volumes, replication, and RPO/RTO.
- **Recovery runbook:** sequence for restoring nodes, checking quorum, waiting for leader stability, reconciling outstanding `UNKNOWN`s, resuming relays with rate limits, and watching consumer duplicates and backlogs.
- **Pre-production drills:** rehearse restarts, node failures, controlled network partitions, consumer crashes, and DB outages in lab/staging.

**Never casually raise replica counts, change queue types, or delete volumes holding production data as a "fix."** Topology and quorum-membership edits require migration procedures, fault-tolerance checks, and proper backups.

## 26. Common Misconceptions

| False claim | Why it is wrong | Right mental model |
| --- | --- | --- |
| "Durable queue means multiple replicas." | Durable means surviving restarts; replication depends on queue type | Inspect queue config and placement |
| "A RabbitMQ cluster keeps every queue alive if any node dies." | A queue may reside on one node or lose quorum | Design queue replication / failure domains |
| "Quorum queues cannot produce duplicates." | Lost confirms + retries can still republish | Quorum + `eventId` + idempotency |
| "Publisher confirm ACK = consumer finished." | Confirms only mean broker handled publish | Track consumers and business state |
| "Timeout = broker definitely didn't receive it." | ACK may have been lost | `UNKNOWN` + safe retry |
| "Auto connection recovery resends all unconfirmed publishes." | Auto-recovery is not an outbox | Relay from durable event source |
| "Consumer ACK means the database committed." | Broker does not inspect the DB | ACK after transaction / idempotency |
| "`redelivered=false` means not a duplicate." | Two publisher attempts can both arrive as first deliveries | Dedupe by `eventId` |
| "Having a DLQ preserves all failing messages forever." | DLX/routing/queue policies can fail | Test dead-letter flows and monitor |
| "`requeue=true` adds automatic delay." | Requeue can redeliver immediately | Backoff/budgeted retries |
| "Maxing out prefetch eliminates backlogs." | Can trap too many messages in unacked | Benchmark and observe |
| "Enabling TLS is enough security." | Still need ACLs, secrets, payload checks, replay authz | Defense in depth |

## 27. Pre-Production Design Checklist

- [ ] Defined target guarantee per flow: at-most-once / at-least-once / effectively-once.
- [ ] Publisher enables **confirm mode** and tracks ACK/NACK/UNKNOWN outcomes instead of just logging `basicPublish`.
- [ ] `mandatory`/returns or AE match the routing contract; never treat confirm ACK as proof of destination queues.
- [ ] Stable **`eventId`**, outbox, or durable event source exists to retry across crashes.
- [ ] Retries use **backoff, jitter, `maxAttempts`**, separating terminal errors from transient ones.
- [ ] `UNKNOWN` states are retained for retry/reconciliation without generating a new `eventId`.
- [ ] Durable exchanges/queues, persistent messages, and queue type fit requirements.
- [ ] If node-fault tolerance is required, quorum queues/replication distribute members across failure domains.
- [ ] Tested **leader loss** and **majority loss** behavior in lab/staging.
- [ ] Consumers never ACK early and use transactional idempotency keyed by business identity.
- [ ] Channel scope of `deliveryTag` is respected; no double-acks or unsafe multi-acks.
- [ ] Consumers separate transient vs permanent errors with bounded retries and tested DLX/DLQ.
- [ ] Backpressure caps publisher outstanding confirms and consumer prefetch/concurrency.
- [ ] Dashboards cover publisher confirms, outbox, broker quorum health, ready/unacked, redeliveries, DLQ, and DB side effects.
- [ ] Runbooks exist for RPO/RTO, cluster recovery, backup/storage, `UNKNOWN` handling, and safe replay.
- [ ] ACLs/vhosts, TLS, credential protection, replay authorization, and payload validation are enforced.

## 28. Self-Assessment Questions

1. Why can a durable classic queue on one node still lose data if that node's volume is permanently destroyed?
2. With a three-member quorum queue, if only one node stays up, what happens to new commits?
3. A quorum queue leader dies after the broker committed E1 but before the publisher received its confirm. What can retrying cause?
4. When a publisher times out, why must `UNKNOWN` not be treated identically to `NACK`?
5. Distinguish **publisher–broker** network loss from **node–node** cluster partitions.
6. Once automatic connection recovery completes, should the publisher assume all pending publishes were resent?
7. Why can a consumer crash after DB commit but before ACK trigger redelivery?
8. Should a consumer ACK before or after DB commit? What risk remains even after commit?
9. Does `redelivered=false` guarantee `eventId` was never handled by another consumer?
10. In a system with independent billing and analytics queues, why does the idempotency key usually require the consumer name?
11. Which failure window does a transactional outbox solve? Does it eliminate publisher duplicates automatically?
12. If a consumer calls an external HTTP payment API outside its DB transaction, what extra safeguards prevent duplicate side effects?
13. When a publisher receives `basic.return`, why is immediately retrying with the same routing key usually futile?
14. Why does repeated `basicNack(tag,false,true)` cause a hot loop?
15. Design four lab cases: broker restart, quorum leader failover, lost publisher confirm, and consumer crash after DB commit. Which metrics must each case observe?

## 29. References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): node failures, disconnects, recovery, and limitations.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): two confirmation layers and uncertain outcomes.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum, leaders, replication, and availability.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): cluster model, queue placement, and node behavior.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): network partitions and cluster handling choices.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, returns, and publish reliability.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting unacked deliveries.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter flows and configuration.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel`, confirms, consume, acknowledgements.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData`, `@RabbitListener`, acknowledgement modes.

### Key Takeaway

**Delivery guarantees when nodes, networks, or applications fail are an end-to-end property, not a single RabbitMQ setting.** On the broker, use **durable/persistent + publisher confirms** and **quorum replication** when node-fault tolerance is required, knowing that losing majority degrades availability. On the publisher, lost confirms produce **UNKNOWN**, requiring **outbox + bounded retries** and accepting potential duplicates. On the consumer, lost ACKs after DB commit cause **redeliveries**, handled via **idempotent transactions + ACK after commit**. For processing failures, pair **backoff retries, DLX/DLQ**, monitoring, and recovery runbooks. Good design never promises to prevent all failures: it defines guarantee boundaries clearly, detects uncertain states, and recovers **without corrupting business outcomes**.
