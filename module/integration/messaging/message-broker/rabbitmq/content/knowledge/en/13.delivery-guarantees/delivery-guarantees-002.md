# At-Most-Once and At-Least-Once in Practical Application Configuration

## Learning Objectives

After this lesson, you can:

- Distinguish **at-most-once** (may lose messages, does not actively redeliver) and **at-least-once** (retries delivery/processing until acknowledged per policy) across **each boundary** of a RabbitMQ system.
- Explain how `autoAck`/`basicAck`, publisher confirms, `mandatory`/`basic.return`, durable queues, persistent messages, and quorum queues affect message loss and duplicate delivery.
- Analyze **failure windows** during publishing, during consumer processing, and between **DB commit → consumer ACK**; avoid confusing publisher confirms with consumer acknowledgements.
- Configure RabbitMQ Java Client and Spring AMQP for both practical modes; build an **idempotent consumer**, bounded retries, and a recoverable dead-letter setup.
- Choose the appropriate guarantee level per business workload (telemetry, email, invoicing, payments), understand the limits of **"exactly once"** claims, and plan testing/monitoring.

## 1. A Delivery Guarantee Is a Contract, Not a Toggle Flag

In an asynchronous integration system, Order Service emits an event:

```json
{
  "eventId": "evt-1001",
  "eventType": "commerce.order.created.v1",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

The exchange routes the message to the Billing queue; Billing creates an invoice in PostgreSQL. The statement "the message was sent successfully" has at least **four** distinct interpretations:

1. The producer called `basicPublish` successfully on the client side.
2. RabbitMQ acknowledged **publisher confirm** for the publish attempt.
3. The queue delivered the message and received a **consumer ACK**.
4. Billing **committed the invoice** exactly once in the database.

These are **different events**. No single RabbitMQ parameter turns all four boundaries into one distributed transaction.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"basic.publish"| E{"Exchange"}
    E -->|"binding"| Q[("Billing queue")]
    Q -->|"basic.deliver"| C["Billing consumer"]
    C -->|"INSERT + COMMIT"| DB[("Billing DB")]
    E -.->|"publisher confirm<br/>ACK / NACK"| P
    C -.->|"consumer ACK"| Q
```

**In this lesson**, "at-most-once" and "at-least-once" primarily describe the **strategy for sending/receiving and acknowledging deliveries**. Making claims about *business outcomes* requires adding transactions, idempotency, and assumptions about retention and recoverability.

### 1.1. Practical Definitions

| Criterion | At-most-once | At-least-once |
|---|---|---|
| Target semantics | A message is not actively redelivered once treated as done; **may be lost** | A message may be redelivered if unacknowledged; **may duplicate** |
| When consumer dies mid-processing | Message may already have been removed from queue | UnACKed delivery may be returned to queue |
| Default protection against duplicate processing | Fewer consumer redeliveries, **does not prevent duplicate producer publishes** | **Must** prevent duplicates when side effects exist |
| Complexity | Low | Higher: ack, retry, DLQ, idempotency, monitoring |
| Typical choice | Low-value data where sample loss is acceptable | Critical work requiring recovery across failures |
| Guarantees infinite eventual success? | No | **Not automatically**: requires sufficient capacity, retention/retry, and error policies |

**At-most-once does not mean guaranteed processing exactly once.** It allows **0 or 1 times** within a defined scope; messages can be lost. **At-least-once also does not mean "never loses data"** if a queue is deleted, TTL/overflow drops messages, a DLX is missing, or messages are skipped due to application bugs.

### 1.2. Scope Must Be Stated Explicitly

In an architecture review, instead of simply writing "RabbitMQ at-least-once," specify:

- **Producer → broker:** are there publisher confirms, return handling, retries on unknown outcomes, and a durable source to replay from?
- **Broker → queue:** do the queue/bindings exist properly, with durable/persistent settings, quorum replication where needed, and no unwanted TTL/overflow deletion?
- **Queue → consumer:** are manual acks, redelivery handling, and proper prefetch used?
- **Consumer → business outcome:** do transactions and idempotency block duplicate invoices/emails/payments?

An architecture can provide "**at-least-once delivery** to Billing" while achieving "**at-most-once side effect**" if Billing uses a unique constraint/idempotency to prevent duplicate invoice creation. These two statements **do not contradict each other**.

## 2. At-Most-Once on the Consumer: Treat Receipt as Completion

In AMQP 0-9-1, a consumer can register with `autoAck=true` (also known as **automatic acknowledgement / no-ack**):

```java
channel.basicConsume(
        "lab.guarantee.atmost",
        true,             // AMQP automatic acknowledgement
        deliverCallback,
        cancelCallback);
```

When the broker delivers a message in this mode, it **does not wait for the business callback or a `basicAck` from the application**. The callback receives the body and starts processing, yet the JVM may crash before saving the result. The broker **has no outstanding delivery** to resend because the delivery was already considered acknowledged.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Consumer autoAck=true
    participant DB as Database
    Q-->>C: basic.deliver (no-ack)
    Note over Q: Not waiting for manual ACK
    C->>DB: Start writing
    C--xDB: JVM crash before COMMIT
    Note over Q,DB: No redelivery based on pending ACK
```

### 2.1. When Is This Acceptable?

Examples:

- Telemetry samples or UI state updates sent continuously; losing a few samples causes no business harm.
- Updates where the latest value supersedes older ones, with **explicit confirmation** that sample loss is acceptable.
- Experimental collection pipelines measuring trends only, not billing or issuing records.

Do not choose `autoAck=true` merely because the code is shorter or appears faster. No-ack allows the broker to push many deliveries when a consumer slows down; **application-side load limiting** is needed, because prefetch based on outstanding ACKs no longer acts as the same barrier as in manual mode.

### 2.2. What At-Most-Once Does Not Protect Against

- A producer may publish the same event **twice** due to retries or bugs, so two *distinct* messages can still cause duplicates.
- A single publish to a topic/fanout exchange may route to **multiple queues** via bindings; at-most-once does not mean only one copy exists across the entire broker.
- A queue can still be deleted, expire, or exceed limits even before a consumer reads from it.
- If an application ACKs early using **manual ack**, the lost-work effect upon crashing after ACK is **similar** to no-ack even though it technically called `basicAck` manually.

Therefore, describe it accurately: *"The consumer accepts losing an in-flight delivery on crash; redelivery is not used as a recovery mechanism."*

## 3. At-Least-Once on the Consumer: Acknowledge **After** Processing

With `autoAck=false`, RabbitMQ tracks deliveries that are **unACKed**. If the channel or connection closes before the broker receives `basicAck`, those deliveries can be redelivered depending on availability and queue state.

```java
channel.basicQos(10);

channel.basicConsume(
        "lab.guarantee.atleast",
        false,           // manual ack
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            processAndCommit(delivery);   // assumed to commit successfully
            channel.basicAck(tag, false); // ACK after commit
        },
        consumerTag -> System.err.println("Cancelled: " + consumerTag));
```

`processAndCommit` is an **illustrative** business method and must be implemented with transactions/idempotency. If it throws an exception, the callback **never reaches the ACK call**, yet an exception-handling and retry strategy is still required rather than leaving deliveries unacked indefinitely.

### 3.1. Two Opposing Timelines

**Normal processing:**

```text
Broker delivers tag=7
  → consumer validates message
  → INSERT invoice + processed_event
  → DB commits
  → consumer basicAck(7,false)
  → broker completes delivery in this queue
```

**Crash before ACK:**

```text
Broker delivers tag=7
  → consumer writes DB / or is mid-processing
  → JVM or connection fails before ACK
  → broker still considers delivery unacknowledged
  → redelivery (possibly on a different channel, different delivery tag)
  → consumer checks eventId; processes/acks safely
```

### 3.2. ACKing After Commit Can Still Cause Repeated Processing

Suppose the transaction committed, but the `basicAck` packet is lost on the network. The broker does not know the application finished, so it may redeliver the message. **This is not a RabbitMQ design flaw**: the broker cannot observe transactions inside the application's database.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Billing
    participant DB as Billing DB
    Q-->>C: Delivery eventId=evt-1001, tag=7
    C->>DB: Commit invoice + processed-event
    DB-->>C: OK
    C--xQ: basic.ack lost due to connection error
    Q-->>C: Redelivery eventId=evt-1001, new tag
    C->>DB: Check processed-event
    DB-->>C: Already processed
    C->>Q: ACK new delivery, do not create duplicate invoice
```

**At-least-once delivery leads to the requirement for idempotency.** An invoicing application must never skip unique-key protection simply because "the queue is durable" or "quorum already replicates it."

### 3.3. Differences Between ACK, NACK, and Reject

| Consumer action | Meaning | Impact on at-least-once |
|---|---|---|
| `basicAck(tag,false)` | Processed successfully / verified duplicate | Broker finishes delivery |
| `basicNack(tag,false,true)` | Request requeue | May redeliver, **no built-in backoff** |
| `basicReject(tag,true)` | Reject and requeue a single delivery | May redeliver rapidly |
| `basicReject(tag,false)` | Reject without requeue | May dead-letter if configured properly, or be dropped |
| Closing channel/connection with unACKed deliveries | Deliveries lose owning subscription | Broker may requeue/redeliver |

**Do not use `basicNack(...,requeue=true)` indefinitely** on perpetually invalid JSON, as it creates a hot loop and stalls the backlog. At-least-once is meaningful when **transient errors are retried with limits and permanent errors are isolated/investigated**, not when retrying at all costs.

## 4. Not Just ACK: Publisher and Queue Also Determine Message Loss

A consumer using manual ACK **cannot rescue** a message that never reached the queue. To build at-least-once across multiple boundaries, both publisher and broker must be considered.

### 4.1. Publisher Confirms and Unknown State

```java
channel.confirmSelect();
channel.basicPublish(
        "lab.guarantee.events", "commerce.order.created.v1",
        true, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

Here:

- `confirmSelect` enables **publisher confirms** on the channel.
- `waitForConfirmsOrDie` waits for the broker to confirm outstanding publishes.
- **ACK** from the broker does not mean the consumer ACKed, nor does it prove Billing recorded an invoice.
- **Timeout or connection loss** only indicates the publish outcome is **unknown**; the broker may have received the message and the ACK was lost on the return path.

If the producer retries after a timeout, the message may appear **twice**. For at-least-once at the producer, a **stable event ID**, failure-recovery retries, and an idempotent consumer are required.

### 4.2. `mandatory` and `basic.return`: ACK Does Not Guarantee the Right Destination

An exchange that received a publish without a **matching binding** can still produce a publisher confirm ACK. With `mandatory=true`, the broker sends `basic.return` when the message cannot be routed under the applicable mechanism; the publisher must handle **both confirms and returns**.

| Scenario | Confirm | Return when mandatory | Meaning |
|---|---|---|---|
| Binding to Billing queue exists and queue accepts | Usually ACK | No | Accepted by broker per semantics |
| No queue receives it | May still ACK | Yes, if no alternate route exists | Must not be marked as delivered to Billing |
| Exchange name wrong / does not exist | Channel may close `404 NOT_FOUND` | Not a normal NO_ROUTE | Fix topology before retrying |
| Only Notification receives, Billing lacks binding | May ACK | Usually no | **Does not** prove Billing received it |

**Mandatory return only detects that no destination queue matched under the active routing mechanism**, not that the full list of consumer groups is intact. If both Billing and Notification must receive an event, **two separate queues, proper bindings, and topology tests** are required.

### 4.3. Durable Queue, Persistent Message, and Quorum

A `durable=true` queue keeps the queue resource across broker restarts under supported conditions; `deliveryMode=2` requests AMQP **persistent** mode. For critical data, **both durable queues and persistent messages** are normally required alongside publisher confirms.

With a **quorum queue**, messages are replicated across member nodes and confirms reflect the corresponding acceptance/quorum rules, providing node-fault tolerance when enough replicas exist. However:

- **A single-node quorum queue provides no node-fault tolerance.**
- Quorum does not fix bad routing/bindings or unemitted messages.
- Quorum does not stop a consumer callback from creating duplicate invoices after redelivery.
- TTL, max-length, overflow, DLX, deletion, and operational policies still affect retention/loss.

Do not infer from "persistent + durable" that **message loss is impossible under all circumstances**, especially if the broker/disk suffers unrecoverable failure or an application deletes the queue.

### 4.4. Points That Can Break the At-Least-Once Guarantee

- Publisher **ignores returned messages** or does not persist events to retry when confirm is missing.
- Producer committed the order to the DB, then the process died before calling `basicPublish`.
- Queue/binding did not exist at publish time; creating the queue later **does not replay** old messages.
- Consumer ACKs **before** processing/committing.
- Consumer rejects with `requeue=false` when **no DLX/parking queue** exists.
- TTL/max-length/overflow removes messages before processing; queue resources are deleted/purged.
- Bounded retries end in a DLQ with **no recovery workflow**, even though business requires eventual successful processing.
- Operations lack sufficient capacity/quorum, consumers fail to restart, or retention policies cannot cover outages.

**Section conclusion:** RabbitMQ provides building blocks for guarantees; it **does not automatically guarantee the entire lifecycle** just because a parameter is enabled.

## 5. Failure Matrix: When Is Data Lost, When Is It Duplicated?

Examine every window in an invoice-creation workflow. Suppose a publisher sends an event through an exchange to the Billing queue, and Billing writes to PostgreSQL.

| Failure point | At-most-once (no wait for processing confirmation) | At-least-once with manual ACK and recovery | Remaining risk |
|---|---|---|---|
| Producer crashes **before publish**, after order DB commit | Event may never be sent | **Still lost** without an outbox/replay source | DB → publish gap |
| Producer loses connection **after publish**, before confirm | Without retry: may be lost | Retry from outbox with same event ID | May publish duplicate |
| Exchange has no binding | Message never reaches Billing | Manual ACK at Billing **cannot help** | Needs mandatory/returns + topology tests |
| Broker/queue loses data before durable storage | May be lost | Durable/persistent/confirm/quorum reduce risk | Config limits, hardware/cluster durability |
| Consumer crashes **before processing** | No-ack: may be lost | UnACKed delivery can redeliver | Requires healthy broker and queue |
| Consumer crashes **mid-DB transaction** | No-ack: may be lost | Transaction rolls back; unACKed delivery retried | If external services were called, state may be unknown |
| DB commits **but ACK fails to reach broker** | Depends on early vs late ACK strategy | Redelivery may occur | Must be idempotent to avoid double writes |
| Consumer receives permanently invalid payload | May skip/lose | Hot retry does not make error disappear | DLQ/parking and recovery mechanism |
| Queue full, TTL expires, or policy drops message | May be lost | **Can still be lost** despite manual ACK | Control retention, overflow, DLX |
| Consumer group added after message published | No historical backlog | **Does not automatically receive history** | Event store, stream, or separate backfill |

Thus **at-least-once is not a "100% always succeeds" metric**. It describes a strategy of **not discarding unacknowledged deliveries on its own**, assuming the data source, queue, and retry capability remain intact. If the business requires every invoice to be created eventually, add **SLOs, alerting, DLQ/replay, and reconciliation**.

### 5.1. Two Important Counterexamples

**Counterexample 1 — manual ACK, yet message lost before queue:**

```text
Order DB COMMIT
    ↓
Producer sends to exchange with wrong routing key
    ↓
Broker confirms ACK (no target queue; mandatory=false)
    ↓
No delivery exists for consumer to manual ACK
```

Fix via topology management, `mandatory=true`, `basic.return` handling, and an outbox/retry source.

**Counterexample 2 — durable queue, yet duplicate invoice:**

```text
Billing receives evt-1001, transaction creates invoice and COMMITs
    ↓
Connection drops before basicAck
    ↓
Quorum queue redelivers message
    ↓
Another consumer creates invoice again if not deduplicated
```

Fix via **unique constraint on business key + processed event ID inside the transaction**, not by abandoning manual ACK.

## 6. Choosing a Guarantee Level by Business Workload

No configuration is simultaneously as simple as no-ack, fully recoverable, and completely free of duplicates without paying a design cost.

| Workload | Partial message loss acceptable? | Duplicate processing harmful? | Design direction |
|---|---|---|---|
| Continuously updating UI telemetry | Possibly | Usually low impact | At-most-once when sample loss is explicitly accepted; batching possible |
| Notification emails | Depends on email type | Yes, repeats are annoying | At-least-once + dedupe by notification ID, backoff retry/DLQ |
| Search index sync | Often recoverable from primary source | Duplicates usually idempotent | At-least-once + versioned upsert, with reindex/backfill |
| Invoicing | **No** per business contract | Very serious | Publisher confirm/outbox, appropriate durable/quorum, manual ACK, DB transaction + unique |
| Payments | **No** | **Extremely serious** | At-least-once delivery plus API idempotency key, status reconciliation, and bounded retries |
| Event analytics requiring long replay | Depends on retention | Usually deduplicable | Stream/event log with retention/offsets; do not treat classic queues as infinite history |

**How to choose:** determine which events can be dropped, required recovery time, duplicate cost, processing deadlines, and node-fault tolerance. Only then pick auto/manual ACK, queue type, retry/DLQ, and replica count.

### 6.1. In What Scope Should "Exactly-Once" Be Understood?

Across multi-system integration, **end-to-end exactly-once** generally cannot be achieved through an ACK mode alone. You can build an **effectively-once business effect**:

1. A message may be delivered **multiple times**.
2. The consumer recognizes the same `eventId`/business key.
3. Transactions + unique constraints ensure **no duplicate invoice is written**.
4. Once confirmed succeeded/already processed, the consumer ACKs each delivery.

This is "one business side effect" within the scope of implemented constraints, **not a claim that RabbitMQ only ever delivers a message once**.

## 7. Lab: Two Queues Receiving the Same Event, Two Different ACK Modes

To observe the difference without affecting real systems, use **two separate queues**:

```mermaid
flowchart LR
    P["Publisher<br/>single eventId"] --> E{"Topic exchange<br/>lab.guarantee.events"}
    E -->|"commerce.order.created.v1"| A[("lab.guarantee.atmost")]
    E -->|"commerce.order.created.v1"| B[("lab.guarantee.atleast")]
    A --> C1["Consumer A<br/>autoAck=true"]
    B --> C2["Consumer B<br/>autoAck=false"]
```

Each publish of `commerce.order.created.v1` arrives at **both queues**. This lets you observe **two independent consumption strategies**; do not confuse it with two competing consumers on the same queue. The same `eventId` appearing in two queues is **intentional pub/sub design**, not duplicate redelivery.

### 7.1. Lab Prerequisites

- RabbitMQ running at `localhost:5672` with vhost `rabbitmq_lab` created.
- Account `lab_student` with `configure/write/read` permissions matching `lab.*` in this vhost.
- Password set in environment variable `RABBITMQ_PASSWORD`.
- Java 17+, dependencies `com.rabbitmq:amqp-client` and `com.fasterxml.jackson.core:jackson-databind` if running the consumer parser.
- Work only on isolated lab queues; **never purge, delete, or intentionally crash** applications holding critical data.

If Java runs inside another container, `localhost` points to the Java container itself; change the host to a RabbitMQ address reachable from the application's network.

### 7.2. Publisher Using Confirms and Return Callback

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public class DeliveryGuaranteePublisher {
    private static final String EXCHANGE = "lab.guarantee.events";
    private static final String KEY = "commerce.order.created.v1";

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

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "lab.guarantee.atmost", true, false, false, null);
            channel.queueDeclare(
                    "lab.guarantee.atleast", true, false, false, null);
            channel.queueBind(
                    "lab.guarantee.atmost", EXCHANGE, KEY);
            channel.queueBind(
                    "lab.guarantee.atleast", EXCHANGE, KEY);

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        returned.set(true);
                        System.err.println(
                                "Unroutable: " + routingKey + " " + replyText);
                    });

            channel.confirmSelect();

            String eventId = "evt-" + java.util.UUID.randomUUID();
            String json = """
                    {"eventId":"%s","orderId":"ord-9001",
                     "schemaVersion":1,"totalVnd":125000}
                    """.formatted(eventId);

            byte[] body = json.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId(eventId)
                            .deliveryMode(2) // persistent
                            .build();

            channel.basicPublish(
                    EXCHANGE, KEY, true, properties, body);
            channel.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                System.err.println(
                        "Broker confirmed publish, BUT no queue received it");
            } else {
                System.out.println(
                        "Broker confirmed publish " + eventId);
            }
        }
    }
}
```

**Reading the results correctly:**

- With both queues/bindings intact, the publisher receives an ACK under confirm mode; the event is routed into both queues per RabbitMQ semantics.
- If you change the key to a non-matching key with no alternate route, the publisher may receive **basic.return + publisher confirm ACK**. Do not mark it "processed" solely because of the ACK.
- In this lab, a new message ID is generated on each **`main` invocation** for clarity. **In production, retries of the same event must keep the original event ID**, never creating a new UUID on confirm timeout.
- The code uses one publish per channel, so a simple `returned` flag still distinguishes missing routes. With concurrent publishes, you must **correlate returns/confirms per message**, e.g., via publisher `seqNo`, correlation ID, and outbox.

### 7.3. Consumer A: At-Most-Once with `autoAck=true`

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AtMostOnceConsumer {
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

        CountDownLatch observed = new CountDownLatch(1);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            String consumerTag = channel.basicConsume(
                    "lab.guarantee.atmost",
                    true,  // broker does not wait for basicAck
                    (tag, delivery) -> {
                        System.out.println(
                                new String(delivery.getBody(),
                                        StandardCharsets.UTF_8));
                        // Try processing or simulate an error here.
                        // Do not call basicAck: subscription is no-ack.
                        observed.countDown();
                    },
                    tag -> observed.countDown());

            observed.await(30, TimeUnit.SECONDS);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

With this consumer, RabbitMQ **does not wait for the callback's outcome**. If it crashes after delivery but before side effects complete, the queue retains no unacked state to redeliver. **Never use this program to process real invoices or payments.**

### 7.4. Consumer B: At-Least-Once with Manual ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AtLeastOnceConsumer {
    private static final ObjectMapper MAPPER = new ObjectMapper();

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

        CountDownLatch observed = new CountDownLatch(1);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.basicQos(5);

            String consumerTag = channel.basicConsume(
                    "lab.guarantee.atleast",
                    false, // manual ACK
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        try {
                            String eventId = validate(
                                    delivery.getBody(),
                                    delivery.getProperties().getContentType());

                            // DEMO: log only. Production needs DB transaction,
                            // dedupe by eventId, and COMMIT before ACK.
                            System.out.println(
                                    "Processed " + eventId
                                    + " redeliver="
                                    + delivery.getEnvelope().isRedeliver());
                        } catch (JsonProcessingException
                                 | IllegalArgumentException invalid) {
                            System.err.println(
                                    "Invalid message: " + invalid.getMessage());
                            // In lab, reject without requeue.
                            // Without a DLX, message will be dropped.
                            try {
                                channel.basicReject(deliveryTag, false);
                            } finally {
                                observed.countDown();
                            }
                            return;
                        }

                        // Keep ACK outside validation catch to avoid double ACK.
                        try {
                            channel.basicAck(deliveryTag, false);
                        } finally {
                            observed.countDown();
                        }
                    },
                    tag -> observed.countDown());

            observed.await(30, TimeUnit.SECONDS);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }

    private static String validate(byte[] body, String contentType)
            throws JsonProcessingException {
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException("Invalid content type");
        }
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid payload length");
        }
        JsonNode json = MAPPER.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new IllegalArgumentException("Invalid event contract");
        }
        return json.path("eventId").asText();
    }
}
```

**Important limitation:** the callback only logs the message; that **is not a DB commit**, and the program does not yet implement durable idempotency. This is a demo of the **manual ACK mechanism**, not a complete financial at-least-once consumer. For invalid data, `basicReject(tag,false)` can drop the message if the queue has no DLX; configure parking/DLQ before using in critical workflows.

**Errors from the ACK operation itself** must be tracked separately. Never wrap `basicAck` inside `catch(Exception) { basicReject(tag,false); }`, because if the ACK reached the broker before the client lost its connection, the subsequent reject may act on an already-handled tag or closed channel.

### 7.5. Inspecting the Two Queues

With the lab broker in container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

**Practice in order:**

1. Run `DeliveryGuaranteePublisher` to create the topology and send an event.
2. Run `AtMostOnceConsumer`, observe queue `lab.guarantee.atmost`.
3. Run `AtLeastOnceConsumer`, observe queue `lab.guarantee.atleast`.
4. Repeat with a new event ID; add a slow processing step in the lab to observe unacked messages on the manual consumer.
5. In the isolated vhost, try **terminating the consumer mid-processing before ACK**: the manual-ack message can be redelivered; the no-ack message has no equivalent unacked state.

If queues contain messages from prior runs, consumers may read older messages first. **Do not purge queues just for clean results** if a queue holds valuable data. Real applications require proper shutdown/recovery and full lifecycle observation rather than a demo waiting at most 30 seconds.

## 8. Spring AMQP: `NONE`, `AUTO`, and `MANUAL` Must Not Be Conflated

Spring Boot with `spring-boot-starter-amqp` provides `@RabbitListener` and listener containers. Distinguish Spring's three **acknowledgement modes**:

| Spring container mode | Practical meaning | When does RabbitMQ consider delivery complete? |
|---|---|---|
| `NONE` | Consumer uses **AMQP no-ack** | Does not wait for listener processing or manual ACK; close to at-most-once |
| `AUTO` | Spring container decides ACK/NACK after listener returns or throws | Usually ACKs when listener succeeds, per container retry/error policy |
| `MANUAL` | Listener method or app logic calls `basicAck`/`basicNack` | At the code's ACK/NACK call on the **receiving channel** |

**Spring `AUTO` is not the same as AMQP `autoAck=true`.** This is a common misconception leading beginners to think default Spring listeners lose jobs right after the broker pushes them. In Spring, `AUTO` normally uses **manual acknowledgements at the underlying AMQP layer**, while the framework sends the ACK after the method returns normally.

### 8.1. Declaring Two Listener Containers in Spring

When using Spring Boot/Spring AMQP with the sample configuration below:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DeliveryGuaranteeListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory atMostFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.NONE);
        factory.setConcurrentConsumers(1);
        return factory;
    }

    @Bean
    SimpleRabbitListenerContainerFactory atLeastFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

**Caution:** the `NONE` factory does not wait for consumer ACK; manual-ACK prefetch does not establish the same unacked limit under no-ack. The `MANUAL` factory with 2–4 consumers processes multiple deliveries concurrently from **the same queue**; that is competing consumption within one consumer group, not duplicating messages per instance.

### 8.2. At-Most-Once Spring Listener

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BestEffortTelemetryListener {
    @RabbitListener(
            queues = "lab.guarantee.atmost",
            containerFactory = "atMostFactory")
    public void onEvent(Message message) {
        String text = new String(
                message.getBody(), StandardCharsets.UTF_8);
        System.out.println("Best-effort event: " + text);

        // DO NOT call basicAck:
        // AcknowledgeMode.NONE = AMQP no-ack.
        // If processing fails, do not expect RabbitMQ to redeliver.
    }
}
```

This example only logs telemetry and is **unsafe for invoicing**. Throwing an exception after the broker delivers the message will not trigger manual-ack redelivery because the subscription selected `NONE`.

### 8.3. DDL for an Idempotent Billing Consumer

To consume at-least-once **without creating duplicate invoices**, PostgreSQL example:

```sql
CREATE TABLE processed_messages (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE invoices (
    invoice_id BIGSERIAL PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL UNIQUE,
    total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0)
);
```

**Role of each constraint:**

- `PRIMARY KEY(consumer_group,event_id)` prevents the same consumer group from processing an event twice.
- `UNIQUE(order_id)` enforces the business invariant **one order has only one invoice**, even if two different event IDs request invoice creation for the same `orderId`.
- Writing the processed ID and the invoice must occur in the **same DB transaction** so both roll back together on failure.

If Billing finishes processing `evt-1001`, Notification **must not** use that status to conclude it already sent the notification: each consumer group records its own progress.

### 8.4. Transaction Service with Duplicate Guard

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreated(
        String eventId, String orderId, long totalVnd) {}

@Service
class BillingTransactionService {
    private final JdbcTemplate jdbc;

    BillingTransactionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreated event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_messages (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "billing", event.eventId());

        if (inserted == 0) {
            // Duplicate eventId in the same consumer group:
            // do not create the invoice again.
            return;
        }

        jdbc.update(
                "INSERT INTO invoices (order_id, total_vnd) VALUES (?, ?)",
                event.orderId(), event.totalVnd());

        // When INSERT invoice fails, @Transactional rolls back
        // the processed_messages marker too, avoiding a false ACK.
    }
}
```

`@Transactional` on a separate service bean takes effect when called through a Spring proxy with a properly configured transaction manager. Production requires database migrations, connection limits, timeouts, `DataAccessException` classification, and two-worker concurrency testing.

### 8.5. At-Least-Once Spring Listener: Validate → Commit → ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

class InvalidMessageException extends RuntimeException {
    InvalidMessageException(String reason) { super(reason); }
    InvalidMessageException(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Component
class BillingAtLeastOnceListener {
    private final ObjectMapper mapper;
    private final BillingTransactionService service;

    BillingAtLeastOnceListener(
            ObjectMapper mapper, BillingTransactionService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.guarantee.atleast",
            containerFactory = "atLeastFactory")
    public void onEvent(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreated event;
        try {
            event = parse(message);
        } catch (InvalidMessageException invalid) {
            // Only use when queue has an appropriate DLX/parking setup.
            // Without a DLX, the message may be discarded.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Call another bean so DB commits before returning.
            service.apply(event);
        } catch (TransientDataAccessException transientDbProblem) {
            // Lab only: transient DB errors can be retried.
            // Production MUST have backoff/retry limits to prevent loops.
            channel.basicNack(tag, false, true);
            return;
        }

        // Success or verified duplicate:
        // ACK exact delivery on the SAME receiving channel.
        // Do not catch ACK errors and reject the delivery again.
        channel.basicAck(tag, false);
    }

    private OrderCreated parse(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new InvalidMessageException("Unsupported content format");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidMessageException("Invalid body length");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidMessageException("Malformed JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new InvalidMessageException("Invalid event contract");
        }

        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

**Decision sequence:**

1. Listener receives a delivery on queue `lab.guarantee.atleast`.
2. Read the `deliveryTag` of the **current delivery**, not a tag from a previous message.
3. Parse JSON/schema; permanently invalid payloads reject without requeue **under a policy requiring a DLX**.
4. `service.apply` inserts the event marker and invoice in the same transaction; duplicates do not create another invoice.
5. After commit, the listener calls `basicAck(tag,false)`.
6. For database errors matching the illustrated branch, the code requeues. **In production, do not use immediate requeue as the sole retry policy**; use delay/backoff, attempt limits, and a DLQ branch.

**Code limitations:** only `TransientDataAccessException` is caught for immediate retry in the lab. Errors such as unique constraint violations, business exceptions, uncertain DB transaction outcomes, ACK/channel errors, and graceful shutdown require dedicated **error handler/parking/retry policies**; never leave deliveries unacked indefinitely or hot-retrying. This lab illustrates processing boundaries, not a complete production financial system.

### 8.6. Connection, Acknowledgement, and Confirms Configuration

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

The listeners above select an **explicit factory** via `containerFactory`. If replaced with Spring Boot's auto-configured `simple` container, configure `spring.rabbitmq.listener.simple.acknowledge-mode`, `prefetch`, `concurrency`, etc. Avoid conflicting YAML settings and custom factories that make it unclear which mode a listener uses.

### 8.7. Spring Publisher: Confirm and Return Are Two Distinct Outcomes

With `RabbitTemplate`, create `CorrelationData` to track each publish:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Placed inside a publisher bean with RabbitTemplate injected.
String eventId = "evt-1001";
String json = """
        {"eventId":"evt-1001","orderId":"ord-9001",
         "schemaVersion":1,"totalVnd":125000}
        """;

MessageProperties props = new MessageProperties();
props.setContentType("application/json");
props.setContentEncoding("utf-8");
props.setMessageId(eventId);
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

CorrelationData correlation = new CorrelationData(eventId);
template.send(
        "lab.guarantee.events",
        "commerce.order.created.v1",
        new Message(json.getBytes(StandardCharsets.UTF_8), props),
        correlation);

CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException(
            "Broker NACK: " + confirm.getReason());
}
if (correlation.getReturned() != null) {
    throw new IllegalStateException(
            "Broker ACKed but message could not be routed");
}
// Passed minimum broker/routing confirmation step,
// DO NOT infer Billing has recorded the invoice.
```

This is a **code fragment inside a method** holding a `template` variable, not a standalone Java class. Timeouts from `get` must transition to **UNKNOWN** rather than concluding the message definitely did not reach the broker. When publishing multiple messages concurrently, each publish needs a distinct correlation ID so confirms/returns are not mixed up.

When using `MessageDeliveryMode.PERSISTENT` in Spring, set it explicitly when the contract requires it; do not rely on unverified assumptions about a message converter. Also pair with consumer idempotency and transactional outbox when cross-DB/publisher reliability is needed.

## 9. Retry and Dead-Letter: Delivery Guarantees Are Not Infinite Loops

An at-least-once consumer may encounter two very different error categories:

- **Permanent errors:** malformed JSON, unsupported schema version, missing required business keys.
- **Transient errors:** DB disconnected, email gateway rate-limited, API timeout, downstream temporarily overloaded.

If every exception leads to `basicNack(tag,false,true)`, a permanently invalid payload can be redelivered almost immediately, consuming CPU and causing a **retry storm**.

### 9.1. Consumer Decision Matrix

| Business outcome | Typical decision | Why? |
|---|---|---|
| Processing and DB commit succeeded | `basicAck(tag,false)` | Consumer responsibility complete |
| Event already processed by this consumer group | `basicAck(tag,false)` | Deduplication succeeded, no duplicate side effect |
| Permanently invalid JSON/contract | `basicReject(tag,false)` **if DLX exists** | Move to parking/DLQ for investigation instead of hot requeue |
| Transient dependency failure, retry scheduler available | Route to backoff retry and persist state/confirm | Separate waiting time from main queue |
| Transient failure, no delayed retry configured | Pick safe policy; do not ACK and lose message | Must be designed before production |
| Exceeded max attempts or deadline | Parking/DLQ + alert and replay per contract | Avoid consuming resources indefinitely |
| ACK/connection lost after DB commit | Let broker redeliver if needed, dedupe next time | Never re-ACK old tag on another channel |

### 9.2. A Dead-Letter Queue Must Have Real Topology

A queue only routes messages to a DLQ if configured with a **dead-letter exchange** and valid target; `basicReject(...,false)` does not auto-create a DLX/queue.

```mermaid
flowchart LR
    E{"Main exchange"} --> Q[("Work queue")]
    Q --> C["Consumer"]
    C -->|"success + ACK"| S["Business state committed"]
    C -->|"reject/no requeue"| DLX{"Dead-letter exchange"}
    DLX --> DLQ[("Parking / DLQ")]
    DLQ --> R["Investigate, fix,<br/>controlled replay"]
```

Items to verify:

1. DLX, DLQ, and binding exist with the right routing key.
2. Queue has the intended DLX policy/arguments applied.
3. Permissions, retention, load limits, and durability of the DLQ are appropriate.
4. Dead-lettered messages retain `eventId`, schema/version, and reason for investigation.
5. A **replay procedure** exists after fixing the root cause or upgrading the consumer.

For certain queue types/configurations, RabbitMQ offers **at-least-once dead-lettering** to strengthen dead-letter transfer reliability; check the queue type, version, and enablement prerequisites. Do not assume every dead-letter transfer is an unbreakable durable transaction by default.

### 9.3. Delayed Retry Instead of Immediate Requeue

Retries can be built using TTL + DLX queues, a scheduler, or a retry outbox. Conceptual flow:

```text
Work queue → consumer hits transient error
     → safely record/forward retry request
     → retry queue/scheduler holds until next attempt time
     → route back to work queue
     → consumer runs next attempt

If attempts exhausted → parking/DLQ → alert/investigate
```

**Be careful when a consumer republishes to a retry exchange itself:** if the app ACKs the original message **before** the retry publish is confirmed by the broker, messages can be lost. If the retry is confirmed by the broker but the original ACK is lost, **two copies** may exist. Therefore, publisher confirms, stable event IDs, state persistence, and idempotency are required.

**There is no automatic "exactly-once republish + ack"** from a pair of `basicPublish` and `basicAck` calls across channels.

### 9.4. Retry Termination Policy

For transient failures, define:

- Maximum attempt count and maximum total duration for a request.
- Backoff (often exponential) and jitter.
- Unchanging idempotency key across all attempts for the same event.
- Error codes that **must not be retried** (schema, authorization, invalid business request).
- Parking queue/DLQ and responsible alerting team/channel.
- Reconciliation workflow when an external API timed out yet actually succeeded.

If retries stop in a DLQ and no person/worker resolves it, **at-least-once delivery attempts do not mean the invoice was eventually created**. Business contracts must specify deadlines and completion mechanisms.

## 10. Guarantees from Order DB to Billing DB: Outbox and Inbox

Publisher confirms alone do not solve the case where Order Service **commits the order successfully, then the process crashes before starting the publish**.

```text
Order DB: COMMIT order SUCCESS
          ↓
    process crash
          ↓
basicPublish was never called

Publisher confirms have no publish attempt to confirm.
```

### 10.1. Transactional Outbox

One design approach:

1. Within **one Order DB transaction**, write the order and an `outbox_events` record containing the event.
2. An outbox worker fetches `PENDING` records, publishes to RabbitMQ, and tracks confirms/returns.
3. Mark `SENT` only when the broker confirms under minimum conditions with no contract-violating return.
4. On timeout/disconnect, keep the record to retry with the same `eventId`.

```mermaid
flowchart LR
    O["Order Service"] --> TX["DB transaction:<br/>order + outbox record"]
    TX --> OD[("Order DB / Outbox")]
    OD --> W["Outbox publisher"]
    W -->|"publish + confirms/returns"| R{"RabbitMQ"}
    R --> BQ[("Billing queue")]
    BQ --> BC["Billing consumer"]
    BC --> BT["DB transaction:<br/>processed-event + invoice"]
    BT --> BD[("Billing DB")]
    BC -.->|"ACK after commit"| BQ
```

PostgreSQL example:

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(120) PRIMARY KEY,
    exchange_name VARCHAR(180) NOT NULL,
    routing_key VARCHAR(180) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

With an existing `orders` table matching your system:

```sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES ('ord-9001', 'CREATED');

INSERT INTO outbox_events (
    event_id, exchange_name, routing_key, payload_json)
VALUES (
    'evt-1001', 'lab.guarantee.events',
    'commerce.order.created.v1',
    '{"eventId":"evt-1001","orderId":"ord-9001",'
    || '"schemaVersion":1,"totalVnd":125000}'
);

COMMIT;
```

*Note:* `orders` DDL and outbox record polling/claiming logic are omitted from this snippet; real systems need migrations, worker locks/leases, and retry limits.

### 10.2. Why Does an Outbox Still Emit Duplicates?

```text
Outbox PENDING
  → worker publishes evt-1001
  → broker ACKs
  → worker crashes before updating SENT
  → another worker republishes evt-1001
```

To avoid losing events, the worker may have to retry; to avoid creating two invoices, Billing must be **idempotent**. An outbox does not turn the overall flow into exactly-once delivery. It narrows the pre-publish loss risk and supports **at-least-once publication**, accepting controlled duplicates.

### 10.3. Consumer Inbox / Processed-Event Table

In the Billing DB, use `processed_messages` keyed by `(consumer_group,event_id)` as in the Spring AMQP section. When `evt-1001` arrives again:

- If no processed marker exists, the transaction creates the invoice and the marker.
- If the marker exists, the consumer skips creating the invoice and still ACKs the delivery.
- If inserting the invoice fails, the transaction rolls back the marker too so future attempts do not skip unfinished work.

**Do not rely solely on `SELECT EXISTS` before inserting**: two consumers can both see no record. Use a unique constraint and transaction to handle concurrency.

### 10.4. What About External Systems Beyond the DB?

If the consumer must charge money via a payment gateway:

- Use a provider-side **idempotency key** when supported.
- On HTTP timeout, **reconcile** the outcome before deciding to charge again.
- Persist workflow state and use an outbox for commands needed after commit.
- Cap retries and avoid generating a new payment request with a different key for the same obligation.

An HTTP call, RabbitMQ `basicAck`, and a PostgreSQL transaction cannot be wrapped into one global transaction using ACK modes alone.

## 11. Common Confusions Between At-Most-Once and At-Least-Once

| Claim | True or false? | Explanation |
|---|---|---|
| "`autoAck=true` makes the broker retry when the callback fails." | **False** | The broker does not wait for manual ACK to know whether the callback succeeded |
| "Spring `acknowledge-mode: auto` equals AMQP `autoAck=true`." | **False** | Spring `AUTO` normally ACKs after listener success |
| "Manual ACK after commit eliminates duplicates." | **False** | ACK can be lost after commit; redelivery requires dedupe |
| "Quorum queues guarantee the producer sends only once." | **False** | Producer retries after UNKNOWN can publish duplicates |
| "Persistent message + durable queue + confirms are all you need for end-to-end at-least-once." | **False** | Also requires topology, outbox, ACK, consumer, retention, DLQ, idempotency |
| "Publisher confirm ACK proves Billing processed the event." | **False** | Confirm only covers the broker boundary |
| "A returned message can still receive a publisher confirm ACK." | **True** | Broker may ACK handling the publish even though it was unroutable |
| "A single topic exchange can deliver to multiple queues." | **True** | When multiple bindings match, each matching queue receives a copy |
| "Three consumers on one queue all receive the same message." | **False** | They are typically competing consumers sharing deliveries |
| "Without a DLX, rejecting with `requeue=false` can lose the message." | **True** | The message may be discarded |
| "At-least-once delivery and creating an invoice once can coexist." | **True** | Through idempotent business transactions |
| "Adding a new queue lets it read all events from last week." | **False** | Standard queues do not replay historical events automatically |

## 12. Operations and Security Under At-Least-Once

### 12.1. Monitoring Queue and Consumer Health

| Metric | Symptom | Questions to investigate |
|---|---|---|
| `messages_ready` rising | Deliveries waiting | Are consumers alive? Is processing throughput keeping up? |
| `messages_unacknowledged` rising | Delivered but unACKed | Slow DB/API, stuck workers, oversized prefetch, or forgotten ACKs? |
| Redelivery rate rising | Frequent message redeliveries | Network/consumer errors, nack/requeue loops, commit latency? |
| DLQ depth/rate rising | Many rejected / retry-exhausted messages | Schema version, bad data, permissions, dependencies? |
| Publisher confirm timeouts | Slow broker ACKs or disconnects | Disk, quorum, network, outstanding count, flow control? |
| `basic.return` / `NO_ROUTE` rising | No matching destination queue | Wrong binding, uncreated new queue, versioned route change? |
| Dedupe hit rate rising | Already-processed events arriving again | Producer retries, lost ACKs, concurrency? |
| DB unique violations / rollbacks rising | Contention or conflicting data | Duplicate events, producer bugs, cross-service sync? |

Do not look solely at `messages_ready=0` and conclude "no messages ever arrived": consumers may receive and ACK very rapidly. Conversely, high `messages_unacknowledged` does not automatically mean data loss, though it may indicate overload or stalled consumers.

### 12.2. Prefetch and Consumer Concurrency

`basicQos(10)` with manual ACK normally limits unacknowledged deliveries **per consumer** in RabbitMQ. Once a consumer hits its credit limit, the broker pauses pushing more messages to that consumer until an ACK/NACK frees a slot.

Design should jointly evaluate:

- Consumer count and processing threads.
- DB connection pool size, transaction latency, external API rate limits.
- Queue capacity, publisher throughput, and confirm latency.
- Memory/disk alarms, network stability, and quorum cluster health.
- Recovery time when a consumer is killed or a broker node is lost.

**At-least-once does not mean setting prefetch huge.** Excessively high prefetch lets one instance hold many unprocessed messages, inflates in-flight memory, and causes a massive redelivery wave if it dies.

### 12.3. Security and Access Control

- Use **virtual hosts** to isolate environments and application groups.
- Grant `write` on exchanges to publishers, `read` on queues to consumers; grant `configure` only to components that truly own topology.
- Do not use `guest` for remote access when the broker enforces default localhost-only restrictions.
- Use TLS and manage credentials via secrets; never hardcode passwords in code or repositories.
- Protect DLQs, logs, and outbox tables as they may hold sensitive payloads.
- Limit logged fields: prefer `eventId`, queue, routing key, `schemaVersion`, confirm/ACK status, and error type; avoid printing full customer data.

### 12.4. Inspection Commands in the Lab Vhost

If RabbitMQ runs in container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

Run only on brokers you are authorized to administer and allowed lab vhosts. In production, use dedicated Management API/monitoring with least-privilege credentials instead of granting cluster-wide admin rights to consumer apps.

## 13. Guarantee Verification Test Matrix

Record **eventId, queue, delivery tag, redeliver flag, confirm/return, DB state, ACK count, and DLQ** for every scenario. Practice failure scenarios in **isolated vhosts with synthetic data**, never against production brokers or queues.

| ID | Scenario | Expected outcome and what to verify |
|---|---|---|
| T1 | Valid message, `autoAck=true` consumer | Callback fires, no manual ACK sent; crashing mid-processing can lose work |
| T2 | Valid message, `autoAck=false` consumer, commit succeeds | ACK after commit; message completes in queue |
| T3 | Manual consumer crashes **before commit** and ACK | Transaction rolls back; broker can redeliver unACKed delivery |
| T4 | Manual consumer crashes **after commit, before ACK** | May redeliver; processed-event/unique key prevents duplicate invoice |
| T5 | Producer times out, yet broker actually received it | Retrying same `eventId` may produce two messages; consumer dedupes |
| T6 | Producer gets confirm ACK with no binding | No queue may receive it; `mandatory=true` surfaces return |
| T7 | Only Notification has binding, Billing missing | No return solely for missing Billing; topology test must catch it |
| T8 | Persistent message in durable queue | Confirm and broker durability verified separately; not consumer success |
| T9 | Quorum queue loses a node with enough replicas remaining | Measure confirms, queue availability, and redelivery per quorum state |
| T10 | Queue TTL/max-length drops message | Guarantee affected; verify policy/DLX and data-loss contract |
| T11 | Consumer with prefetch=2, two deliveries unACKed | Broker throttles further pushes to that consumer per QoS |
| T12 | Permanently invalid JSON payload, immediate requeue | Risk of hot retry loop; verify routing to parking/DLQ |
| T13 | Message rejected without requeue, **no DLX** | Message may be dropped; cannot claim full recovery |
| T14 | Message rejected with proper DLX/binding | Message moves to parking; verify state/durability and replay procedure |
| T15 | Outbox worker crashes after broker ACK, before updating `SENT` | Another worker may republish; does not produce two invoices |
| T16 | Spring listener `NONE` | No manual ACK; suitable for best-effort lab |
| T17 | Spring listener `AUTO` | Container ACKs when method succeeds per config, not AMQP no-ack |
| T18 | Spring listener `MANUAL` | Method ACKs exact channel/tag after transaction |
| T19 | Two Billing instances process duplicate event concurrently | DB unique constraint preserves single side effect |
| T20 | New Consumer Group queue added after publish | New queue does not automatically receive history; backfill/event log needed |

### 13.1. Walkthrough of a Controlled Failure Injection

Example on lab queue `lab.guarantee.atleast` only:

1. Publish an event with `eventId=evt-test-1`.
2. Manual consumer receives delivery and **simulates stopping right before ACK** (after marking test processing state) in an isolated environment.
3. Close the consumer's connection/channel instead of ACKing; do not delete the queue.
4. Restart the consumer; observe the event ID and a **possibly different** delivery tag.
5. Verify repeated processing **creates no second side effect** thanks to the processed-event or unique key.

If no database/idempotency exists yet, perform the demo step only on messages with no side effects. Never intentionally drop confirms or kill a broker node holding valuable data.

### 13.2. End-to-End Verification Test

Assuming Order Service and Billing Service have separate databases, a test case should assert:

```text
Given:  Order DB does not have ord-9001
When:   Create ord-9001 and outbox evt-1001 in the same transaction
And:    Outbox publisher sends evt-1001 at least once
And:    Billing may receive evt-1001 multiple times due to retry/redelivery
Then:   Order DB has exactly one order ord-9001
And:    Billing DB has exactly one invoice for ord-9001
And:    processed_messages contains (billing, evt-1001)
And:    All successfully processed deliveries are eventually ACKed
And:    No unresolved retry/DLQ items remain for this event
```

The endpoint **"eventually"** must be framed within agreed **deadlines/SLOs and assumptions**—such as broker availability, running outbox workers, and recoverable errors. Do not turn a conditional test case into a claim of infallibility under all conditions.

## 14. Practice Exercises

### Exercise 1 — Choosing a Guarantee Level

A system has three flows:

1. Updating cursor positions on a dashboard every 100 ms.
2. Sending purchase confirmation emails.
3. Sending payment capture commands through a payment gateway.

**Task:** recommend at-most-once or at-least-once for each flow, and describe how to handle message loss and duplicates.

**Hint:** (1) can use best-effort if sample loss is acceptable; (2) should use retries and deduplication by notification ID; (3) requires controlled at-least-once delivery plus provider idempotency keys and reconciliation. Do not force one mode onto all three just because they share RabbitMQ.

### Exercise 2 — Predicting Early-ACK Consequences

A consumer receives `evt-1001` with `autoAck=false` but calls `basicAck(tag,false)` **before** inserting the invoice. The DB then throws an error.

**Answer:** The broker may already have finalized the delivery; there is no automatic mechanism to redeliver that delivery for invoicing. This design fails the business at-least-once goal.

### Exercise 3 — Predicting Late-ACK Consequences

A consumer commits the invoice and loses its connection before ACKing. The broker redelivers `evt-1001`.

**Answer:** This is expected behavior under manual ACK. The consumer must recognize `(billing,evt-1001)` was already processed, **skip writing a second invoice**, and ACK the new delivery on the right channel.

### Exercise 4 — Publisher Confirm with No Target Queue

A publisher sends to a correctly named topic exchange whose binding only matches `commerce.order.cancelled.v1`. The publisher sends `commerce.order.created.v1` with confirm mode and `mandatory=true`.

**Answer:** It may receive `basic.return(NO_ROUTE)` followed by **confirm ACK**. The publish status must not be marked "delivered to Billing." Check routing/bindings and retain the event for controlled retry.

### Exercise 5 — Two Groups Processing the Same Event

Both Billing and Notification need `order.created.v1`. Should both consumers read from a shared `orders.shared` queue?

**Answer:** No. Consumers on the same queue normally **split deliveries**; each consumer group needs its own queue and binding for independent copies and ACKs. Within each group, multiple instances can scale out to share load.

### Exercise 6 — Finding the Message Loss Path

An application has durable queues, persistent messages, publisher confirms, and manual ACK. Yet the consumer encounters a schema error and calls `basicReject(tag,false)` without a DLX configured.

**Answer:** The message can be dropped; the system still fails to guarantee recovery of all events. A parking/DLQ and schema-error handling workflow must be designed.

### Exercise 7 — Designing a Storm-Free Retry

Billing DB goes offline for 20 minutes. Currently the consumer receives messages and calls `basicNack(tag,false,true)` continuously; CPU, logs, and redelivery rates spike.

**Hint:** Use bounded retries with backoff/jitter, alerting, DLQ upon exhaustion, and prefetch/concurrency throttling. If republishing to a retry queue yourself, coordinate publisher confirms with original message ACKs and handle duplicates via idempotency.

### Exercise 8 — Testing Outbox/Inbox

Design a test where the outbox publisher received a broker ACK but the process crashed before updating `SENT`. A new worker republishes the same event ID, and Billing receives it twice.

**Answer:** The outbox may emit two messages, yet Billing stores **one invoice** thanks to unique constraints/transactions. That is at-least-once publication and effectively-once business effect within the DB scope.

## 15. Quick Review Questions

**Q1.** Does at-most-once mean a message is guaranteed to be processed once?

**Answer:** No. A message may be processed **zero times** on failure; the goal is simply not actively redelivering within the defined scope.

**Q2.** Does at-least-once allow consumers to see duplicates?

**Answer:** Yes. Duplicates/redeliveries are expected whenever ACK or publish outcomes are uncertain.

**Q3.** Does `basicConsume(queue,true,...)` wait for the callback to finish before ACKing?

**Answer:** No. That is AMQP automatic acknowledgement / no-ack.

**Q4.** Is Spring `AcknowledgeMode.AUTO` the same as AMQP no-ack?

**Answer:** No. The container normally ACKs after the listener succeeds per configuration.

**Q5.** Why is manual ACK before DB commit wrong for critical jobs?

**Answer:** If the DB fails after ACK, the broker may already have finished the delivery and will not know to retry it.

**Q6.** Why does manual ACK after DB commit still need deduplication?

**Answer:** The ACK can be lost after commit, causing the broker to redeliver.

**Q7.** Does a publisher confirm ACK prove a message routed to Billing?

**Answer:** No. The broker can ACK an unroutable message or one routed to a different queue; returns/topology validation are required.

**Q8.** Do durable queues and persistent messages eliminate the need for producer retries/outbox?

**Answer:** No. If the producer never published or lost confirm state, the broker cannot help with data that never reached it.

**Q9.** Does `basicReject(tag,false)` auto-create a DLQ?

**Answer:** No. A properly configured DLX, binding, and target queue must exist.

**Q10.** Does a redelivered message always carry the same delivery tag?

**Answer:** No. Delivery tags are channel-scoped and can change upon redelivery.

**Q11.** Can a single shared `processed(eventId)` flag be used across all consumer groups?

**Answer:** No, if Billing completing would cause Notification to be treated as finished. Track separately per consumer group.

**Q12.** If a system has one invoice per order despite receiving an event twice, is that RabbitMQ exactly-once delivery?

**Answer:** No. That is **idempotent business processing** over potentially duplicate deliveries.

**Q13.** Why must we not change the event ID on every producer retry?

**Answer:** Doing so prevents consumers from recognizing copies of the **same business event**.

**Q14.** With at-least-once delivery, is the consumer guaranteed to succeed before the deadline?

**Answer:** No. It still depends on retry budgets, broker/consumer capacity, DLQ handling, valid data, and recovery procedures.

## 16. References

Consult official documentation to verify behavior for your exact RabbitMQ, Java Client, and Spring AMQP versions:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, auto/manual ACK, publisher confirms, and guarantee boundaries.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, retransmission, acknowledgements, and duplicates.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting unACKed deliveries per consumer.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durability, optional arguments, queue lifecycle.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, dead-lettering, and delivery limits.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `basic.reject/nack`, TTL, and dead-letter routing.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, recovery, publisher confirms, and channel safety.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, acknowledgement modes, and publisher confirms/returns.

## 17. Summary

**At-most-once** prioritizes simplicity and accepts the risk of unprocessed messages on failure; **at-least-once** prioritizes retrying unacknowledged deliveries, but must accept **duplicates**. With RabbitMQ, `autoAck=true`/Spring `NONE` demonstrates an at-most-once consumer; `autoAck=false` and ACKing **after business commit** is the foundation for an at-least-once consumer. **Spring `AUTO` is not AMQP no-ack**.

To achieve reliability across **publisher → broker → queue → consumer → database**, also design **publisher confirms, mandatory return handling, durable queues/persistent messages, quorum queues when needed, transactional outbox, idempotent consumer transactions, bounded retries, dead-letter/parking queues, and monitoring**. No single mechanism creates end-to-end exactly-once automatically. The verifiable goal is **never silently dropping critical business events and never producing duplicate side effects when messages are resent or redelivered**.
