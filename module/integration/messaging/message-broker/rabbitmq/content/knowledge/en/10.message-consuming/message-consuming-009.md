# Designing the Consume, Validate, Execute, and Acknowledge Processing Loop

## Learning Objectives

After this lesson, you will be able to:

- Design a **complete message processing loop** in RabbitMQ: receive delivery → validate data → check if already processed → execute business logic → acknowledge delivery.
- Understand the boundary between **AMQP consumer acknowledgement** and **business transactions**, placing `basic.ack` at the right moment to minimize lost work.
- Distinguish **invalid messages**, **duplicate events**, **permanent business errors**, and **transient infrastructure errors**, choosing ack, nack, retry, or dead-lettering appropriately.
- Build Java Client examples using `basic.consume` and Spring AMQP examples using `@RabbitListener` with manual ack, validation, idempotency, error handling, and prefetch.
- Identify failure scenarios at commit/ack, publish/confirm, network, and redeployment boundaries to **prevent duplicates, monitor, and recover** in a controlled manner.

## 1. Why Simply "Receiving a Message" Is Not Enough

In an e-commerce system, Order Service publishes `commerce.order.created.v1`. RabbitMQ routes the message to Billing Service's queue to issue an invoice:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

If the consumer merely prints the JSON and calls `ack`, the broker marks the message complete on the queue **even though no invoice was written to the database**. Conversely, if the consumer writes the invoice successfully yet loses its connection before `ack`, the message can be redelivered, risking **issuing the invoice twice**.

A sound processing loop must address **both data and business state**, not merely call a receive API:

```mermaid
flowchart TD
    Q[("RabbitMQ queue")] --> A["1. RECEIVE delivery"]
    A --> B["2. VALIDATE codec, schema, business rules"]
    B -->|Invalid| P["Reject / parking queue / DLQ"]
    B -->|Valid| C["3. CHECK if eventId already processed?"]
    C -->|Already processed| E["5. ACK matching delivery"]
    C -->|Not yet processed| D["4. EXECUTE + commit + mark processed"]
    D -->|Success| E
    D -->|Transient error| R["Bounded retry / backoff"]
    R -->|Retries exhausted| P
```

**Invariants to uphold:**

1. **Never ack before required work completes** or the message is confirmed handled per policy (e.g., verified as a duplicate).
2. **Never blindly re-execute side effects** when the same event is redelivered or republished.
3. **Never hot-retry indefinitely** on an unparseable message or unsupported schema.
4. **A successful broker receive/ack does not substitute for a database transaction result.**
5. **Each consumer group tracks its own state**: Billing having processed an event does not mean Notification has also processed it.

## 2. Four Boundaries to Understand Clearly

| Boundary | Question | Mechanism |
|---|---|---|
| Publisher → broker | Did the broker confirm the publish operation? | Publisher confirms and unroutable/return handling |
| Exchange → queue | Was the message routed to the right group's queue? | Exchange, routing key, binding, queue topology |
| Queue → consumer | Did the consumer receive it, and which deliveries are unacked? | `basic.consume`, `basic.deliver`, prefetch, acknowledgement |
| Consumer → database/external service | Did business work commit/execute successfully? | Transactions, idempotency, outbox, timeouts, and logging |

These boundaries **do not form one system-wide transaction**. RabbitMQ does not automatically open a database transaction, and a `basicAck` call does not commit data in MySQL/PostgreSQL.

### 2.1. Ideal Timeline

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ
    participant C as Billing Consumer
    participant DB as Billing Database
    P->>Q: basic.publish(eventId=evt-1001)
    Q-->>P: publisher confirm
    Q-->>C: basic.deliver(deliveryTag=42)
    C->>C: Decode + validate schema
    C->>DB: Begin transaction
    C->>DB: INSERT processed_event + invoice
    DB-->>C: Commit succeeded
    C->>Q: basic.ack(deliveryTag=42)
    Note over Q,C: Broker completes delivery on Billing queue
```

**The critical order is business commit first, ack second.** If you ack before DB commit and the DB fails, the broker may already have removed the message while the job never completed.

### 2.2. Timeline with a Failure Between Commit and Ack

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Database
    Q-->>C: basic.deliver(evt-1001)
    C->>DB: Commit invoice + processed_event
    DB-->>C: Success
    C--xQ: Connection drops before ack reaches broker
    Note over Q: Delivery not yet acknowledged
    Q-->>C: Redelivery(evt-1001)
    C->>DB: Check processed_event
    DB-->>C: Already processed
    C->>Q: Ack without creating another invoice
```

That is why **manual ack + idempotency** must go together. Raising queue durability (e.g., using quorum queues) does not eliminate the risk window between DB commit and ACK.

## 3. Step 1 — Receiving Deliveries in a Controlled Way

In AMQP 0-9-1, consumers usually register via `basic.consume`, after which the broker proactively sends deliveries when messages exist and the consumer has credit. With the RabbitMQ Java Client:

```java
channel.basicQos(10);

String consumerTag = channel.basicConsume(
        "lab.pipeline.billing",
        false,         // autoAck = false → use manual acknowledgement
        deliverCallback,
        cancelCallback
);
```

Fields to inspect:

| Data | Source | Purpose |
|---|---|---|
| `consumerTag` | Subscription | Identifies registered consumer; used for `basicCancel` |
| `deliveryTag` | Delivery envelope | Used for `basicAck`/`basicNack` on the **exact receiving channel** |
| `redeliver` | Delivery envelope | Hints at prior delivery; **not** a retry counter |
| `exchange` and `routingKey` | Delivery envelope | Traces publish path, checks against contract |
| `messageId`, `contentType`, headers | Message properties | Tracing and determining decoding method |
| `body` | `byte[]` | Payload to validate and process |

**A delivery tag is not a message ID.** It is valid only on the receiving channel and must not be stored in the database as an idempotency key.

### 3.1. Prefetch and Backpressure

`channel.basicQos(10)` caps **concurrently unacked** deliveries per RabbitMQ's consumer prefetch semantics. Once 10 deliveries are outstanding, the broker normally pauses pushing more to that consumer until ack/nack frees credit.

This prevents a consumer from hoarding thousands of unprocessed messages. With multiple consumers on the same queue, each shares load according to capacity; there is no strict guarantee of equal message splits.

**Never use `autoAck=true` for work that needs protection against JVM crashes**: in no-ack mode, the broker treats the message as acknowledged upon dispatch without waiting for application completion. Spring AMQP `acknowledge-mode=AUTO` means something different: the listener container typically acks **after** the listener returns normally.

### 3.2. Choosing Queues by Business Group

Billing, Notification, and Analytics wanting the same event must each have **a separate queue per consumer group**, bound to the appropriate exchange. To scale Billing capacity, run **multiple Billing instances competing on the same Billing queue**; do not create a separate queue per pod when the goal is work sharing rather than fan-out.

## 4. Step 2 — Validating Before Executing Business Logic

Never treat messages from the broker as already-trusted input. A buggy publisher, outdated client, or overly permissive sender can emit malformed schemas, oversized payloads, or dangerous inputs.

**Recommended validation order:**

1. **Size limit:** `body` length is within agreed bounds; prevents DoS and memory pressure.
2. **Metadata:** `contentType=application/json`, agreed charset/`contentEncoding`; verify event type/version if present.
3. **Codec:** parse UTF-8 JSON safely; never use native Java deserialization on untrusted input.
4. **Schema:** required fields, data types, supported `schemaVersion`, matching headers/body if version appears in both.
5. **Semantics:** valid `eventId` and `orderId`, `totalVnd >= 0`, currency units and business meaning unchanged.
6. **Authorization and boundaries:** verify the processing group actually supports that event and data does not cross tenant boundaries where applicable.

Complete JSON example:

```json
{
  "eventId": "evt-1001",
  "eventType": "commerce.order.created.v1",
  "schemaVersion": 1,
  "orderId": "ord-9001",
  "totalVnd": 125000
}
```

### 4.1. Valid JSON Is Not Automatically Valid Contract

A payload `{"schemaVersion":1,"totalVnd":-1}` parses as valid JSON yet lacks `eventId`, `orderId`, and carries an invalid amount.

A payload `{"eventId":"evt-1001","totalVnd":125000,"schemaVersion":2,...}` cannot be safely understood by a V1 consumer if the V2 contract changed units or field names. **Never coerce an unsupported version into V1 just to make parsing "succeed".**

### 4.2. Choosing a Policy for Validation Errors

| Error | Useful to immediately retry same message? | Suggestion |
|---|---|---|
| Invalid JSON syntax | Usually **no** | Reject/dead-letter/investigate publisher |
| Missing required `eventId` | Usually **no** | Park message, fix contract/producer |
| Unsupported `schemaVersion` | Usually **no** | DLQ or newer version handler |
| Unsupported content type | Usually **no** | Controlled reject |
| Database temporarily disconnected | Possibly | Bounded retry with backoff |
| External service timed out | Possibly, yet outcome uncertain | Dedupe/idempotency and status check before retrying |

**Permanent errors do not heal after 1,000 `basicNack(..., true)` attempts.** Tight requeue loops burn load and block valid messages; separate permanent from transient errors.

### 4.3. Do Not Blindly Log Sensitive Bodies

For investigation, prefer structured logs containing `eventId`, `messageId`, `queue`, `routingKey`, `schemaVersion`, error type, timestamp, and correlation/tracing IDs. If bodies contain customer PII or payment info, store them only per data-protection and access-control policies.

## 5. Step 3 — Checking Idempotency Before Side Effects

In asynchronous systems, duplicates are not rare edge cases: publishers may retry when confirms are missed, and brokers can redeliver when consumers disconnect before ACK.

### 5.1. Which Deduplication Key Should Be Used?

A contract can use:

```text
consumerGroup = billing
eventId       = evt-1001
dedupeKey     = (billing, evt-1001)
```

**Never share a global `processed(evt-1001)` state across all service groups** if Billing finishing would cause Notification to treat it as already processed. Each consumer group must record progress for **itself**.

If one order must produce at most one invoice, add a **business unique constraint** on `orderId` or invoice reference to stop two differently-IDed events from requesting duplicate invoices.

### 5.2. Recording Processed Marker and Business Result in One Transaction

PostgreSQL example:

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

Inside **one database transaction**:

1. Attempt to insert `(billing, evt-1001)` into `processed_messages` protected by its unique key.
2. If the insert **reports already existing**, simply confirm it was already processed earlier; do not create a second invoice.
3. If the insert succeeds, insert the invoice with its `orderId` and amount.
4. Commit both. If creating the invoice fails, **roll back the processed marker too** so a valid retry is not blocked.
5. Only after the transaction commits does the consumer **ack** the RabbitMQ delivery.

**Never rely solely on a separate `SELECT exists` followed by an `INSERT` outside a transaction** for deduplication: two concurrent workers can both see "not found" and both execute. Unique constraints paired with transactions establish a tight concurrency boundary.

### 5.3. External Systems Require Extra Design

Sending emails, calling payment gateways, or invoking external APIs **do not automatically participate in a PostgreSQL transaction**. If an email is sent and the consumer crashes before recording `processed_messages`, retries can send the email again.

Implementation approaches:

- Use **idempotency keys** when supported by external APIs.
- Use a **transactional outbox**: commit business state and outbound messages in one DB transaction, while a separate publisher dispatches them with confirms.
- Persist workflow state, reconcile outcomes after timeouts, and classify **unknown success/failure** states.
- For email, use unique business keys and deduplication at the notification provider or app layer.

**Never claim exactly-once across broker, database, and HTTP solely because you use manual ack.** Document real-world limits explicitly in contracts.

## 6. Step 4 — Execute and Commit Before ACKing

After validation and deduplication, execute business logic inside a **clear transaction boundary**:

```text
receive delivery
    |
    v
decode / validate
    |
    v
begin transaction
    |-- try insert processed_messages (unique consumer_group, event_id)
    |-- if new: insert invoice (unique order_id)
    |
commit transaction
    |
    v
basic.ack(deliveryTag)
```

If business logic fails before commit, the transaction rolls back. The consumer **has not acked**, leaving room for recovery via retry or dead-lettering per policy.

| Where failure happens | Possible business state | Required decision |
|---|---|---|
| Before parsing finishes | Not executed | Reject/DLQ for data investigation |
| After validation, before transaction | Not executed | Bounded retry if transient error |
| Inside transaction, before commit | Rolled back if transaction designed properly | Retry per error class |
| After commit, before ACK | **Committed**, broker may not know | Redelivery must be handled by idempotency |
| While sending ACK | ACK outcome **may be uncertain** on connection error | Do not re-issue invoice on redelivery |
| After ACK | Broker marks queue delivery complete | No "undo ACK" exists if downstream later fails |

### 6.1. Calling External APIs

Suppose Billing calls a payment gateway and times out. A timeout **does not prove the payment failed**. You cannot blindly retry charging until the client sees a success and then ack.

Use **business idempotency keys**, query provider status (if supported), enforce timeouts, and build reconciliation flows. An **outbox** can separate "recording intent" from "calling another service" into stateful steps; the consumer acks once the work defined in **its receive contract** commits safely.

### 6.2. Order of Operations for Multi-Step Business Flows

If one message requires both a DB write and sending an email:

- Avoid sending emails inside long-held DB transactions without timeout bounds.
- Prefer writing DB state + an outbox event/command to send the email in the same transaction.
- After commit, ack the original message.
- An outbox publisher dispatches the email command with publisher confirms; Notification Service handles it idempotently from its own queue.

This architecture **narrows the atomic boundary** to the local database rather than pretending broker, database, and email provider share one distributed transaction.

## 7. Step 5 — Deciding ACK, NACK, Reject, or DLQ

With `autoAck=false`, the consumer must conclude each delivery's lifecycle:

```java
// Processing succeeded or verified already processed:
channel.basicAck(tag, false);

// Transient failure, immediate requeue (use only with controls):
channel.basicNack(tag, false, true);

// Permanent error or needs investigation flow:
channel.basicReject(tag, false);

// Equivalent single-delivery reject, no requeue:
channel.basicNack(tag, false, false);
```

**The second parameter of `basicAck` is `multiple`**, not requeue. `basicAck(tag, true)` acks all outstanding deliveries up to `tag` on that channel—dangerous when concurrent tasks complete out of order. Always use `multiple=false` per delivery unless using a verified batch-ack strategy.

`basicNack(tag, false, true)` requests requeue. Requeue **adds no built-in delay/backoff**; the message can be redelivered immediately. `basicReject(tag, false)` does not requeue; **dead-lettering occurs only if the queue has an appropriate DLX configured** and that DLX has a matching route. Without one, the message may be discarded.

### 7.1. Decision Table

| Processing result | Suggested ACK/NACK | Reason |
|---|---|---|
| Transaction committed successfully | `basicAck(tag, false)` | Delivery complete |
| Event ID already processed by **same consumer group** | `basicAck(tag, false)` | No second side effect needed |
| Invalid body or unsupported version | `basicReject(tag, false)` | Parking/DLQ for investigation; no hot retry |
| Transient infra failure, safe retry scheduler exists | Move to retry branch, then ACK once retry publish confirms | Avoid immediate requeue loops |
| Transient failure, no retry scheduler yet | Depends on policy: bounded unacked hold, close channel for redelivery, or dead-letter for reprocessing | No single ack/nack API provides built-in backoff |
| Uncertain whether transaction committed | Never assume failure and repeat side effects | Reconcile and rely on idempotency |
| ACK failed because channel closed | Do not send a compensating reject on another channel | Delivery may redeliver; rely on deduplication |

**Never wrap `basicAck` inside a broad `catch(Exception) { basicReject(tag, false); }`.** If the broker already received the ACK yet the client saw an `IOException`, sending reject again causes double-ack / unknown delivery tag or fails on a closed channel. Separate parse/business exceptions from ACK exceptions.

### 7.2. Delayed and Bounded Retries

One architectural option is a **retry queue** with TTL that dead-letters back to the processing exchange, or using a scheduler/outbox. Ensure you:

1. Track attempt count in **reliable application state**, not solely inferred from `redeliver=true`.
2. Apply backoff/jitter and a maximum attempt limit; move to parking/DLQ once exhausted.
3. If the consumer **manually republishes** a new retry message to a retry exchange, wait for publisher confirms before acking the original; losing connection between the two can still duplicate, requiring idempotency.
4. Prevent infinite DLX loops between the main queue and retry queue.
5. Measure retry rates and causes, not just DLQ depth.

Quorum queues support **delivery limits** and more reliable dead-lettering depending on version/config; these help, yet **do not replace business retry strategies**, especially for external dependencies with varying recovery times.

## 8. Java Client — Example Receive, Validate, Process, and ACK Loop

This example uses Java 17+, `com.rabbitmq:amqp-client`, and `com.fasterxml.jackson.core:jackson-databind` in a RabbitMQ lab with:

- Broker `localhost:5672`, vhost `rabbitmq_lab`, user `lab_student` with permissions on `lab.*` resources.
- Environment variable `RABBITMQ_PASSWORD` holding the password; no hardcoded credentials.
- A **direct exchange** for commands, a work queue, and a **DLX/DLQ** for rejected messages.

To focus on the ACK loop, the example logs results to the console and uses an **in-memory** `Set` to simulate duplicate detection. **This is not durable idempotency**: across process restarts or multiple workers, an in-memory set cannot replace the database transaction in Section 5.

### 8.1. Demonstration Program with Topology and Test Publisher

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class MessageProcessingLoopLab {
    private static final String EXCHANGE = "lab.pipeline.commands";
    private static final String QUEUE = "lab.pipeline.billing";
    private static final String DLX = "lab.pipeline.dlx";
    private static final String DLQ = "lab.pipeline.dlq";
    private static final ObjectMapper MAPPER = new ObjectMapper();

    record OrderEvent(String eventId, String orderId, long totalVnd) {}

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

        // For single-process demo use only.
        Set<String> processedInMemory = ConcurrentHashMap.newKeySet();
        CountDownLatch oneDelivery = new CountDownLatch(1);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, "invalid");

            channel.queueDeclare(QUEUE, true, false, false, Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "invalid"
            ));
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Publish one test message onto the same queue before consuming.
            byte[] payload = """
                    {"eventId":"evt-1001","orderId":"ord-9001",
                     "schemaVersion":1,"totalVnd":125000}
                    """.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-1001")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(EXCHANGE, "order.created",
                    true, props, payload);
            channel.waitForConfirmsOrDie(5_000);

            channel.basicQos(5);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    OrderEvent event = decodeAndValidate(
                            delivery.getBody(),
                            delivery.getProperties().getContentType());

                    if (processedInMemory.contains(event.eventId())) {
                        System.out.println("Duplicate event: " + event.eventId());
                    } else {
                        // LAB: illustrative side effect, no DB write.
                        System.out.printf("Invoice order=%s totalVnd=%d%n",
                                event.orderId(), event.totalVnd());
                        processedInMemory.add(event.eventId());
                    }
                } catch (JsonProcessingException
                         | IllegalArgumentException validationFailure) {
                    System.err.println(
                            "Reject invalid payload: "
                                    + validationFailure.getMessage());
                    // Do not requeue; moves to DLQ per configuration above.
                    channel.basicReject(tag, false);
                    oneDelivery.countDown();
                    return;
                }

                // ACK SEPARATE FROM catch(validation):
                // if ACK fails, never re-reject a delivery that
                // the broker may already have acknowledged.
                try {
                    channel.basicAck(tag, false);
                } finally {
                    oneDelivery.countDown();
                }
            };

            String consumerTag = channel.basicConsume(
                    QUEUE, false, onDelivery,
                    tag -> {
                        System.err.println("Consumer cancelled: " + tag);
                        oneDelivery.countDown();
                    });

            // Lab receives at most one delivery or waits up to 30 seconds.
            oneDelivery.await(30, TimeUnit.SECONDS);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }

    private static OrderEvent decodeAndValidate(byte[] body, String contentType)
            throws JsonProcessingException {
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException("Unsupported contentType");
        }
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode json = MAPPER.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new IllegalArgumentException("Invalid order schema");
        }

        return new OrderEvent(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

### 8.2. What to Observe

1. `exchangeDeclare`, `queueDeclare`, and `queueBind` establish the message path; the queue has a DLX so rejected messages **are not silently lost** in this lab.
2. `channel.confirmSelect` verifies the **publisher confirm** for the test message; that is a separate question from consumer `basicAck`.
3. `basicQos(5)` limits outstanding deliveries.
4. `basicConsume(..., false, ...)` picks manual ack; the callback executes **validate → check processed → simulate business work → ack**.
5. The invalid branch calls `basicReject(tag, false)`; the queue has a DLX and `invalid` binding to the DLQ.
6. The code separates `basicAck` errors from the parse/validation catch block to avoid **double-ack/reject**.
7. `CountDownLatch` only keeps the lab running for one delivery. Real systems run consumers across the service lifecycle with explicit shutdown and recovery.

**Two limitations to remember:** (a) `processedInMemory` vanishes when the JVM restarts, is unsafe across multiple instances, and lacks atomic transactions; (b) in the lab, `mandatory=true` is passed without registering a `basic.return` callback. A real system must handle returned messages and uncertain publish states; this lesson focuses on the **consumer loop**.

**If re-running on a queue that still holds old messages**, the first `basicConsume` may pick up an older message instead of the newly published one. Check `eventId` and `messages_ready`, and never test on production queues.

### 8.3. Avoid Arbitrary Channel Sharing Across Threads

The RabbitMQ Java Client discourages uncoordinated multi-threaded operations on the same `Channel`. ACKs must use the **delivery tag on the receiving channel**; if offloading work to a thread pool, coordinate ack/channel ownership carefully. `basicAck(tag, true)` from out-of-order workers is especially prone to double-acking and closing the channel.

In the example, callbacks are dispatched by the client and ACKed on the receiving channel. For real parallel processing, bound concurrency, choose an explicit ack strategy, and protect channel access. With Spring Boot, listener containers offer cleaner concurrency controls while still requiring transaction boundaries.

## 9. Spring AMQP — Receive, Validate, Transact, ACK

With Spring Boot and `spring-boot-starter-amqp`, `@RabbitListener` uses a **listener container** to manage AMQP registrations, prefetch, concurrency, and consumer lifecycle. For explicit ACK control, configure `AcknowledgeMode.MANUAL` and accept `Channel` in the listener method.

This example uses:

- Java 17+, Spring Boot/Spring AMQP, Jackson.
- `spring-jdbc` and the PostgreSQL JDBC driver for straightforward transactions.
- The two tables `processed_messages` and `invoices` created in Section 5.
- Named direct exchange `lab.pipeline.commands`, queue `lab.pipeline.billing`, and DLX `lab.pipeline.dlx`.

**The four snippets below belong to one Spring Boot application.** Their purpose is showing transaction and ACK placement clearly; a real system needs database migrations, metrics, logs, user permissions, and DLQ operations.

### 9.1. Topology Declarations for Main Queue and DLQ

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PipelineTopology {
    @Bean
    Declarables pipelineDeclarations() {
        DirectExchange commands =
                new DirectExchange("lab.pipeline.commands", true, false);
        DirectExchange deadLetters =
                new DirectExchange("lab.pipeline.dlx", true, false);

        Queue jobs = QueueBuilder.durable("lab.pipeline.billing")
                .deadLetterExchange("lab.pipeline.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
        Queue parking = QueueBuilder.durable("lab.pipeline.dlq").build();

        return new Declarables(
                commands, deadLetters, jobs, parking,
                BindingBuilder.bind(jobs).to(commands).with("order.created"),
                BindingBuilder.bind(parking).to(deadLetters).with("invalid")
        );
    }
}
```

**Note:** `deadLetterExchange`/`deadLetterRoutingKey` set optional arguments at queue declaration time. In production, managing DLX via a **RabbitMQ policy** can be more flexible; never re-declare an existing queue with incompatible arguments. A DLQ only works when exchange, queue, binding, and permissions are all properly configured.

### 9.2. Internal DTO and Transaction on a Separate Bean

Define the DTO for the supported contract:

```java
record OrderCreated(String eventId, String orderId, long totalVnd) {}
```

Create a separate `@Transactional` service so the processed-event marker and invoice commit or roll back together:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class BillingTransactionalService {
    private final JdbcTemplate jdbc;

    BillingTransactionalService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreated event) {
        // Example uses PostgreSQL and composite PRIMARY KEY
        // (consumer_group, event_id) on processed_messages.
        int inserted = jdbc.update(
                """
                INSERT INTO processed_messages (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "billing", event.eventId());

        if (inserted == 0) {
            // Billing consumer group already committed this event.
            // Do not create another invoice.
            return;
        }

        // order_id has a UNIQUE constraint on invoices.
        // If conflicting data arrives, an exception rolls back
        // the processed_messages marker in this transaction too.
        jdbc.update(
                """
                INSERT INTO invoices (order_id, total_vnd)
                VALUES (?, ?)
                """,
                event.orderId(), event.totalVnd());
    }
}
```

**Why a separate bean?** Spring `@Transactional` normally works via proxy when invoked from **another bean**. Self-invocation `this.apply(...)` inside the same class bypasses the proxy unless configured otherwise.

**Never put unconditional `ON CONFLICT DO NOTHING` on `invoices` to hide discrepancies.** If two different `eventId`s ask for different totals on the same `orderId`, the business constraint should catch it and trigger investigation rather than silently marking conflicting data "processed".

### 9.3. Listener Validates and ACKs After Service Commits

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class BillingPipelineListener {
    private final ObjectMapper mapper;
    private final BillingTransactionalService service;

    BillingPipelineListener(ObjectMapper mapper,
                            BillingTransactionalService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = "lab.pipeline.billing",
                    containerFactory = "manualPipelineFactory")
    public void handle(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreated event;

        try {
            event = parseAndValidate(message);
        } catch (JsonProcessingException | IllegalArgumentException ex) {
            // Permanently invalid payload: send to configured DLQ.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Separate bean: @Transactional commits or rolls back before returning.
            service.apply(event);
        } catch (DataAccessException ex) {
            // Demo preserves failure via DLQ for investigation and replay.
            // Production: classify transient errors and use backoff retries.
            channel.basicReject(tag, false);
            return;
        }

        // Success or duplicate handled: ACK only after commit.
        // If ACK fails, let container/lifecycle handle the failure.
        // NEVER catch ACK failure and re-reject the same delivery.
        channel.basicAck(tag, false);
    }

    private OrderCreated parseAndValidate(Message message)
            throws JsonProcessingException {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Unsupported content format");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode json = mapper.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("totalVnd").isIntegralNumber()
                || !json.path("totalVnd").canConvertToLong()
                || json.path("totalVnd").longValue() < 0) {
            throw new IllegalArgumentException("Invalid order schema");
        }

        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

Actual flow:

1. Spring listener container receives a delivery from RabbitMQ and calls `handle`.
2. `parseAndValidate` verifies codec/schema/value domains.
3. `service.apply` **attempts to write the processed marker and invoice in the same DB transaction**.
4. If the event was already processed, the transaction creates no extra invoice yet still completes normally.
5. **After the transaction commits**, the method calls `basicAck`.
6. For permanent or DB errors in this **demo**, the message is rejected to the DLQ when DLX routing works; real apps need transient-error classification and controlled replay.

**Limitation:** this pattern covers one PostgreSQL database. If you also call an external API or send email, that step does not automatically join the JDBC transaction. Use outbox/idempotency/reconciliation as in Section 6.

### 9.4. Configuring the Container in MANUAL Mode

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PipelineListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory manualPipelineFactory(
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

Here `AcknowledgeMode.MANUAL` lets the listener decide ACK/NACK. If using Spring container **AUTO** instead of MANUAL, the framework typically acks on success or rejects/requeues on error via its error handler; **never manually call `channel.basicAck` inside an AUTO listener** unless specifically designed to coordinate with the container.

Each consumer/channel must manage delivery tags within its scope. Creating **2–4 consumers** in the example shares load on one queue without duplicating events for other services.

### 9.5. Corresponding Connection and Publisher Configuration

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

For the publisher, serialize the DTO to JSON with Jackson and send to `lab.pipeline.commands` with key `order.created`, `contentType=application/json`, `contentEncoding=utf-8`, and `messageId=eventId`. When using `RabbitTemplate`, configure and **handle confirm/returns callbacks or equivalent**; merely enabling YAML properties does not prove every message routed to the intended queue.

For consumers running in a separate container from RabbitMQ, replace `localhost` with the reachable broker hostname. In production, use per-service accounts/credentials with least-privilege `read` access to their queues instead of sharing one user across all services.

### 9.6. What to Verify Before Considering Transactions Safe

- Both tables have the stated constraints; `processed_messages` has the **composite primary key**, and `invoices.order_id` is **UNIQUE**.
- `BillingTransactionalService.apply` is invoked through the Spring proxy so `@Transactional` takes effect.
- JDBC driver and transaction manager are wired to the right datasource.
- Exceptions trigger **rollback**, not caught and swallowed inside the transaction when rollback is needed.
- Consistency is tested when **two instances** receive the same `eventId` or the same `orderId` with different IDs.
- Messages are ACKed **after the transaction completes**, not merely after input validation.
- When transaction commit status is uncertain due to a DB connection drop at commit time, rely on **reconciliation and idempotency**, never assuming it always rolled back.

## 10. Controlled Error Handling and DLQ Design

### 10.1. Dead-Lettering Is Not an Automatic Retry Loop

In RabbitMQ, a queue can have a **dead-letter exchange (DLX)**. A message rejected via `basicReject(..., requeue=false)` or `basicNack(..., requeue=false)` can be dead-lettered per queue configuration; RabbitMQ **does not automatically create a DLQ** just because a consumer throws an exception.

A simple example:

```mermaid
flowchart LR
    P["Publisher"] --> E{"lab.pipeline.commands"}
    E --> Q[("lab.pipeline.billing")]
    Q --> C["Billing consumer"]
    C -->|"ACK on success"| Q
    C -->|"reject requeue=false"| DX{"lab.pipeline.dlx"}
    DX -->|"routing key invalid"| DLQ[("lab.pipeline.dlq")]
    DLQ --> I["Investigate / controlled replay"]
```

**The DLX/DLQ path must be verified:** does the exchange exist, is the DLQ bound with the right routing key, are permissions valid, and could the queue hit length/TTL limits or be deleted? A rejected message that cannot be dead-lettered may not end up where you expect.

### 10.2. Separate Permanent Failures from Delayed Retries

| Path | Goal | When to use |
|---|---|---|
| **Retry delay** | Retry after a pause when a dependency fails temporarily | Timeouts, brief DB outages, overloaded APIs |
| **Parking/DLQ** | Isolate and investigate unprocessable messages | Bad schema, unsupported version, exhausted retries |
| **Manual replay** | Replay after fixing code/data and verifying | Data investigated and approved by an operator |
| **Policy-based discard** | Drop messages with no remaining value/allowed to be lost | Only when explicitly permitted by the business contract |

In financial/invoicing flows, **never discard by default**. If a transient DB error routes directly to the DLQ as in the Spring demo above, establish an investigation/replay workflow; the lab uses that path to **avoid hot requeues**, not to claim DLQs are the optimal retry mechanism.

### 10.3. Deduplicate and Preserve Provenance During Replay

A message in the DLQ might have already caused **partial or full side effects** prior to the error. Before replaying:

1. Check `eventId`, error type, attempt count, and current business state.
2. Fix data or contracts if needed; never arbitrarily change `eventId` just to bypass deduplication filters.
3. If replaying as a new message, preserve **correlation/original event ID** and record operational history.
4. Publish with confirms/returns and handle uncertain outcomes.
5. Monitor transactions, ACKs, and remaining DLQ depth after replay.

**If an unprocessed message was wrongly marked processed**, replays will skip it. Therefore recording "processed" must share the same transaction as business side effects whenever both reside in the DB.

## 11. Concurrency, Ordering, and Consumer Lifecycle

### 11.1. Multiple Consumers on the Same Queue

With two Billing Service instances on `lab.pipeline.billing`, RabbitMQ distributes deliveries to eligible consumers. **Both instances do not each receive a copy.** This scales throughput while imposing requirements:

- Database **unique constraints** to block duplicate processing across instances.
- Prefetch sized to the transactions the service can actually handle.
- Never assume messages **commit in exact publish order** under concurrency, retries, and redeliveries.
- When scaling out, monitor DB pool usage, lock contention, and dead-letter rates.

If business logic requires per-`orderId` ordering, design key-based partitioning/serialization or single active consumer where compatible with queue type and requirements. Simply calling `basicConsume` or calling a queue "FIFO" **is not enough** to guarantee **business completion order** across multiple workers.

### 11.2. Graceful Shutdown

A controlled shutdown should:

1. Cancel subscriptions or pause listener containers to stop accepting new deliveries.
2. Wait for in-flight transactions to complete within operational deadlines.
3. ACK committed deliveries; handle uncommitted ones per policy without reckless ACKs.
4. Close channels and connections after active work settles.
5. Expect redelivery if the broker has to re-dispatch unacked deliveries.

`basicCancel(consumerTag)` cancels the subscription—**it does not delete the queue** or auto-commit in-flight transactions. Abruptly killing the JVM can make the broker redeliver unacked messages.

### 11.3. Channels and Delivery Tags

Delivery tags are scoped solely to the **receiving channel**. ACKing on the wrong channel, double-ACKing, or calling `basicAck(tag, true)` when workers finish out of order can trigger `PRECONDITION_FAILED` and close the channel.

**Recommendation:** in the Java Client, coordinate ACKs on valid channels and avoid uncoordinated `Channel` sharing across threads. In Spring AMQP, use supported listener container factories/concurrency patterns and keep `AUTO` or `MANUAL` mode aligned with your code.

### 11.4. When a Consumer Is Cancelled by the Broker or Loses Connection

Possible causes:

- Queue deleted or topology altered while consumers are active.
- Channel closed due to protocol error or invalid tag ACK.
- Connection dropped due to network, heartbeat timeout, or broker restart.
- Consumer ran out of credit because prefetch filled up with stuck unacked deliveries.
- Downstream dependency (DB/API) hung, preventing callbacks from completing.

The Java Client provides cancellation callbacks and configurable connection recovery; Spring listener containers have their own lifecycle/recovery. **Connection recovery does not resolve uncertain DB commit outcomes** and never replaces idempotency. In Spring, avoid stacking conflicting recovery mechanisms without verifying behavior.

## 12. Observing and Operating the Processing Loop

A useful dashboard reflects **both the queue and business execution**.

| Metric | How to read it | Investigation hint |
|---|---|---|
| `messages_ready` | Messages waiting to be delivered | Consumer count, throughput, bindings, backlog |
| `messages_unacknowledged` | Delivered messages not yet ACKed | Slow transactions, stuck callbacks, excessive prefetch |
| `consumers` | Active registered subscriptions on queue | Connections, deployments, cancellations, permissions |
| Deliver/ack rate | Delivery vs. completion throughput | Processing errors, concurrency, DB pool |
| Redelivery rate | Deliveries being re-sent | Connection drops, nack/requeues, consumer crashes |
| DLQ depth/rate | Messages failing the happy path | Schema errors, DB issues, quotas, app versions |
| Database transaction latency | Business execution duration | Lock contention, DB pool, slow queries |
| Duplicate detection rate | Rate of already-processed event IDs | Publish retries, redeliveries, dedupe policy |
| Publish confirm/return rate | Upstream publish health | Broker flow control, unroutables, timeouts |
| Memory/disk alarms | Broker may throttle via flow control | Capacity planning, queue growth, resource limits |

When seeing no messages in a queue, **`messages_ready=0` does not prove no messages arrived**: consumers may have processed and ACKed them quickly. Conversely, large `messages_unacknowledged` does not automatically mean lost data; inspect processing times, timeouts, and whether consumers are still making progress.

### 12.1. Inspection Commands in a RabbitMQ Lab

Assuming RabbitMQ runs in container `rabbitmq-lab` with virtual host `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

These commands require administrative access to the container/broker. In real environments, use a dedicated monitoring account or Management API—**never grant consumer accounts full cluster admin rights** just to scrape metrics.

### 12.2. Structured Tracing and Logging

A helpful processing log:

```json
{
  "service": "billing",
  "queue": "lab.pipeline.billing",
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "outcome": "processed",
  "durationMs": 27
}
```

Never use `deliveryTag` as a global identifier in logs, as it is only channel-scoped. You can log delivery tag and consumer tag for local debugging, yet **contract `eventId` and correlation IDs** are what tie publisher, consumer, and redeliveries together.

Never log full message bodies containing PII, card numbers, or secrets. When retaining failed payloads in a DLQ, enforce access control, retention limits, and investigation procedures.

## 13. Processing Loop Test Matrix

| ID | Test condition | Expected outcome |
|---|---|---|
| T1 | Valid V1 JSON, new event | Single transaction inserts invoice + processed_messages; ACK after commit |
| T2 | Same `eventId` sent again | No duplicate invoice; ACK because already processed |
| T3 | Two workers receive duplicate `eventId` from publisher retry | Unique constraint/transaction blocks duplicate side effect |
| T4 | Different event ID yet `orderId` already has an invoice | Business unique constraint catches it; investigate instead of silently overwriting |
| T5 | Missing `orderId` or `totalVnd < 0` | Validation fails; no DB write; reject/park per policy |
| T6 | `schemaVersion=99` | Not parsed as V1; not hot-retried forever |
| T7 | DB unavailable before commit | Not marked processed; bounded retry or DLQ for replay |
| T8 | DB committed, connection lost before ACK | Redelivery; dedupe check skips second invoice |
| T9 | ACK fails due to closed channel | Do not blindly send second reject; monitor recovery |
| T10 | Small prefetch, many messages | Unacked capped; broker waits for ACKs before sending more |
| T11 | Queue lacks DLX yet rejects with `requeue=false` | Message can be lost; verify policy before production |
| T12 | DLX exists yet routing key doesn't match DLQ | Message missing from expected parking queue; catch topology bug |
| T13 | Spring consumer in AUTO mode | Framework handles ACK based on listener outcome and error config |
| T14 | Spring consumer in MANUAL mode | Code ACKs/NACKs exact delivery tag and channel; container doesn't double-ack |
| T15 | Two consumers on same Billing queue | Share deliveries; not every instance gets every event |
| T16 | Separate queues for Billing and Notification | Each queue tracks ACK state independently |

**Environment note:** to simulate disconnects, service restarts, or policy edits, use only an **isolated lab vhost/queue**. Never delete queues with critical messages or stop production brokers for practice.

## 14. Hands-On Exercises

### Exercise 1 — Trace the Path to ACK

Starting from an `order.created.v1` event, diagram the flow: publisher, topic/direct exchange, Billing queue, listener, validation, transaction, ACK, and DLX/DLQ.

**Question:** should the processed-event marker be written before or after saving the invoice? Can it run in a separate transaction?

**Hint:** write both the processed-event marker and the invoice in the **same DB transaction**, rolling back both if either fails; ACK only after commit.

### Exercise 2 — Error Classification

Given six messages/jobs:

1. Body fails JSON parsing.
2. V2 event arrives at a V1-only consumer.
3. DB loses connection for 10 seconds.
4. Event `evt-1001` already committed yet redelivers.
5. Payment gateway times out after receiving the request.
6. `totalVnd=-1`.

**Hint:** (1), (2), (6) are permanent errors needing investigation; (3) can usually use bounded retry; (4) should ACK after dedupe check; (5) requires idempotency/reconciliation instead of assuming the charge never ran.

### Exercise 3 — Experiment with Prefetch and Concurrency

Publish 20 valid messages, set `prefetch=2` with two consumers on one queue, and add simulated processing delay in the lab. Watch `ready`, `unacked`, and ack rate. Then raise `prefetch` to 10 and explain when throughput increases vs. when it only buffers more in-flight messages.

### Exercise 4 — Replay from DLQ

Send a schema-invalid message to the DLQ in the lab. After fixing the consumer or data, build a replay workflow preserving `eventId`, using publisher confirms, and logging outcomes. Test replaying an already-processed message to verify no duplicate invoice is created.

### Exercise 5 — Failure Between DB Commit and ACK

Simulate an event committing an invoice while losing the ACK. Let another Billing instance receive the redelivery, then inspect `processed_messages` and `invoices`.

**Expected outcome:** the unique constraint/transaction blocks a second side effect and the consumer ACKs safely. Do not use the `redeliver` flag as a business counter.

### Exercise 6 — Compare Spring AUTO and MANUAL

Use two separate lab listeners to test:

- With Spring `AUTO`, the method throws an exception and the container applies reject/requeue policy.
- With Spring `MANUAL`, the method ACKs the exact tag **after** transaction commit or rejects explicitly.

**Explanation:** Spring `AUTO` lets the container decide ACK based on execution, **not** AMQP `autoAck=true`; in MANUAL, the application must ensure every delivery reaches an explicit disposition.

## 15. Review Questions

**Q1.** Why not ACK immediately upon receiving JSON?

**A:** Validation and business commit have not happened yet; early ACKing lets the broker drop the delivery even if business work fails.

**Q2.** Why can a successful DB commit followed by ACK still risk redelivery?

**A:** The connection can drop before the broker receives the ACK. Consumers must use idempotency to prevent executing business logic twice.

**Q3.** Does RabbitMQ automatically join a PostgreSQL transaction with `basicAck`?

**A:** No. Those are two separate boundaries requiring commit-then-ack and deduplication.

**Q4.** Can `deliveryTag` serve as a cross-service deduplication key?

**A:** No. Delivery tags are channel-scoped; use a stable event ID or business key.

**Q5.** Why is a unique constraint better than `SELECT exists` then `INSERT`?

**A:** Two workers can both observe "not exists" simultaneously and both write; a unique constraint inside a transaction handles concurrency atomically.

**Q6.** Does `basicReject(tag, false)` automatically create a DLQ?

**A:** No. The queue must have a DLX and matching binding to a DLQ; otherwise the message can be discarded.

**Q7.** Should permanently malformed JSON be immediately requeued?

**A:** No. Permanent errors do not fix themselves and create hot loops; park/investigate instead.

**Q8.** If Billing already processed `evt-1001`, should Notification skip that event ID?

**A:** Not just because Billing processed it. Each consumer group keeps its own idempotency state.

**Q9.** Does Manual ACK in Spring mean sharing one channel across all threads?

**A:** No. The listener container manages consumers/channels; ACK must use the supplied channel and delivery tag without arbitrary cross-thread sharing.

**Q10.** Does `prefetch=10` mean only 10 messages can sit in the queue?

**A:** No. It limits outstanding deliveries per applicable scope; additional messages stay Ready in the queue.

## 16. References

Cross-check behaviors that vary by RabbitMQ, Java Client, and Spring versions:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, NACK, delivery tags, and publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): subscriptions, consumer lifecycle, and delivery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer prefetch mechanics.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): configuring DLX and dead-lettering.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits and durability conditions.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basic.consume`, channels, recovery, and ACK.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener containers, AUTO/MANUAL ack, retries, and error handling.

## 17. Summary

A reliable consumer processing loop requires clear stages: **receive → validate → deduplicate → execute/commit → ACK**. RabbitMQ delivers messages and receives acknowledgements; the application is responsible for **validating bodies, enforcing contracts, controlling transactions, and managing business side effects**. Because DB commits and ACKs are not atomic together, consumers must support idempotency to handle redeliveries safely.

In asynchronous integration systems using RabbitMQ with Java or Spring AMQP, coordinate **prefetch, concurrency, publisher confirms, consumer acknowledgements, bounded retries, dead-letter queues, quorum queues where needed, security, and monitoring**. The goal is not pretending every message arrives strictly once, but ensuring **every delivery and every retry leaves the system in a verifiable, correct business state**.
