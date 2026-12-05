# Designing Retries for Ambiguous Outcomes and Preventing Duplicate Processing

## 1. The Problem: Sent Successfully, Yet the Producer Does Not Know

In **Spring AMQP**, applications typically use `RabbitTemplate` to send events to RabbitMQ and `@RabbitListener` to process them in downstream services. Exchanges, queues, and bindings handle **routing**; publisher confirms and returns provide **publish outcome visibility**; consumer ACK/NACK and retries/dead-lettering manage **consumer-side deliveries**. Even so, a reliable asynchronous system still faces a hard scenario: **the message may have reached the broker, yet the producer received no answer**.

For example, `Order Service` emits `orders.created` so `Billing Service` creates a payment request:

1. Order Service commits the order to the database.
2. It publishes an event with `messageId=evt-101` to exchange `orders.events`.
3. RabbitMQ receives the message and routes it into queue `billing.orders`.
4. The broker sends a publisher confirm ACK.
5. The network drops before the ACK reaches the application.
6. The producer only observes a timeout and **does not know whether the event was received**.

If it **does not resend**, a message that never actually reached the broker may be lost. If it **resends**, a message that already reached the broker may be published again and the consumer may execute side effects twice. This is the tension between **at-least-once delivery** and **duplicate processing**.

This lesson belongs to the **Confirms and Returns** chapter of the **SPRING_AMQP** module, focusing on designing both sides:

- **Publisher:** use confirms/returns with proper semantics, durably save events in a transactional outbox, retry with bounds when outcomes are ambiguous, and **keep the event ID unchanged**.
- **Consumer:** use an inbox/idempotency key, database transactions, and error handling so duplicate messages never produce duplicate side effects.
- **Operations:** distinguish timeouts, NACKs, returned messages, poison messages, and dead-lettered messages; trace events across publishes, retries, and redeliveries.

After this lesson, you can design an event-publishing pipeline where network faults **never permanently lose send intent**, without turning every retry into a brand-new business transaction.

## 2. Distinguishing Confirmation Types in AMQP 0-9-1

An application must place each signal within its **proper scope**:

| Mechanism | Origin | What it tells you | What it does **not** guarantee |
| --- | --- | --- | --- |
| **Publisher confirm ACK** | RabbitMQ → publisher, on publish channel | Broker processed the publish per publisher confirms semantics | Consumer finished processing, consumer DB committed, message entered the **intended business queue** |
| **Publisher confirm NACK** | RabbitMQ → publisher | Broker did not confirm publish successfully; handle failure/uncertain outcome | Every target queue definitely did not receive the message |
| **Publisher return** | RabbitMQ → publisher when `mandatory` applies and message is unroutable | Message returned because routing at broker found no matching queue | Broker storage failure, message expiry, or consumer processing failure |
| **Consumer ACK** | Consumer → RabbitMQ on receive channel | Consumer confirmed processing/taking responsibility for the delivery | Producer automatically knows downstream business succeeded |
| **Consumer NACK/reject** | Consumer → RabbitMQ | Requests failed-delivery handling per `requeue` and queue configuration | Automatically equivalent to publisher publish failure |
| **Business result** | Business database/API | Intended work committed or reached a definite state | Inferable solely from publisher confirm or delivery ACK |

```mermaid
sequenceDiagram
    participant P as Order Service / Publisher
    participant X as RabbitMQ Exchange
    participant Q as billing.orders Queue
    participant C as Billing Consumer
    participant DB as Billing Database
    P->>X: basic.publish(eventId=evt-101)
    X->>Q: Route via binding
    X-->>P: Publisher confirm ACK
    Q->>C: Delivery
    C->>DB: Transaction processing evt-101
    DB-->>C: Commit succeeds
    C-->>Q: Consumer ACK
    Note over P,DB: Confirm ACK and consumer ACK are two independent signals
```

With a valid exchange name whose routing key matches no binding, the broker **can still send a publisher confirm ACK** for an unroutable publish. To observe that case, enable `mandatory` and publisher returns, or configure an alternate exchange with a fallback queue and monitor that fallback queue.

### 2.1. Returns and Confirm ACKs Can Coexist

An unroutable message with `mandatory=true` can be **returned first**, and the publisher still receives a **confirm ACK**. The two signals do not contradict:

- **Return:** routing found no matching destination queue.
- **Confirm ACK:** the broker processed the publish under confirm semantics, even though the message is not in a destination queue.

Conversely, if an alternate exchange routed the message to a fallback queue, it will not necessarily be returned; nor does publisher confirm ACK indicate whether the message landed in the **normal queue** or the **fallback queue**. Therefore, for business routing contracts, inspect topology and queue metrics.

### 2.2. Missing Confirm Does Not Equal Failed Send

When `RabbitTemplate` times out waiting for a confirm, at least these possibilities exist:

1. The broker **never received** the message.
2. The broker **received it** but has not finished processing or sending the confirm.
3. The broker **sent** the confirm, but the network dropped it in transit.
4. The confirm reached the client, but the app crashed before persisting success to the database.

In all four cases, producer logs may end in "uncertain". **You cannot infer the true message state from a timeout alone.** A solid design records `UNKNOWN` and relies on **at-least-once retries + idempotent consumers**, rather than guessing the message was never sent.

## 3. Post-Publish Decision Matrix

Suppose the producer uses Spring AMQP with `publisher-confirm-type: correlated`, `publisher-returns: true`, `template.mandatory: true`, and verified destination queues in topology:

| Received outcome | Practical classification | Outbox decision | Why |
| --- | --- | --- | --- |
| Confirm **ACK**, no return | `CONFIRMED` | Can mark published per routing contract | Broker confirmed publish; not business consumer confirmation |
| Confirm **ACK**, **return present** | `UNROUTABLE` | Retain event and escalate to routing fix/quarantine; avoid infinite tight retries | Broker processed publish, yet no destination queue existed |
| Confirm **NACK** | `UNKNOWN_OR_FAILED` | Retain record, investigate or schedule retry | Do not assume all destination queues missed the message |
| Confirm wait **timed out** | `UNKNOWN` | Retain record, retry after backoff | Broker may have already received it |
| Connection/channel closed during publish | `UNKNOWN` unless proven definitely unsent | Do not delete outbox row; controlled retry needed | Network boundary leaves outcome uncertain |
| Converter/schema error before sending | `LOCAL_VALIDATION_ERROR` | Fix payload or quarantine; **do not** blindly retry | Deterministic errors rarely vanish by waiting |
| Routed to queue while **consumer offline** | Publish can ACK | Monitor backlog; do not misclassify as return | Queue still accepts messages even when consumers are down |

**Important rule:** `CONFIRMED` only proves one leg of the system. To know whether Billing created a payment request, maintain dedicated business status or an independent reply event.

In applications where multiple queues bind the same routing key, a publish might be accepted by one queue and rejected by another (e.g., overflow policy). When retrying the entire publish, the queue that already accepted it can receive a **duplicate**. This is yet another reason consumer idempotency is mandatory.

## 4. Preserving Event Identity Across Retries

### 4.1. Message ID, Correlation ID, and Delivery Tag Are Not the Same

| Value | Scope | Rule for retries |
| --- | --- | --- |
| `eventId` / `messageId` | One **logical event** | Generate once, **keep constant** across republishes of the same event |
| `orderId` | One business entity | May appear across multiple distinct events for the same order |
| `correlationId` | One workflow/request | May be shared across multiple events in the same flow |
| `CorrelationData.id` | Tracking one publish/confirm in Spring AMQP | Can be `eventId` or `eventId + attempt` for correlation; does not replace `messageId` |
| Delivery tag | One specific consumer channel | Reissued by broker per delivery; **never** use as dedup key |
| Trace/span ID | Distributed tracing context | Correlates logs and spans; not a business event ID |

One order can emit `orders.created`, `orders.confirmed`, and `orders.cancelled`. Using only `orderId` as a dedup key would make Billing accidentally ignore valid subsequent events. A dedup key must identify the exact unit of business side effect, typically **`(consumerName, eventId)`**.

### 4.2. Generate the ID When Creating the Event, Not When Retrying

**Wrong**:

```java
for (int attempt = 0; attempt < 3; attempt++) {
    // Wrong: every retry becomes a brand-new eventId.
    String eventId = UUID.randomUUID().toString();
    rabbitTemplate.convertAndSend(
            "orders.events", "orders.created", payload,
            m -> {
                m.getMessageProperties().setMessageId(eventId);
                return m;
            });
}
```

**Correct in principle**:

```java
// Event is created and persisted before publishing.
String eventId = eventFromOutbox.eventId();

for (int attempt = 0; attempt < maxAttempts; attempt++) {
    // All retries of the SAME event reuse the same eventId.
    publishAttempt(eventId, eventFromOutbox.payload());
}
```

This loop only illustrates identity; in production **never retry inside a tight synchronous loop**. Use a durable outbox, backoff, timeouts, retry caps, and crash recovery.

A message can also be **redelivered** by the broker even when the publisher never retried—for example, when a consumer commits its DB transaction and loses connection before ACKing. Both publish retries and consumer redeliveries demand the same principle: **idempotent side effects**.

## 5. Reference Architecture: Transactional Outbox + Idempotent Inbox

To avoid losing publish intent if Order Service crashes, save the event in an **outbox within the same transaction that saves the order**. To avoid duplicating side effects on repeated messages, Billing records processed events in an **inbox/processed-events table within the same transaction that updates business data**.

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction"]
    TX --> O["Orders table"]
    TX --> OUT["Outbox<br/>stable eventId"]
    OUT --> WORK["Outbox dispatcher<br/>publish + confirm/return"]
    WORK --> X["orders.events<br/>Exchange"]
    X -->|"orders.created"| Q["billing.orders"]
    Q --> L["@RabbitListener"]
    L --> BTX["Billing DB transaction"]
    BTX --> IN["Inbox / processed_events<br/>UNIQUE(consumer,eventId)"]
    BTX --> BILL["Billing business state"]
    WORK -.->|"UNKNOWN -> retry"| OUT
    L -.->|"ACK after commit"| Q
```

Separate two guarantees clearly:

- **Outbox:** eliminates the risk of committing an order without keeping a record to emit the event. If a publish succeeds before the outbox status updates, the dispatcher may resend; that is **at-least-once** behavior.
- **Inbox + transaction:** when the same `eventId` arrives again, the consumer detects the duplicate, skips already-committed side effects, and still ACKs cleanly per policy.

This is **at-least-once delivery + idempotent processing**, **not** an atomic distributed transaction across RabbitMQ and both databases.

## 6. Publisher-Side Transactional Outbox

### 6.1. Writing Business Changes and Outbox in One Database Transaction

Illustrative SQL schema (syntax may need adaptation for your RDBMS):

```sql
CREATE TABLE orders (
    order_id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(40) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    exchange_name VARCHAR(200) NOT NULL,
    routing_key VARCHAR(200) NOT NULL,
    payload TEXT NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP WITH TIME ZONE NOT NULL,
    lease_until TIMESTAMP WITH TIME ZONE,
    last_error TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confirmed_at TIMESTAMP WITH TIME ZONE
);
```

Write in the same transaction:

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('order-123', 'CREATED');

INSERT INTO outbox_events(
    event_id, aggregate_id, event_type,
    exchange_name, routing_key, payload, status, next_attempt_at
) VALUES (
    'evt-101', 'order-123', 'orders.created',
    'orders.events', 'orders.created',
    'order-123',
    'PENDING', CURRENT_TIMESTAMP
);

COMMIT;
```

Throughout this example, the payload is kept simple as the string `order-123`; `eventId` lives in the outbox record and is placed into AMQP `messageId` on publish. If your app uses JSON, producer and consumer must share a consistent JSON contract/converter rather than reading a raw JSON body as an order ID.

If the transaction rolls back, neither the order nor the outbox event is created. If it commits and the service dies, the `PENDING` row remains for the dispatcher to send.

**Never keep the order-creation DB transaction open while waiting for a publisher confirm.** A long network timeout would hold DB locks and connections needlessly. The outbox worker picks up and publishes rows **after** the order transaction commits.

### 6.2. Outbox States and Transition Timing

A simple state machine:

```mermaid
flowchart TD
    P["PENDING"] -->|"Claim via lease"| I["IN_FLIGHT"]
    I -->|"ACK, no return"| S["CONFIRMED"]
    I -->|"ACK + return"| R["ROUTING_ERROR"]
    I -->|"NACK / timeout / connection fail"| W["RETRY_WAIT"]
    W -->|"nextAttemptAt reached"| I
    I -->|"Worker crash, lease expired"| W
    R -->|"Fix topology and controlled redrive"| W
    W -->|"Retry budget / deadline exceeded"| M["MANUAL_REVIEW"]
```

Principles:

1. `CONFIRMED` only marks the **publish leg**; it does not say Billing succeeded.
2. `RETRY_WAIT` preserves **`eventId` and original payload**, updating only attempt count, latest error, and next schedule.
3. `ROUTING_ERROR` typically requires fixing exchange/binding/routing key; repeatedly resending unchanged just produces more returns.
4. Worker crashes during `IN_FLIGHT` must recover via **lease timeouts** or an equivalent mechanism. Once a lease expires, the row becomes eligible again.
5. `MANUAL_REVIEW` is an operational state, not automatic deletion; business rules decide whether to redrive or compensate.

### 6.3. Multiple Workers: Claiming via Leases or Appropriate Locks

When running multiple outbox dispatcher instances, they must not freely grab the same `PENDING` record and publish concurrently. Strategies include:

- `SELECT ... FOR UPDATE SKIP LOCKED`, marking `IN_FLIGHT` with a lease in **a short transaction**, committing, and then publishing.
- Conditional updates keyed by status/lease/version, checking affected row counts.
- Partitioning outbox rows by tenant/aggregate, or using leader election.

**Even if claiming prevents concurrent work, it cannot guarantee exactly-once publishing.** A worker may publish successfully and crash before updating the outbox; the lease expires and another worker resends. Consumer deduplication remains essential.

If an app requires per-order event ordering, add sequence/aggregate version numbers and design claiming/retries so newer events do not leapfrog older ones and corrupt business logic. Stable IDs alone do not enforce ordering.

## 7. Spring Boot Configuration for Publisher Confirms and Returns

### 7.1. Dependencies and Configuration

Spring Boot commonly uses:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    connection-timeout: 5s
    requested-heartbeat: 30s
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 20
```

Meaning:

- `publisher-confirm-type: correlated` enables correlated publisher confirms via `CorrelationData` and callbacks/futures.
- `publisher-returns: true` plus `template.mandatory: true` enables observing messages unroutable to any queue.
- `default-requeue-rejected: false` in this example rejects uncaught exceptions without requeueing; if the queue has a DLX configured, the broker dead-letters them. Pair with a **bounded retry policy** for transient failures rather than sending everything straight to the DLQ.
- `acknowledge-mode: auto` means **the Spring listener container ACKs after the handler method succeeds**; it is not RabbitMQ Java client `autoAck=true`.

This configuration does not replace business outcome verification. Settings must also match your project's Spring Boot / Spring AMQP version. The `guest` account normally only connects from localhost by default in RabbitMQ; production must use dedicated accounts, vhosts, and permissions.

### 7.2. Declaring the Example Topology

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String KEY = "orders.created";
    public static final String QUEUE = "billing.orders";
    public static final String DLX = "orders.dead";
    public static final String DLQ = "billing.orders.dlq";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    Declarables orderResources() {
        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        DirectExchange dlx = new DirectExchange(DLX, true, false);

        Queue work = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue dead = QueueBuilder.durable(DLQ).build();

        Binding route = BindingBuilder.bind(work).to(exchange).with(KEY);
        Binding deadRoute = BindingBuilder.bind(dead).to(dlx).with(DEAD_KEY);

        return new Declarables(exchange, dlx, work, dead, route, deadRoute);
    }
}
```

`RabbitAdmin` declares these resource beans when auto-declare is enabled and connections/permissions are valid. Never assume exchanges/queues exist simply because beans exist in code. If a queue with the same name but differing arguments already exists, the broker may reject declaration with `PRECONDITION_FAILED`; never delete production queues as a quick fix.

In this flow, the DLQ is for **deliveries a consumer failed to process after error policies**, **not** the default storage for publisher timeouts or unpublished events.

## 8. Publisher Example: `CorrelationData` + Future to Classify Outcomes

### 8.1. A Single Send Attempt, Without Guessing Retries

The code below represents **one send attempt** for an outbox record, intentionally avoiding marking the DB complete on its own. The outbox coordinator updates state and retry schedules in a separate transaction.

```java
package example.messaging;

import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmingOrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ConfirmingOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public enum Outcome {
        CONFIRMED,       // ACK and no return
        UNROUTABLE,      // Returned message present
        UNKNOWN          // NACK, timeout, or connection loss...
    }

    public record OutboxEvent(
            String eventId,
            String payload) {}

    public Outcome sendOnce(OutboxEvent event) {
        // This ID correlates the publisher confirm.
        CorrelationData correlation = new CorrelationData(event.eventId());

        try {
            rabbitTemplate.convertAndSend(
                    OrdersTopology.EXCHANGE,
                    OrdersTopology.KEY,
                    event.payload(),
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(event.eventId());
                        message.getMessageProperties()
                                .setType("orders.created");
                        message.getMessageProperties()
                                .setHeader("eventType", "orders.created");
                        message.getMessageProperties()
                                .setHeader("schemaVersion", 1);
                        message.getMessageProperties()
                                .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation);

            // Wait for the confirm belonging to this exact publish/correlation data.
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            // With returns and mandatory enabled, Spring sets returned message
            // on CorrelationData before the future completes.
            if (!confirm.isAck()) {
                return Outcome.UNKNOWN;
            }
            if (correlation.getReturned() != null) {
                return Outcome.UNROUTABLE;
            }
            return Outcome.CONFIRMED;

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (ExecutionException | TimeoutException | AmqpException ex) {
            // Do not assume the broker definitely never received the message.
            return Outcome.UNKNOWN;
        }
    }
}
```

**Conditions for this example to hold:** `publisher-confirm-type: correlated`, `publisher-returns: true`, `template.mandatory: true`, and valid topology must be active. In Spring AMQP versions supporting correlated futures with returned messages, the returned field is populated before the future completes; verify your stack's exact API/release.

In this code, `UNROUTABLE` takes precedence whenever a returned message is present; in real apps, log both `confirm.isAck()`/reason and return `replyCode`, `replyText`, exchange, and routing key for accurate diagnostics. Never delete an `UNROUTABLE` row from the outbox without a business decision; fix routing and perform a controlled redrive.

If the producer throws an exception due to invalid data **before sending**, classify it as `INVALID_PAYLOAD`/quarantine instead of lumping it into `UNKNOWN`; this minimal example focuses on network/confirm uncertainty. Run converter and schema validation before claiming outbox records.

### 8.2. Why Use `CorrelationData` Instead of Only Reading ACK Logs?

Under concurrent publishing, confirms do not arrive synchronously with HTTP requests or business loops. `CorrelationData` pairs each publish with its outcome. In advanced designs you can use:

- `CorrelationData.id = eventId + ":" + attemptNo` to distinguish **attempts**, while keeping AMQP `messageId = eventId` constant.
- `CorrelationData.getFuture()` to await asynchronously or react upon future completion.
- A worker/dispatcher that writes outbox state once an outcome is verified and ensures **only the active attempt** updates the row.

The key is **separating logical event identity from send attempt identity**. Never increment `messageId` whenever `attemptNo` increments.

### 8.3. Waiting on a Future Is Not a Transaction

`getFuture().get(5, TimeUnit.SECONDS)` demonstrates synchronous waiting, which is easy to learn but suboptimal for throughput if every row blocks a thread for seconds. Under high load, handle confirms asynchronously with concurrency-safe outbox updates and bound the number of in-flight unconfirmed messages.

Furthermore, a future returning ACK **does not atomically commit outbox status**. If ACK arrives yet the DB update fails, the row stays `PENDING/IN_FLIGHT` and can be resent. Consumer idempotency is an essential safeguard.

## 9. Retry Coordinator: Bounded, Scheduled, and Stateful

### 9.1. Outbox Dispatcher Pseudocode

```text
each cycle:
  claim a batch of eligible outbox events using a lease
  for each event:
    if business deadline expired -> mark EXPIRED/REVIEW per business rules
    if payload/schema invalid -> QUARANTINE, do not hot-retry
    outcome = sendOnce(event)
    if CONFIRMED:
       attempt to mark outbox CONFIRMED in a separate transaction
    if UNROUTABLE:
       persist return details; ROUTING_ERROR; alert on routing contract
    if UNKNOWN:
       increment attempt; compute nextAttemptAt via backoff + jitter
       if retry budget exceeded -> MANUAL_REVIEW
       else -> RETRY_WAIT
  if worker crashes -> once lease expires, eligible rows are reclaimed
```

Align single-publish timeouts with lease durations. A lease that is too short can let a second worker reclaim an event while the first is still awaiting confirm; a lease that is too long slows crash recovery. Renew/heartbeat leases for long operations or bound single-attempt duration.

### 9.2. Exponential Backoff with Jitter

A reference retry schedule:

| Failed attempt | Base backoff | Illustrative jitter range |
| --- | --- | --- |
| 1 | 1 second | 0.5–1.5 seconds |
| 2 | 2 seconds | 1–3 seconds |
| 3 | 4 seconds | 2–6 seconds |
| 4 | 8 seconds | 4–12 seconds |
| 5 | 16 seconds | 8–24 seconds |
| 6 and above | Cap, e.g., 30 seconds | Controlled variance |

These are only examples. Factor in load, deadlines, timeouts, latency budgets, and scale. Never let thousands of dispatchers retry simultaneously exactly one second after an outage: **jitter** prevents retry storms.

A simple delay helper (illustrative, Java 17+):

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class Backoff {
    private Backoff() {}

    public static Duration nextDelay(int failedAttempt) {
        int exponent = Math.max(0, Math.min(failedAttempt - 1, 10));
        long baseMs = Math.min(30_000L, 1_000L << exponent);
        long jitterMs = ThreadLocalRandom.current()
                .nextLong(baseMs / 2, baseMs + baseMs / 2 + 1);
        return Duration.ofMillis(jitterMs);
    }
}
```

In production, persist `nextAttemptAt` **in the outbox DB** rather than relying solely on in-memory `Thread.sleep()`. Across restarts, retry schedules remain intact.

### 9.3. Errors That Should Not Be Retried As-Is

- `UNROUTABLE` due to missing binding/queue, wrong exchange, or wrong routing key: fix topology/contract first; hot-retrying simply generates more returns.
- Malformed payload schema, unserializable payload, or missing required fields: fix data or route to manual handling.
- Bad authorization/vhost: fix configuration and permissions.
- Event past business deadline and no longer valid: apply expiry/compensation rules instead of replaying as active.
- Repeated poison message at consumer: apply bounded retries, DLQ/quarantine, and redrive after bug fixes.

**Never change the event ID to "bypass" deduplication after an error.** When a genuinely new business event occurs, emit a new event with a new ID and link to the prior event via explicit metadata.

## 10. Consumer Inbox: Handling Duplicates Safely Inside the Same DB Transaction

### 10.1. Why Checking "Already Processed" Before Updating Is Not Enough

Broken pattern:

```text
if (!exists(eventId)) {
    createBillingCharge(orderId);
    saveProcessed(eventId);
}
```

Two concurrent listeners can **both see `exists=false`** and both create charges. Or the app can crash after `createBillingCharge` before `saveProcessed`, causing redelivery to repeat the side effect. You need an **atomic** database mechanism and a database-enforced unique key.

### 10.2. Per-Consumer Inbox Schema

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_requests (
    event_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    state VARCHAR(40) NOT NULL
);
```

`consumer_name` is a logical processor identity, e.g., `billing-orders-created`. Two distinct features are allowed to process the same `eventId`, so keying on `(consumer_name, event_id)` avoids accidentally blocking unrelated business consumers.

### 10.3. Service Executing Inside One Database Transaction

Example using `JdbcTemplate` and PostgreSQL `ON CONFLICT DO NOTHING`. This requires JDBC dependencies, driver, and the DB schema; it demonstrates deduplication, **not automatic table creation**:

```java
package example.billing;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingProcessor {
    private final JdbcTemplate jdbc;

    public BillingProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
                "INSERT INTO processed_events(consumer_name, event_id) "
                + "VALUES (?, ?) ON CONFLICT DO NOTHING",
                "billing-orders-created", eventId);

        if (inserted == 0) {
            // This event was already processed and committed by another transaction.
            return;
        }

        // Business side effect executes in the SAME database transaction.
        jdbc.update(
                "INSERT INTO billing_requests(event_id, order_id, state) "
                + "VALUES (?, ?, ?)",
                eventId, orderId, "PENDING");
    }
}
```

Key properties:

- Both `INSERT` statements share the **same Spring DB transaction**. If inserting the billing request fails, the inbox insert rolls back too, allowing redelivery to reprocess cleanly.
- The `PRIMARY KEY` constraint resolves races across concurrent consumers receiving the same event ID. A separate `SELECT EXISTS` followed by an insert is insufficient.
- For an already-committed duplicate, `inserted==0` returns normally; the listener ACKs the duplicate without creating another billing record.
- If the business DB differs from the inbox DB, or side effects are HTTP calls/emails, a different coordination pattern is needed. A single DB transaction cannot wrap external APIs.

**Especially for payments:** never call a third-party charge API directly after claiming the inbox row assuming DB rollback will undo the charge. Use the payment provider's idempotency key (tied to the event/business operation ID), durable processing states, or an outbox for external calls.

### 10.4. Listener Receiving Messages and Delegating to the Transactional Service

Lesson example using UTF-8 order ID as body and `messageId` as event ID:

```java
package example.billing;

import java.nio.charset.StandardCharsets;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingProcessor processor;

    public BillingListener(BillingProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(queues = "billing.orders")
    public void onMessage(Message message) {
        String eventId = message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Must quarantine or DLQ; never retry infinitely.
            throw new AmqpRejectAndDontRequeueException(
                    "Missing messageId");
        }

        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        processor.processOnce(eventId, orderId);
        // Only return after the service transaction committed successfully.
        // With Spring listener AUTO ack, the container ACKs afterward.
    }
}
```

In this example, `BillingProcessor` is a **separate** injected Spring bean so `@Transactional` routes through the proper proxy/interceptor. If business logic throws an exception, the transaction rolls back; the listener/container applies error handling and rejects/requeues per configuration. With `default-requeue-rejected: false` and a DLX configured, failed messages move to the DLQ; to survive transient DB outages, add **bounded retry/backoff** before dead-lettering.

A delivery may be redelivered after DB commit but before the consumer ACK reaches the broker. When that happens, the service finds the event ID already committed in the inbox and skips the side effect. This is the single most important test case for this design.

### 10.5. When Consumers Must Trigger Side Effects Outside the Database

Suppose the task calls a payment gateway:

1. Persist a durable processing/idempotency record within the event-consumption transaction.
2. Have a dedicated worker call the payment provider with a **stable idempotency key** tied to that business operation.
3. Persist provider responses and distinguish timeouts from confirmed charges.
4. If the API lacks idempotency support, design an `UNKNOWN` state and reconciliation workflow; never blindly call again and cause a double charge.

**Exactly-once external side effects cannot be achieved using RabbitMQ message IDs or SQL inboxes alone.** They require protocol/business-key idempotency on the target external system.

## 11. Why Consumer ACKs and Transactions Must Be Ordered Properly

A typical scenario:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as @RabbitListener
    participant DB as Billing DB
    B->>L: Delivery evt-101
    L->>DB: BEGIN
    L->>DB: INSERT inbox(eventId) + business change
    DB-->>L: COMMIT
    Note over L,B: Connection may drop here
    L--xB: ACK fails to reach broker
    B->>L: Redelivery evt-101
    L->>DB: INSERT inbox(eventId) ON CONFLICT DO NOTHING
    DB-->>L: Duplicate, skip side effect
    L-->>B: ACK
```

Never ACK **before** durable business data commits; if an ACK reaches the broker and the DB later rolls back, the event disappears from the queue without the work happening. In our `@RabbitListener` example with `AUTO` mode and a synchronous `@Transactional` service, the DB transaction commits before `processOnce` returns and before the listener method exits; only then does the listener container issue the ACK.

Still, never claim an atomic distributed transaction spans the broker and database. Crash windows still exist; the inbox enforces **application-defined idempotency** rather than replacing the ACK mechanism.

If a listener runs asynchronously, offloads work to a thread pool, or finishes its transaction after the method returns, re-evaluate the ack mode and completion handling; **do not** assume async code inherits the guarantees of synchronous execution.

## 12. Coordinating Retries, Dead-Lettering, and Message TTL

### 12.1. Two Distinct Types of Retries

| Retry type | Trigger | Where handled | Primary risk |
| --- | --- | --- | --- |
| **Publisher retry** | Confirm NACK/timeout, network fail, uncertain outcome | Outbox dispatcher | Duplicate publishes of the same event |
| **Consumer retry/redelivery** | Handler error, channel/connection drop before ACK, NACK requeue | Listener container / RabbitMQ / retry topology | Duplicate side effects when committed before ACK |

The same message can be published twice **and** each copy redelivered. Therefore, idempotency keys must follow the **logical event**, not delivery tags or retry counts.

### 12.2. Dead-Letter Queues Do Not Store Publisher `UNKNOWN` Outcomes

A DLX handles messages that **already reached a queue** and were subsequently dead-lettered via reject/nack without requeue, TTL expiry, queue limits, or other broker rules. A publisher timing out before knowing if the broker accepted a message **does not automatically create a DLQ record**.

The outbox stores unconfirmed **publish intent**. The DLQ stores **queue deliveries** diverted under broker policies. Both need clear operational processes, but their semantics must not be mixed.

### 12.3. TTL and Deadlines

An outbox row can store `businessExpiresAt`:

- Before each retry, check the deadline. If the event is a command valid only within a time window, stop publishing past the deadline without a business decision.
- If setting per-message `expiration`, compute remaining TTL against the fixed deadline; **never reset the full lifetime on each retry** if doing so illegally extends a business deadline.
- A message delivered to a consumer right before TTL expires can still be processed past the deadline; consumers should check deadlines when business rules require.
- An event representing a historical fact ("occurred") used for auditing/state sync should generally **not expire** merely due to slow retries; distinguish historical events from time-bounded commands.

## 13. Critical Failure Scenarios to Analyze

### Scenario A — Broker Received It, Producer Lost Confirm

1. Publisher sends `evt-101`; broker routes to Billing.
2. Confirm ACK is lost in transit.
3. Dispatcher marks `UNKNOWN` and retries after 2 seconds with the **same event ID**.
4. Billing receives two copies of `evt-101`.
5. The committed inbox row ensures only one payment request is created.

**Desired outcome:** zero lost events, zero duplicate billing requests, and retry logs/metrics recorded.

### Scenario B — Broker Confirmed ACK, Outbox DB Update Failed

1. RabbitMQ ACKs the publish.
2. Worker crashes before updating the outbox to `CONFIRMED`.
3. Lease expires; another worker reclaims and republishes.
4. Billing ignores the duplicate via `(consumer,eventId)`.

**Lesson:** there is no simple way to use confirms to create an atomic commit between the broker and outbox DB; at-least-once plus idempotency resolves this scenario.

### Scenario C — Return Due to Missing Binding

1. Publisher sends `orders.created` to an existing exchange matching zero queues.
2. Because `mandatory=true`, the broker returns the message.
3. The broker can still confirm ACK.
4. Dispatcher **does not** mark the publish as delivered to the business queue merely because of ACK.
5. Row transitions to `ROUTING_ERROR`; team inspects exchange/queue/binding/vhost.

**Lesson:** publisher ACK and routing success are two separate signals.

### Scenario D — Consumer Committed DB, Then Lost ACK

1. Billing writes inbox and business state, then commits.
2. Connection drops as the container sends consumer ACK.
3. Broker redelivers the event.
4. Inbox blocks duplicate side effects and the handler returns normally so the container ACKs again.

**Lesson:** consumer deduplication is needed even when the publisher sends only once.

### Scenario E — One Event Routed to Two Queues

1. `orders.created` routes to both Billing and Analytics.
2. Billing queue rejects the publish due to overflow limits while Analytics accepts it.
3. Publisher may receive a publish-level NACK.
4. Publisher retries the whole event.
5. Analytics receives a duplicate even though Billing needed the retry.

**Lesson:** never interpret NACK as "zero queues received it"; every consumer needs independent idempotency.

### Scenario F — Consumer Calls Payment API, Then Times Out

1. Billing calls the provider with an operation ID.
2. Provider may execute the charge while the response is lost.
3. RabbitMQ delivery retries because the DB inbox did not finish committing.
4. Calling again with a new operation ID risks double-charging.

**Lesson:** external side effects require **idempotency keys/reconciliation on the target system**, not just a SQL inbox.

## 14. System Observability: Measure Both Send and Receive Points

### 14.1. Publisher / Outbox Metrics

| Metric | Meaning |
| --- | --- |
| `outbox_pending_count` | Events not yet confirmed published |
| `outbox_retry_wait_count` | Events waiting to retry |
| `outbox_oldest_age_seconds` | Age of oldest unconfirmed record |
| `publish_confirm_ack_total` | Publishes ACKed by broker |
| `publish_confirm_nack_total` | Publishes NACKed |
| `publish_confirm_timeout_total` | Confirms missed within wait limit |
| `publish_return_total` | Messages returned as unroutable |
| `publish_attempts_per_event` | Send attempts per logical event |
| `publish_confirm_latency` | Latency from send to confirm |
| `outbox_routing_error_count` | Events requiring routing contract fixes |

For each attempt, log `eventId`, `attemptId`, exchange, routing key, elapsed time, confirm outcome, return reply code/text, and `nextAttemptAt`. Never log sensitive payloads or credentials.

### 14.2. Consumer / Inbox Metrics

| Metric | Meaning |
| --- | --- |
| `message_redelivered_total` | Deliveries flagged as broker redeliveries |
| `inbox_duplicate_total` | Event ID already processed; side effect skipped |
| `consumer_processed_total` | New events processed successfully |
| `consumer_processing_error_total` | Business/DB processing failures |
| `consumer_processing_latency` | Event processing duration |
| `queue_messages_ready` | Backlog awaiting consumers |
| `queue_messages_unacknowledged` | In-flight deliveries |
| `dlq_message_count` | Failed messages needing analysis/redrive |

RabbitMQ's `redelivered` flag is neither an idempotency key nor an accurate duplicate counter: **two separate publishes** of the same event ID will each arrive with `redelivered=false` on their first delivery. The inbox event ID is the true business deduplication key.

### 14.3. When Investigating an Error, In What Order Should You Search?

If Order Service reports a timeout while Billing already processed the event:

1. Query the outbox by `eventId` and inspect its latest state/attempt.
2. Check producer confirm/return logs and connection/channel errors.
3. Inspect exchanges/bindings and message rates on the target queue.
4. Query the inbox by `(consumerName,eventId)` and verify committed business state.
5. Distinguish **publish retry** from **consumer redelivery** if two deliveries appear.
6. Manually redrive only after confirming contracts and idempotency protect the path.

## 15. Hands-On Labs for Testing Failure Windows

Run against local/test RabbitMQ; never deliberately kill production brokers or alter production bindings.

### Lab 1 — Happy Path with Confirms

1. Start RabbitMQ and create exchange `orders.events`, queue `billing.orders`, and binding `orders.created`.
2. Enable correlated publisher confirms and mandatory returns.
3. Create an outbox event `evt-test-001` with body `order-001`.
4. Send the event and observe confirm ACK with no return.
5. Verify the outbox transitions to `CONFIRMED`, the listener receives the message, and the inbox holds one row.

### Lab 2 — Lost Confirm After Broker May Have Received It

1. Send `evt-test-002` with a finite timeout.
2. Perform a controlled disconnect in the lab while sending/awaiting confirm; exact timing is intentionally non-deterministic.
3. The outbox must retain a retryable status rather than deleting on exception.
4. Restore the broker and let the dispatcher retry the same `eventId`.
5. Compare listener receipt counts against business record counts: **business records must not duplicate**.

If fault injection cannot reliably hit the exact window, simulate a timeout test double **after** a message is enqueued on the broker; testing duplicate behavior remains equally valuable.

### Lab 3 — Outbox DB Update Fails After ACK

1. Let the broker confirm the publish.
2. Simulate a DB update failure or dispatcher crash right after ACK.
3. Once the lease expires, another worker reclaims and republishes.
4. Billing must recognize the duplicate via the inbox primary key.

### Lab 4 — Simultaneous Return and ACK

1. Pick a routing key with no queue binding.
2. Enable mandatory/returns and publish a test event.
3. Observe the returned message while noting publisher confirm may still ACK.
4. Outbox transitions to `ROUTING_ERROR`, not `CONFIRMED`, under the queue-delivery contract.
5. Restore the binding and redrive with the same event ID, avoiding endless retries while topology was broken.

### Lab 5 — DB Commit Succeeded, Consumer ACK Lost

1. Consumer processes an event and commits inbox/business data.
2. Simulate connection loss right before sending ACK; if hard to reproduce reliably, redeliver a message with the same `eventId` to test.
3. Business data must have only one record/side effect.
4. The duplicate processing pass must return normally so the container can ACK it.

### Lab 6 — Multi-Queue and Retries

1. Bind an additional queue `analytics.orders` to the exchange with key `orders.created`.
2. Configure the test environment so one queue rejects further publishes while the other accepts them.
3. Have the publisher observe failure/uncertainty and retry.
4. Verify both Billing and Analytics have **per-consumer** deduplication keys.
5. Check exact broker version, queue type, and overflow policy behavior during simulation.

### Result Matrix to Fill In

| Scenario | Producer outcome | Event ID on retry | Inbox duplicate? | Business side effect |
| --- | --- | --- | --- | --- |
| Happy path | ACK, no return | Unchanged | No | Once |
| Lost confirm | UNKNOWN | Preserved | Possibly | Once |
| ACK then crash before DB update | UNKNOWN because outbox unconfirmed | Preserved | Possibly | Once |
| Wrong routing | RETURN + possible ACK | Preserved on redrive | Depends if previously routed | Not duplicated |
| Consumer lost ACK | Publisher may have ACKed | Independent of publisher retry | Yes | Once |
| Multi-queue partial outcome | NACK/UNKNOWN | Preserved | Possible on queue that accepted | Once per consumer |

## 16. Pre-Production Design Checklist

- [ ] Every business event has a stable `eventId`, never regenerated per publish attempt.
- [ ] Outbox rows are written in the **same transaction** as producer business changes.
- [ ] Dispatcher implements claim/lease, timeouts, backoff + jitter, and retry budgets.
- [ ] Publish is marked confirmed only against **both confirm and routing contracts**; never infer consumer completion from ACK.
- [ ] Publisher returns have a dedicated handling path without infinite tight retries when bindings are missing.
- [ ] `UNKNOWN` is durably retained, recoverable across crashes, and never treated as "definitely unsent".
- [ ] Consumers use an appropriate unique key, typically `(consumerName,eventId)`.
- [ ] Inbox claim and business DB state commit in the **same transaction** whenever possible.
- [ ] Consumers never ACK before durable business state commits.
- [ ] External APIs are invoked with idempotency keys or reconciliation workflows.
- [ ] Consumer retry/dead-lettering separates transient errors from poison messages with safe redrive paths.
- [ ] Metrics cover outbox age, confirms, returns, retries, inbox duplicates, queue ready/unacked, and DLQ.
- [ ] Tested lost confirm, ACK-then-crash, consumer commit-then-lost-ACK, and multi-queue delivery.
- [ ] Exchange names, routing keys, queues, and message types have versioned contracts; sensitive data is excluded from logs/headers.

## 17. Self-Assessment Questions

1. Why does a publisher timeout not prove the message never reached the broker? List three real states that could have occurred.
2. Can confirm ACK and publisher return happen together? What does that mean?
3. Why is keeping `messageId/eventId` stable across retries more critical than generating a fresh UUID per attempt?
4. Why can an outbox still publish twice even with publisher confirms enabled?
5. Why is `(consumerName,eventId)` a better inbox key than `eventId` alone in systems with multiple business consumers?
6. Describe the race condition in `if (!exists(eventId)) { process(); saveProcessed(eventId); }`.
7. Why should the inbox insert and business data update live in the same transaction?
8. When a consumer already committed to the DB but its ACK was lost, what design prevents duplicate side effects?
9. If Billing calls a payment provider, why are a database transaction and RabbitMQ ACK still insufficient to prevent double charging?
10. How should retry policies differ between `UNROUTABLE` and `UNKNOWN`?
11. When a publish routes to two queues and only one rejects due to overflow, why can retrying deliver a duplicate to the other queue?
12. Which metric would you monitor to catch a dispatcher stuck in a multi-hour retry loop without losing outbox records?

**Key Takeaway:** **Losing a confirm does not mean the broker never received the message.** The right design **retains events in an outbox until confirmed under the full contract, retries with bounds using the same event ID, and guards side effects with consumer inbox/idempotency**. Publisher confirms, returns, consumer ACKs, and business commits sit at separate stages; no single signal produces end-to-end exactly-once. By combining proper routing, retry/backoff, dead-lettering, suitable database transactions, and full observability, Spring AMQP operates reliably even when messages are published or delivered multiple times.
