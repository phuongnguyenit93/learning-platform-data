# Failure Window Between Business Processing and Sending Acknowledgement

> **Chapter:** Delivery Guarantees  
> **Lesson:** Failure Window Between Business Processing and Sending Acknowledgement  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ; understanding exchanges, queues, bindings, and routing; sending/receiving via Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Learning Outcomes and Central Question

A consumer receives an `order.created` event, writes a fulfillment job into the database, and then sends `basic.ack`. Between **a successful database commit** and **the broker receiving the acknowledgement**, the application can crash or lose network connectivity. RabbitMQ then **does not know the database committed**; the unacknowledged message can be redelivered. This is the central *failure window* of this lesson.

After this lesson, you can:

1. Distinguish *delivery* (broker delivers the message), *business commit* (business state durably persisted), *consumer acknowledgement* (broker notified of completion), and *publisher confirm* (broker responds to publisher).
2. Draw the timeline before and after `COMMIT`/`basic.ack`, identifying where **lost work** can occur and where **duplicate processing** can occur.
3. Explain why **ACK after commit** is a necessary rule yet **insufficient** to guarantee business-level exactly-once.
4. Design an idempotent consumer using `eventId`, unique constraints, and a `processed_events` marker written in the **same transaction** as the local side effect.
5. Recognize **ACK sent without certainty of broker receipt**, and handle reconnects, closed channels, redeliveries, and uncertain states.
6. Classify pre-commit errors, data errors, transient DB failures, post-commit errors, and consumer timeouts; choose ACK, reject/NACK, retry, or DLQ.
7. Practice with RabbitMQ Java Client + persistent H2, simulating rollbacks, holding Unacked deliveries, closing channels after commit without ACKing, and receiving the same event again without duplicating jobs.
8. Connect to Spring AMQP `AcknowledgeMode.MANUAL`/`AUTO`, `@Transactional`, and scenarios involving external HTTP or outbox/saga patterns.
9. Read Ready, Unacked, Total, and redelivery-rate metrics and run bounded fault-injection tests in a lab.

**Core acceptance criterion:** send an event; consumer commits to H2 without **ACKing** and closes the channel; RabbitMQ redelivers the event; the second attempt detects `eventId` already committed, **creates no extra job**, and ACKs the new delivery. After the experiment, the `business_jobs` count for that event remains **1**.

> **Lab safety boundary:** use only lab resources `lab.guarantees.006.*`. Never purge/delete production queues, intentionally shut down shared brokers, or send requests to real external services to reproduce side effects.

## 2. Three Completely Distinct Milestones

Once a producer puts a message into a queue, the consumer goes through these steps:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Business database
    Q->>C: basic.deliver M (manual ack)
    Note over Q: M is Unacked
    C->>C: Parse + validate
    C->>DB: BEGIN + mutate data
    DB-->>C: COMMIT succeeded
    Note over C,Q: Failure window: DB committed, broker has not received ACK yet
    C-->>Q: basic.ack(deliveryTag)
    Note over Q: Broker finalizes delivery
```

| Signal | Who knows what? | What is **not yet guaranteed** |
|---|---|---|
| `basic.deliver` / `basic.get` | Broker delivered the payload to the consumer under the chosen ACK mode. | Whether the consumer parsed cleanly, committed DB, or completed side effects. |
| `COMMIT` from database | Database committed the transaction under DB guarantees. | Whether RabbitMQ received `basic.ack`. |
| `basicAck(tag,false)` returns in Java | Client executed the call to send the ACK frame. | Whether the broker actually received the ACK before the connection died. |
| Broker processes `basic.ack` | The corresponding delivery is no longer tracked by the broker as Unacked. | Does not verify business correctness outside RabbitMQ. |
| Publisher confirm ACK | Broker confirmed the publish attempt under publisher confirm semantics. | Whether the consumer processed, committed DB, or sent consumer ACK. |

**There is no default atomic transaction** spanning RabbitMQ delivery/ACK and a database commit. Database transaction features and AMQP transactions/callbacks do not merge into a single distributed transaction automatically.

### 2.1 Why Is Saying "Sent ACK" Not Strong Enough?

In AMQP 0-9-1, consumer `basic.ack` is an asynchronous operation with no per-delivery synchronous `ack-ok` reply. Calling `channel.basicAck(tag, false)` can return **before the broker actually processes the frame**. If the network drops immediately afterward, the consumer cannot assert "the broker definitely deleted the message."

Therefore, even when code **calls** ACK after commit, you must still design for the case where the broker **never received** the ACK and redelivers the message.

### 2.2 Ready / Unacked / Total Inside the Failure Window

For a single message with no competing actors:

| Moment | Ready | Unacked | Total |
|---|---:|---:|---:|
| Message routed, not yet delivered | 1 | 0 | 1 |
| Consumer received with `autoAck=false` | 0 | 1 | 1 |
| Database COMMITted, not yet ACKed | 0 | 1 | 1 |
| Broker received valid ACK | 0 | 0 | 0 |
| Instead of ACK, channel closed and requeued | Possibly 1 | Possibly 0 | 1 |

The `Total` column is the number of messages **currently in the queue** at a snapshot, not the total ever published historically. When the broker requeues with another active consumer present, the message can be redelivered so quickly that the UI never visibly catches `Ready=1`.

## 3. Two Processing Orders and the Lost-Work vs. Duplicate-Work Trade-Off

### 3.1 Mistake A — ACK Before Commit

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Database
    Q->>C: Delivery M
    C-->>Q: basic.ack
    Note over Q: Broker may drop M
    C->>DB: Business UPDATE/INSERT
    Note over C,DB: Process crash or DB rollback
    Note over Q: No delivery left to redeliver
```

```java
// WRONG if the business task must not be lost:
channel.basicAck(tag, false);
businessRepository.createShipmentJob(orderId);
```

When ACK reaches the broker before the DB commits and the process dies, the message is **no longer available for reprocessing** from the queue. This is the **lost-work** window. It is especially dangerous when code ACKs immediately on receipt, right after JSON parsing, or after submitting a task to a thread pool without durable storage.

### 3.2 Approach B — COMMIT Before ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    Q->>A: Delivery eventId=evt-001
    A->>DB: BEGIN; write inbox + job
    DB-->>A: COMMIT succeeded
    Note over Q,A: Crash/network loss before broker receives ACK
    Q->>Q: Requeue unACKed delivery
    Q->>B: Redelivery eventId=evt-001
    B->>DB: BEGIN; check inbox/unique key
    DB-->>B: Event already committed
    B-->>Q: ACK NEW delivery's tag
    Note over DB: Do not create a second job
```

```java
// RIGHT ORDER, yet still requires deduplication:
businessService.commitOrderEvent(eventId, orderId);
channel.basicAck(tag, false);
```

If the broker misses the ACK, the event **can be redelivered** even though the DB already committed. This is the **duplicate delivery** window, and does not require the publisher to have published twice. The remedy is **idempotent business effects**.

### 3.3 You Cannot Fix Both by Reversing the Order

With just two independent operations `DB COMMIT` and `AMQP ACK`:

- Putting ACK before COMMIT → risks *message removed while business work never committed*.
- Putting COMMIT before ACK → risks *business work committed while message is redelivered*.
- Swapping order cannot create atomicity. Choose **COMMIT before ACK** to prioritize never losing business work, then handle redeliveries with idempotency.

In this lesson, the practical target is **at-least-once delivery + idempotent business effects**, rather than claiming exactly-once delivery at every layer.

## 4. Detailed Timeline and Failure Windows

Suppose a handler updates the DB for event `evt-order-001`:

```text
T0 Broker has M in Ready.
T1 Broker delivers M (autoAck=false) → Unacked.
T2 Consumer validates payload / begins transaction.
T3 Database writes inbox and business row (not yet COMMITted).
T4 Database COMMIT succeeds.
T5 Consumer calls basicAck(tag, false).
T6 Broker actually processes ACK.
```

| Window | Possible failure | Broker / DB state | Recovery action |
|---|---|---|---|
| **Before T1** | Consumer not yet receiving or disconnected. | M stays Ready, DB untouched. | Another consumer receives normally. |
| **T1–T2** | Process crashes right after delivery. | M Unacked then requeued once broker detects channel/connection close; DB uncommitted. | Redelivered and processed for the first time. |
| **T2–T3** | DB timeout/rollback mid-transaction. | No commit (assuming proper rollback); M unACKed. | Retry with backoff; avoid hot requeue. |
| **T3–T4** | Process lost while DB is committing. | **COMMIT outcome may be unknown on client** if response is lost. | Query DB/inbox by `eventId`; do not assume rollback or commit. |
| **T4–T5** | DB committed, consumer dies before calling ACK. | DB holds result; M unACKed so it can redeliver. | New consumer uses unique `eventId` then ACKs without creating a second side effect. |
| **T5–T6** | TCP drops while ACK frame is in flight. | Broker may **or may not** have received ACK; DB committed. | If redelivered, dedupe and ACK new tag. |
| **After T6** | Consumer crashes after broker processed ACK. | M left queue; DB committed. | No redelivery needed for M in that queue. |
| **Anytime** | Publisher retries due to lost publisher confirm. | May emit **two independent messages** with the same event ID. | Consumer must still dedupe; `redelivered` flag is insufficient. |

**Pay special attention to T3–T4:** a "connection to DB lost" exception does not always mean the DB rolled back. The DB may have committed while the response never reached the consumer. Retrying a non-idempotent charge or side effect produces the same harm as a lost RabbitMQ ACK.

### 4.1 Why Can You Not Ask the Broker "Did My ACK Arrive?"

AMQP delivery tags are **channel-scoped**. Once the old channel closes, there is no simple API to "query whether tag 17 of the old channel was definitely ACKed" to resolve business state. Rely on durable database state keyed by `eventId` to determine whether side effects completed, and rely on redelivery/ACK mechanics to close out any new delivery lifecycle.

### 4.2 What If Many Messages Are Unacked?

If one channel holds 20 Unacked deliveries and its connection drops, the broker can requeue all unACKed deliveries. Messages that already COMMITted to the DB without ACKs can reappear **alongside** uncommitted messages.

This affects system load and requires:

- Handling every event via transactions/idempotency.
- Sizing prefetch to real capacity so consumers do not hold excessive uncommitted work.
- Graceful shutdown to minimize interrupted deliveries, while still surviving abrupt crashes.
- Never assuming every unACKed message has not yet been processed by the DB.

## 5. You Need a Durable Business Key, Not a Delivery Tag

### 5.1 Distinguishing Identifiers

| Identifier | Example | Scope | Used for |
|---|---|---|---|
| `deliveryTag` | `17` | Deliveries on **one RabbitMQ channel**. | `basicAck`, `basicNack`, `basicReject`. |
| `consumerTag` | `amq.ctag-...` | One `basic.consume` subscription. | Cancelling/inspecting a consumer, **not** ACKing deliveries. |
| `messageId` | `evt-order-001` | AMQP property set by publisher; not guaranteed unique. | Tracing/correlation per contract. |
| `eventId` | `evt-order-001` | Stable business event ID across retries. | Deduplication/inbox and reconciliation. |
| `orderId` | `order-001` | Business aggregate/record. | Identifies entity; one order may have many events. |

**Never** use `deliveryTag` as a business unique key. When redelivered on a new channel, the tag can differ or collide with a tag from another delivery on the new channel.

### 5.2 Transactional Inbox Tied to Business Mutation

Basic PostgreSQL/H2-compatible schema example:

```sql
CREATE TABLE processed_events (
    handler_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (handler_name, event_id)
);

CREATE TABLE fulfillment_jobs (
    handler_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    PRIMARY KEY (handler_name, event_id)
);
```

With `handler_name=fulfillment`, processing an event:

1. `BEGIN` transaction.
2. Insert processed marker keyed by `(handler_name, event_id)` with a **unique constraint**. On conflict, read committed state and **verify matching `orderId`/event type**.
3. If it is a new event, insert the job into `fulfillment_jobs` inside the **same transaction**.
4. `COMMIT`.
5. Only after commit succeeds, send `basicAck(tag, false)`.

```mermaid
flowchart TD
    A["Receive delivery\nmanual ack"] --> B{"INSERT inbox inside transaction"}
    B -->|"New event"| C["INSERT/UPDATE business data"]
    C --> D["COMMIT"]
    B -->|"Unique conflict"| E{"Existing eventId\nsame meaning?"}
    E -->|"Yes"| F["Do not re-apply business effect"]
    E -->|"No"| G["Contract collision\nquarantine + alert"]
    D --> H["basicAck(tag,false)"]
    F --> H
```

**Atomicity is essential:** if the inbox insert runs in one transaction and the business job write in another, a crash in between leaves a "processed" marker even though the business work never happened. Subsequent redeliveries will see the inbox row and wrongly skip it. Both the marker and the DB side effect must commit together.

### 5.3 Why `SELECT` Then `INSERT` Is Not Enough

```text
Consumer A: SELECT processed_events WHERE event_id='evt-001' → none
Consumer B: SELECT processed_events WHERE event_id='evt-001' → none
Consumer A: creates job
Consumer B: creates job
```

Without a unique constraint/atomic insert or strict isolation, two workers can both observe "not yet processed" and produce duplicate side effects. Rely on the `PRIMARY KEY` and transactions to resolve races, never an in-memory `HashSet`.

### 5.4 Same ID with Different Payload Is a Special Case

If `evt-001` was already processed for `order-A`, yet a later redelivery or publish carries `evt-001` with `order-B`, you must not blindly treat it as a "safe duplicate." That signals a producer bug or an event-ID contract violation; reject/quarantine it, log safely, and reconcile rather than silently ACKing and losing a business operation.

### 5.5 Deduplication Scope Across Multiple Subscribers

One event may flow to Billing, Fulfillment, and Analytics queues. If all three services share a single processed-events table, keying solely on `eventId` causes the second service to see the first service's marker and skip its own work. Key by `(handler_name, event_id)` or keep separate databases per consumer group/handler.

## 6. Understanding ACK/NACK Mechanics Inside the Failure Window

### 6.1 ACKing a Delivery on the Right Channel

```java
long tag = delivery.getEnvelope().getDeliveryTag();
businessService.commitTransaction(eventId);
channel.basicAck(tag, false);
```

- `tag` is valid only on the **channel that received this delivery**.
- `multiple=false` ACKs only that single delivery.
- `multiple=true` ACKs all outstanding deliveries on the channel up through `tag`, risking early ACKs for uncommitted work under concurrent/out-of-order processing.
- ACKing on the wrong channel, double-ACKing a tag, or ACKing a nonexistent tag can trigger `406 PRECONDITION_FAILED` and cause the broker to close the channel.
- When a channel closes, any other unACKed deliveries on that channel can be requeued.

```java
// Wrong if tag 7 has not committed while tag 8 committed:
channel.basicAck(8, true);  // Can also ACK tag 7.

// For tag 8 individually:
channel.basicAck(8, false);
```

### 6.2 Why NACK and Reject Need Clear Policies

```java
// Transient failure: request requeue (can redeliver very fast).
channel.basicNack(tag, false, true);

// Permanent failure: do not requeue.
channel.basicReject(tag, false);

// Do not requeue multiple deliveries with careful scope:
channel.basicNack(tag, false, false);
```

In `basicNack(tag, multiple, requeue)`, the second parameter controls delivery range and the third controls requeue. `basicReject(tag, requeue)` handles a single delivery only.

**Caution:** repeating `requeue=true` immediately when the DB is down or JSON is malformed creates a tight redelivery loop, saturating CPU/network and quickly exhausting retry counts or quorum delivery limits. Design retries with backoff, caps, and DLQ. With `requeue=false`, messages route to a DLQ only when the source queue has a valid DLX and binding with appropriate forwarding semantics; never assume every setup stores dead letters reliably.

### 6.3 Auto-Ack Hides the Unacked Window Without Solving Business Reliability

```java
channel.basicConsume(queueName, true, deliveryCallback, cancelCallback);
```

With `autoAck=true`, the broker marks delivery finished upon dispatch without waiting for business commit. A consumer crash before commit can lose tasks. **Never** enable `autoAck` merely to make dashboards show `Unacked=0`.

Spring `AcknowledgeMode.AUTO` **is not** Java Client `autoAck=true`: Spring `AUTO` normally ACKs after the listener completes successfully; Spring `NONE` is what maps to broker no-ack.

### 6.4 Delivery Acknowledgement Timeout and Prefetch

```java
channel.basicQos(5);
```

In RabbitMQ, prefetch (defaulting to `global=false`) limits Unacked deliveries **per consumer**, not a global cap of 5 across the whole app. A consumer holding a message for several minutes can hit the broker's **consumer delivery acknowledgement timeout**; RabbitMQ can close the channel and requeue the unACKed delivery.

On systems with slow DBs, multiple handlers, or high HTTP latency, raising prefetch indefinitely simply inflates in-flight work and redelivery spikes on crash. Measure processing time, transaction latency, DB pool capacity, channel lifetime, and concurrency limits.

## 7. Disconnects, Retries, and the `redelivered` Flag

When a channel/connection closes with unACKed deliveries, the broker can return them to the queue and redeliver. Example:

```text
Message M, eventId=evt-001
  Delivery #1: channel A, tag=5,  redelivered=false
  Database COMMIT ✅
  Connection A drops before ACK
  Delivery #2: channel B, tag=1,  redelivered=true (possible)
  Inbox already has evt-001 → skip job creation → ACK tag=1 on B
```

Do not rely solely on `delivery.getEnvelope().isRedeliver()` to decide whether to process:

- `redelivered=true` indicates the broker previously attempted delivery per broker semantics; it does not tell you whether the database committed.
- `redelivered=false` **does not prove** the consumer never saw the event: a publisher may retry and emit two independent publishes with the same event ID (after losing a publisher confirm), and both deliveries can carry `false`.
- This flag is not a durable identity; **`eventId` + transactional unique constraints** are what protect side effects.

### 7.1 When the Broker Closes the Channel on an ACK Error

If a consumer ACKs an already-settled or nonexistent tag, the broker can send `channel.close(406 PRECONDITION_FAILED)`. Other unACKed deliveries on that channel may then be requeued. Thus a single ACK bug can trigger redelivery of already-committed messages. This is another reason to avoid `multiple=true` unless all prior deliveries in range are proven committed.

### 7.2 Connection Loss and Consumer Timeout Can Overlap

If a consumer holds a delivery past the timeout, the broker may close the channel while the business logic is still executing. The old worker can still commit to the DB even after the message was redelivered to another worker, creating a **race between two workers**. Unique constraints and transactions must handle concurrent execution, not merely sequential restarts.

### 7.3 Publisher Confirms and Consumer ACKs Are Two Separate Layers

A producer may receive a publisher confirm ACK (broker handled publish) while the consumer disconnects before ACKing. Consumer-side redelivery **does not revoke the publisher confirm**. Conversely, a producer losing a confirm and retrying can generate two independent publishes; the consumer must still be idempotent. Both duplicate sources can happen simultaneously.

## 8. When Business Includes External Services: Guarantee Scope Changes

If a consumer writes only to one relational DB, `processed_events + business change` can share one transaction. If the consumer writes to a DB and also calls a payment HTTP API or sends email, a single database transaction **does not** span the external system's side effects.

```mermaid
flowchart LR
    Q[("RabbitMQ")] --> C["Consumer"]
    C --> DB[("Local DB")]
    C --> API["External API\npayment/shipping"]
    C -.->|"consumer ACK"| Q
```

### 8.1 HTTP Timeout After the Provider Already Committed

```text
Consumer calls POST /shipping (Idempotency-Key=evt-001:ship)
Provider creates shipment successfully
HTTP response is lost
Consumer gets timeout → outcome UNKNOWN
RabbitMQ unACKed → redelivery
New consumer retries the same operation
```

If retried with a new key, the provider can create **two shipments**. Use stable idempotency keys, status-query APIs, or reconciliation. Never infer from an HTTP timeout that the provider definitely did nothing.

### 8.2 Durable Handoff via Inbox/Outbox

Instead of holding a delivery Unacked across a slow HTTP workflow:

1. Consumer receives the event.
2. One DB transaction writes inbox `eventId` and outbox intent `create-shipment`.
3. **COMMIT** both.
4. Consumer **ACKs RabbitMQ**.
5. Another worker claims `PENDING` outbox rows, calls the external API with a fixed operation ID, and updates `DONE`/`NEEDS_REVIEW` or schedules retries.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Local DB
    participant W as Outbox worker
    participant API as External service
    Q->>C: Deliver eventId=evt-001
    C->>DB: BEGIN, insert inbox + outbox intent
    DB-->>C: COMMIT succeeded
    C-->>Q: basic.ack
    W->>DB: Claim PENDING outbox
    W->>API: POST with stable Idempotency-Key
    API-->>W: Terminal result or UNKNOWN
    W->>DB: DONE / retry / NEEDS_REVIEW
```

**ACKing before HTTP in this design is not ACKing before doing anything**: responsibility moved into **durable storage** backed by workers, retries, and monitoring. Merely doing `executor.submit` into RAM and ACKing loses tasks on crash and is not a durable handoff.

### 8.3 When Are Sagas / Compensation Needed?

When multiple side effects cannot share one transaction (saving order, creating shipment, charging card, sending email), use a workflow/saga persisting durable state and compensation steps (cancel shipment / refund) when needed. Compensation also needs retries and idempotency, and is not an atomic rollback. ACKing RabbitMQ after committing a durable workflow step **does not** mean the entire saga finished.

### 8.4 Do Quorum Queues Eliminate the Commit–ACK Window?

No. Quorum queues use replication/consensus to strengthen message fault tolerance per their semantics, yet the broker **cannot observe** DB or HTTP provider transactions. The DB can still commit while the ACK fails to reach the broker; duplicate processing still must be handled on the consumer. Quorum `delivery-limit` can also bound poison-message redeliveries, so configure DLX and monitoring accordingly.

**Foundational conclusion:** the failure window between business processing and acknowledgement arises from **two systems lacking a shared atomic commit**. Proper ordering, stable event IDs, and idempotency are complementary pieces; none can be skipped just because RabbitMQ has confirms or durable queues enabled.

## 9. Hands-On Lab: Simulating the Exact COMMIT → ACK Window with Java and H2

The lab below uses **RabbitMQ Java Client 5.x**, **Java 17+**, **Maven**, and a **file-backed H2** database. H2 persists state across separate Java invocations, letting us prove a job committed during a prior run even when the consumer disconnects before ACKing.

### 9.1 Purpose and Boundaries

Modes:

| Mode | Action | What to observe |
|---|---|---|
| `setup` | Create direct exchange, source queue, DLX/DLQ, and two H2 tables | Lab queue and DB persist without wiping old data automatically. |
| `publish <eventId> <orderId>` | Publish event with fixed ID, `mandatory` + publisher confirms enabled | Message sits in Ready when no consumer runs. |
| `receive-ack` | Manual receive, transaction commits inbox + business job, then ACK | One job commits and message leaves queue. |
| `receive-hold` | Commits then waits for Enter before ACK | DB holds the job while queue remains Unacked. |
| `receive-noack` | Commits then **intentionally skips ACK**, closes channel | Broker requeues delivery; later run sees duplicate. |
| `receive-rollback` | Intentionally rolls back before commit, no ACK, closes channel | No new job; message can still redeliver. |
| `publish-invalid` | Sends malformed schema payload to test reject | Consumer rejects without requeue; message enters DLQ if routable. |
| `inspect` | Prints Ready/consumer counts and H2 row counts | Database and queue metrics reflect two separate systems. |

**Use a lab environment** at `127.0.0.1:5672` or a test broker you administer, with an account holding configure/read/write permissions on the target vhost. All resource names in code begin with `lab.guarantees.006`. Never target production queues, purge real queues, or use real customer order data.

### 9.2 Project Structure and `pom.xml`

```text
rabbitmq-ack-window-lab/
├── pom.xml
└── src/main/java/demo/AckWindowLab.java
```

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-ack-window-lab</artifactId>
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

Versions are illustrative for API demonstration; real projects should use managed versions and BOMs checked for security and broker compatibility. This lesson does not require running Maven/tests against the module repository being authored.

### 9.3 Java Source — Topology, Parsing, and DB

Place sections `9.3`, `9.4`, and `9.5` consecutively inside **a single file `src/main/java/demo/AckWindowLab.java`**. The first snippet opens the class and the last closes it.

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AckWindowLab {

    private static final String EXCHANGE =
            "lab.guarantees.006.events";
    private static final String ROUTING_KEY = "job.created";
    private static final String QUEUE =
            "lab.guarantees.006.jobs.q";

    private static final String DLX =
            "lab.guarantees.006.dlx";
    private static final String DLQ =
            "lab.guarantees.006.invalid.q";

    private static final String JDBC_URL =
            "jdbc:h2:file:./ack-window-lab-db";

    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String HANDLER = "fulfillment-lab";

    private record Event(String eventId, String orderId) {}

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory newFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);
        return cf;
    }

    private static java.sql.Connection openDb() throws SQLException {
        return DriverManager.getConnection(JDBC_URL, "sa", "");
    }

    private static void setupDb() throws SQLException {
        try (java.sql.Connection db = openDb();
             Statement s = db.createStatement()) {
            s.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events (
                        handler_name VARCHAR(80) NOT NULL,
                        event_id VARCHAR(120) NOT NULL,
                        order_id VARCHAR(120) NOT NULL,
                        processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY(handler_name, event_id)
                    )
                    """);
            s.execute("""
                    CREATE TABLE IF NOT EXISTS business_jobs (
                        handler_name VARCHAR(80) NOT NULL,
                        event_id VARCHAR(120) NOT NULL,
                        order_id VARCHAR(120) NOT NULL,
                        PRIMARY KEY(handler_name, event_id)
                    )
                    """);
        }
    }

    private static void setupTopology(Channel channel)
            throws Exception {
        channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);

        channel.queueDeclare(
                DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, "invalid");

        channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "invalid")
        );
        channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

        System.out.println("Topology ready: " + QUEUE);
    }

    private static String requiredText(
            JsonNode json, String field) {
        JsonNode value = json.get(field);
        if (value == null || !value.isTextual()
                || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing/invalid " + field);
        }
        return value.asText();
    }

    private static Event parse(byte[] bytes)
            throws JsonProcessingException {
        JsonNode json = JSON.readTree(
                new String(bytes, StandardCharsets.UTF_8));
        if (json == null || !json.isObject()) {
            throw new IllegalArgumentException(
                    "Expected JSON object");
        }

        if (!"lab.job.created".equals(
                requiredText(json, "eventType"))) {
            throw new IllegalArgumentException("Wrong eventType");
        }

        JsonNode version = json.get("schemaVersion");
        if (version == null || !version.canConvertToInt()
                || version.asInt() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion");
        }

        String eventId = requiredText(json, "eventId");
        String orderId = requiredText(json, "orderId");
        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !orderId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    "Invalid eventId/orderId format");
        }
        return new Event(eventId, orderId);
    }

    private static String lookupOrder(
            String table, String eventId) throws SQLException {
        // table is an internal constant, NEVER derived from external input.
        try (java.sql.Connection db = openDb();
             PreparedStatement ps = db.prepareStatement(
                    "SELECT order_id FROM " + table
                    + " WHERE handler_name=? AND event_id=?")) {
            ps.setString(1, HANDLER);
            ps.setString(2, eventId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // true: created new business job, false: already committed earlier.
    private static boolean commitOnce(Event event)
            throws SQLException {

        try (java.sql.Connection db = openDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox =
                        db.prepareStatement("""
                            INSERT INTO processed_events
                                (handler_name, event_id, order_id)
                            VALUES (?, ?, ?)
                            """)) {
                    inbox.setString(1, HANDLER);
                    inbox.setString(2, event.eventId());
                    inbox.setString(3, event.orderId());
                    inbox.executeUpdate();
                }

                try (PreparedStatement job =
                        db.prepareStatement("""
                            INSERT INTO business_jobs
                                (handler_name, event_id, order_id)
                            VALUES (?, ?, ?)
                            """)) {
                    job.setString(1, HANDLER);
                    job.setString(2, event.eventId());
                    job.setString(3, event.orderId());
                    job.executeUpdate();
                }

                db.commit(); // Commit BEFORE code sends AMQP ACK.
                return true;

            } catch (SQLException failure) {
                db.rollback();

                if ("23505".equals(failure.getSQLState())) {
                    String oldInbox = lookupOrder(
                            "processed_events", event.eventId());
                    String oldJob = lookupOrder(
                            "business_jobs", event.eventId());

                    if (event.orderId().equals(oldInbox)
                            && event.orderId().equals(oldJob)) {
                        return false; // Event already processed successfully.
                    }

                    if (oldInbox != null || oldJob != null) {
                        throw new IllegalArgumentException(
                            "eventId conflict or incomplete business data");
                    }
                }
                throw failure;
            }
        }
    }

    private static void simulateRollback(Event event)
            throws SQLException {
        try (java.sql.Connection db = openDb()) {
            db.setAutoCommit(false);

            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO processed_events
                        (handler_name, event_id, order_id)
                    VALUES (?, ?, ?)
                    """)) {
                ps.setString(1, HANDLER);
                ps.setString(2, event.eventId());
                ps.setString(3, event.orderId());
                ps.executeUpdate();
                System.out.println(
                        "Inserted inbox marker but NOT committed");
                db.rollback();
                System.out.println(
                        "ROLLBACK completed; no AMQP ACK will be sent");
            } catch (SQLException failure) {
                db.rollback();
                throw failure;
            }
        }
    }
```

**Why must both tables share the same transaction?** If only `processed_events` were inserted and committed before creating `business_jobs`, a crash in between would make redeliveries falsely treat the event as "already processed" even though the job was never created. Inside `commitOnce`, both inserts **commit together or roll back together**.

**Why use file-backed H2?** So business/processed state **persists across subsequent Java runs**. Replacing H2 with an in-memory `HashSet` cannot prove idempotent handling of redeliveries after restarts.

### 9.4 Java Source Continued — Publish and Processing Windows

**Paste this section immediately after `simulateRollback`, still inside class `AckWindowLab`:**

```java
    private static void publish(
            Channel channel, String eventId, String orderId,
            boolean invalid) throws Exception {

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !orderId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    "IDs must be stable alphanumeric lab identifiers");
        }

        byte[] body = invalid
                ? "{bad-json".getBytes(StandardCharsets.UTF_8)
                : JSON.writeValueAsBytes(Map.of(
                      "eventId", eventId,
                      "eventType", "lab.job.created",
                      "schemaVersion", 1,
                      "orderId", orderId
                  ));

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        // Lab publishes only one message on this channel.
        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(returnedMessage -> {
            returned.set(true);
            System.err.println("[BASIC.RETURN] "
                    + returnedMessage.getReplyCode() + " "
                    + returnedMessage.getReplyText());
        });

        channel.confirmSelect();
        channel.basicPublish(
                EXCHANGE, ROUTING_KEY, true, properties, body);
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            throw new IllegalStateException(
                    "Unroutable message; check topology");
        }
        System.out.println("PUBLISHED eventId=" + eventId);
    }

    private static void receiveOne(
            Channel channel, String mode) throws Exception {

        // basic.get only used to hold one Unacked delivery cleanly.
        // Production should use basic.consume / @RabbitListener.
        GetResponse response = channel.basicGet(QUEUE, false);
        if (response == null) {
            System.out.println("Queue has no READY messages");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();
        System.out.println("Delivery tag=" + tag);
        System.out.println("Redelivered="
                + response.getEnvelope().isRedeliver());

        try {
            Event event = parse(response.getBody());

            if (mode.equals("receive-rollback")) {
                // Transaction rolls back, no ACK → requeues when
                // channel closes via try-with-resources in main.
                simulateRollback(event);
                return;
            }

            boolean newlyCommitted = commitOnce(event);
            System.out.println(
                    "DB COMMIT complete; new job? " + newlyCommitted);
            System.out.println("Event ID=" + event.eventId());

            if (mode.equals("receive-noack")) {
                System.out.println(
                    "Deliberately skip ACK after COMMIT. "
                    + "Closing channel will requeue delivery.");
                return;
            }

            if (mode.equals("receive-hold")) {
                System.out.println(
                    "DB committed, message is still UNACKED.");
                System.out.println(
                    "Inspect UI/CLI. Press Enter to ACK, "
                    + "or Ctrl+C to simulate crash before ACK.");

                int ch = System.in.read();
                if (ch < 0) {
                    System.out.println(
                        "No interactive stdin; leave unacknowledged");
                    return;
                }
            }

            // CORRECT: business already committed, or previously
            // processed with the same ID and payload.
            channel.basicAck(tag, false);
            System.out.println("ACK sent after DB COMMIT");

        } catch (JsonProcessingException | IllegalArgumentException e) {
            System.err.println(
                    "Permanent/invalid message: " + e.getMessage());
            // Lab queue has DLX and binding to DLQ.
            channel.basicReject(tag, false);

        } catch (SQLException e) {
            System.err.println(
                    "DB failure; do not ACK: " + e.getMessage());
            // Run exits, channel closes, and broker requeues.
            // Production needs bounded retry/backoff.
        }
    }

    private static void inspect(Channel channel) throws Exception {
        AMQP.Queue.DeclareOk primary =
                channel.queueDeclarePassive(QUEUE);
        AMQP.Queue.DeclareOk dead =
                channel.queueDeclarePassive(DLQ);

        System.out.println(
                "MAIN ready=" + primary.getMessageCount()
                + ", consumer subscriptions="
                + primary.getConsumerCount());
        System.out.println(
                "DLQ ready=" + dead.getMessageCount());
        System.out.println(
                "Unacked / Total: inspect Management UI, CLI or API");

        try (java.sql.Connection db = openDb();
             Statement s = db.createStatement()) {

            try (ResultSet rs = s.executeQuery(
                    "SELECT COUNT(*) FROM processed_events")) {
                rs.next();
                System.out.println(
                        "processed_events rows=" + rs.getInt(1));
            }

            try (ResultSet rs = s.executeQuery(
                    "SELECT COUNT(*) FROM business_jobs")) {
                rs.next();
                System.out.println(
                        "business_jobs rows=" + rs.getInt(1));
            }

            try (ResultSet rs = s.executeQuery("""
                    SELECT event_id, order_id FROM business_jobs
                    ORDER BY event_id
                    """)) {
                while (rs.next()) {
                    System.out.println(
                            "COMMITTED eventId=" + rs.getString(1)
                            + " orderId=" + rs.getString(2));
                }
            }
        }
    }
```

**Key branches:**

- `receive-rollback` **skips** `commitOnce`, only attempts an insert then rolls back in H2 without ACKing; closing the channel lets the broker redeliver.
- `receive-noack` **COMMITs** and deliberately skips calling `basicAck`; when the method returns, the channel closes. This is a **deterministic** way to expose the failure window in a lab without shutting down RabbitMQ.
- `receive-hold` creates a pause so you can observe `Unacked=1` while the DB already holds the job. Pressing Ctrl+C before Enter simulates a process crash, allowing the broker to redeliver once connection close is detected.
- `receive-ack` COMMITs and then ACKs. If the event ID already committed earlier with the same `orderId`, it creates no new job and still ACKs the current delivery.
- `publish-invalid` sends malformed JSON; the consumer calls `basicReject(tag,false)` and the message enters the DLQ per declared lab topology.

### 9.5 Final Java Source — Command-Line and Class Closing

```java
    private static void usage() {
        System.out.println("""
                Usage:
                  AckWindowLab setup
                  AckWindowLab publish <eventId> <orderId>
                  AckWindowLab publish-invalid
                  AckWindowLab receive-ack
                  AckWindowLab receive-hold
                  AckWindowLab receive-noack
                  AckWindowLab receive-rollback
                  AckWindowLab inspect
                """);
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            usage();
            return;
        }

        String mode = args[0];

        if (mode.equals("publish")) {
            if (args.length != 3) {
                usage();
                return;
            }
        } else if (args.length != 1) {
            usage();
            return;
        }

        // Create lab DB schema if needed. Do not delete old data.
        setupDb();

        try (Connection connection = newFactory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "setup" -> setupTopology(channel);

                case "publish" ->
                        publish(channel, args[1], args[2], false);

                case "publish-invalid" ->
                        publish(channel, "evt-invalid-demo",
                                "order-invalid-demo", true);

                case "receive-ack",
                     "receive-hold",
                     "receive-noack",
                     "receive-rollback" ->
                        receiveOne(channel, mode);

                case "inspect" -> inspect(channel);

                default -> usage();
            }
        }
    }
}
```

**Prerequisites before running:** `setup` must declare the topology. Subsequent modes **do not** recreate exchanges/queues if setup was skipped; publishing to a nonexistent exchange causes RabbitMQ to close the channel with `404 NOT_FOUND`. Never declare demo resources in production.

**Operational warning:** production implementations must handle channel/connection shutdowns, transient DB failures, invalid event policies, delayed retries, and concurrent consumers. The lab code intentionally runs one step per invocation to observe state transitions cleanly and is not an HA production template.

## 10. Running the Lab Across the Failure Windows

### 10.1 Connection Configuration

By default the code connects to `127.0.0.1:5672`, vhost `/`, user `guest`. RabbitMQ usually restricts `guest` to loopback connections; for non-local brokers, create a dedicated lab user with permissions on the target vhost.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**Windows PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

These commands only show terminal input for a lab. In production, use a secret manager, TLS where needed, and never place passwords in source code, command history, or CI logs.

### 10.2 Step A — Create Topology and Publish an Event

From the directory containing `pom.xml`, run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=setup

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-001 order-001"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=inspect
```

**PowerShell:**

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.AckWindowLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.AckWindowLab" "-Dexec.args=publish evt-ack-001 order-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.AckWindowLab" "-Dexec.args=inspect"
```

Assuming the queue started empty with no other consumers, expected output:

```text
MAIN ready=1, consumer subscriptions=0
DLQ ready=0
processed_events rows=0
business_jobs rows=0
```

`inspect` calls `queueDeclarePassive(...).getMessageCount()` to read **Ready**, not Unacked. Use Management UI/CLI/API shown later to inspect Unacked/Total.

### 10.3 Step B — COMMIT Without ACKing

Run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-noack
```

Console output:

```text
Delivery tag=1
Redelivered=false
DB COMMIT complete; new job? true
Event ID=evt-ack-001
Deliberately skip ACK after COMMIT. Closing channel will requeue delivery.
```

`try-with-resources` closes the channel/connection when the process exits. RabbitMQ sees the **unACKed** delivery and requeues it. After broker shutdown cleanup with no competing consumer, you can observe:

```text
MAIN ready=1
processed_events rows=1
business_jobs rows=1
```

**This is the exact failure window we want to prove:** the DB already holds the job, yet the broker still holds the message because ACK never occurred. UnACKed messages can return to Ready or be dispatched right away to another consumer; there is no contradiction in that state.

### 10.4 Step C — Receive the Same Event Again and ACK

Run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-ack
```

Example output:

```text
Delivery tag=1
Redelivered=true
DB COMMIT complete; new job? false
Event ID=evt-ack-001
ACK sent after DB COMMIT
```

Tags can vary by channel; because each run opens a fresh channel, the first delivery tag can be 1 again. **Never use tag numbers to identify events.**

Next:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=inspect
```

Expected:

```text
MAIN ready=0
processed_events rows=1
business_jobs rows=1
COMMITTED eventId=evt-ack-001 orderId=order-001
```

Thanks to `PRIMARY KEY(handler_name,event_id)` and the transaction, redelivery does not create a second job. Even if the process had committed and the second ACK also failed to reach the broker, subsequent reprocessing **remains safe**: consumers continue to see `new job? false`.

### 10.5 Step D — Hold a Delivery Unacked After Commit

Publish a fresh event:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-002 order-002"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-hold
```

When the program prints:

```text
DB COMMIT complete; new job? true
DB committed, message is still UNACKED.
Inspect UI/CLI. Press Enter to ACK, or Ctrl+C to simulate crash before ACK.
```

**Do not press Enter yet.** Open the UI/CLI in another terminal. With one newly held event and no competing deliveries:

```text
Ready=0
Unacked=1
Total=1
business_jobs already has evt-ack-002
```

Press Enter → Java sends `basicAck`; once the broker processes ACK, `Total` drops to 0. Or press Ctrl+C before Enter → the process dies before ACK, RabbitMQ requeues upon detecting connection loss, and a subsequent `receive-ack` sees the event already committed and ACKs without creating a second job.

**Terminal caveat:** `System.in.read()` requires interactive stdin. When running Maven in a tool without interactive stdin, the code detects EOF, **skips ACK**, and closes the channel. Use an interactive terminal or debugger breakpoint to inspect `Unacked`.

### 10.6 Step E — Failure Before COMMIT

To verify the opposite case, use a brand-new event:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-003 order-003"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-rollback
```

Illustrative output:

```text
Inserted inbox marker but NOT committed
ROLLBACK completed; no AMQP ACK will be sent
```

Check H2: **no** job exists for `evt-ack-003`. RabbitMQ can still redeliver the message because it was not ACKed. Running `receive-ack` afterward creates the `evt-ack-003` job and ACKs.

**Difference from Step B:** rollback before COMMIT → no side effect exists; close after COMMIT → side effect already exists, requiring dedupe on redelivery.

### 10.7 Step F — Two Independent Publishes with the Same Event ID

Even without consumer redelivery, a **publisher** can emit the same event twice. On an empty queue with a fresh event ID:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-004 order-004"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-004 order-004"
```

Both publishes can be broker-confirmed, leaving **two independent messages** in the queue. Run `receive-ack` twice: the first creates the job, the second detects the duplicate and skips creating a second job. The second publish's `redelivered` flag **does not have to be true**; it is a separate publish, not a redelivery of the first delivery.

### 10.8 Step G — Invalid Data and DLQ

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=publish-invalid

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-ack
```

The consumer encounters invalid JSON and calls `basicReject(tag, false)`. With the lab DLX and binding intact, the message leaves the main queue and appears in `lab.guarantees.006.invalid.q`. Inspect the DLQ via `inspect` or the Management UI.

**Do not equate reject with retry:** `requeue=false` rejects without returning to the source queue. Delayed/backoff retries or DLQ replay must be designed separately.

### 10.9 Verification Table for a Controlled Run

| Step | RabbitMQ Ready | Unacked | New H2 job | Meaning |
|---|---:|---:|---:|---|
| `publish evt-ack-001` | 1 | 0 | 0 | Message waiting for delivery. |
| `receive-noack` mid-commit (before closing) | 0 | 1 | 1 | DB committed, broker has not received ACK. |
| `receive-noack` finishes and channel closes | Possibly 1 | Possibly 0 | 1 | Broker requeues if unACKed. |
| `receive-ack` after redelivery | 0 | 0 | **0 added** | Duplicate detected and ACKed. |
| `receive-hold` waiting for Enter | 0 | 1 | 1 | Message unACKed despite DB commit. |
| After pressing Enter | 0 | 0 | **0 added** | ACK completes delivery. |
| `receive-rollback` finishes | Possibly 1 | Possibly 0 | **0** | DB rolled back; message still needs processing. |
| `receive-ack` after rollback | 0 | 0 | 1 | Business work commits for the first time. |

These are **illustrative values per independent scenario**, not cumulative totals across all commands in Section 10. Running scenarios sequentially leaves earlier jobs in H2. There is no need to wipe data to "reset counts to 0"; simply check the **increment for the specific event ID**.

## 11. Spring AMQP: Commit via Transaction Proxy, ACK at the Right Moment

Spring AMQP provides `@RabbitListener` and listener containers to manage consumers. The COMMIT → ACK failure window **still exists**, even with annotations, transaction managers, and auto-recovery.

### 11.1 Do Not Confuse ACK Modes

| Mode | Semantics |
|---|---|
| **Java Client `autoAck=true`** | Broker treats delivery as complete upon send, without waiting for business callback. |
| **Spring `AcknowledgeMode.AUTO`** | Listener container ACKs after the listener completes normally per config; **not equivalent** to Java Client `autoAck=true`. |
| **Spring `AcknowledgeMode.MANUAL`** | Application explicitly calls `basicAck`/`basicNack` for the delivery on the corresponding channel. |
| **Spring `AcknowledgeMode.NONE`** | Broker-side no-ack; does not wait for manual ACK. |

We pick `MANUAL` in the example to show precisely where the ACK is sent after DB commit.

### 11.2 `MANUAL` Listener Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualAckConfig {

    @Bean("manualAckAfterCommitFactory")
    public SimpleRabbitListenerContainerFactory listenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        return factory;
    }
}
```

With two consumers, each consumer can hold multiple Unacked deliveries per prefetch (RabbitMQ semantics), so total queue Unacked is **not necessarily** capped at 5. Measure capacity, processing duration, DB pool sizing, and channel acknowledgement timeout.

### 11.3 Business Service with Its Own Transaction

Example below uses **Spring JDBC + PostgreSQL**. `ON CONFLICT` is PostgreSQL syntax, not universal across every SQL database. Assume tables `processed_events` and `business_jobs` exist with primary key `(handler_name,event_id)` as in Section 5.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class FulfillmentService {

    private final JdbcTemplate jdbc;

    public FulfillmentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(String eventId, String orderId) {
        final String handler = "fulfillment";

        int inserted = jdbc.update("""
                INSERT INTO processed_events
                    (handler_name, event_id, order_id)
                VALUES (?, ?, ?)
                ON CONFLICT (handler_name, event_id) DO NOTHING
                """, handler, eventId, orderId);

        if (inserted == 0) {
            String oldOrder = jdbc.queryForObject("""
                    SELECT order_id FROM processed_events
                    WHERE handler_name=? AND event_id=?
                    """, String.class, handler, eventId);

            String oldJobOrder = jdbc.queryForObject("""
                    SELECT order_id FROM business_jobs
                    WHERE handler_name=? AND event_id=?
                    """, String.class, handler, eventId);

            if (!orderId.equals(oldOrder)
                    || !orderId.equals(oldJobOrder)) {
                throw new IllegalArgumentException(
                    "eventId collision or incomplete effect");
            }
            return false;
        }

        jdbc.update("""
                INSERT INTO business_jobs
                    (handler_name, event_id, order_id)
                VALUES (?, ?, ?)
                """, handler, eventId, orderId);

        // @Transactional proxy COMMITs before caller
        // receives normal return from this method.
        return true;
    }
}
```

**Critical constraint:** the `@Transactional` method must be invoked **through a Spring proxy** (typically from another listener bean), not self-invoked within the same class where transaction advice is bypassed. If inserting into `business_jobs` fails, the transaction rolls back the `processed_events` marker too. Hence the caller **only ACKs when `applyOnce` returns normally through the proxy**.

### 11.4 Listener Sending ACK After Service Commit

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class FulfillmentListener {

    private final FulfillmentService business;
    private final ObjectMapper mapper;

    public FulfillmentListener(
            FulfillmentService business, ObjectMapper mapper) {
        this.business = business;
        this.mapper = mapper;
    }

    @RabbitListener(
            queues = "lab.guarantees.006.jobs.q",
            containerFactory = "manualAckAfterCommitFactory")
    public void onDelivery(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            String body = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            JsonNode json = mapper.readTree(body);

            if (json == null || !json.isObject()
                    || !"lab.job.created".equals(
                            json.path("eventType").asText())
                    || json.path("schemaVersion").asInt(-1) != 1) {
                throw new IllegalArgumentException("Invalid schema");
            }

            String eventId = json.path("eventId").asText();
            String orderId = json.path("orderId").asText();
            if (eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing IDs");
            }

            // DB transaction in another bean; returns AFTER COMMIT.
            boolean created = business.applyOnce(eventId, orderId);
            System.out.println("Created job? " + created);

        } catch (JsonProcessingException
                | IllegalArgumentException invalid) {
            // Permanent error: send to DLX/quarantine per contract.
            channel.basicReject(tag, false);
            return;

        } catch (DataAccessException dbFailure) {
            // Illustrative policy: NACK without hot requeue,
            // route to DLQ if topology has a valid DLX.
            // Production needs delayed retry and safe redrive.
            channel.basicNack(tag, false, false);
            return;
        }

        // Only ACK after business.applyOnce COMMITted successfully.
        channel.basicAck(tag, false);
    }
}
```

Real applications must also handle JSON conversion exceptions, non-`DataAccessException` DB errors, channel failures, listener container error handlers, and delayed retries. The code above **chooses DLQ/quarantine** for certain DB failures to avoid hot requeue in the lab; it does **not** retry the DB automatically. That choice must match message criticality, dead-letter reliability, and redrive workflows; do not copy blindly into production.

### 11.5 Why Does `@Transactional` Not Eliminate the Failure Window?

The moment the Spring service commits still differs from the moment the broker receives `basicAck`. If the JVM dies in between, RabbitMQ can redeliver. If a `@Transactional` bean is invoked bypassing the proxy, or if a listener ACKs before the transaction completes, business work can even be lost.

`AcknowledgeMode.AUTO` can fit synchronous listeners with properly configured exception handling and clear service transactions, yet it **still does not** merge RabbitMQ and the database into one atomic transaction.

## 12. Monitoring the Failure Window via UI, CLI, and HTTP API

### 12.1 Management UI

Open RabbitMQ Management UI (typically `http://127.0.0.1:15672`), select the right vhost → **Queues and Streams** → `lab.guarantees.006.jobs.q`.

Relevant metrics:

| Metric | Meaning during experiments |
|---|---|
| **Ready** / `messages_ready` | Messages awaiting delivery. |
| **Unacked** / `messages_unacknowledged` | Deliveries dispatched by broker without ACK yet. |
| **Total** / `messages` | Total backlog in the queue at the moment of observation. |
| **Consumers** | Active `basic.consume` / listener-container subscriptions. `basic.get` creates no persistent subscription, so **Consumers=0** can appear even with `Unacked=1`. |
| **Deliver/Get rate** | Rate at which broker delivers / consumers fetch messages. |
| **Ack rate** | Rate at which broker records consumer ACKs; says nothing about whether DB committed properly. |
| **Redeliver rate** | Redelivery after NACK/requeue/connection failure; not every duplicate publish shows as a redelivery. |
| **Queue type** | Classic/quorum affects storage, replication, and delivery-limit policies. |

### 12.2 CLI on the Broker

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

With container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

While `receive-hold` waits for Enter, you may see:

```text
name                      messages_ready  messages_unacknowledged  messages  consumers
lab.guarantees.006.jobs.q 0               1                        1         0
```

**`Consumers=0` + `Unacked=1` is normal** when using `basic.get`. To see the full picture, inspect H2 `business_jobs` containing the committed row. Polling repeatedly or running another consumer can change Ready/Unacked between snapshots.

### 12.3 HTTP API

Vhost `/` URL-encodes as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.guarantees.006.jobs.q"
```

Abbreviated example fields:

```json
{
  "name": "lab.guarantees.006.jobs.q",
  "vhost": "/",
  "messages_ready": 0,
  "messages_unacknowledged": 1,
  "messages": 1,
  "consumers": 0
}
```

Management HTTP 404/403 are HTTP management API responses; do not confuse them with AMQP channel-level `404 NOT_FOUND`. Remember Management statistics update periodically; correlate using timestamps alongside logs and DB state rather than a single dashboard screenshot.

### 12.4 What Application Metrics Are Needed?

| Metric | Why it matters |
|---|---|
| `consumer_processing_duration_seconds` | Measures delivery-to-commit duration, spotting slow handlers. |
| `consumer_commit_success_total` | Count of committed business transactions, distinct from broker-seen ACKs. |
| `consumer_duplicate_event_total` | Count of redeliveries/duplicate publishes deduplicated by inbox. |
| `consumer_ack_attempt_total` | Count of application ACK calls; **does not** prove broker receipt. |
| `consumer_ack_failure_total` | Client/channel errors during ACK, for investigating closed channels. |
| `consumer_redelivery_total` | Deliveries carrying the `redelivered` flag; does not replace event-ID duplicate counts. |
| `consumer_unacked_current` | In-flight messages awaiting ACK per broker. |
| `consumer_db_tx_rollback_total` | DB rollbacks / deadlocks / timeouts preventing ACK. |
| `consumer_poison_reject_total` | Messages rejected for schema/business invalidity. |
| `consumer_dlq_depth` | Unresolved failure queue backlog. |
| `consumer_oldest_pending_age_seconds` | Age of oldest waiting task, tied to SLA. |

If the consumer calls external services via an outbox, also measure `outbox_pending_total`, `outbox_oldest_pending_age_seconds`, `external_unknown_outcome_total`, and `needs_review_total`. **An empty queue does not prove downstream workflows finished.**

### 12.5 Which Logs Suffice for Reconciliation?

Emit logs/traces with `eventId`, `handlerName`, `messageId` (per contract), vhost, queue, transaction outcome, start/commit timestamps, delivery `redelivered` flag, ACK attempted, channel shutdown code, and retry reason.

**Never** log raw payloads containing sensitive data, card numbers, passwords, or authorization headers. Avoid high-cardinality event IDs as Prometheus labels; keep them in access-controlled, retention-bounded structured logs and traces.

## 13. Diagnosing and Handling Tough Scenarios

| Symptom | Possible cause | Right fix |
|---|---|---|
| DB already has job, yet queue redelivers same event | ACK failed to reach broker after COMMIT; consumer/channel died. | Inbox/dedupe by event ID without creating a second job; ACK new delivery. |
| Job lost despite empty queue | Premature ACK, `autoAck=true`, or app ACKed before COMMIT. | Fix ACK ordering; recover from durable source/outbox/audit if available. |
| Prolonged high Unacked | Slow DB/API, stuck handler, missing ACK/NACK, huge prefetch. | Measure transaction duration, thread pools, DB locks, prefetch, and ack timeout. |
| Ready climbs quickly, Unacked stays low | Consumers stopped or low throughput. | Check consumer subscriptions, queue/vhost, deliver/ack rates, and connection errors. |
| Unacked drops, Ready rises after restart | UnACKed deliveries requeued by broker. | Expect redelivery; verify idempotency instead of blaming the broker. |
| ACK triggers `406 PRECONDITION_FAILED` | Wrong channel/tag, already-settled tag, or unsafe concurrency. | ACK on exact channel with `multiple=false`; govern callback/channel lifecycle. |
| Same `eventId` creates two jobs | Missing unique constraint, or marker and work in separate transactions. | Atomic inbox + business mutation; test concurrent races. |
| Same `eventId` with conflicting payloads | Producer reused ID or schema bug. | Contract collision / quarantine, alert, and reconcile. |
| Continuous NACK requeue, high CPU | Poison message or DB down with hot retry. | Delayed retry, backoff/jitter, attempt caps, and DLQ. |
| Consumer finishes yet ACK hits timeout | Broker closed channel due to ack timeout; handler too slow. | Investigate DB/API latency, prefetch, timeouts; design durable handoff. |
| Rejected message leaves queue yet DLQ stays empty | Broken DLX/binding or failed dead-lettering. | Inspect queue arguments/policies, permissions, target queue, and broker logs. |
| Intermittent network produces two publishes with same event ID | Publisher lost confirm and retried; `redelivered=true` not required. | Publisher outbox + confirms, consumer unique event ID. |
| Consumer retries payment API and double-charges | External timeout left outcome unknown; retried with new key or non-idempotent provider. | Stable idempotency key, status query, reconciliation/saga. |
| Quorum queue drops poison message after several deliveries | Delivery limit per policy/version. | Check delivery count, DLX, and proper replay rules. |
| Queue Ready=0 yet workflow still has pending work | Consumer ACKed after durable handoff into outbox. | Monitor outbox `PENDING`, oldest age, workers, and external results. |

### 13.1 Do Not Classify Every Post-COMMIT Error as "Needs NACK"

When `COMMIT` succeeds and `basicAck` throws due to a lost channel, **never** roll back the DB artificially: the transaction already committed independently. The proper state is "business done, broker delivery outcome unknown." If the broker redelivers, the inbox verifies the event was already handled and ACKs on the **new channel**, rather than trying to resend the old tag.

If other callbacks are concurrently handling messages on that same channel, closing the channel to "reset state" can requeue **many** other in-flight deliveries. Account for redelivery load and manage channel lifecycles carefully.

### 13.2 When Failure Strikes Right at DB COMMIT

A DB client reporting a connection reset may not know whether the DB committed. In that situation, the consumer must read **durable DB state** by event ID / operation ID before repeating non-idempotent side effects. Rely on unique constraints to protect concurrent retries rather than treating every `SQLException` as a guaranteed rollback.

In the H2 lab, `commitOnce` demonstrates transactions with known outcomes. In real systems, handling uncertain outcomes at the database layer must also be part of retry design.

### 13.3 A New Consumer Can Run Concurrently with the Old Worker

A harder scenario than sequential restarts:

1. Worker A received M, is calling the database, and runs slow.
2. Broker hits ACK timeout / closes Worker A's channel and requeues M.
3. Worker B receives M and starts a transaction.
4. Worker A **keeps executing** despite its closed channel; both A and B try to commit for `eventId`.

If using `SELECT not exists` then insert without a unique constraint, both workers create duplicates. With a unique constraint + atomic transaction, only one worker commits the marker/business effect; the other hits the conflict and reads the committed state. **Idempotency must be concurrency-safe**, not merely safe "one consumer at a time."

### 13.4 Retries Also Need Policies Per Error Class

- **Permanent data errors** (unsupported `schemaVersion`, invalid payload): reject/quarantine via a verified DLX.
- **Transient DB errors** (deadlock, timeout, overload): retry **with backoff** and cap, avoiding tight queue loops.
- **Uncertain commit outcome**: query inbox/business DB by stable key before retrying.
- **Broker connection/channel errors**: recover lifecycle; never reuse closed channels or ACK old tags.
- **External API unknown**: query status or retry with the **same idempotency key**; never create a new operation.

Never claim "every failure uses `NACK requeue=true`." Sometimes you must pause consumers, route to delayed retry, quarantine, or manually reconcile depending on the business domain.

## 14. Pre-Production Design and Testing Checklist

### 14.1 Business Processing Checklist

- [ ] Precisely defined *business completed* or *durably handed off*.
- [ ] Consumer uses the right acknowledgement mode; never accidentally `autoAck=true`.
- [ ] ACK sent only **after** transaction / durable handoff succeeds.
- [ ] No early `return` on success path forgets to ACK/NACK indefinitely.
- [ ] Stable `eventId`/operation ID preserved across publish retries and consumer redeliveries.
- [ ] `processed_events` and local side effect written in the **same transaction**.
- [ ] Unique constraint / atomic claim ensures safety when two consumers run concurrently.
- [ ] Conflicting payload under an existing ID is detected and quarantined.
- [ ] ACK uses the exact delivery tag on the receiving channel; `multiple=false` for out-of-order processing.
- [ ] Post-commit errors **do not** artificially roll back committed business work.
- [ ] Never rely on the `redelivered` flag as the sole deduplication guard.

### 14.2 RabbitMQ and Environment Checklist

- [ ] Queue/exchange/binding live in the right vhost with contract queue type and routing key.
- [ ] Producer enables publisher confirms and handles mandatory returns where needed.
- [ ] Consumer prefetch/concurrency sized to throughput and database capacity.
- [ ] Consumer acknowledgement timeout matches real processing durations.
- [ ] Connection/channel shutdowns have clear logging and recovery; never retry ACKs on old channels.
- [ ] Queue durability and persistence/quorum match durability needs without confusing them with exactly-once.
- [ ] Retry/DLX/DLQ/policies are valid, with delays, poison-message caps, and redrive procedures.
- [ ] Monitoring covers Ready, Unacked, redeliveries, duplicate events, transaction successes, DB rollbacks, and outbox backlog.
- [ ] Graceful shutdown waits reasonably for in-flight work, while sudden crashes remain safe.
- [ ] Secret manager, TLS, per-vhost permissions, and log/DLQ retention enforced without leaking PII in event IDs.
- [ ] Staging fault-injection tests cover **after commit before ACK** and **connection loss during commit**.

### 14.3 Matrix-Based Fault-Injection Testing

| Injection point | Expected valid outcome |
|---|---|
| Before DB BEGIN | UnACKed message is redelivered; no side effect exists. |
| After inbox insert, before COMMIT | Entire transaction rolls back; no false "processed" marker. |
| Right before DB COMMIT when DB connection drops | Outcome may be unknown; read back by event ID then retry safely. |
| After DB COMMIT, before ACK | Redelivery may occur, yet business side effect **does not repeat**. |
| After `basicAck` returns, before broker processes frame | Redelivery may occur; consumer remains idempotent. |
| Two consumers process the same ID concurrently | Only one transaction creates effect; concurrent unique conflict handled cleanly. |
| Invalid schema message | Enters DLQ/quarantine or policy classification without hot-looping. |
| Downstream HTTP timeout after side effect | Retries same idempotency key / status query without duplicating effect. |
| Quorum queue leader failover with many Unacked | Recovery/redelivery may occur without producing duplicate effects. |

Every test must record **event ID, queue state, commit state, ACK attempt, redelivery count, and business row count**. Mark PASS only with evidence from both RabbitMQ **and** the database, never from a single UI metric.

## 15. Practice Exercises

### Exercise A — Picking the Right ACK Point

Given:

```java
Delivery delivery = ...;
channel.basicAck(deliveryTag, false);
jdbcTemplate.update("INSERT INTO fulfillment_jobs (...) VALUES (...)");
```

1. Identify the lost-work window.
2. Reorder the operations.
3. Explain why reordering alone still does not prevent duplicates.
4. Add an inbox + unique key + transaction design.

**PASS:** ACK after commit plus idempotency.

### Exercise B — Closing Channel Right After COMMIT

1. `setup` and publish `evt-homework-001`.
2. Run `receive-noack`.
3. Observe H2 holds the job while the message is requeued.
4. Run `receive-ack`.
5. Prove no second job was created and the new delivery is ACKed.

**PASS:** distinguish "message delivered twice" from "business action executed twice."

### Exercise C — Holding Unacked Then Simulating Crash

1. Publish `evt-homework-002`.
2. Run `receive-hold` and wait for `DB COMMIT complete`.
3. Confirm `Unacked=1` via Management UI or CLI.
4. Kill the process with Ctrl+C before pressing Enter.
5. Observe broker requeue/redelivery and confirm H2 adds no duplicate job.

**PASS:** accurately explain the COMMIT → ACK window and redelivery mechanics.

### Exercise D — Failure Before COMMIT

1. Publish `evt-homework-003` with a fresh ID.
2. Run `receive-rollback`.
3. Verify no new marker/job exists for that ID.
4. Run `receive-ack` and observe one new job commits.
5. Compare results with Exercise B.

**PASS:** understand pre-commit rollback and post-commit unACKed state are independent states.

### Exercise E — Two-Consumer Race

Suppose workers A and B simultaneously receive copies of `evt-race-001`. Both see no `processed_events` row at the start.

Describe:

- Why `SELECT` then `INSERT` without a unique constraint is insufficient.
- Which transaction wins with `PRIMARY KEY(handler_name,event_id)`.
- How the losing worker handles the conflict and decides to ACK.
- How to reconcile if the same ID carries mismatched payloads.
- How to test via parallel integration tests against a shared database.

**PASS:** grasp atomic uniqueness and never ACKing before knowing the transaction/dedupe outcome.

### Exercise F — External Service and ACK Boundaries

A consumer must create a shipment via an API whose provider supports idempotency keys and may return an HTTP timeout after creating the shipment.

Compare:

1. Calling HTTP synchronously before ACK using a stable key and status query.
2. Committing inbox + outbox intent before ACK, with a separate worker handling HTTP.
3. The mistake of ACKing after `executor.submit` before durable persistence.

**PASS:** identify timeouts as *unknown outcomes*, place ACK at durable responsibility, and avoid unconditional exactly-once promises.

### Sample Lab Report

```text
Date/time:
RabbitMQ broker/version/vhost:
Exchange, queue, and queue type:
Handler name:
Event ID / order ID:
Consumer mode: basic.get / basic.consume / Spring MANUAL
Prefetch / consumer count:
Before receive: Ready=..., Unacked=..., Total=...
After DB COMMIT, before ACK:
  DB processed_events row=...
  DB business_jobs row=...
  RabbitMQ Ready/Unacked/Total=...
Fault injection action:
  rollback / close without ack / Ctrl+C before ACK / normal ACK
After recovery:
  Redelivery occurred?: ...
  New delivery tag:
  DB business_jobs increment?:
  Duplicate event detected?: ...
  ACK attempt/result:
DLQ/Retry status (if any):
Broker/consumer/DB logs and metric snapshots:
Verdict PASS/FAIL:
```

## 16. Knowledge Self-Check

1. Why are consumer ACK and DB COMMIT not a single atomic transaction by default?
2. Which creates a **lost-work** risk: ACK before COMMIT or COMMIT before ACK?
3. What risk does COMMIT before ACK create on connection loss?
4. If `basicAck` just returned, can you be certain the broker received the ACK?
5. If DB committed yet the broker redelivers, what should the consumer do?
6. Can a delivery tag replace event ID as an idempotency key?
7. Why must the inbox use a unique constraint or atomic insert?
8. Why must the inbox marker and business update share the same transaction?
9. When two workers concurrently process the same event ID, what prevents duplicate jobs?
10. Does `redelivered=false` prove this is a brand-new business event?
11. Does a publisher confirm ACK mean the consumer committed business work?
12. If a publisher retries after a confirm timeout, what duplicate can the consumer receive?
13. Why avoid `basicAck(tag,true)` when earlier deliveries have not finished?
14. If ACKing the wrong channel/tag, how can the broker respond?
15. If DB reports connection loss during COMMIT, can you assume it rolled back?
16. What issue does repeated `basicNack(tag,false,true)` cause?
17. Is Java Client `autoAck` appropriate for payment/fulfillment work queues?
18. Is Spring `AcknowledgeMode.AUTO` the same as Java Client `autoAck=true`?
19. If a consumer hits ack timeout while the old worker keeps running, what race occurs?
20. Do quorum queues eliminate the possibility of duplicate business effects?
21. In an external HTTP timeout scenario, why must the idempotency key stay unchanged?
22. When is it valid to ACK before calling an external HTTP service?
23. Does RabbitMQ `Total=0` prove an external outbox is `DONE`?
24. Why can `basic.get` produce `Unacked=1` while `Consumers=0`?
25. Which evidence items must be recorded when testing the COMMIT → ACK window?

**Suggested answers:** (1) Two independent committing systems. (2) ACK before COMMIT. (3) Redelivery after business work already committed. (4) No, consumer ACK is asynchronous with no per-ack confirmation. (5) Check inbox, skip side effect, ACK new delivery's tag. (6) No, tags are channel-scoped. (7) Prevents multi-consumer races. (8) Separate marker commit can mark done even when business rolls back. (9) Unique constraint + transaction. (10) No, publishers can emit independent duplicate publishes. (11) No. (12) Two publishes carrying the same event ID. (13) May ACK uncommitted messages. (14) `406 PRECONDITION_FAILED` and closes the channel. (15) Not always; reconcile by ID. (16) Hot redelivery loop. (17) No, except workloads tolerating loss. (18) No, Spring `AUTO` ACKs after listener success per config. (19) Two workers concurrently trying to commit the same event. (20) No. (21) Prevents provider from executing the effect twice when the first response was lost. (22) After committing durable inbox/outbox intent for another worker to continue. (23) No. (24) `basic.get` creates no consumer subscription. (25) Event ID, DB state, queue Ready/Unacked, ACK attempt, redelivery, job count, logs.

## 17. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual ACK, auto-ack, delivery tags, negative acknowledgements, and publisher confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — channel/connection failures, recovery, and redelivery possibilities.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basic.consume`, `basic.get`, `basicAck`, and shutdown behavior.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — limiting in-flight/Unacked deliveries.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — consumer lifecycle and acknowledgement timeouts.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — reject/NACK without requeue and dead-letter policies.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limits, and recoverability.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue state, consumers, and rates.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener acknowledgement modes, container lifecycles, Spring transactions, and error handlers.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — idempotent message processing, processed message IDs, and transactions.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — persisting durable intent in a transaction and handling duplicates during relay.

> **Takeaway:** **ACK before COMMIT can lose business work; COMMIT before ACK can trigger redeliveries that are safely handled via idempotency.** Never treat sending `basicAck` as proof the broker received it; combine **unique event ID + transactional inbox/business mutation + right-channel ACK after commit**. For side effects outside the database, add **idempotency keys, transactional outbox/sagas, and reconciliation**. That turns an unavoidable failure window into a recoverable scenario instead of gambling on networks and processes never failing.
