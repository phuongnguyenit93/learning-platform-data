# Manual Acknowledgement After Business Logic Completes

> **Chapter:** Consumer Acknowledgements  
> **Lesson:** Manual Acknowledgement After Business Logic Completes  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, mastering exchanges, queues, bindings, routing, and sending/receiving with Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Learning Objectives

After this lesson, learners can:

1. Accurately explain **manual consumer acknowledgement** in RabbitMQ and why ACK should be sent **after** business logic completes according to defined criteria.
2. Separate three points in time: the broker **delivers the message**, the application **commits the result**, and the broker **receives the ACK**; read Ready, Unacked, and Total metrics.
3. Properly use `basicAck(deliveryTag, false)` on the **right channel** and avoid wrong-channel ACKs, double ACKs, and unsafe `multiple=true`.
4. Classify processing outcomes into success, invalid data, and transient failure; deliberately choose ACK, NACK, reject, retry, or dead-letter.
5. Explain the failure window **commit succeeded but ACK lost** and design an **idempotent** consumer using `eventId`/inbox or unique constraints.
6. Practice Java 17 with RabbitMQ Client, simulated database transactions via file-backed H2, publisher confirms, and a Ctrl+C-before-ACK lab; relate to Spring AMQP's `@RabbitListener`.
7. Configure prefetch, timeouts, monitor Unacked, and plan poison-message handling suitable for operations.

**Acceptance outcome:** an `order.created` event is processed and committed to the database. The message remains in **Unacked** before `basicAck` is called. If the consumer stops after commit but before ACK, the broker can redeliver the message; the consumer checks `eventId` and ACKs without creating extra side effects. A normal successful execution must ACK after the transaction has committed.

> **Central Principle:** *Only acknowledge a delivery once the application has completed the work that the delivery represents.* If multiple business operations are required, clearly define the "completion" and durability condition of each operation. Never ACK just because you read/parsed JSON or want to make Unacked drop on a dashboard.

## 2. What States Does a Message Pass Through?

The producer publishes to an exchange; the exchange routes to a queue via a binding. For one queue:

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X{"Exchange"}
    X --> Q[("orders.created.q")]
    Q --> R["Ready\nnot yet delivered"]
    R -->|"basic.consume / basic.get,\nautoAck=false"| U["Unacked\ndelivered, awaiting processing"]
    U -->|"Business commit done\nbasic.ack"| OK["Leaves queue"]
    U -->|"nack/reject,\nrequeue=true"| R
    U -->|"nack/reject,\nrequeue=false"| D{"DLX if configured"}
    D --> DLQ[("Dead-letter queue\nif routed successfully")]
```

| State | Metric name | Meaning |
|---|---|---|
| **Ready** | `messages_ready` | Message has entered the queue and is currently waiting to be delivered to a consumer. |
| **Unacked** | `messages_unacknowledged` | Broker delivered the message in a mode requiring ACK, but has not yet received final confirmation. |
| **Total** | `messages` | Total messages remaining in the queue; in a consistent snapshot, usually Ready + Unacked. |

Suppose there is only **one message**:

| Milestone | Ready | Unacked | Total |
|---|---:|---:|---:|
| Empty queue | 0 | 0 | 0 |
| Message routed into queue | 1 | 0 | 1 |
| Consumer receives with `autoAck=false` | 0 | 1 | 1 |
| Consumer writes DB done, **not yet ACKed** | 0 | 1 | 1 |
| Broker receives `basic.ack` | 0 | 0 | 0 |
| Or channel closes before ACK | Can return to 1 | Drops to 0 after broker requeues | 1 |

**Easy-to-miss point:** at the moment the DB has committed but ACK has not yet been sent, **the broker still only knows the message is Unacked**. The broker does not inspect database transactions and does not acknowledge messages on the application's behalf.

### 2.1 One Queue with Multiple Consumers

With **competing consumers**, multiple workers subscribe to the same queue to share load. A message is normally delivered to one worker at a time; if a worker dies before ACK, the broker can redeliver to another worker.

A message routed by an exchange into multiple **different queues** produces independent copies: ACKing in `billing.q` does not remove the corresponding message in `audit.q`. Every ACK example in this lesson refers only to the delivery and queue of the **receiving consumer**.

### 2.2 When a Consumer Receives via `basic.get`

`basic.get(queue, false)` fetches a single delivery with manual acknowledgement. It can result in `Unacked=1` while `Consumers=0`, because `basic.get` does not create a long-lived consumer subscription. By contrast, `basic.consume(queue, false, ...)` registers a push consumer and is more appropriate for continuously running applications.

## 3. The "Commit First, ACK Later" Rule

Consider a Fulfillment consumer receiving an order event:

```json
{
  "eventId": "evt-order-1001-created",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "order-1001",
  "occurredAt": "2026-11-28T04:00:00Z"
}
```

The application wants to create a fulfillment preparation job. The safe processing sequence is typically:

1. Receive delivery with `autoAck=false`; broker places the message in **Unacked**.
2. Parse/validate contract: `eventId`, `eventType`, `schemaVersion`, `orderId`, and constraints.
3. Begin **database transaction**.
4. Check/record `eventId` to prevent duplicate processing, **within the same transaction** as creating the fulfillment job.
5. Commit transaction successfully; if transaction rolls back, **do not ACK as success**.
6. Send `basicAck(deliveryTag, false)` on the **exact AMQP channel that received the delivery**.
7. Monitor ACK errors, redeliveries, latency, and unacknowledged message counts.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Business DB
    B->>C: Deliver M(autoAck=false, tag=17)
    Note over B: M is in Unacked
    C->>C: Parse + validate + check eventId
    C->>DB: BEGIN, write inbox + business logic
    DB-->>C: COMMIT succeeded
    C-->>B: basic.ack(tag=17, multiple=false)
    Note over B: M leaves queue
```

### 3.1 What Is Wrong with ACKing Before Transaction Commit?

```text
Receive M → ACK → Write DB → DB error/crash
```

The broker may have already removed M from the queue; if the consumer fails after ACK, **there is no delivery left to redeliver**. Unless the application has separate storage/compensation, the business job risks being lost.

### 3.2 If We Commit First and Then ACK, Does That Guarantee Exactly-Once?

**No.** This is the safer direction against losing work, but there is a window that cannot be eliminated by AMQP ACK alone:

```text
Receive M → DB COMMIT succeeded → network drops before ACK
                                  └→ broker may requeue M
                                      └→ M is delivered again
```

Therefore, the consumer must be designed to be **idempotent**, meaning the same event delivered multiple times does not create unwanted repeated business side effects. The common combination is:

- **At-least-once processing**: retry/redelivery when unacked.
- **Idempotent effects**: unique constraint or **inbox/processed_events** for `eventId`.
- **ACK after commit**: ACK only when there is evidence the business logic completed or was previously processed.

### 3.3 What If One Handler Calls Multiple Systems?

For example, a handler both writes to a DB and sends an email or calls a shipping API. A single DB transaction **does not** automatically encompass HTTP/email side effects.

| Workload | What is required before ACK |
|---|---|
| Writing only to one relational DB | Commit succeeds; handle duplicates via unique key/inbox. |
| Writing DB and publishing a new event | Consider **transactional outbox**: commit business record + outbox in the same DB transaction; another worker publishes events using publisher confirms. |
| Calling downstream HTTP | Send idempotency key/correlation ID; define timeout/unknown-outcome handling and reconciliation. |
| Sending email/notification | Record intent in DB/outbox or use an idempotent API; accept/resolve potential duplicates. |
| Executing payment | Use a transaction ID/idempotency key supported by the payment system; reconcile outcome before ACK, never hot-retry charge commands. |

**"Business logic complete"** must be an observable, verifiable condition, not merely a callback returning without throwing an exception.

## 4. The `basicAck` API and Delivery Tag

With the RabbitMQ Java Client:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

// After business logic completes:
channel.basicAck(tag, false);
```

Signature:

```java
void basicAck(long deliveryTag, boolean multiple) throws IOException;
```

### 4.1 Delivery Tag Differs from Event ID

| Value | Example | Scope and purpose |
|---|---|---|
| **Delivery tag** | `17` | Issued by the broker for a **delivery on one AMQP channel**. Used in `basicAck`/`basicNack`/`basicReject`. |
| `eventId` | `evt-order-1001-created` | Stable business ID across publish retries/redeliveries, used for deduplication and tracing. |
| `messageId` property | `evt-order-1001-created` | Optional publisher metadata; can relate to event ID if clearly agreed upon. |
| Consumer tag | `amq.ctag-...` | Identifier of the `basic.consume` subscription, **not** the tag of a delivery. |

**Do not use delivery tag as a deduplication key** in the DB. After reconnecting, a new channel has a different delivery tag sequence; the same event can be delivered multiple times with different tags. Conversely, do not pass `eventId` to `basicAck` because the API expects the channel's numeric delivery tag.

### 4.2 ACK on the Right Channel

RabbitMQ requires a delivery to be ACKed on **the same channel through which it was sent to the consumer**. If you send a tag on another channel, re-ACK an already settled tag, or ACK a nonexistent tag, the broker can return `406 PRECONDITION_FAILED` for **unknown delivery tag** and close the channel.

```java
// CORRECT: use the channel and tag of this delivery.
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);

// WRONG: take the tag from a delivery on channel A and ACK via channel B.
// channelB.basicAck(tag, false);
```

A channel closed due to an invalid ACK can cause other Unacked deliveries on that channel to be requeued. This generates extra redeliveries and can sometimes amplify the incident.

### 4.3 Meaning of `multiple=false` and `multiple=true`

- `multiple=false` ACKs **one delivery** with the specified tag.
- `multiple=true` ACKs **all unacked deliveries on the channel with tags up to the specified value**, not just one message.

For example, a channel has delivery tags `11`, `12`, `13`, but parallel processing causes message 12 to finish before 11:

```text
Tag 11: processing (NOT done yet)
Tag 12: finished processing
Tag 13: processing

basicAck(12, true)  → UNSAFE:
    ACKs both tag 11 and 12 per the multiple range.
basicAck(12, false) → ACKs only tag 12.
```

In applications with multiple workers/asynchronous callbacks, **prefer `multiple=false`** and manage channels/deliveries clearly. Only use batch ACK when you truly know **every delivery in that range has completed**.

### 4.4 Be Careful with Parallel Processing and Channel Sharing

A RabbitMQ Java Client `Channel` **should not be used concurrently without coordination from multiple threads** for publish/consume/ack operations. If offloading business logic to a thread pool:

- Do not accidentally ACK using a different channel.
- Do not send batch ACKs from tasks that complete out of order.
- Ensure thread-safe channel usage per client recommendations; avoid closing the channel while tasks are still about to ACK.
- Manage prefetch and in-flight pressure according to actual worker count.
- Do not ACK just because you **submitted** a task to an executor; ACK after the task truly commits.

## 5. Classifying Processing Outcomes: ACK, NACK, and Reject

Manual acknowledgement is not simply calling ACK in all cases. The consumer must decide based on the outcome and recoverability.

| Outcome | Example | Appropriate action |
|---|---|---|
| **Processing succeeded** | Created job in DB, transaction committed | `basicAck(tag, false)`. |
| **Previously processed** | `eventId` already exists in inbox/processed_events with the same meaning | Do not create new side effects; **ACK** after confirming duplicate. |
| **Invalid/permanent message** | Malformed JSON schema, unsupported `eventType` | `basicReject(tag, false)` or `basicNack(tag, false, false)`; routes to DLX if configured. |
| **Transient failure** | DB timeout, API `503`, rate limit | Retry **with backoff and bounds**; do not ACK as success while unprocessed. |
| **Unknown downstream outcome** | HTTP timeout after sending a request with side effects | Reconcile via idempotency key/downstream status before deciding to retry or ACK. |
| **Consumer stopped before ACK** | Process crash/channel close | Broker can requeue and redeliver; consumer must be idempotent. |

### 5.1 Rejection API

```java
// Permanent error: do not requeue; can dead-letter if queue has DLX.
channel.basicReject(tag, false);

// Reject one delivery, do not requeue:
channel.basicNack(tag, false, false);

// Request putting message back into queue:
channel.basicNack(tag, false, true);
```

`basicNack(tag, multiple, requeue)` has **three** parameters; do not confuse `multiple` with `requeue`. `basicReject(tag, requeue)` has **two** parameters and does not support multiple.

### 5.2 Why Not Continuous `nack(requeue=true)`?

If a consumer hits a recurring failure and RabbitMQ redelivers immediately, a loop can occur:

```text
Deliver → DB unavailable → NACK requeue=true
   ↑                                |
   └────────────── redeliver ───────┘
```

This wastes CPU, network, and logs, and can trap the consumer on one message forever. For transient failures, design **retry queues/delays** or an application retry mechanism with backoff, maximum attempts, and an eventual DLQ. For permanent errors, never requeue infinitely.

### 5.3 DLX Is Not Safe by Default

The source queue only dead-letters messages rejected/nacked with `requeue=false` if a dead-letter exchange is configured and that exchange routes to a valid destination queue; there can also be forwarding risks depending on queue type and configuration. Do not assert that `basicReject(tag, false)` **guarantees** a message ends up in the DLQ without verifying the topology and forwarding capability.

**Successful ACK does not dead-letter.** Purging a queue, deleting a queue, and consumer ACK also do not automatically move messages to a DLQ.

## 6. ACK, Prefetch, and Consumer Acknowledgement Timeout

### 6.1 Prefetch Caps Unacked Volume

With a `basic.consume` push consumer, setting:

```java
channel.basicQos(10);
```

In RabbitMQ, prefetch in the common `global=false` mode applies **per consumer** (RabbitMQ semantics), limiting the number of unacked deliveries sent to that consumer. For example, a consumer with prefetch=10 can hold up to roughly 10 Unacked; when an ACK frees a slot, the broker can deliver the next Ready message.

| Prefetch | Practical effect | Risk |
|---|---|---|
| `1` | Easy to control number of in-flight messages; useful for long/ordered processing. | Throughput may be low if latency is high. |
| `10` | Keeps multiple deliveries in-flight to reduce broker wait time. | Can increase Unacked; requires sufficient worker/DB capacity. |
| `100` | Fits certain high-throughput workloads after measurement/testing. | Many deliveries to requeue if worker dies, higher memory and recovery cost. |
| `0` | Usually no prefetch limit. | Risk of piling up too many Unacked when consumer is slow. |

**Do not ACK early to free prefetch** if business logic has not committed; instead measure actual processing capacity, optimize concurrency, and bound incoming load.

### 6.2 Why Is Unacked High?

Unacked increases when the broker has delivered messages but the consumer has not ACKed them. Causes can include:

- Slow, locked, or hung DB transactions/HTTP dependencies.
- Consumer missing ACK calls in success/error branches.
- Prefetch too high relative to processable task capacity.
- Many workers holding deliveries simultaneously.
- Client shutting down, broken channel, or acknowledgement timeout.
- Handler receiving a message and waiting on an external operation without timeouts.

When diagnosing, check **Ready, Unacked, Total, consumer count, prefetch, processing duration, ACK rate, redelivery rate, and DB/API metrics**. A single high-Unacked snapshot does not prove a broker bug.

### 6.3 Consumer Delivery Acknowledgement Timeout

RabbitMQ provides a **delivery acknowledgement timeout** to protect the broker when a consumer holds a message unacknowledged for too long, depending on configuration/version. If expired, the broker can close the channel with an exception and requeue unacked deliveries on that channel.

Do not solve this by increasing the timeout infinitely. Determine what the worker is doing, throughput, downstream timeouts, in-flight task count, and a strategy to split long work into smaller steps with durable state.

### 6.4 Manual ACK and Message Ordering

With multiple consumers, large prefetch, and redeliveries, **commit/ACK order** can differ from queue insertion order. To process correctly per aggregate, add sequence numbers, single active consumer, or appropriate partitioning/business-locking strategies. ACKing after commit alone does not guarantee global exactly-once or strict FIFO across all failures.

## 7. Failure Window: Committed, but Broker Has Not Received ACK

This is the most critical scenario in reliability design:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    Q->>A: Deliver eventId=evt-101, tag=5
    Note over Q: M is in Unacked
    A->>DB: BEGIN + check inbox + create fulfillment job
    DB-->>A: COMMIT succeeded
    Note over A,Q: Crash/disconnect before basic.ack
    Q->>Q: Requeue unacked delivery
    Q->>B: Redeliver eventId=evt-101
    B->>DB: Check processed_events(eventId)
    DB-->>B: Already processed, do not create second job
    B-->>Q: basic.ack for new delivery
```

**Correct outcome:** an event can be **delivered twice**, yet create only **one business job**.

### 7.1 Inbox/processed_events Must Share the Same Transaction as Business Logic

Simple DB example:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE fulfillment_jobs (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL
);
```

Workflow:

1. Start DB transaction.
2. Attempt to insert `event_id` into `processed_events` (unique constraint), or perform an equivalent atomic operation.
3. If the event is new, write `fulfillment_jobs` in the **same transaction**.
4. Commit both changes together.
5. If `event_id` already exists and business attributes match, treat the event as processed; do not create a new job.
6. ACK the new delivery **after** the DB state is durable.

**Do not** mark processed and then call an external HTTP API without idempotency/reconciliation: a DB unique key alone only protects side effects within the same transaction.

### 7.2 What Happens If ACK Fails After Commit?

The consumer may throw `IOException` when sending ACK or the channel may close before the ACK reaches the broker. **Do not roll back** an already committed DB transaction just because ACK failed. When the broker redelivers the same event, the consumer uses the `processed_events` marker to skip job creation and ACKs on the **new delivery tag, new channel**.

AMQP's ACK is not a coordinated transaction with the DB. The realistic goal is **at-least-once delivery + idempotent business effects**, not claiming exactly-once from basic APIs alone.

### 7.3 Publisher Confirm Failures and Event Duplicates

Publisher sends M, the broker accepts it but the confirm is lost, and the publisher retries. The queue can end up holding two independent publishes with the **same eventId**. The message's redelivery flag **does not necessarily** indicate a duplicate in this case. Deduplicate by `eventId`, not solely by the `redelivered` flag.

### 7.4 What If Same `eventId` Has a Different Payload?

This is a **contract violation** or producer bug. The consumer should not automatically treat it as a safe duplicate and ACK without detection: reusing the same `eventId` for two business meanings can mask lost data. You can store the aggregate ID/hash or required attributes in the inbox; if the ID was processed but critical content differs, alert/quarantine per policy instead of processing twice.

## 8. Java Lab: Commit Database First, Then ACK Later

This lab creates **a simulated business queue**, a DLQ for invalid data, and a **disk-backed** H2 database to observe a consumer dying after commit but before ACK. This is a **safe experiment on lab data**, not a production payment application.

### 8.1 Scenario to Demonstrate

- **`setup`:** declare queue `lab.ack.after-commit.q` and DLQ; create tables `processed_events` and `fulfillment_jobs`.
- **`publish evt-demo-001`:** publish an `order.created` event with a stable `eventId`.
- **`receive-hold`:** receive the message with manual ACK, commit DB, **wait for Enter before ACK**. While waiting, the queue has **Unacked=1**.
- **Press Enter:** ACK succeeds, queue returns to empty.
- **Or Ctrl+C before Enter:** connection closes before ACK, message is requeued. Run `receive` again: DB shows `eventId` was already processed; no new job is created, then the new delivery is ACKed.
- **`publish-invalid`:** send malformed JSON; consumer rejects without requeue, observable in DLQ.

**Prerequisites:** RabbitMQ AMQP at `127.0.0.1:5672` (or your lab environment), `/` or a dedicated lab vhost, Java 17+, Maven 3.9+, and an account with permission to create exchanges/queues/bindings, publish, and consume. Only use resources prefixed with `lab.ack.`.

### 8.2 Project Structure

```text
rabbitmq-manual-ack-lab/
├── pom.xml
└── src/main/java/demo/ManualAckAfterCommitLab.java
```

**`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-manual-ack-lab</artifactId>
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

Versions are illustrative; in real projects, use dependencies managed under security and broker compatibility policies. The H2 database is used to create **a real transaction in the lab**; production environments may use PostgreSQL/MySQL or another store, while applying the corresponding transaction and uniqueness principles.

### 8.3 Code for `ManualAckAfterCommitLab.java`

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
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ManualAckAfterCommitLab {

    private static final String QUEUE = "lab.ack.after-commit.q";
    private static final String DLX = "lab.ack.after-commit.dlx";
    private static final String DLQ = "lab.ack.after-commit.dead.q";
    private static final String DEAD_KEY = "invalid";

    // H2 stored on disk in project directory, preserving results across JVM restarts.
    private static final String JDBC_URL = "jdbc:h2:file:./lab-ack-db";
    private static final ObjectMapper JSON = new ObjectMapper();

    private record OrderEvent(String eventId, String orderId) {}

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        return factory;
    }

    private static java.sql.Connection openDb() throws SQLException {
        return DriverManager.getConnection(JDBC_URL, "sa", "");
    }

    private static void setupDb() throws SQLException {
        try (java.sql.Connection db = openDb();
             Statement statement = db.createStatement()) {
            statement.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL,
                      processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """);
            statement.execute("""
                    CREATE TABLE IF NOT EXISTS fulfillment_jobs (
                      event_id VARCHAR(120) PRIMARY KEY,
                      order_id VARCHAR(120) NOT NULL
                    )
                    """);
        }
    }

    private static void setupQueue(Channel channel) throws Exception {
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, DEAD_KEY);

        channel.queueDeclare(
                QUEUE,
                true,   // durable queue
                false,  // non-exclusive
                false,  // not auto-delete
                Map.of(
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", DEAD_KEY)
        );
    }

    private static byte[] validBody(String eventId) {
        String json = """
                {"eventId":"%s",
                 "eventType":"order.created",
                 "schemaVersion":1,
                 "orderId":"order-1001"}
                """.formatted(eventId);
        return json.getBytes(StandardCharsets.UTF_8);
    }

    private static AMQP.BasicProperties props(String eventId) {
        return new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2) // persistent message
                .messageId(eventId)
                .type("order.created")
                .build();
    }

    private static void publish(
            Channel channel, String eventId, boolean invalid)
            throws Exception {

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException("Invalid event ID");
        }

        byte[] bytes = invalid
                ? "{broken-json".getBytes(StandardCharsets.UTF_8)
                : validBody(eventId);

        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(reply -> {
            returned.set(true);
            System.err.println("UNROUTABLE: "
                    + reply.getReplyText());
        });

        channel.confirmSelect();
        channel.basicPublish(
                "", // default exchange, routing key is queue name
                QUEUE,
                true, // mandatory
                props(eventId),
                bytes
        );
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            throw new IllegalStateException(
                    "Broker confirmed an unroutable message");
        }
        System.out.println("Published eventId=" + eventId);
    }

    private static String requiredText(JsonNode node, String key) {
        JsonNode value = node.get(key);
        if (value == null || !value.isTextual()
                || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing/invalid " + key);
        }
        return value.asText();
    }

    private static OrderEvent parse(byte[] body)
            throws JsonProcessingException {

        JsonNode node = JSON.readTree(body);
        if (node == null || !node.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        if (!"order.created".equals(
                requiredText(node, "eventType"))) {
            throw new IllegalArgumentException(
                    "Unexpected eventType");
        }

        JsonNode version = node.get("schemaVersion");
        if (version == null || !version.canConvertToInt()
                || version.asInt() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion");
        }

        String eventId = requiredText(node, "eventId");
        String orderId = requiredText(node, "orderId");

        if (eventId.length() > 120 || orderId.length() > 120) {
            throw new IllegalArgumentException("ID exceeds DB limit");
        }
        return new OrderEvent(eventId, orderId);
    }

    private static String lookupCommittedOrder(String eventId)
            throws SQLException {

        try (java.sql.Connection db = openDb();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT order_id FROM processed_events"
                     + " WHERE event_id = ?")) {

            ps.setString(1, eventId);
            try (ResultSet result = ps.executeQuery()) {
                return result.next()
                        ? result.getString("order_id") : null;
            }
        }
    }

    // Transaction includes BOTH inbox marker and business logic.
    // true: created job; false: same eventId was already processed previously.
    private static boolean commitBusiness(OrderEvent event)
            throws SQLException {

        try (java.sql.Connection db = openDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox = db.prepareStatement(
                        "INSERT INTO processed_events"
                        + "(event_id, order_id) VALUES (?, ?)")) {
                    inbox.setString(1, event.eventId());
                    inbox.setString(2, event.orderId());
                    inbox.executeUpdate();
                }

                try (PreparedStatement job = db.prepareStatement(
                        "INSERT INTO fulfillment_jobs"
                        + "(event_id, order_id) VALUES (?, ?)")) {
                    job.setString(1, event.eventId());
                    job.setString(2, event.orderId());
                    job.executeUpdate();
                }

                db.commit(); // Return for ACK only after COMMIT completes.
                return true;

            } catch (SQLException failure) {
                db.rollback();

                // SQLState 23505 = unique constraint violation (H2).
                // When a previous worker committed the same eventId,
                // treat as duplicate if orderId also matches.
                if ("23505".equals(failure.getSQLState())) {
                    String previousOrder =
                            lookupCommittedOrder(event.eventId());

                    if (event.orderId().equals(previousOrder)) {
                        return false; // Already processed, do not create job again.
                    }

                    if (previousOrder != null) {
                        throw new IllegalArgumentException(
                                "Same eventId but different orderId");
                    }
                }
                throw failure;
            }
        }
    }

    private static void receive(Channel channel, boolean hold)
            throws Exception {

        // basic.get provides a predictable single delivery for learning Unacked.
        // In production, use basic.consume / @RabbitListener.
        GetResponse response = channel.basicGet(QUEUE, false);

        if (response == null) {
            System.out.println("No READY message");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();

        System.out.println("DeliveryTag=" + tag);
        System.out.println("Redelivered="
                + response.getEnvelope().isRedeliver());

        try {
            OrderEvent event = parse(response.getBody());

            boolean newlyProcessed = commitBusiness(event);
            System.out.println(
                    "DB COMMIT finished. New job? " + newlyProcessed);
            System.out.println("Event ID=" + event.eventId());

            if (hold) {
                System.out.println(
                        "Message is UNACKED. Observe queue now.");
                System.out.println(
                        "Press Enter to ACK; Ctrl+C before Enter "
                        + "to simulate crash after DB COMMIT.");
                System.in.read();
            }

            // ACK only after transaction COMMITTED or eventId was
            // found already committed with the same meaning.
            channel.basicAck(tag, false);
            System.out.println("ACK sent after DB COMMIT");

        } catch (JsonProcessingException | IllegalArgumentException e) {
            System.err.println(
                    "Permanent/invalid message: " + e.getMessage());
            // DLX is declared with binding to the lab DLQ.
            channel.basicReject(tag, false);

        } catch (SQLException e) {
            System.err.println(
                    "Database failure; do NOT ACK: " + e.getMessage());
            // Do not ACK. try-with-resources in main closes the channel,
            // and the broker will requeue the unacked delivery on exit.
            // Production: delayed bounded retry, never hot-loop.
        }
    }

    private static void inspect(Channel channel) throws Exception {
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(QUEUE);
        System.out.println("Ready=" + info.getMessageCount());
        System.out.println("Consumers=" + info.getConsumerCount());
        System.out.println(
                "Use UI/CLI/API to inspect Unacked and Total");

        try (java.sql.Connection db = openDb();
             Statement statement = db.createStatement();
             ResultSet result = statement.executeQuery(
                     "SELECT COUNT(*) FROM fulfillment_jobs")) {
            if (result.next()) {
                System.out.println(
                        "Committed fulfillment jobs=" + result.getInt(1));
            }
        }
    }

    private static void usage() {
        System.out.println(
                "Usage: ManualAckAfterCommitLab "
                + "setup|publish [eventId]|publish-invalid|"
                + "receive|receive-hold|inspect");
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];
        if (!(mode.equals("setup")
                || mode.equals("publish")
                || mode.equals("publish-invalid")
                || mode.equals("receive")
                || mode.equals("receive-hold")
                || mode.equals("inspect"))) {
            usage();
            return;
        }

        if (args.length == 2 && !mode.equals("publish")) {
            usage();
            return;
        }

        try (Connection amqp = factory().newConnection();
             Channel channel = amqp.createChannel()) {

            if (mode.equals("inspect")) {
                // Do not auto-create queue if only inspecting.
                inspect(channel);
                return;
            }

            setupQueue(channel);

            if (mode.equals("setup")) {
                setupDb();
                System.out.println("Lab topology + DB ready");
                return;
            }

            if (mode.equals("publish")) {
                String eventId = args.length == 2
                        ? args[1] : UUID.randomUUID().toString();
                publish(channel, eventId, false);
                return;
            }

            if (mode.equals("publish-invalid")) {
                publish(channel, UUID.randomUUID().toString(), true);
                return;
            }

            setupDb();
            receive(channel, mode.equals("receive-hold"));
        }
    }
}
```

### 8.4 Explaining How the Code Ensures Commit Before ACK

The key point lies in the `receive` method:

```java
OrderEvent event = parse(response.getBody());
boolean newlyProcessed = commitBusiness(event); // DB COMMIT here
channel.basicAck(tag, false);                    // ACK AFTER commit
```

`commitBusiness` executes **two INSERT statements** in the same transaction:

1. Insert `event_id` into `processed_events` (marking the event as processed).
2. Create a row in `fulfillment_jobs` (the demo's business side effect).
3. Commit both; on failure, roll back.
4. If the insert hits unique constraint `23505` and the DB already has the **same eventId + orderId**, treat it as a duplicate without creating a second job; the consumer can still ACK.

The `processed_events` and `fulfillment_jobs` tables in H2 are stored in file `./lab-ack-db`. Thus, when you stop the JVM and restart it, the "processed event" marker **is not lost with the process** like an in-memory `HashSet`.

**Academic caveat:** file-embedded H2 is only a practice DB and does not replace an HA/transactional database in a real system. With multiple workers across multiple machines, use a shared database and unique constraints; if complex concurrency collisions/timeouts arise, define explicit DB error classification policies.

### 8.5 Error Handling Rules in the Code

- **Invalid JSON/schema:** reject `requeue=false`. The lab queue has a DLX routing to `lab.ack.after-commit.dead.q`; inspect the actual DLQ instead of assuming every dead-letter is saved successfully.
- **Transient DB failure:** the code **does not ACK** and exits the run; closing the channel leads to requeue. Do not implement this pattern as a hot retry loop, because production needs backoff, retry quotas, and a DLQ mechanism.
- **Duplicate committed event ID:** do not create a second `fulfillment_jobs` row; ACK after confirming with the DB.
- **ACK exception after commit:** the DB transaction is already durable; if the broker redelivers, the `processed_events` logic prevents duplicate side effects.

### 8.6 Step-by-Step Execution

**Bash:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=setup

mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args="publish evt-demo-001"

mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=receive-hold
```

**Windows PowerShell:**

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.ManualAckAfterCommitLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.ManualAckAfterCommitLab" "-Dexec.args=publish evt-demo-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.ManualAckAfterCommitLab" "-Dexec.args=receive-hold"
```

In a loopback lab environment, the code defaults to `guest/guest`. If the broker uses a separate user, set environment variables as follows:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

With PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Do not use `guest` for remote connections; by default RabbitMQ restricts this account to loopback. For production, use a secret manager/TLS and vhost-scoped credentials.

**Checking while `receive-hold` waits for Enter:** assuming the queue was previously empty and only one message was published:

| Milestone | Ready | Unacked | Total | DB jobs |
|---|---:|---:|---:|---:|
| After `setup`, before publish | 0 | 0 | 0 | 0 |
| After `publish evt-demo-001` | 1 | 0 | 1 | 0 |
| After consumer committed and waiting for Enter | 0 | 1 | 1 | **1** |
| After Enter and broker receives ACK | 0 | 0 | 0 | **1** |

You can open another terminal and run `inspect` to check **Ready** and committed DB jobs. The Management UI/CLI shows **Unacked**. In the lab, `basic.get` creates no consumer subscription, so `Consumers` may still be **0** while Unacked equals 1.

### 8.7 Simulating a Crash After Commit but Before ACK

To verify idempotency:

1. In a clean lab environment, run `setup` and `publish evt-demo-002`.
2. Run `receive-hold` in an interactive terminal; wait for the console to print **`DB COMMIT finished`** and the Enter prompt.
3. **Do not press Enter.** Stop the process with Ctrl+C. This simulates the broker not receiving ACK despite DB commit.
4. Once the broker detects the closed connection/channel, the unacked message is requeued. The queue may show `Ready=1, Unacked=0` (with no other consumers).
5. Run `receive` to fetch the redelivered message. `commitBusiness` hits the unique event ID, confirms the same order ID, prints **`New job? false`**, and sends ACK.
6. Run `inspect` and observe that the job count **did not increase** upon redelivery.

Note that if you processed other events in the DB beforehand, the total job count may exceed 1. Compare the **increment** and event ID rather than expecting an always-empty database file. Do not delete the H2 file containing data you need to prove duplicate history.

**If your Maven runner environment does not forward interactive stdin** to pause `receive-hold`, use a terminal that properly supports stdin or place a breakpoint/use a debugger in the lab code; do not replace `System.in.read()` with a fixed sleep and treat timing outcomes as guaranteed.

### 8.8 Testing Duplicate Publish Independent of Redelivery

To show that **the publisher can also produce two messages with the same event ID**, when the queue is empty run twice:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args="publish evt-demo-003"
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args="publish evt-demo-003"
```

With no consumers, `Ready` rises by 2. Run `receive` twice. The first creates the job (if event ID is unprocessed); the second prints `New job? false` and ACKs. These are **two separate publishes**, not necessarily carrying the `redelivered` flag on the second receive; idempotency still works thanks to the stable `eventId`.

### 8.9 Invalid Schema Messages and DLQ

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=publish-invalid
mvn -q compile exec:java -Dexec.mainClass=demo.ManualAckAfterCommitLab -Dexec.args=receive
```

The consumer encounters malformed JSON and calls `basicReject(tag, false)`. If the lab DLX and binding work, the message leaves `lab.ack.after-commit.q` and appears in `lab.ack.after-commit.dead.q`.

**Do not confuse:** this is a **permanent** error classified for dead-lettering; it does not prove an automatic retry system exists. DB errors in the demo are handled by not ACKing and closing the channel; production systems must build a retry mechanism with delay/backoff and clear limits.

## 9. Manual Acknowledgement in a `basic.consume` Consumer

`basic.get` works well for observing a single delivery in a lab. Real applications normally use a **push consumer** with `basic.consume`:

```java
channel.basicQos(5);  // Max 5 unacked deliveries per consumer in common mode.

channel.basicConsume(
        "lab.ack.after-commit.q",
        false, // manual ACK
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                OrderEvent event = parse(delivery.getBody());

                // A business service commits the transaction here:
                // commitBusiness(event) must truly return AFTER COMMIT.
                boolean newlyProcessed = commitBusiness(event);

                System.out.println(
                        "Committed; new job=" + newlyProcessed);
                channel.basicAck(tag, false);

            } catch (JsonProcessingException | IllegalArgumentException e) {
                // Invalid data, do not requeue infinitely.
                channel.basicReject(tag, false);

            } catch (SQLException e) {
                // Illustrative example: route DB error to investigation flow
                // because the lab queue has a DLX configured.
                // Production needs a retry flow with backoff and bounds.
                channel.basicNack(tag, false, false);
            }
        },
        consumerTag ->
                System.out.println("Cancelled: " + consumerTag)
);
```

This is an **illustrative snippet** to replace the lab's `basic.get` section, reusing `OrderEvent`, `parse`, and `commitBusiness` inside `ManualAckAfterCommitLab`. Those methods/record are `private` in the full example; if placing the consumer in another class, create a service/DTO with appropriate visibility.

Points to note:

- `autoAck=false` makes the broker wait for acknowledgement.
- ACK is sent only **after** `commitBusiness`.
- If valid but the DB already processed the event previously, the service returns a duplicate result; the consumer still ACKs that delivery.
- Invalid JSON is rejected without requeue, per the lab's DLX topology.
- For transient DB errors, the example **chooses to send to the DLQ** to avoid hot requeues, not automatic retries. Real applications need retry queues with TTL/delay or application-level retry with backoff, attempt limits, and unknown-outcome handling.
- Consumer callbacks may be invoked on threads managed by the Java Client. When processing takes long or requires concurrency, follow Channel usage rules, ACK the right delivery tag, and coordinate graceful shutdown.
- Never call `basicAck(tag, true)` unless earlier deliveries are guaranteed to have committed.

**A common mistake:** writing code that receives a message and submits it to an executor:

```java
executor.submit(() -> processBusiness(body));
channel.basicAck(tag, false); // WRONG: task was only submitted, not committed.
```

If the worker pool shuts down or the task fails before committing, the broker has already received the ACK and cannot redeliver. For asynchronous processing, use futures/callbacks after transaction completion, ensuring ACK is executed safely on the right channel while managing in-flight tasks and channel lifecycle.

## 10. Spring AMQP: `AcknowledgeMode.MANUAL` After Commit

Spring Boot commonly uses `@RabbitListener` with a listener container. Here are two frequently confused concepts:

| Mode | ACK semantics |
|---|---|
| RabbitMQ Java Client `basicConsume(queue, true, ...)` | **AMQP Auto ACK**: broker does not wait for callback completion. |
| Spring `AcknowledgeMode.AUTO` | **Container ACKs after listener completes successfully**; can have Unacked during processing. |
| Spring `AcknowledgeMode.MANUAL` | **Application sends `basicAck`/`basicNack` itself** on the delivery's channel. |
| Spring `AcknowledgeMode.NONE` | Listener uses no-ack semantics with broker; does not wait for manual ACK. |

**Spring's `AUTO` is not the RabbitMQ Java Client's `autoAck=true`**. If you want direct control over "commit first, then ACK," choose `MANUAL` and write explicit ACK logic.

### 10.1 Configuring a MANUAL Listener Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerManualAckConfig {

    @Bean("businessManualAckFactory")
    public SimpleRabbitListenerContainerFactory manualFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }
}
```

With this factory bean, Spring only manages listener registration/lifecycle. **Business code must settle every delivery**: ACK, NACK, reject, or handle errors via an intentionally configured container policy.

### 10.2 Separating the Transactional Service from the Listener

The following example uses **Spring JDBC and PostgreSQL** with the two tables from section 7.1. The `ON CONFLICT` clause is PostgreSQL syntax, **not universal SQL across all databases**:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderBusinessService {

    private final JdbcTemplate jdbc;

    public OrderBusinessService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void commitOnce(String eventId, String orderId) {
        // PostgreSQL: unique(event_id) ensures event is processed only once.
        int inserted = jdbc.update("""
                INSERT INTO processed_events(event_id, order_id)
                VALUES (?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """, eventId, orderId);

        if (inserted == 0) {
            String previous = jdbc.queryForObject(
                    "SELECT order_id FROM processed_events WHERE event_id = ?",
                    String.class, eventId);

            if (!orderId.equals(previous)) {
                throw new IllegalArgumentException(
                        "eventId reused with different orderId");
            }
            return; // Duplicate already committed; do not create new job.
        }

        jdbc.update("""
                INSERT INTO fulfillment_jobs(event_id, order_id)
                VALUES (?, ?)
                """, eventId, orderId);

        // Transaction interceptor COMMITS after method returns.
        // Listener ACKs only when @Transactional proxy returns cleanly.
    }
}
```

This single transaction atomically records the processed marker and the business job. If inserting the job fails, the transaction rolls back the event ID marker as well. If a redelivery carries the same event ID, the unique constraint prevents creating a duplicate job.

**Important:** the `@Transactional` method must be invoked through a **Spring-managed proxy**, not self-invoked within the same bean where transaction advice would be bypassed. Injecting `commitOnce` into a listener in a separate bean is an appropriate approach.

### 10.3 Listener ACKs After Service Transaction Succeeds

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class OrderManualAckListener {

    private final OrderBusinessService business;
    private final ObjectMapper json;

    public OrderManualAckListener(
            OrderBusinessService business,
            ObjectMapper json) {
        this.business = business;
        this.json = json;
    }

    @RabbitListener(
            queues = "lab.ack.after-commit.q",
            containerFactory = "businessManualAckFactory")
    public void onDelivery(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            JsonNode root = json.readTree(message.getBody());
            if (root == null
                    || !"order.created".equals(
                            root.path("eventType").asText())
                    || root.path("schemaVersion").asInt(-1) != 1) {
                throw new IllegalArgumentException("Invalid event");
            }

            String eventId = root.path("eventId").asText();
            String orderId = root.path("orderId").asText();
            if (eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing IDs");
            }

            // Separate @Transactional bean: commits successfully
            // before the next line executes.
            business.commitOnce(eventId, orderId);
            channel.basicAck(tag, false);

        } catch (com.fasterxml.jackson.core.JsonProcessingException
                | IllegalArgumentException invalid) {
            // Malformed message: DLX if configured and routable.
            channel.basicReject(tag, false);

        } catch (DataAccessException temporaryDbFailure) {
            // Example chooses quarantine/DLQ instead of hot requeue.
            // Production should replace with delayed retry with bounded attempts.
            channel.basicNack(tag, false, false);
        }
    }
}
```

**Key takeaway on transaction boundaries:** `@Transactional` sits on a separate service; when the `commitOnce` proxy method returns normally, the transaction interceptor has already handled the commit before the listener sends ACK. If commit throws an exception, the listener must not ACK as success.

**Sample code limitations:** this is an example illustrating manual ACK semantics, assuming `processed_events` and `fulfillment_jobs` share the same PostgreSQL datasource, `ObjectMapper`/`JdbcTemplate` beans are configured, and queue topology is owned/declared by an appropriate component. Cases where the transaction throws an error other than `DataAccessException` or an ACK/channel error occurs require listener-container-level error handling/monitoring. Do not treat this snippet as a complete production retry suite.

### 10.4 When to Use Spring AUTO Instead of MANUAL?

If the listener processes synchronously with a clear transaction boundary and you want the container to manage ACK after a successful callback, `AcknowledgeMode.AUTO` can reduce boilerplate. However, you must configure error handlers, default requeue, retry advice, and DLQ to prevent poison loops. This lesson uses `MANUAL` so you understand and control the exact moment of ACK after commit.

**Do not turn on Spring `AcknowledgeMode.NONE` or Java `autoAck=true` just to make Unacked zero** if the system requires preserving orders/tasks.

## 11. Observing ACK State via UI, CLI, and HTTP API

### 11.1 Management UI

When running the `receive-hold` lab, open RabbitMQ Management UI (usually `http://127.0.0.1:15672`) → **Queues and Streams** → `lab.ack.after-commit.q`.

Observe:

- **Ready:** messages waiting for broker delivery; after `publish`, may be 1.
- **Unacked:** messages delivered where the broker has not received ACK; while `receive-hold` waits for Enter, may be 1.
- **Total:** total backlog; at the milestone above, 1.
- **Consumers:** the lab uses `basic.get`, so this **can be 0 even with Unacked=1**. `basic.get` is not a long-lived consumer subscription.
- **Rates:** publish, deliver/get, ack, redeliver. The ACK rate only increases after ACK; do not infer from Ready dropping that business logic is finished.

If a message is rejected and DLX is configured as in the lab, also inspect `lab.ack.after-commit.dead.q`. Dead-lettering and retrying are two distinct behaviors; seeing DLQ grow does not prove the message was retried.

### 11.2 Broker CLI

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

If running RabbitMQ in Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Example:

```text
name                            messages_ready messages_unacknowledged messages consumers
lab.ack.after-commit.q          0              1                       1        0
lab.ack.after-commit.dead.q     0              0                       0        0
```

This is the state while H2 **has committed** but Java has not yet sent ACK. Actual figures depend on other messages/consumers, statistics refresh intervals, and queue policies.

### 11.3 Management HTTP API

Vhost `/` must be URL-encoded as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.ack.after-commit.q"
```

The JSON fields to compare are `messages_ready`, `messages_unacknowledged`, `messages`, and `consumers`. Abbreviated example:

```json
{
  "messages_ready": 0,
  "messages_unacknowledged": 1,
  "messages": 1,
  "consumers": 0
}
```

Management UI/API updates periodically, so do not take one dashboard snapshot and conclude an ACK was lost. Combine with Java logs, DB state, channel shutdowns, and the timing when the broker recorded ACK.

### 11.4 Each Kind of Problem Has an Indicator

| Symptom | Potentially related to | Investigate first |
|---|---|---|
| Ready grows fast, Unacked low | Consumer not running or low throughput | Consumer count, bindings, deliver rate, backlog age. |
| Ready low, Unacked high for long | Consumer holding deliveries unacked | Processing time, DB locks, prefetch, ACK timeout, missing ACK. |
| Unacked rises then Ready rises again after restart | Channel/connection closed, messages requeued | Shutdown logs, redeliveries, idempotency records. |
| Ready drops and Unacked drops to 0 | Could be consumer ACK, auto-ack, TTL/overflow/purge | Check ACK rate/consumer mode and policies. |
| DLQ grows | Reject/NACK without requeue, TTL, or delivery limit | `x-death` headers, error logs, retry policy, DLQ retention. |
| DB committed but queue remains Unacked | ACK not sent/received | Check where ACK is sent, channel, processing confirmation, connection state. |
| Created two jobs for one `eventId` | Non-atomic dedupe or side effects outside transaction | Unique constraints, transactions, inbox/outbox, concurrency tests. |

## 12. Security, Quorum Queues, and Long-Term Operations

Manual ACK protects the job delivery process, yet **does not replace** other reliability mechanisms:

- **Durable queue + persistent message + publisher confirms:** helps handle the publisher side safely per queue type/broker conditions. Does not prove the consumer finished business work.
- **Classic/quorum queues:** both provide manual ACK; quorum queues add Raft-based replication and delivery-limit when configured/supported. A quorum queue does not make DB transactions and AMQP ACKs atomic.
- **Retry/DLX:** a consumer can NACK or reject a message; it only reaches a DLQ if the queue has a DLX configured with a valid route and dead-lettering actually succeeds.
- **Prefetch/concurrency:** limit in-flight deliveries according to consumer/DB capacity, especially since a connection failure can force many unacked messages to be redelivered.
- **Monitoring:** measure Ready/Unacked, consumer count, ack/redelivery rates, processing duration, DB/outbox backlog, DLQ, and broker memory/disk alarms.
- **Vhost/permissions:** publisher has write permission on the exchange, consumer has read on the queue; topology provisioning components need scoped configure rights. Apply least privilege and secure connections/TLS.
- **Sensitive data:** do not put PII/secrets in routing keys, event IDs, logs, or DLQs unnecessarily; manage DLQ retention/read access separately.

If the business has strict RPO/RTO requirements, test single-node loss, consumer restarts, database timeouts, and deliberate replays. Do not infer that enabling quorum, publisher confirms, and manual ACK suffices for **end-to-end exactly-once**.

## 13. Common Bugs and How to Fix Them

| Mistake | Why it is dangerous | Remediation |
|---|---|---|
| ACK immediately on receiving message | Process crash after ACK loses the chance to redeliver work. | Process/commit business logic before ACK. |
| ACK after parsing JSON but before DB write | Successful parsing is not business completion. | Place ACK after transaction commit. |
| Using `autoAck=true` to reduce Unacked | Broker does not wait for business success. | Manual ACK or Spring AUTO with proper error handling. |
| Using `deliveryTag` as dedupe key | Tag only exists within channel scope and changes on redelivery. | Store stable `eventId`/DB unique key. |
| ACKing with another channel or double-ACKing | Can trigger `406 PRECONDITION_FAILED`, closing channel and requeuing other deliveries. | Keep the right channel/tag and state. |
| `basicAck(tag, true)` during parallel processing | May ACK uncommitted deliveries too. | Use `multiple=false` unless certain the entire range is finished. |
| ACK after submitting task to a thread pool | Task hasn't run/committed yet, risk of losing work. | ACK from completion after commit, manage thread-safely. |
| Marking `processed_events` while writing business logic outside transaction | Marker can commit before side effect actually succeeds. | Put marker + DB side effect in same transaction; use outbox for external systems. |
| No unique constraint on `eventId` | Two workers can both check "not processed" and both produce results. | Transaction + unique constraint/atomic insert. |
| Not checking payload when event ID duplicates | Event ID reused with different content may be masked. | Compare key attributes/aggregate ID, quarantine on conflict. |
| Infinite NACK `requeue=true` when DB is down | Hot redelivery spikes CPU/logs without solving the failure. | Delayed/backoff retry, attempt limits, DLQ, and circuit breaker when needed. |
| Believing `basicReject(tag,false)` guarantees DLQ storage | DLX/binding may be missing or forwarding may fail. | Verify DLX, destination queue, dead-letter reliability, and monitoring. |
| Treating publisher confirm as consumer ACK | Both sides confirm different stages. | Track publish confirmations and consumer processing separately. |
| Shutting down a consumer holding many Unacked without a plan | Burst of redeliveries, duplicate processing, load spike. | Graceful shutdown, lower prefetch if needed, idempotency, and capacity plan. |

## 14. Practice Exercises

### Exercise A — Proving ACK After Commit

1. Create the lab queue and send `evt-demo-101`.
2. Run `receive-hold`, wait for **`DB COMMIT finished`**.
3. Verify H2 has one fulfillment job and the queue shows **Unacked=1**.
4. Press Enter to ACK.
5. Observe the queue returning to Total=0.

**PASS:** ACK is only called after a successful commit; while waiting, the message remains in the Unacked state.

### Exercise B — Crash in the Commit–ACK Window

1. Send `evt-demo-102` and run `receive-hold`.
2. Once DB has committed, **Ctrl+C before Enter**.
3. Verify the broker requeues the unacked delivery.
4. Run `receive`, observe **`New job? false`**, then ACK the new delivery.
5. Confirm no extra job is generated for the same `eventId`.

**PASS:** the message can be redelivered, yet the business side effect executes only once.

### Exercise C — Distinguishing Transient and Permanent Errors

1. Send invalid-schema JSON using `publish-invalid`.
2. Run `receive`; verify the consumer rejects without requeue.
3. Verify DLQ `lab.ack.after-commit.dead.q` holds the message when DLX routes successfully.
4. Assume the DB temporarily goes down; explain why you neither ACK nor NACK-requeue immediately in an infinite loop.

**PASS:** can classify errors, explain how to design bounded retries, and understand not all NACKs are safe.

### Exercise D — ACKing the Right Delivery Tag

Suppose a channel receives delivery tags 11, 12, 13; only tag 12 finished processing:

- Predict the consequence of `basicAck(12, true)`.
- Give the correct ACK call for only tag 12.
- Explain why using another channel to ACK tag 12 is wrong.
- If unsure whether tag 11 committed, what must be done with that message?

**PASS:** answers `basicAck(12, false)`, knows `multiple=true` can ACK unfinished tag 11 as well.

### Exercise E — Spring Manual ACK

1. Configure listener factory `AcknowledgeMode.MANUAL` with prefetch=5.
2. Invoke a `@Transactional` service via another bean, performing idempotency insert and business logic.
3. Only ACK when the service transaction returns cleanly.
4. Design invalid-JSON and unavailable-database branches; state how they reject/quarantine or retry.
5. Contrast with Spring `AUTO` and Java Client `autoAck=true`.

**PASS:** does not confuse container-managed ACK after callback with broker no-ack.

### Lab Report Template

```text
Timestamp:
RabbitMQ version / node / vhost:
Queue: lab.ack.after-commit.q
Queue type:
Event ID:
Before receive: Ready=..., Unacked=..., Total=...
After DB COMMIT, before ACK:
  Ready=..., Unacked=..., Total=...
  processed_events has event ID?: Yes/No
  fulfillment_jobs for same event ID?: Yes/No
Action: Enter ACK / Ctrl+C / Reject invalid
After processing/recovery:
  Ready=..., Unacked=..., Total=...
  Extra jobs created after redelivery:
Delivery tag (attempt 1):
Delivery tag (attempt 2 if any):
Redelivered flag (if any):
DLQ depth:
UI/CLI/API/DB/log evidence:
Conclusion PASS/FAIL:
```

## 15. Self-Check Questions

1. Why should manual ACK be sent after the business transaction commits?
2. Is a message delivered to a consumer but not yet ACKed in Ready or Unacked?
3. If DB commit succeeds but the process dies before ACK, what can RabbitMQ do?
4. Why does "commit before ACK" not guarantee end-to-end exactly-once on its own?
5. How do `deliveryTag` and `eventId` differ?
6. How does `basicAck(tag, false)` differ from `basicAck(tag, true)`?
7. What can happen if you ACK on the wrong channel or double-ACK?
8. Why not ACK immediately after `executor.submit` succeeds?
9. Upon seeing the same `eventId` previously processed, how should the consumer handle it?
10. If the `eventId` is the same but `orderId` changed, should you silently ignore it?
11. What is dangerous about `basicNack(tag, false, true)` when a message always fails?
12. Does `basicReject(tag, false)` guarantee the message appears in the DLQ regardless of configuration?
13. Is Spring `AcknowledgeMode.AUTO` equivalent to Java `autoAck=true`?
14. With prefetch=10, how many unacked deliveries can a consumer hold under typical limits?
15. Does a one-off `basic.get` create a long-lived consumer subscription?
16. Does a publisher confirm ACK say the consumer committed business logic?
17. Why is a unique constraint or atomic dedupe operation needed?
18. If a consumer calls an external API with side effects, does our database's unique key protect the external system automatically?
19. Can a quorum queue replace transactions + idempotency?
20. When Unacked rises for a long time, which metrics and logs should be checked?

**Answer hints:** (1) Avoid ACKing and losing unfinished work. (2) Unacked. (3) Requeue/redeliver. (4) ACK can be lost after commit, and duplicate deliveries still happen. (5) Tag is scoped to channel/delivery; event ID persists across retries. (6) One delivery vs multiple deliveries up to tag. (7) Protocol exception closes channel, other deliveries may requeue. (8) Submitting is not committing. (9) Verify already processed and ACK without creating new side effects. (10) No, report contract violation/quarantine. (11) Hot requeue loop. (12) No, depends on DLX/routing/reliability. (13) No. (14) Up to roughly 10 under matching QoS conditions. (15) No. (16) No. (17) Prevents race across multiple workers. (18) No, needs separate idempotency/outbox/reconciliation. (19) No. (20) Prefetch, ACK rate, consumer count, DB/downstream latency, channel timeouts, redeliveries, DLQ, alarms.

## 16. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual acknowledgements, ACK/NACK, delivery tags, publisher confirmations.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — `basic.qos` and unacked delivery counts.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — consumer lifecycle, ACK timeout, client behavior.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — connection failures, redelivery, and delivery guarantees.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — dead-lettering on reject/NACK or TTL/delivery limit.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication and delivery-limit.
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/) — `basic.consume`, `basic.get`, channels, and callbacks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — Ready, Unacked, Total, rates, and resource alarms.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `AcknowledgeMode.MANUAL`, listener containers, transactions, and error handling.

> **Key Takeaway:** **ACK after business logic commits** is the key principle to avoid deleting messages too early. However, the gap between **DB commit** and the **broker receiving ACK** can lead to **redelivery**. Use **transaction + idempotency via event ID**, ACK on the right channel/tag, controlled retries, DLQ, and Unacked monitoring to achieve reliable processing in RabbitMQ.
