# Connection Loss, Timeouts, and Indeterminate Publish Outcomes

> **Chapter:** Publisher Confirms  
> **Lesson:** Connection Loss, Timeouts, and Indeterminate Publish Outcomes  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, and routing; practicing Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Lesson Objectives

After this lesson, you can:

1. Explain why `basicPublish` succeeding on the client side **does not** mean RabbitMQ confirmed the message.
2. Distinguish **publisher confirm ACK**, **confirm NACK**, **`basic.return`** (unroutable message), channel-level protocol errors, and the **UNKNOWN** state on disconnect/timeout.
3. Analyze the gap between **broker accepting the message** and **producer receiving the confirm**, including cases where the confirm is lost after the broker already persisted the message.
4. Understand the per-channel scope of **publish sequence numbers**, `multiple` in confirms, asynchronous confirmations, and unsettled outstanding publishes.
5. Design a retry policy that never loses messages, preserves a **stable event ID**, tolerates at-least-once delivery, and ensures idempotent consumers.
6. Use a **transactional outbox** (or equivalent durable persistence) rather than relying on RAM across publisher crashes.
7. Practice with the Java Client and Spring AMQP, explaining limits of automatic connection recovery, mandatory returns, confirm timeouts, and correlation IDs.
8. Design metrics and alerts for `CONFIRMED`, `RETURNED`, `NACKED`, `UNKNOWN`, outbox pending, connection resets, queue depth, and redeliveries.

**Acceptance criteria:** publish a message with a normal confirm; deliberately send an unroutable message to observe that confirm ACK **can still accompany** `basic.return`; finally close the connection right after publishing without awaiting confirm and prove that **from the publisher's side, you cannot conclude whether the message was lost or saved**. When retrying with the same `eventId`, the consumer must safely handle the message appearing twice.

> **Scope note:** this lab uses only resources prefixed with `lab.confirm.009`. Never intentionally sever connections, restart brokers, purge queues, or inject fault traffic in production environments.

## 2. When a Publisher Calls `basic.publish`, What Is Guaranteed?

A producer sends a message to a RabbitMQ exchange:

```java
channel.basicPublish(
        "lab.confirm.009.events",
        "order.created",
        properties,
        body
);
```

The Java method emits AMQP 0-9-1 frames over a **channel**. Under normal conditions, the call may return once the client has written/pipelined the data for transmission, **without waiting for a broker response per publish**.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant N as TCP / network
    participant B as RabbitMQ
    participant Q as Queue
    P->>N: basic.publish + properties + body
    Note over P: basicPublish may return
    N->>B: Frames arrive at broker
    B->>Q: Route / process message
    B-->>N: publisher confirm ACK or NACK
    N-->>P: callback / waitForConfirms...
```

Separate three layers:

| Layer | Signal | What You Know | What Cannot Be Inferred |
|---|---|---|---|
| **Client API** | `basicPublish` throws no exception | Client executed the publish call at the API level. | Broker saved the message or routed it successfully. |
| **Broker publish** | Publisher confirm ACK or NACK | Broker reports publish processing outcome per confirmation semantics. | Consumer processed business logic or ACKed delivery. |
| **Consumer processing** | Consumer `basic.ack` | Consumer reports queue delivery processed. | Publisher received confirm, or consumers on other queues finished. |

**Publisher confirm** is not **consumer ACK**. A message can be broker-confirmed yet remain Ready in a queue waiting for consumers, or be picked up by a consumer and stay Unacked for minutes.

### 2.1 Enabling Publisher Confirms Per Channel

In RabbitMQ Java Client:

```java
channel.confirmSelect();
channel.basicPublish(exchange, routingKey, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

- `confirmSelect()` activates publisher confirm mode **for this channel**; normally called **before the first publish** on the channel.
- `waitForConfirmsOrDie(timeout)` waits for outstanding confirms per the API; on NACK or timeout/channel close, the application must handle it via an appropriate policy.
- Timeout `5_000` is solely a **client-side wait threshold**, not a message TTL and not a broker-side "cancel publish" command.
- Clean completion means the broker confirmed the publish within the call scope; it does **not** prove the consumer processed the message or that mandatory routing avoided a return.

### 2.2 What Exactly Does an `ACK` Confirmation Say?

When RabbitMQ sends a publisher confirm **`basic.ack`** for a publish, the broker processed the publish under the guarantees of the target exchange/queues and queue type. Confirm ACK does not necessarily mean "the message was written to the expected queue" if the message was **unroutable** with no alternate path.

For example, the exchange exists yet the routing key matches no binding. With `mandatory=true`, the broker can send:

```text
basic.return(replyCode=312, replyText=NO_ROUTE)
basic.ack(deliveryTag=sequenceNo, multiple=false)
```

Therefore, in systems where "received by at least one queue" defines success, the required condition is **confirm ACK with no related return for that publish**, alongside contract-compliant routing/alternate exchange configuration.

### 2.3 What Does a `NACK` Confirmation Say?

Publisher confirm **`basic.nack`** indicates the broker **could not take responsibility for the publish under confirm mechanics** in that situation. This is not a consumer NACKing a delivery. Upon receiving a NACK, the producer should log a trace and may retry with backoff/idempotency rather than deleting the event from durable storage immediately.

While NACK/ACK are explicit outcomes once received, **disconnecting before receiving a confirm** leaves an UNKNOWN state. Never write logic like "no ACK seen → definitely NACKed," as they are distinct states.

## 3. Publish States: `ACK`, `NACK`, `RETURN`, and `UNKNOWN`

A pragmatic operational model:

```mermaid
flowchart TD
    A["Outbox PENDING\nready to publish"] --> B["SENT / IN_FLIGHT\nbasic.publish called"]
    B -->|"Confirm ACK + routing criteria met"| C["CONFIRMED\ncan mark publish complete"]
    B -->|"basic.return (mandatory)"| R["UNROUTABLE\nfix exchange/key/binding"]
    B -->|"Publisher confirm NACK"| N["NACKED\ncontrolled retry"]
    B -->|"Timeout / connection lost\nno final confirm"| U["UNKNOWN\ndo not conclude lost"]
    U -->|"Retry with same eventId"| B
    N -->|"Retry with same eventId"| B
    R -->|"Fix topology then retry"| B
```

| Application State | Observable Basis | Appropriate Action |
|---|---|---|
| **PENDING** | Event durably saved, no publish attempt dispatched yet. | Queue for publishing, manage attempt counts. |
| **IN_FLIGHT** | Publish call sent, awaiting confirm/return. | Track channel, sequence, and deadline. |
| **CONFIRMED** | Proper confirm ACK received, required routing criteria satisfied. | Mark publish complete in outbox. |
| **NACKED** | Broker emitted confirm NACK. | Record error, retry/backoff per policy. |
| **UNROUTABLE** | Received `basic.return` for a mandatory-routed publish. | Check exchange/binding/key/vhost; avoid hot-retrying config bugs. |
| **UNKNOWN** | Indeterminate due to connection loss, channel close, timeout, or process death. | **Never** assert lost; keep event/outbox and retry idempotently. |
| **NEEDS_REVIEW** | Retry budget exhausted, contract/permission error, or data inconsistency. | Alert, reconcile/replay safely under operator control. |

These states are an **application model**, not built-in RabbitMQ enums.

### 3.1 Timeout Does Not Negate a Sent Publish

```text
waitForConfirmsOrDie(5000) → timeout
```

You can only conclude: **within the wait threshold, the client did not receive the expected responses**. Remaining possibilities:

- The message never left the process or never reached the broker.
- The message reached the broker, yet processing/confirmation stalled due to load/disk/replication/flow control.
- The broker processed it and **already sent ACK**, but ACK was delayed or lost over a broken connection.
- The client received the response frame right at timeout; the waiting thread had not processed the callback yet.
- The channel/connection closed and confirms for some outstanding publishes were never observed.

You cannot distinguish these possibilities from a timeout exception alone.

### 3.2 The Message May Already Be in the Queue Before the Publisher Knows

An important timeline:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Quorum/Classic Queue
    P->>B: Publish M(eventId=evt-01)
    B->>Q: Accept/enqueue per semantics
    Q-->>B: Confirmation conditions satisfied
    B-->>P: publisher ACK
    Note over B,P: Network drops, ACK never reaches client
    Note over P: Client gets timeout/disconnect → UNKNOWN
    P->>B: Retry M(eventId=evt-01)
    B->>Q: May accept second publish copy
    Note over Q: Consumer must be idempotent by eventId
```

If the producer retries `M` with a **new event ID**, the consumer usually cannot tell the two publishes represent the same business action. Even when retrying with the old event ID, RabbitMQ **does not automatically deduplicate publishes by `messageId`**; idempotency must be built into the consumer or a dedicated layer.

### 3.3 Which States Can Be Considered "Definitively Failed"?

Certain errors are clearly classified, e.g.:

- Non-existent exchange: the broker can close the channel with `404 NOT_FOUND`; publishing to that exchange **was not routed through the missing exchange**.
- `basic.return` with `NO_ROUTE` for a specific `mandatory=true` publish: the broker could not route the message under the active topology; the channel usually stays open.
- Publisher confirm NACK: the broker signaled it could not take confirmation responsibility for the publish.

However, if a connection breaks while many publishes are **outstanding**, never deduce from a generic error that **none of the recently sent messages were processed by the broker**. Each message's outcome can differ; preserve known outcomes and mark the rest `UNKNOWN`.

## 4. Failure Windows on Connection or Channel Loss

### 4.1 Before Publish

If the application crashes before sending AMQP frames, the only source of truth is the **DB outbox or event store**. Without an outbox, an event produced by a business transaction can be lost right before calling RabbitMQ.

```text
DB order COMMIT → process crash → basic.publish never called
```

Use a transactional outbox to persist **order + outbound event** in the same transaction, then have a worker send it.

### 4.2 Publish Called, Confirm Not Yet Received

```text
basic.publish → TCP send → broker processed? → confirm not yet arrived
               ↑
          network reset / client crash
```

**UNKNOWN.** There is no standard AMQP command to query "did publish sequence number 42 on a lost channel definitely enter the queue?" Sequence numbers belong to the prior channel, not a durable global ID.

### 4.3 Broker Sent Confirm, Client Never Received It

The broker may have confirmed cleanly while the TCP connection died with the frame in flight. Seeing no ACK, the producer retries, potentially placing two copies of `M` into the queue. This is a **different** source of duplicates from consumer redelivery caused by missing consumer ACKs.

### 4.4 Client Received Confirm, Crashed Before Updating Outbox

```text
Broker confirm ACK → client callback sees ACK → process crash
                         ↓
                  outbox not yet UPDATED to DONE
```

The outbox remains `PENDING`. After restart, a worker may resend the message. **Publisher code alone cannot eliminate this window**, because the broker and DB manage independent transactions. Rely on stable event IDs and consumer idempotency.

### 4.5 Channel Errors Are Independent of the Connection

Channel-level errors (`404 NOT_FOUND` when publishing to a missing exchange, `406 PRECONDITION_FAILED` on incompatible declare, invalid consumer ACK tag...) can close **a channel** while the connection remains open. In that case:

- Never continue reusing the closed channel.
- Outstanding publisher confirms on the failed channel must be classified into known outcomes and `UNKNOWN`.
- Open a **new channel** after fixing the root cause; the new channel's sequence numbers are not a global continuation usable for matching old confirms.
- Never treat automatic connection recovery as a way to "self-heal" missing exchanges or permission errors.

### 4.6 Connection-Level Faults

TCP drops, heartbeat timeouts, broker restarts, network partitions, or client crashes affect **every channel on the connection**. On a shared connection, publishers across multiple channels can lose outstanding confirms simultaneously. UnACKed consumer deliveries on that connection can also redeliver—a **second source of duplicates** that must work smoothly alongside publisher retries.

### 4.7 Failure Matrix Summary

| Failure Point | Could Broker Hold Message? | Does Producer Know Success? | Handling Direction |
|---|---|---|---|
| Before writing event to outbox DB | No durable event to retry. | No. | Transactional outbox at business source. |
| Event committed to outbox, publish not called | No publish from this worker yet. | No yet. | Send from outbox. |
| After `basicPublish`, before confirm | **Possibly yes or no**. | **No — UNKNOWN.** | Retry same event ID + dedupe. |
| Broker confirm ACK reaches client | Broker confirmed publish. | Yes, if routing and confirm semantics met. | Mark outbox CONFIRMED. |
| Client receives ACK yet outbox DB update fails | Broker likely received and confirmed. | Client saw ACK, DB still PENDING. | Idempotent replay; never auto-delete outbox. |
| `basic.return(NO_ROUTE)` | Publish reached no queue per mandatory rules. | Unroutable signal present. | Fix topology, alert, resend after fixing. |
| Channel closes due to non-existent exchange | Not routed through missing exchange. | Protocol error on channel known. | Fix exchange/vhost, open new channel. |
| Consumer crashes before consumer ACK | Publish may already be confirmed. | Consumption-layer fault. | Broker redelivery, consumer dedupe. |

## 5. Sequence Numbers and Outstanding Confirms on a Channel

With confirm mode enabled, a publisher can read the **next publish sequence number**:

```java
channel.confirmSelect();
long seqNo = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, properties, body);
```

The sequence number:

- Increments per publish on that **channel** in confirm mode.
- Correlates broker ACK/NACK callbacks back to which publish is outstanding.
- Is **not** an event ID, message ID, consumer delivery tag, or DB sequence.
- Cannot serve as an idempotency key across channels, connections, or restarts because new channels start their own sequences.
- With multiple concurrent publishers, never use an unsynchronized `Channel` without coordination: reading `seqNo` and calling publish must belong to the same controlled operation.

### 5.1 Confirm Callbacks and `multiple`

Example:

```java
channel.addConfirmListener(
    (deliveryTag, multiple) -> {
        // ACK publish sequence #deliveryTag.
    },
    (deliveryTag, multiple) -> {
        // NACK publish sequence #deliveryTag.
    }
);
```

If `multiple=false`, the callback applies to one sequence. If `multiple=true`, it applies to **all unconfirmed publishes with sequence <= deliveryTag** on that channel.

A high-throughput publisher can maintain `NavigableMap<Long, PendingPublish>`:

```java
ConcurrentNavigableMap<Long, PendingPublish> outstanding =
        new ConcurrentSkipListMap<>();

channel.addConfirmListener(
    (seqNo, multiple) -> {
        if (multiple) {
            var confirmed =
                    outstanding.headMap(seqNo, true);
            // Process all entries in range, then remove.
        } else {
            // Process outstanding.get(seqNo).
        }
    },
    (seqNo, multiple) -> {
        // Classify NACK across the same range.
    }
);
```

This snippet is a **sketch**, incomplete regarding atomicity and races. When updating an outbox DB, avoid blocking SQL I/O directly on the callback thread if it stalls incoming confirms; hand outcomes off to a safe internal worker while **ensuring uncommitted outcomes still retry after a crash**.

### 5.2 Confirms Need Not Arrive Strictly in Per-Message Order

RabbitMQ can batch confirms via `multiple`, and when publishes route to queues with differing types or durability, confirm timing can diverge from send order. **Never** write logic assuming "ACK seq 50 means seq 1..49 all succeeded" unless `multiple=true` is set and the range is settled properly.

### 5.3 What Remains When a Channel Is Lost?

Suppose outstanding holds:

```text
Channel A:
  seq=101 eventId=evt-A    ACK received
  seq=102 eventId=evt-B    no confirm yet
  seq=103 eventId=evt-C    no confirm yet
  seq=104 eventId=evt-D    NACK received
Connection lost
```

Upon reconnection:

- `evt-A` can be marked `CONFIRMED` if its outcome was durably recorded.
- `evt-D` is marked `NACKED` / retried per policy.
- `evt-B` and `evt-C` are **UNKNOWN**, never automatically `NACKED`.
- The new channel has its own sequence numbers; `evt-B` and `evt-C` retry with **the same `eventId`** under new sequence numbers.

Never rely solely on RAM as the single source of truth: on process crash, the outstanding map vanishes. A DB outbox or event store must preserve events not yet marked `CONFIRMED`.

## 6. Mandatory Returns and Alternate Exchanges

Publisher confirms answer "did the broker confirm processing the publish?", whereas **mandatory returns** detect when a message cannot be routed to any queue.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Topic exchange
    participant B as RabbitMQ
    P->>E: basic.publish(mandatory=true, routingKey=unmatched)
    E->>B: No matching binding
    B-->>P: basic.return(NO_ROUTE)
    B-->>P: publisher confirm ACK may follow
    Note over P,B: Channel remains open if merely unroutable
```

Distinguish:

| Scenario | `basic.return` | Publisher Confirm | Channel |
|---|---|---|---|
| Exchange has matching queue | Normally none. | ACK/NACK per broker. | Usually open. |
| Exchange exists, no route, `mandatory=true` | `NO_ROUTE` if no alternate route. | May ACK despite return. | Usually open. |
| Exchange exists, `mandatory=false`, unrouted | No return requested. | May ACK. | Usually open. |
| Exchange does not exist | Not a normal return. | Channel closed via protocol exception. | **Closed** with `404 NOT_FOUND`. |
| Alternate exchange (AE) routes it | Return depends on routing outcome via AE. | Per broker. | Usually open. |

To **avoid silently dropping messages due to binding mistakes**, consider enabling `mandatory` with return handling alongside confirms, or configuring an AE with a monitored queue. **Never** look solely at publisher confirm ACK and conclude "Billing received it."

In producers sending many messages concurrently, **correlate returns to specific messages** (e.g., via `messageId`/`CorrelationData`) and match confirms to the exact publish sequence. Never share one global `wasReturned` flag across concurrent publishes; it will misattribute outcomes.

## 7. Why Are Retries Necessary Yet Capable of Creating Duplicates?

After a timeout/lost connection, publishers commonly make two mistakes:

- **Not retrying** assuming the message arrived: if it never entered the broker, business data is lost.
- **Retrying with a new `eventId`** assuming it never arrived: if it did enter the broker, downstream processes **two distinct events** for the same work.

The safe path is **at-least-once publishing + idempotent consumer**:

```text
DB transaction saves eventId=evt-2026-0001
    ↓
Outbox publisher sends M(eventId=evt-2026-0001)
    ↓
Timeout → keep status UNKNOWN/PENDING
    ↓
Retry M(eventId=evt-2026-0001) on new channel
    ↓
RabbitMQ may hold 1 or 2 publish copies
    ↓
Consumer transaction deduplicates by eventId
    ↓
One business side effect
```

### 7.1 What Roles Do `messageId` and `eventId` Play?

Declare a stable ID in both payload and AMQP properties:

```json
{
  "eventId": "evt-2026-0001",
  "eventType": "commerce.order.created",
  "schemaVersion": 1,
  "orderId": "order-1001"
}
```

```java
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();
```

`messageId` is metadata, **not an automatic deduplication mechanism for generic RabbitMQ queues**. Consumers should maintain a unique constraint/inbox on `eventId` within the same transaction as business side effects.

### 7.2 Consumer Idempotency After Redelivery or Duplicate Publish

Example schema:

```sql
CREATE TABLE processed_events (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (consumer_name, event_id)
);
```

Consumer flow:

```text
BEGIN
  INSERT processed_events(consumer_name, event_id)
  If unique conflict:
      verify payload/contract consistency, skip repeating business logic
  If new:
      apply business changes in same transaction
COMMIT
basicAck(deliveryTag, false) on receiving channel
```

The `consumer_name` scope matters: if both Billing and Audit must process the same event, **never** share one global dedupe key that causes Audit to skip because Billing already finished. If an `eventId` is reused with conflicting payload data, detect the contract collision rather than silently ACKing and losing data.

### 7.3 Never Promise "Exactly-Once" Solely from Confirms

RabbitMQ publisher confirms increase reliability for **broker receipt of publishes**; consumer ACKs increase reliability for **delivery processing**. Because gaps remain between independent systems, there is **no automatic end-to-end exactly-once side effect**.

An achievable goal is:

1. Producer never marks an event complete while status is `UNKNOWN`.
2. Retries reuse **the same ID**.
3. Consumer commits idempotently.
4. Outbox/inbox preserve state durably.
5. Error observability and business-key reconciliation are in place.

## 8. Designing a Transactional Outbox for Publishers When Confirms Are Indeterminate

When publishing results from a business transaction such as order creation, a reliable design persists **the event to be emitted into an outbox inside the same DB transaction** as the business update.

```mermaid
flowchart LR
    A["HTTP API: create order"] --> T["DB transaction"]
    T --> O[("orders + publisher_outbox\nsame COMMIT")]
    O --> W["Outbox publisher worker"]
    W -->|"basic.publish + confirm mode"| R{"RabbitMQ"}
    R -->|"Confirm ACK"| W
    W -->|"Mark CONFIRMED"| O
    W -->|"Timeout / disconnect"| U["Keep PENDING/UNKNOWN"]
    U -->|"Backoff + retry same eventId"| W
    R --> Q[("orders.events.q")]
    Q --> C["Idempotent consumer"]
```

### 8.1 Minimal Schema

```sql
CREATE TABLE publisher_outbox (
    event_id VARCHAR(120) PRIMARY KEY,
    event_type VARCHAR(120) NOT NULL,
    routing_key VARCHAR(120) NOT NULL,
    payload CLOB NOT NULL,
    state VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_error VARCHAR(500)
);
```

Explanation:

| Field | Role |
|---|---|
| `event_id` | Durable key preserved across retries and reconnections. |
| `event_type`, `routing_key`, `payload` | **Preserve the exact business event** on republish. Never rebuild bodies from mutable state that may have changed. |
| `state` | `PENDING`, `UNKNOWN`, `CONFIRMED`, `UNROUTABLE`, `NEEDS_REVIEW`... managed by the application. |
| `attempt_count` | Attempt counter to cap retries and trigger alerts. |
| `next_attempt_at` | Backoff schedule preventing retry storms during broker faults. |
| `last_error` | Sanitized error code/source for classification. |

**Never write `CONFIRMED` merely because `basicPublish` returned.** Persist status only after confirming broker-publish success criteria. If the application must verify **a queue was routed**, monitor mandatory returns/alternate exchanges and routing contracts.

### 8.2 Ensuring the Outbox and Business Changes Commit Together

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('order-1001', 'CREATED');

INSERT INTO publisher_outbox (
    event_id, event_type, routing_key, payload, state
) VALUES (
    'evt-order-1001-created',
    'commerce.order.created',
    'commerce.order.created',
    '{"eventId":"evt-order-1001-created","orderId":"order-1001"}',
    'PENDING'
);

COMMIT;
```

This SQL is illustrative (assuming `orders` already exists), not full DDL for every DB. The key point is **one transaction** committing both order changes and the event. Committing the order first and placing the event into an in-memory queue risks losing the event if the process crashes between steps.

### 8.3 Marking `CONFIRMED` Is Also a Failure Window

Do not assume an outbox "eliminates all duplicates." If the broker confirms cleanly yet the producer dies before writing `CONFIRMED` to the DB, the outbox remains `PENDING`. Upon restart, the worker retries and may emit a second publish. **An outbox prevents event loss, and in turn requires consumer idempotency.**

### 8.4 Multiple Workers Reading the Outbox

The lab below uses one worker for clarity. Multi-instance deployments need:

- Transactional row claiming via `SELECT ... FOR UPDATE SKIP LOCKED` (if DB-supported) or an appropriate lease/optimistic locking mechanism.
- `lease_until`, `owner`, and reclamation when a worker dies.
- Never blindly mark `CONFIRMED` from callbacks belonging to another channel or attempt; check attempt ID/lease tokens.
- Lease duration must exceed publish timeout; even with leases, duplicates still happen on lease expiry → consumer idempotency remains mandatory.
- Limits on batches/concurrency/outstanding confirms, backpressure, and connection/channel counts.
- Retention/archival, auditing, and safe replay operations by event ID.

### 8.5 Is `UNKNOWN` a Permanent Failure?

**No.** `UNKNOWN` means **lacking confirmatory evidence of a publish attempt's outcome**, insufficient to declare success or failure. Common policy:

1. Schedule retry using exponential backoff + jitter.
2. Keep `eventId`/payload untouched.
3. Fix configuration issues if signals indicate missing exchange, wrong vhost, or permissions.
4. Create a fresh channel/connection via safe lifecycle management.
5. Resend with publisher confirms and mandatory returns.
6. Mark `CONFIRMED` only upon strong evidence; after repeated failures transition to `NEEDS_REVIEW`/alert, **never deleting the payload**.

## 9. Java 17 Lab: Normal Confirmation, Unroutable, and `UNKNOWN`

This lab builds a **producer backed by an H2 file outbox** and a demo consumer using a DB to deduplicate. You will observe successful publishes, return responses, and abruptly cutting the connection right after publishing **without waiting for confirm**.

**Learning purpose:** contrast what **the publisher knows** with what **the broker actually holds**. A disconnect experiment may leave the message either enqueued or absent; that **indeterminacy** is precisely what must be observed.

### 9.1 Topology

```text
Lab vhost (/ or an assigned vhost)
Topic exchange: lab.confirm.009.events
Binding: order.created
Queue: lab.confirm.009.orders.q (durable)
Publisher outbox H2 file: ./lab-confirm-publisher
Consumer inbox H2 file: ./lab-confirm-consumer
```

```mermaid
flowchart TB
    O[("H2 publisher_outbox")] --> P["Java publisher"]
    P -->|"order.created"| E{"lab.confirm.009.events\nTopic exchange"}
    E -->|"order.created"| Q[("lab.confirm.009.orders.q")]
    Q --> C["Manual ACK consumer"]
    C --> I[("H2 processed_events\n+ business_jobs")]
```

The lab queue has no TTL/length limit; run no other consumers against it. If topology with the same name already exists with different arguments/types, avoid deleting in-use resources; change the lab prefix in code instead.

### 9.2 Maven Project

```text
rabbitmq-publish-unknown-lab/
├── pom.xml
└── src/main/java/demo/PublishUnknownLab.java
```

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-publish-unknown-lab</artifactId>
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
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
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

Dependency versions illustrate the lesson; real projects should use managed BOMs/versions and verify security/broker compatibility.

### 9.3 Java Code — Class Declaration, H2, and Topology

Save all Java code blocks **from 9.3 through 9.6** sequentially into **one file `PublishUnknownLab.java`**. The first block opens the class, subsequent blocks reside inside the class, and the last block closes the class.

```java
package demo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PublishUnknownLab {

    private static final String EXCHANGE =
            "lab.confirm.009.events";
    private static final String QUEUE =
            "lab.confirm.009.orders.q";
    private static final String ROUTING_KEY = "order.created";

    private static final String PUBLISHER_DB =
            "jdbc:h2:file:./lab-confirm-publisher";
    private static final String CONSUMER_DB =
            "jdbc:h2:file:./lab-confirm-consumer";

    private static final ObjectMapper JSON = new ObjectMapper();

    private record Outbound(
            String eventId, String routingKey, String body) {}

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);

        // Lab focuses on the app resolving UNKNOWN itself
        // and creating a new connection/channel after failure.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static java.sql.Connection publisherDb()
            throws SQLException {
        return DriverManager.getConnection(PUBLISHER_DB, "sa", "");
    }

    private static java.sql.Connection consumerDb()
            throws SQLException {
        return DriverManager.getConnection(CONSUMER_DB, "sa", "");
    }

    private static void setupDatabase() throws SQLException {
        try (java.sql.Connection db = publisherDb();
             Statement s = db.createStatement()) {
            s.execute("""
                    CREATE TABLE IF NOT EXISTS publisher_outbox (
                      event_id VARCHAR(120) PRIMARY KEY,
                      routing_key VARCHAR(120) NOT NULL,
                      payload CLOB NOT NULL,
                      status VARCHAR(20) NOT NULL,
                      attempt_count INTEGER NOT NULL DEFAULT 0,
                      last_error VARCHAR(500)
                    )
                    """);
        }

        try (java.sql.Connection db = consumerDb();
             Statement s = db.createStatement()) {
            s.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL
                    )
                    """);
            s.execute("""
                    CREATE TABLE IF NOT EXISTS business_jobs (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL
                    )
                    """);
        }
    }

    private static void setupBroker() throws Exception {
        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
        }
    }

    private static String eventBody(String eventId) throws Exception {
        return JSON.writeValueAsString(Map.of(
                "eventId", eventId,
                "eventType", "commerce.order.created",
                "schemaVersion", 1,
                "orderId", "order-demo-1001"
        ));
    }

    private static void enqueue(String eventId) throws Exception {
        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid eventId");
        }

        String body = eventBody(eventId);
        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     INSERT INTO publisher_outbox(
                       event_id, routing_key, payload, status
                     ) VALUES (?, ?, ?, 'PENDING')
                     """)) {
            ps.setString(1, eventId);
            ps.setString(2, ROUTING_KEY);
            ps.setString(3, body);
            ps.executeUpdate();
            System.out.println("ENQUEUED " + eventId);

        } catch (SQLException uniqueError) {
            // Demo does not overwrite an event with the same ID.
            // Ensures retries use the persisted payload, not a new event.
            if ("23505".equals(uniqueError.getSQLState())) {
                System.out.println(
                        "Event ID already in outbox: " + eventId);
            } else {
                throw uniqueError;
            }
        }
    }

    private static Outbound loadPending() throws SQLException {
        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     SELECT event_id, routing_key, payload
                     FROM publisher_outbox
                     WHERE status IN ('PENDING', 'UNKNOWN')
                     ORDER BY event_id LIMIT 1
                     """);
             ResultSet rs = ps.executeQuery()) {

            if (!rs.next()) return null;
            return new Outbound(
                    rs.getString(1),
                    rs.getString(2),
                    rs.getString(3)
            );
        }
    }

    private static Outbound loadById(String eventId)
            throws SQLException {
        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     SELECT event_id, routing_key, payload
                     FROM publisher_outbox WHERE event_id=?
                     """)) {
            ps.setString(1, eventId);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next()
                        ? new Outbound(rs.getString(1),
                                rs.getString(2), rs.getString(3))
                        : null;
            }
        }
    }

    private static void updateStatus(
            String eventId, String status, String error)
            throws SQLException {

        try (java.sql.Connection db = publisherDb();
             PreparedStatement ps = db.prepareStatement("""
                     UPDATE publisher_outbox
                     SET status=?, attempt_count=attempt_count+1,
                         last_error=?
                     WHERE event_id=?
                     """)) {
            ps.setString(1, status);
            ps.setString(2, error);
            ps.setString(3, eventId);
            ps.executeUpdate();
        }
    }

    private static AMQP.BasicProperties props(String eventId) {
        return new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .messageId(eventId)
                .type("commerce.order.created")
                .build();
    }
```

### 9.4 Java Code Continued — Sending with Confirms and Simulating Disconnect

The methods below belong to **the same `PublishUnknownLab` class**:

```java
    private static void sendOne(boolean cutConnection,
                                long confirmTimeoutMillis)
            throws Exception {

        Outbound event = loadPending();
        if (event == null) {
            System.out.println("No PENDING/UNKNOWN outbox rows");
            return;
        }

        System.out.println("Attempting eventId=" + event.eventId());

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            channel.addShutdownListener(signal ->
                    System.err.println(
                            "[CHANNEL SHUTDOWN] " + signal));

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(reply -> {
                // One publish per channel in this demo;
                // production must correlate each return to messageId.
                returned.set(true);
                System.err.println("[BASIC.RETURN] "
                        + reply.getReplyCode() + " "
                        + reply.getReplyText()
                        + ", messageId="
                        + reply.getProperties().getMessageId());
            });

            channel.confirmSelect();

            long seqNo = channel.getNextPublishSeqNo();
            System.out.println(
                    "Channel publish sequence=" + seqNo);

            channel.basicPublish(
                    EXCHANGE,
                    event.routingKey(),
                    true,  // mandatory
                    props(event.eventId()),
                    event.body().getBytes(StandardCharsets.UTF_8)
            );

            if (cutConnection) {
                // Do NOT wait for confirm: UNKNOWN status scenario.
                // abort() creates a client-side disconnect.
                // Broker MAY or MAY NOT have received the message.
                connection.abort();

                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "No publisher confirm observed; aborted");
                System.out.println(
                        "Connection aborted before waiting; UNKNOWN");
                return;
            }

            try {
                // waitForConfirms returns boolean: false means a
                // publisher NACK occurred; timeout yields UNKNOWN.
                boolean allAcked =
                        channel.waitForConfirms(confirmTimeoutMillis);

                if (!allAcked) {
                    updateStatus(
                            event.eventId(), "NACKED",
                            "Publisher confirm NACK observed");
                    System.out.println(
                            "NACKED by broker; schedule retry");
                } else if (returned.get()) {
                    updateStatus(
                            event.eventId(), "UNROUTABLE",
                            "BASIC.RETURN observed");
                    System.out.println(
                            "UNROUTABLE (do not mark CONFIRMED)");
                } else {
                    updateStatus(
                            event.eventId(), "CONFIRMED", null);
                    System.out.println(
                            "CONFIRMED by broker, no return observed");
                }

            } catch (TimeoutException e) {
                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "Confirm timeout");
                System.out.println(
                        "UNKNOWN: timeout does not prove message lost");

            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "Interrupted while waiting for publisher confirm");
                throw e;

            } catch (RuntimeException e) {
                // For instance, channel/connection was already closed.
                // Do not treat as NACK without seeing a confirm.
                updateStatus(
                        event.eventId(), "UNKNOWN",
                        "Confirm unavailable: "
                        + e.getClass().getSimpleName());
                System.out.println(
                        "UNKNOWN: connection/channel error");
            }
        } catch (Exception e) {
            // If status was not written because exception occurred
            // BEFORE wait, row stays PENDING and gets retried.
            System.err.println(
                    "Send attempt not conclusively confirmed: " + e);
            throw e;
        }
    }

    // Intentional experiment: resend an already saved event.
    // Call ONLY in LAB; production never replays CONFIRMED items
    // unless under a formal reconciliation plan.
    private static void replay(String eventId) throws Exception {
        Outbound event = loadById(eventId);
        if (event == null) {
            throw new IllegalArgumentException(
                    "Unknown event ID: " + eventId);
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                    EXCHANGE, event.routingKey(), true,
                    props(event.eventId()),
                    event.body().getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("REPLAYED same eventId=" + eventId);
        }
    }

    // Control check: exchange exists, yet key matches no binding.
    private static void unroutable() throws Exception {
        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            CountDownLatch returned = new CountDownLatch(1);
            channel.addReturnListener(reply -> {
                System.out.println(
                        "BASIC.RETURN code=" + reply.getReplyCode()
                        + ", text=" + reply.getReplyText());
                returned.countDown();
            });

            channel.confirmSelect();
            String eventId = UUID.randomUUID().toString();

            channel.basicPublish(
                    EXCHANGE,
                    "does.not.match",
                    true, // mandatory
                    props(eventId),
                    eventBody(eventId)
                            .getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
            boolean sawReturn =
                    returned.await(2, TimeUnit.SECONDS);

            System.out.println(
                    "Publisher confirm returned without exception");
            System.out.println("basic.return observed? " + sawReturn);
            System.out.println("Channel open? " + channel.isOpen());
        }
    }
```

**Simulation limitation:** `sendOne(true, ...)` calls `connection.abort()` after publishing. That **does not** tell you whether the broker got the message; the actual outcome depends on network/buffering/scheduling. Across runs, you might get one copy or two copies; the goal is understanding **UNKNOWN**, not forcing two copies every time.

**Lab return-correlation limitation:** `sendOne` sends **one** message per channel and awaits confirm, so `AtomicBoolean` suffices for illustration. Production apps with multiple in-flight publishes must correlate `basic.return` by message ID/correlation ID and confirms by sequence number; callbacks run asynchronously, so never use a global boolean flag to decide outcomes for multiple messages. If callback/DB update ordering races, use explicit event/confirm coordination rather than treating lab code as a high-throughput publishing engine.

### 9.5 Java Code Continued — Idempotent Consumer

With `basic.get(queue, false)`, the consumer reads one delivery, records `eventId` and business side effects in **the same H2 transaction**, then ACKs. Dedupe state lives in `lab-confirm-consumer`, persisting across process exits.

```java
    private static String committedOrder(String eventId)
            throws SQLException {
        try (java.sql.Connection db = consumerDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM processed_events"
                     + " WHERE event_id=?")) {
            ps.setString(1, eventId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // true: new business job created, false: duplicate eventId/orderId.
    private static boolean commitOnce(
            String eventId, String orderId) throws SQLException {

        try (java.sql.Connection db = consumerDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox =
                        db.prepareStatement("""
                                INSERT INTO processed_events
                                  (event_id, order_id) VALUES (?, ?)
                                """)) {
                    inbox.setString(1, eventId);
                    inbox.setString(2, orderId);
                    inbox.executeUpdate();
                }

                try (PreparedStatement job =
                        db.prepareStatement("""
                                INSERT INTO business_jobs
                                  (event_id, order_id) VALUES (?, ?)
                                """)) {
                    job.setString(1, eventId);
                    job.setString(2, orderId);
                    job.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException e) {
                db.rollback();

                if ("23505".equals(e.getSQLState())) {
                    String previous = committedOrder(eventId);
                    if (orderId.equals(previous)) {
                        return false;
                    }
                    if (previous != null) {
                        throw new IllegalArgumentException(
                                "Same eventId with a different orderId");
                    }
                }
                throw e;
            }
        }
    }

    private static void consumeOnce() throws Exception {
        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            GetResponse response = channel.basicGet(QUEUE, false);
            if (response == null) {
                System.out.println("No Ready message");
                return;
            }

            long tag = response.getEnvelope().getDeliveryTag();
            String body = new String(
                    response.getBody(), StandardCharsets.UTF_8);

            try {
                JsonNode json = JSON.readTree(body);
                if (json == null || !json.isObject()
                        || !"commerce.order.created".equals(
                                json.path("eventType").asText())
                        || json.path("schemaVersion").asInt(-1) != 1) {
                    throw new IllegalArgumentException("Invalid event");
                }

                String eventId = json.path("eventId").asText();
                String orderId = json.path("orderId").asText();
                if (eventId.isBlank() || orderId.isBlank()) {
                    throw new IllegalArgumentException("Missing IDs");
                }

                boolean newJob = commitOnce(eventId, orderId);
                System.out.println(
                        "eventId=" + eventId
                        + ", new business job=" + newJob
                        + ", redelivered="
                        + response.getEnvelope().isRedeliver());

                // Manual ACK AFTER committing business/dedupe work.
                channel.basicAck(tag, false);

            } catch (IOException | IllegalArgumentException invalid) {
                // Demo detects bad data without creating a hot loop.
                System.err.println("Invalid payload: "
                        + invalid.getMessage());
                channel.basicReject(tag, false);
                // Lab queue has no DLX; reject without requeue
                // drops this message. Never use this for
                // unquarantined production data.
            }
            // SQLException is not caught here:
            // channel closes and broker requeues unACKed delivery.
        }
    }
```

**Remember:** `redelivered=false` does not prove this is the first time the business event was processed. A publisher can **publish two independent messages** carrying the same `eventId` after `UNKNOWN`, and both deliveries can arrive with `redelivered=false`. An inbox unique constraint is what prevents duplicate side effects.

### 9.6 Final Java Code — Inspect and Command-Line

```java
    private static void inspect() throws Exception {
        try (java.sql.Connection db = publisherDb();
             Statement s = db.createStatement();
             ResultSet rs = s.executeQuery("""
                     SELECT event_id, status, attempt_count,
                            last_error
                     FROM publisher_outbox ORDER BY event_id
                     """)) {
            while (rs.next()) {
                System.out.printf(
                        "OUTBOX %s status=%s attempts=%d error=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getInt(3),
                        rs.getString(4));
            }
        }

        try (java.sql.Connection db = consumerDb();
             Statement s = db.createStatement();
             ResultSet rs = s.executeQuery(
                     "SELECT COUNT(*) FROM business_jobs")) {
            rs.next();
            System.out.println(
                    "Committed business jobs=" + rs.getInt(1));
        }

        try (Connection conn = factory().newConnection();
             Channel channel = conn.createChannel()) {
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(QUEUE);
            System.out.println(
                    "RabbitMQ Ready=" + info.getMessageCount()
                    + " Consumers=" + info.getConsumerCount());
            System.out.println(
                    "For Unacked/Total use Management UI/API/CLI");
        }
    }

    private static void usage() {
        System.out.println(
                "Usage: PublishUnknownLab "
                + "setup | enqueue <eventId> | send | send-short "
                + "| send-cut | unroutable | replay <eventId> "
                + "| consume | inspect");
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];
        setupDatabase();

        if ((mode.equals("enqueue") || mode.equals("replay"))
                && args.length == 2) {
            if (mode.equals("enqueue")) {
                enqueue(args[1]);
            } else {
                replay(args[1]);
            }
            return;
        }

        if (args.length != 1) {
            usage();
            return;
        }

        switch (mode) {
            case "setup" -> {
                setupBroker();
                System.out.println("Lab topology and DB ready");
            }
            case "send" -> sendOne(false, 5_000);
            case "send-short" -> sendOne(false, 1);
            case "send-cut" -> sendOne(true, 5_000);
            case "unroutable" -> unroutable();
            case "consume" -> consumeOnce();
            case "inspect" -> inspect();
            default -> usage();
        }
    }
} // End of PublishUnknownLab.
```

**Lab limitation:** `loadPending` picks one row by `eventId` without atomic claim/lease; run only **one publisher instance** during practice. `updateStatus` increments attempts when writing status, which misses attempts if the process dies before `UPDATE`; production monitoring must separate attempt creation from finalization with timestamps/leases. Never treat this lab code as concurrency-ready for multiple publishers.

### 9.7 Why Does the Demo Consumer Not Corrupt Business State on Duplicate Publishes?

Suppose the producer sent `evt-replay-001` and received confirm; afterward the operator runs `replay evt-replay-001` to intentionally create a duplicate:

```text
RabbitMQ queue:
  Message A: eventId=evt-replay-001
  Message B: eventId=evt-replay-001

Consumer:
  A → INSERT processed_events + business_jobs, COMMIT, ACK
  B → unique key conflict, verifies orderId, skips second job, ACK
```

Total messages received is 2, while `business_jobs` increments by **1**. This models the consequence of a producer retrying after `UNKNOWN`; `replay` is strictly for testing, not an instruction to resend `CONFIRMED` messages in production.

## 10. Running the Lab and Comparing Publish Outcomes

### 10.1 Environment Preparation

Prerequisites:

- RabbitMQ AMQP listener at `127.0.0.1:5672` or an authorized test host.
- Java 17+, Maven 3.9+, and RabbitMQ Management Plugin if viewing the dashboard.
- Test vhost (default `/`), account with `configure` for exchanges/queues, `write` to publish, and `read` to consume.
- Never use queues with production data or resources owned by another team.
- Run only one lab publisher/consumer against the queue while observing.

Environment variables, e.g., on Bash:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

The default RabbitMQ `guest` user is typically restricted to loopback connections. In real environments, use a secret manager and TLS; never commit passwords to source code or shell history.

### 10.2 Scenario A — Normally Confirmed Publish

From the directory containing `pom.xml`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=setup

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-confirm-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=inspect
```

Expected:

```text
ENQUEUED evt-confirm-001
Attempting eventId=evt-confirm-001
Channel publish sequence=1
CONFIRMED by broker, no return observed

OUTBOX evt-confirm-001 status=CONFIRMED attempts=1 error=null
RabbitMQ Ready=1 Consumers=0
Committed business jobs=0
```

`Ready=1` holds only if the test queue started empty, one message was published, and no consumer ran. Across multiple runs, compare message IDs and deltas—**never purge a queue serving another app to force clean counts**.

Now consume:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=consume
```

The consumer commits one `business_job` for the event ID, then ACKs. The queue returns to `Ready=0` if no other messages remain.

**Key observation:** the producer receives publisher confirm **before or independently of** consumer processing. `CONFIRMED` in the outbox does **not** mean `business_jobs` incremented.

### 10.3 Scenario B — Exchange Exists, No Binding

Run:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=unroutable
```

Expected:

```text
BASIC.RETURN code=312, text=NO_ROUTE
Publisher confirm returned without exception
basic.return observed? true
Channel open? true
```

Unroutable errors differ from timeouts. A publisher can receive an ACK even when the message was returned; code inspecting only confirms risks **falsely** marking success. In the lab, `unroutable` uses key `does.not.match`, matching no `order.created` binding, with no alternate exchange.

### 10.4 Scenario C — `UNKNOWN` Outcome When Not Awaiting Confirm

First enqueue an unsent event:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-unknown-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send-cut
```

The program calls `basicPublish` then `connection.abort()`, without waiting for confirm. The H2 outbox records `UNKNOWN`:

```text
Attempting eventId=evt-unknown-001
Channel publish sequence=1
Connection aborted before waiting; UNKNOWN
```

Now check `inspect` and the Management UI. **Both outcomes are valid**:

- The message was processed by RabbitMQ in time → `Ready` may increment by 1.
- The connection closed before the broker received it fully → `Ready` does not increment.

**Do not infer from `basicPublish` or `abort()` alone which case occurred.** In production, the broker may even have sent a confirm ACK that was lost before the client saw it; even then, the publisher lacks definitive proof.

Run `send` again to retry the `UNKNOWN` row:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=inspect
```

When topology is healthy, the retry receives a confirm. **The queue may now hold 1 or 2 messages** with the same `eventId`. The outbox transitions to `CONFIRMED`; that confirms only the retry attempt, without disproving that the broker received the prior one.

Run `consume` enough times to drain all Ready messages. Thanks to the `processed_events(event_id)` unique constraint, `business_jobs` increments by **only one** for `evt-unknown-001` even if two copies sat in the queue.

### 10.5 Scenario D — Intentional, Reproducible Duplicate

Because `send-cut` is non-deterministic, you cannot force it to yield two messages every time. To verify **idempotency deterministically**, use `replay` on an already confirmed event:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-duplicate-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="replay evt-duplicate-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=consume

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=consume
```

With an initially empty queue, one publisher, and no other consumers:

```text
After send + replay: Ready=2, two payloads with same eventId.
Consume #1: new business job=true
Consume #2: new business job=false
business_jobs count increases by exactly 1.
```

`replay` is for **education and testing**, never a recommendation for operators to replay `CONFIRMED` events arbitrarily.

### 10.6 Scenario E — 1 ms Timeout Does Not Guarantee Timing Out

Try:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args="enqueue evt-timeout-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.PublishUnknownLab \
  -Dexec.args=send-short
```

This mode uses `waitForConfirmsOrDie(1)`. It **may** time out, yet on a fast local broker it can still confirm within 1 ms. Both results are valid:

- Confirm arrives in time → `CONFIRMED`.
- No confirm within 1 ms → `UNKNOWN`, **not** `NACKED` or "message definitely lost."

After `UNKNOWN`, raise the timeout appropriately and run `send` to retry; the `eventId` and payload are reused from H2.

**Never use a 1 ms timeout in production.** Real timeouts must reflect queue type, publisher load, network latency, disk/replication speed, and SLAs; exceeding a timeout should feed a retry policy rather than blocking indefinitely.

### 10.7 Equivalent PowerShell Commands

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=enqueue evt-confirm-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=send"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=unroutable"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=send-cut"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.PublishUnknownLab" "-Dexec.args=consume"
```

Note that H2 persists on disk across runs. If an `eventId` was already processed previously, the consumer treats it as a duplicate. For clean lab verification, use a **fresh, unique event ID per scenario** without wiping data needed for reconciliation.

### 10.8 Lab Acceptance Summary Table

| Scenario | What Does the Publisher Know? | Is Message in Queue? | Correct Action |
|---|---|---|---|
| `send` and confirm ACK | Broker confirmed publish. | Yes if routing valid and unaffected by consumer/policy. | Mark outbox `CONFIRMED`. |
| `unroutable` | Got `NO_ROUTE` return; confirm ACK may still arrive. | Not under mismatched key. | Fix binding/key; never mark ACK as routed. |
| `send-cut` | **UNKNOWN**, did not wait for ACK. | Possibly 0 or 1 copy from first send. | Retry same event ID, consumer dedupes. |
| `send-short` timeout | Confirm did not arrive by deadline. | May already have reached queue. | Keep `UNKNOWN`, backoff/retry. |
| `replay` after confirm | Two publishes share same event ID. | Likely two copies. | Consumer commits side effect once. |
| Second `consume` with duplicate ID | Consumer finds ID in processed inbox. | New delivery must still be ACKed. | Skip second job; ACK after verifying. |

## 11. Spring AMQP: Correlated Confirms, Returns, and Timeouts

Spring AMQP provides `RabbitTemplate`, `CachingConnectionFactory`, and `CorrelationData` to map publish outcomes back to logical events.

### 11.1 Configuring Confirm Type and Returns

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Inside @Configuration, declare proper beans and manage lifecycle cleanly.
CachingConnectionFactory cf =
        new CachingConnectionFactory("127.0.0.1");
cf.setUsername("lab-admin");
cf.setPassword(System.getenv("RABBITMQ_PASS"));

cf.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
cf.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(cf);
template.setMandatory(true);

template.setReturnsCallback(returned -> {
    System.err.println(
            "BASIC.RETURN key=" + returned.getRoutingKey()
            + ", reason=" + returned.getReplyText());
});

template.setConfirmCallback((correlationData, ack, cause) -> {
    String id = correlationData == null
            ? "<no-correlation>"
            : correlationData.getId();
    System.out.println(
            "Publish confirm id=" + id
            + ", ack=" + ack + ", cause=" + cause);
});
```

In production, credentials come from a secret manager, TLS is configured where needed, and connection factories and `RabbitTemplate` are Spring-managed beans. Never instantiate a new `CachingConnectionFactory` per publish.

### 11.2 Sending Messages with `CorrelationData`

Example service with an injected `RabbitTemplate`:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class SpringConfirmedPublisher {

    private final RabbitTemplate template;

    public SpringConfirmedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendOne(
            String eventId, String json) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("UTF-8");

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation = new CorrelationData(eventId);

        // send() returning does not mean the broker confirmed.
        template.send(
                "lab.confirm.009.events",
                "order.created",
                message,
                correlation);

        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                // Broker NACK: do not mark outbox CONFIRMED.
                throw new IllegalStateException(
                        "Publisher NACK: " + confirm.getReason());
            }

            // With correlated confirms/returns and mandatory,
            // inspect the corresponding returned message.
            if (correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "Unroutable publish: "
                        + correlation.getReturned().getReplyText());
            }

            // Here is where outbox can be marked CONFIRMED.
            System.out.println("CONFIRMED eventId=" + eventId);

        } catch (TimeoutException unknown) {
            // Confirm not received in time ≠ message lost.
            System.err.println(
                    "UNKNOWN eventId=" + eventId
                    + ": confirm timeout");
            throw unknown;
        }
    }
}
```

**Important:** this snippet illustrates Spring AMQP's correlated publisher confirms API. In real code, match your exact Spring AMQP version and verify lifecycle/callback contracts (`CorrelationData.getFuture()`, `getReturned()`). A resolved future does not automatically commit a DB outbox; the application must still update state and retry. Exceptions from `template.send`, connection closures, or abnormal future completions **must likewise never be interpreted as "message definitely lost."**

### 11.3 Why Does Spring Not Automatically Guarantee Exactly-Once?

`RabbitTemplate`, correlated confirms, and `@Transactional` make code cleaner, yet:

- A publisher's DB transaction is not atomic with a RabbitMQ publish.
- A confirm ACK may arrive right before the process crashes prior to marking the DB outbox.
- A future timeout can occur after the broker already accepted the message.
- Spring recovery/caching cannot fix contract errors like missing exchanges or wrong vhosts.
- Consumer `@RabbitListener` can still receive duplicate publishes or redeliveries.

Production architectures typically combine **transactional outbox + producer confirms/returns + consumer inbox/idempotency**. These tools work together to raise reliability rather than forming an implicit distributed transaction.

### 11.4 `RabbitTemplate` Sending Many Messages Concurrently

When sending multiple events concurrently, each event needs its **own `CorrelationData` ID**; never share one boolean for all returns and callbacks. Maintain the `eventId` → `CorrelationData` → outbox row link and explicitly handle awaiting futures/callbacks, reclaiming outstanding entries on connection loss, capping concurrency, and recording callback outcomes.

When using `ConfirmCallback` or `ReturnsCallback`, avoid running heavy SQL queries directly on the callback thread without care; a safe outcome handoff and durable persistence prevent callback stalls. Still, if the process crashes before callback outcomes commit, outbox rows must remain retryable rather than trusting RAM-only success.

## 12. Quorum Queues, Persistence, and Publisher Confirm Latency

How RabbitMQ emits confirms depends on target queue type and processing state:

| Component | Impact on Publish Decisions |
|---|---|
| **Durable exchange/queue** | Preserves topology per configuration; insufficient alone to guarantee every message is durable. |
| **Persistent message** (`deliveryMode=2`) | Requests durable storage per queue semantics, but pair with publisher confirms to verify broker processing. |
| **Classic queue** | Confirms reflect broker processing under queue/persistence semantics and current state. |
| **Quorum queue** | Replication/consensus impacts confirm latency and availability; monitor Raft leader, quorum availability, disk/network. |
| **Flow control/resource alarms** | Can block/slow publishers and spike confirm latency; client timeout does not mean the broker dropped the message. |
| **Broker/network partition** | Can disconnect channels so outstanding confirms fail to return in time. |
| **Consumer backlog** | High queue `Ready` does not prove producers went unconfirmed; publish and consume are separate stages. |

### 12.1 How to Set Confirm Timeouts

No single timeout fits every cluster. Measure:

- Publish-to-confirm latency distribution (`p50`/`p95`/`p99` and tail).
- Message size, destination queue count per publish, queue type, and replication.
- Node recovery / quorum leader failover durations.
- Disk I/O, network RTT, resource alarms, and blocked-connection notifications.
- Business SLAs and retry budgets.
- Amplification risk if many workers retry simultaneously after timeouts.

Too short a timeout creates **false UNKNOWNs** and duplicates. Too long a timeout holds too many outstanding messages, worsens tail latency, and delays incident detection. Pair choices with **backoff, jitter, concurrency limits, and circuit breakers**.

### 12.2 Can `confirmSelect` Replace Consumer ACK?

**No.** Publisher confirm ACK reports broker acceptance of a publish; consumer ACK reports consumer processing of a delivery. Quorum queues do not merge these two mechanisms either. If a consumer disconnects before ACKing, the message can be redelivered despite prior producer confirmation; consumers still need deduplication.

### 12.3 Confirm ACK and Queue Routing

When publishing to a **topic exchange**, one routing key may match multiple queues; one publish may require handling across multiple queues and receives confirms per broker semantics. Each queue maintains an independent Ready/Unacked/ACK lifecycle; publisher confirm does not prove **each consumer** completed its work.

## 13. When Connection Automatically Recovers, Does It Auto-Retry Publishes?

RabbitMQ Java Client supports **automatic connection recovery**. However:

1. Auto recovery re-establishes connections/channels as supported; it **does not automatically complete application logic** for unconfirmed publishes.
2. When a connection drops, outstanding messages may lose their confirms.
3. New channels get new sequence namespaces; never mix old and new publish sequences.
4. A publish attempted during recovery can throw or miss confirms; an `UNKNOWN` policy is required.
5. Topology recovery has limited scope; it does not fix wrong exchange names, bindings, vhosts, or permissions.
6. **You cannot replay from lost RAM** after a process crash. That is why an outbox/event store is needed.

The lab disables auto recovery for easier observation. In real apps, you can enable auto recovery while **still needing an outbox, stable event IDs, confirm tracking, and consumer idempotency**. Never equate "connection reconnected" with "previous messages definitely did not reach the broker."

### 13.1 Graceful Publisher Shutdown

During deploy/restart:

- Stop accepting new events into transient memory.
- Flush events being written to the outbox.
- Wait for outstanding confirms within a reasonable deadline.
- Mark confirmed events per received evidence.
- Leave unconfirmed events as **PENDING/UNKNOWN** so workers after restart pick them up.
- Close channels/connections via client mechanisms.
- Never discard pending events just to shut down faster.

**Never use `connection.abort()` as a normal shutdown path**; `send-cut` exists strictly for lab fault injection.

## 14. Observing and Alerting on `UNKNOWN` Outcomes

### 14.1 Management UI, CLI, HTTP API

Management UI (typically `http://127.0.0.1:15672`) shows exchanges/queues/bindings and queue metrics:

- `messages_ready`: messages waiting for consumers.
- `messages_unacknowledged`: delivered messages awaiting consumer ACK.
- `messages`: total queue backlog.
- Publish/confirm/return/ack rates (varies by screen/version).
- Connection/channel counts, blocked connections, resource alarms.
- Quorum queue leader and node status via appropriate tools.

CLI on a RabbitMQ node:

```bash
rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers

rabbitmqctl list_connections \
  name state channels send_pend
```

If running container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

HTTP API, vhost `/` URL-encoded as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.confirm.009.orders.q"
```

**Note:** API/UI/CLI show broker state; they give no way to retroactively query every publish sequence of a **vanished** channel. Queue `Ready=0` does not prove a message never reached the broker (a consumer may have ACKed). Queue `Ready>0` does not prove the publisher received its confirm (the confirm may have been lost).

### 14.2 Outbox Metrics Are Crucial for Evaluating Publishers

| Metric | Meaning and Alerting |
|---|---|
| `publisher_outbox_pending_total` | Events not yet marked `CONFIRMED`. |
| `publisher_outbox_unknown_total` | Events lacking conclusion due to timeout/disconnect; require retry/reconciliation. |
| `publisher_outbox_oldest_pending_age_seconds` | How long events have been delayed; track against SLO. |
| `publisher_confirm_ack_total` | Confirm ACKs received, not consumer-processed counts. |
| `publisher_confirm_nack_total` | NACKs received from broker. |
| `publisher_return_total{reason=...}` | Unroutable or returned messages. |
| `publisher_confirm_latency_seconds` | Publish-to-confirm distribution and tail latency. |
| `publisher_confirm_timeout_total` | Calls exceeding client deadline. |
| `publisher_outstanding_count` | Unsettled publishes across channels. |
| `publisher_retry_total{cause=...}` | Retry rate and causes; catch retry storms. |
| `publisher_connection_close_total` | Connection/channel failure tracking. |
| `consumer_duplicate_event_total` | Duplicate events received and deduplicated. |

Never put `eventId` or PII-bearing routing keys into **high-cardinality metric labels**. Keep event IDs in structured logs/traces with proper retention and access controls; keep metric labels bounded to status/error categories.

### 14.3 Procedure for Investigating `UNKNOWN` Spikes

1. Verify timestamps, application version, and target broker/vhost/cluster.
2. Correlate connection resets, heartbeat timeouts, broker restarts, queue leader changes, disk/memory alarms, and blocked connections.
3. Compare p95/p99 confirm latency against timeout; adjust timeout only after measuring if too short.
4. Classify errors: channel protocol exceptions (`404/406/403`), `NO_ROUTE`, NACK, timeout, TCP loss. Never lump everything into "broker down."
5. Assess `PENDING`/`UNKNOWN` outbox backlog, attempts, and oldest age.
6. Throttle retry concurrency and increase backoff/jitter while the cluster is unstable.
7. Verify consumer idempotency / DB unique constraints before bulk replay.
8. Once the broker stabilizes, retry from the durable outbox and monitor confirms/returns/consumer duplicates.
9. Reconcile source committed business events against outbox rows and downstream results by event ID.

### 14.4 Why Statistics Do Not Equal Per-Event Proof

Counters and snapshots are **aggregate observations**. A message `evt-A` can be published, routed by the broker, and ACKed by a consumer in under a second; by the time you open the UI, queue `Ready` is 0. You cannot use that to conclude the publish never arrived. Cross-check logs/correlation IDs, outbox states, consumer inboxes, and business DBs.

## 15. Common Mistakes

| Mistake | Why Is It Wrong? | Fix |
|---|---|---|
| "`basicPublish` threw no error → succeeded." | AMQP publishing is asynchronous; broker may not have confirmed. | Use publisher confirms/returns and outbox. |
| "Timeout proves message was lost." | Broker may have saved it and only lost the confirm. | Mark `UNKNOWN`, retry with same event ID. |
| "Reconnected means old publish never arrived." | Reconnect does not undo messages already in queues. | Keep outstanding state, retry idempotently. |
| "Confirm ACK means consumer ACKed." | Two mechanisms on two different stages. | Track broker acceptance and consumer processing separately. |
| "Confirm ACK means a queue always received it." | Unroutable messages can be returned and ACKed. | Mandatory returns/alternate exchanges + routing contracts. |
| "Confirm NACK means consumer rejected delivery." | Publisher NACK and consumer NACK are distinct protocol signals. | Use distinct names and metrics. |
| "No `basic.return` seen so every publish routed." | Callback missing, AE routed elsewhere, or mandatory off. | Configure return tracking, correlation, and verify bindings. |
| "Publish sequence number is the event ID." | Sequence is per-channel and resets on new channels. | Use a separate durable `eventId`. |
| "Confirm seq 100 means 1..99 ACKed." | True only with `multiple=true` within valid outstanding scope. | Handle `multiple` flag accurately. |
| "Retry mints a new UUID per attempt." | Consumer cannot detect duplicate event. | Reuse `eventId`/payload. |
| "Outbox eliminates duplicates completely." | Crash after confirm before DB update triggers retry. | Downstream inbox/idempotency. |
| "Hold events only in RAM until confirm." | Process crash loses unconfirmed events. | Transactional outbox/durable storage. |
| "Cutting connection safely cancels publish." | Broker may already have received the message. | Fault injection only in labs; production uses state/retries. |
| "Quorum queues guarantee exactly-once side effects." | Replication does not span external DBs/APIs. | Consumer transaction + idempotency. |
| "Infinite timeouts eliminate `UNKNOWN`." | Hangs outstanding entries, hides incidents, stalls throughput. | Measure latency, bound timeouts, apply backoff. |
| "Changing exchanges without migration." | Missing exchanges/`NO_ROUTE` and channel errors. | Provision topology first, run contract tests, audit. |
| "Multiple workers can read and send the same outbox row." | Unlocked `SELECT` creates duplicate attempts. | Atomic claim/lease plus consumer dedupe. |
| "Delete all logs once confirmed." | Impossible to reconcile if consumers/downstream APIs fail. | Audit eventId with proper retention and no PII leaks. |

## 16. Exercises and Applied Assessments

### Exercise A — Classify Outcomes

For each scenario, pick `CONFIRMED`, `NACKED`, `UNROUTABLE`, or `UNKNOWN`:

1. `basicPublish` returns; connection drops before any confirm.
2. Confirm ACK arrives, yet the exchange returned `NO_ROUTE` with `mandatory=true`.
3. Explicit confirm NACK received for the message's `seqNo`.
4. Publisher waits 10 seconds and `waitForConfirmsOrDie` times out.
5. Confirm ACK succeeds and bindings routed to the contract queue.
6. Channel closes due to missing exchange before confirms arrive for several earlier publishes.
7. Broker ACKed, yet the process dies before marking outbox `CONFIRMED`.

**Suggested Answers:** (1) `UNKNOWN`. (2) `UNROUTABLE` under target-queue criteria. (3) `NACKED`. (4) `UNKNOWN`. (5) `CONFIRMED` at publish layer, not business completion. (6) Missing exchange causes an explicit error for that publish; other earlier outstanding publishes must be classified by per-message evidence, with unconfirmed ones as `UNKNOWN`. (7) DB outbox likely remains `PENDING`/`UNKNOWN` and retry may duplicate; consumer needs idempotency.

### Exercise B — Connection Abort Scenario

1. Run `setup`, `enqueue evt-homework-001`.
2. Use `send-cut` to publish without awaiting confirm.
3. Inspect outbox and queue states.
4. Explain why message count at the broker can be 0 or 1.
5. Run `send` to retry.
6. Run consumer until Ready drains; check `business_jobs`.

**PASS:** accurately conclude `UNKNOWN` and explain why the consumer does not create two jobs when the broker received both attempts.

### Exercise C — Timeouts and Callbacks

1. Run `enqueue evt-homework-002` then `send-short`.
2. If it times out, document why that does **not** prove the message was lost.
3. Retry using `send` with the same event ID.
4. If it confirms too fast, explain why `1ms` does not create a deterministic timeout test.
5. Contrast with `unroutable`, which emits a `basic.return` signal.

### Exercise D — Asynchronous Publisher Callbacks

Suppose outstanding holds:

```text
seq=21 → eventId=evt-A
seq=22 → eventId=evt-B
seq=23 → eventId=evt-C
seq=24 → eventId=evt-D
```

The broker sends `basic.ack(deliveryTag=23, multiple=true)`, then the connection drops before any confirm for `seq=24`.

**Task:** determine each event's status, propose what to persist durably, and describe how to retry `seq=24` on a new channel **without** using `seqNo` as a dedupe key.

**Hint:** A/B/C received confirm ACK; D is `UNKNOWN`. If the outbox ACK update did not commit before crash, the app may still replay A/B/C; consumer idempotency handles it.

### Exercise E — Designing a Retry Policy

Design a publisher with 10,000 `PENDING` events. A quorum queue cluster is failing over, and confirm latency jumps from 30 ms to 5 seconds.

Choose:

- Client timeout based on latency distribution/SLOs rather than an overly low static number.
- Max outstanding, concurrency, circuit breaker, and backoff/jitter.
- Max attempts and transition conditions to `NEEDS_REVIEW`.
- Dashboards: pending age, unknown count, confirm p99, return rate, broker alarms.
- How to guarantee messages are not lost on process restart.
- How consumers handle retry duplicates.

**PASS:** never say "turn off confirms to stop timeouts"; instead tune load and durable recovery mechanisms.

### Lab Report Template

```text
Date/Time:
RabbitMQ broker/version/vhost:
Exchange / queue / binding:
Queue type:
Event ID and messageId:
Publisher channel/sequence:
Mode: send / send-short / send-cut / unroutable / replay
basicPublish return / exception:
Confirm ACK/NACK/timeout:
basic.return code/text (if any):
Channel/connection shutdown:
Outbox before: PENDING / UNKNOWN:
Outbox after: CONFIRMED / UNKNOWN / UNROUTABLE:
Queue Ready/Unacked/Total after publish:
Consumer processed_events/biz jobs:
Publish attempts made:
Side effects after consume:
Remaining indeterminate errors:
Retry and dedupe measures:
Evidence from logs/UI/CLI/DB:
Result PASS/FAIL:
```

## 17. Self-Check Questions

1. Is `basicPublish` returning normally enough to mark a DB outbox `CONFIRMED`?
2. Does a publisher confirm ACK mean a consumer ACKed the delivery?
3. What does a confirm wait timeout tell you, and what does it not tell you?
4. When the network drops after the broker saved the message but before the producer received ACK, what is the producer's state?
5. Should a new event ID be created when retrying the same business event?
6. Does RabbitMQ automatically deduplicate generic queues by AMQP `messageId`?
7. Why is a unique constraint or transactional inbox needed on the consumer?
8. Can `basic.return(NO_ROUTE)` be accompanied by a confirm ACK?
9. Does `mandatory=true` turn a missing exchange into a routable exchange?
10. Is a publish sequence number cluster-wide or channel-scoped?
11. What does `multiple=true` mean in publisher confirms?
12. Can a new connection use an old sequence number to query lost publishes?
13. If the broker sends confirm ACK yet the process dies before updating the outbox, why can duplicates appear?
14. At what point does an outbox transaction prevent event loss?
15. Why does an outbox not replace an idempotent consumer?
16. During a quorum queue leader failover, can timeouts increase even though messages were accepted?
17. Does one `send-cut` always create two copies upon retry?
18. With Spring `CorrelationData.getFuture()`, what does a future timeout mean?
19. Do quorum queues prevent duplicate consumer side effects without a DB transaction?
20. When `UNKNOWN` spikes, which broker and application signals should be inspected?
21. Why is queue `Ready` metric alone insufficient to investigate an event ID?
22. How should you handle an existing exchange where the routing key matches no binding?
23. After catching `IOException` from a connection reset, can you call `basicPublish` again on the dead channel?
24. When running multiple concurrent publishers off one outbox, what mechanism prevents row contention?
25. Why might a publish-`CONFIRMED` event still remain unprocessed by business logic?

**Suggested Answers:** (1) No. (2) No. (3) Confirm not received within deadline; do not conclude broker lost message. (4) `UNKNOWN`. (5) No. (6) Not by default. (7) Prevent duplicate side effects from retries/redeliveries. (8) Yes. (9) No. (10) Per channel. (11) Confirms multiple outstanding publishes with seq <= deliveryTag. (12) No. (13) Outbox remains pending and gets retried. (14) Between business DB commit and publish call. (15) Crash after confirm before outbox update still causes duplicates. (16) Yes. (17) No; depends on whether broker received the first send. (18) Confirm not observed in time; `UNKNOWN`. (19) No. (20) Confirm latency, retries, resets/heartbeats, alarms, outbox pending. (21) Consumer may have ACKed or another queue/vhost is involved. (22) Fix routing, watch returns/AE, do not mark routed. (23) No; open a new channel after recovery. (24) Atomic claim/lease. (25) Consumer is an independent stage.

## 18. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — confirm mode, ACK/NACK, `multiple` flag, broker confirmation timing, and consumer ACK.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `confirmSelect`, `waitForConfirmsOrDie`, asynchronous confirms, client recovery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — connection loss, outstanding confirms, and publisher retries.
- [RabbitMQ — Publisher Confirms tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java) — synchronous, batching, and asynchronous publisher confirms.
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchanges, bindings, routing keys, and queues.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges) — exchange types, routing, and alternate exchanges.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — quorum-based confirmations, replication, and HA.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — publish/confirm rates, queue metrics, blocked connections, resource alarms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — handling rejected/expired messages and DLQs.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — correlated publisher confirms, returns, `CorrelationData`, `RabbitTemplate`.
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox) — persisting events in DB transactions, relay publishing, and duplicate handling.

> **Takeaway:** **connection loss or publisher confirm timeout does not prove a message never reached RabbitMQ**. Whenever a confirm is unobserved, the state is **UNKNOWN**. Persist payloads/event IDs durably, retry with the same ID over a valid channel, and combine **publisher confirms + mandatory returns + transactional outbox + consumer idempotency** to avoid losing work or duplicating side effects. Broker confirmation of publish receipt **never** replaces confirmation of business processing.
