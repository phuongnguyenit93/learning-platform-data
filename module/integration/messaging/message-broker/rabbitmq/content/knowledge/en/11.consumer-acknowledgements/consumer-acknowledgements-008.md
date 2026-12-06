# Disconnection Before or After Acknowledgement and Redelivery in RabbitMQ

## 1. An Event Was Processed, So Why Was It Delivered Again?

Suppose the `billing-worker` service receives a `PaymentCaptured` message from RabbitMQ. The worker updates the order status in the database and then sends a **consumer acknowledgement** (`basic.ack`) so RabbitMQ knows it can finish the delivery. At that exact moment, the network drops. Once the connection is re-established, the worker sees the **same event** arrive again.

Did RabbitMQ "send it by mistake"? Not really. There are two distinct outcomes that the application must separate:

- **Business logic committed** in the application's database.
- **Broker received and processed the acknowledgement** for that delivery.

These two outcomes do not live inside a single atomic transaction. The worker can commit successfully yet lose connection **before the broker processes the ack**. RabbitMQ still treats the message as unacknowledged and can **redeliver** it to another consumer or to the same worker after reconnecting. If the application is not idempotent, the same event can trigger side effects twice.

This lesson belongs to the **Consumer Acknowledgements** chapter of the RabbitMQ module: focusing on consumer acknowledgement, redelivery, and failure windows, connecting to exchanges, queues, bindings, Java Client/Spring AMQP, publisher confirms, retries, dead-lettering, quorum queues, and cluster operations.

### Learning Outcomes

After this lesson, you will be able to:

1. Accurately describe `basic.deliver`, `basic.ack`, `basic.nack`, `basic.reject`, and `Ready`/`Unacked` states.
2. Predict what happens when a **connection/channel/consumer** closes before or after acknowledgement.
3. Explain why "calling `basicAck`" does not equate to "the broker definitely received the ack."
4. Design **commit business logic first, ack later**, paired with idempotency to tolerate redelivery.
5. Write Java/Spring AMQP consumers, handling retry/DLQ, shutdown, and reconnect within proper scope.
6. Practice simulating failure windows and using metrics to distinguish valid redeliveries from publisher-side duplicates.

## 2. Lifecycle of a Delivery with Manual Acknowledgement

A publisher sends a message to an exchange, the broker routes it to a queue, and a consumer subscribes with `basic.consume`. With **manual acknowledgement** (`autoAck=false`), RabbitMQ tracks messages that have been delivered but not yet acknowledged.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant X as Exchange
    participant Q as RabbitMQ queue
    participant C as Consumer
    participant DB as Business database
    P->>X: basic.publish(eventId=evt-501)
    X->>Q: Route message via binding
    Q->>C: basic.deliver(deliveryTag=17)
    Note over Q,C: Delivery is Unacked
    C->>DB: Business transaction
    DB-->>C: Commit succeeded
    C-->>Q: basic.ack(deliveryTag=17)
    Note over Q: Broker processes ack, removes message from queue
```

| State | What does RabbitMQ know? | What must the consumer do? |
|---|---|---|
| **Ready** | Message is waiting to be delivered to a consumer | No active delivery being processed for this message yet |
| **Unacked** | Message was delivered in manual ack mode; broker has not received final ack | Process business logic; ack or nack/reject appropriately |
| **Acknowledged** | Broker processed the delivery's ack | Broker can remove the message from the queue; no longer available as unacked |
| **Requeued** | Unacked delivery returned to queue due to error/consumer cancel/connection close, or application requested requeue | Consumer can receive it again, possibly a different consumer |
| **Dead-lettered** | Message removed from source queue for a supported reason with valid DLX | Investigate or retry per topology; never assume it always remains in DLQ |

The entries above are **logical states**, not an API lifecycle where every transition is transactional. `Unacked` reflects that the broker is awaiting **consumer acknowledgement**, not whether the consumer has or hasn't committed business work.

### 2.1. Ack Belongs to the Delivery, Not the Event ID

`basic.ack` carries a numeric **delivery tag**. The delivery tag is meaningful **only within the channel that received the delivery**, not as a global message ID:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
```

- Use the exact **channel that received the delivery** to ack.
- `multiple=false` acknowledges strictly one delivery tag.
- `multiple=true` acknowledges all unacked deliveries with tags **less than or equal to** the specified tag on the channel; never use carelessly when multiple tasks run concurrently without finishing together.
- Acking a second time for a tag already confirmed by the broker or acking on the wrong channel can cause `PRECONDITION_FAILED - unknown delivery tag` and channel closure.

When a message is redelivered on a new channel, it receives a **new delivery tag**. Never store tags in the database to deduplicate; use `eventId` or a stable business key.

### 2.2. Auto Ack Does Not Provide the Same Guarantee

In the RabbitMQ Java Client:

```java
channel.basicConsume(queueName, true, callback, cancelCallback);
// true = autoAck: broker does not wait for business processing to succeed
```

With `autoAck=true`, the broker treats the delivery as automatically acknowledged upon send. If the application crashes or disconnects mid-processing, **the broker has no obligation to redeliver** that message simply because business logic didn't finish. This poses a risk of **losing work** for critical tasks.

With `autoAck=false`, the broker can redeliver unacked deliveries when a channel/connection closes. This forms the basis for **at-least-once delivery**, yet requires appropriate durable/persistent or quorum setup, publisher confirms, idempotent processing, and clear error policies; manual ack **does not guarantee exactly-once business execution by itself**.

**Spring AMQP note:** `AcknowledgeMode.AUTO` in a listener container normally means **the container acks after the listener succeeds**, completely different from AMQP 0-9-1's `autoAck=true`.

## 3. Milestones That Make the Difference

A delivery has four milestones to distinguish:

```text
T0  Broker delivers message, state Unacked
T1  Consumer begins processing side effect
T2  Business DB commit succeeds
T3  Consumer sends basic.ack
T4  Broker actually receives and processes basic.ack
```

Between **T2 and T4** lies a critical window of uncertainty. Additionally, an application might misorder steps and perform **T3 before T2**, creating a risk of work loss.

### 3.1. Failure Matrix by Timing

Assuming manual ack, message has not expired or been deleted, queue remains available, and no error config drops the message:

| Disconnect timing | Business state | What can the broker do? | Application risk |
|---|---|---|---|
| **After T0, before T1** | Processing not yet started | Requeue and redeliver | Mainly delay; possible duplicate attempt |
| **During T1, before T2** | Not committed or transaction may roll back | Requeue and redeliver | Repeated task execution; external side effects may have already run |
| **After T2, before sending ack T3** | Committed | Ack not received, requeue/redeliver | **Duplicate business processing** if not idempotent |
| **Called ack T3, yet before T4** | Committed | Uncertain whether broker processed ack | May not redeliver **or** may redeliver |
| **After T4** | Committed, broker processed ack | Does not redeliver that already-acked delivery | No duplicate from lost ack; duplicates from other sources remain possible |
| **Ack before commit (wrong order)** | Broker may have deleted message, business logic uncommitted | May **not redeliver** if ack was processed | **Lost business work** |

Never write a rule claiming "if network drops after calling `basicAck`, redelivery definitely won't happen." Consumer `basicAck` is a one-way protocol frame, with **no ack-of-ack** letting the client know for sure the broker processed it before the network died.

### 3.2. "Connection Loss" Can Happen at Multiple Layers

- **TCP connection closes or loses heartbeat:** the broker eventually detects the dead connection and handles unacked deliveries across that connection's channels.
- **AMQP channel closes:** unacked deliveries on that channel can return to the queue even while the client's TCP connection stays open.
- **Consumer cancelled or unsubscribed:** distinguish cancelling a subscription from closing a channel/connection; already-delivered messages still need to be acked/nacked or handled upon channel close.
- **Application process crashes:** state held only in RAM vanishes; the broker may only detect the failure after a timeout/heartbeat interval.
- **Queue node/leader fails:** quorum/classic queues have different storage and recovery semantics; consumers holding unacked deliveries must still handle redelivery.

Never treat the broker's **detection** of a dead connection as instantaneous. Meanwhile, `messages_unacknowledged` may still remain visible before the broker requeues, depending on connection and queue state.

## 4. Case A: Disconnecting Before Acknowledgement

### 4.1. Disconnecting Before Consumer Processes

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant A as Consumer A
    participant B as Consumer B
    Q->>A: Deliver evt-501, tag=7
    Note over Q,A: evt-501 is Unacked
    A-xQ: TCP lost / channel closed before ack
    Note over Q: Broker detects channel/connection gone
    Q->>Q: Return unacked delivery to queue
    Q->>B: Redeliver evt-501, tag=12
    B->>B: Process and commit
    B-->>Q: Ack tag=12
```

The broker can redeliver the message to **Consumer B** or to **Consumer A after reconnecting**. The delivery tag on redelivery belongs to the new channel. `redelivered` may be set to true if the message was previously delivered, yet this flag **does not prove** prior business logic committed.

### 4.2. Disconnecting Mid-Processing

Suppose Consumer A is processing a money transfer:

1. A receives the message and calls the payment provider.
2. The payment provider executes the side effect, but A loses network before receiving the response.
3. A's RabbitMQ connection also drops, and the message is requeued.
4. B receives it again and attempts to call the payment provider.

Even though A's local database transaction never committed, the **external system's side effect** may have already completed. Therefore, rolling back a local database is not always enough to avoid transferring money or sending email twice. Use a **business-defined idempotency key**, such as `eventId` or `paymentOperationId`, accepted by the downstream API if supported.

In payment scenarios, verify actual transaction state before repeating risky operations. RabbitMQ only knows whether the delivery was acked; **it does not know whether external side effects occurred**.

### 4.3. Unacked Consumer Does Not Mean Broker Loses Messages

In manual ack consumers, the broker retains responsibility for unacked messages and can requeue when the consumer/channel/connection disappears. However, **survivability across broker crashes** also depends on queue type, durable/persistent messages, quorum, and publish confirms; never treat manual ack as a substitute for queue durability.

If a message expires, is evicted by policy, or the queue is deleted, it may **not** be redelivered even though the consumer never acked. Always check topology conditions and operational policies before making guarantee claims.

## 5. Case B: Committed, Yet Disconnected Before Broker Processes Ack

This is the central scenario of at-least-once design: **successful processing does not eliminate the possibility of re-processing**.

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant DB as Business DB
    participant B as Consumer B
    Q->>A: Deliver evt-502, tag=9
    A->>DB: Begin transaction
    A->>DB: Update order status
    A->>DB: Commit
    DB-->>A: Commit OK
    Note over A: Business logic succeeded
    A-xQ: Network lost before broker receives ack
    Note over Q: evt-502 is still unacked
    Q->>B: Redeliver evt-502, tag=13
    B->>DB: Check if eventId processed?
    DB-->>B: Already processed, skip extra write
    B-->>Q: Ack tag=13
```

The danger is that Consumer B may execute the same side effect **a second time** if the application relies solely on `deliveryTag`, `redelivered`, or the belief that "a message from the queue has only one consumer." Even allowing only one active consumer at a time (Single Active Consumer) **does not eliminate** crashing after commit and before ack.

### 5.1. Ack Sent Yet Connection Drops: Impossible to Know for Sure

Suppose a consumer executes:

```java
database.commit();
channel.basicAck(deliveryTag, false); // method returns
```

Right afterward the connection drops. Two possibilities exist:

- **Broker received/applied `basic.ack`:** the message is not redelivered due to that ack.
- **Broker did not receive/apply `basic.ack`:** the message is still considered unacknowledged and can be redelivered after channel/connection close.

The client receives no "ack-of-ack" for consumer acks. `basicAck` returning without exception usually only indicates the call was made client-side; it **does not produce durable proof that the broker deleted the message**.

Therefore, the consumer must be able to:

1. Receive the same `eventId` again after having committed.
2. Recognize the already-processed outcome via **inbox/deduplication** or business state.
3. Refrain from re-executing risky side effects.
4. **Ack the new delivery** after verifying processing already completed.

### 5.2. What Does Choosing "Ack After Commit" Trade Off?

| Ordering | If crash happens in between | Dangerous behavior |
|---|---|---|
| **Commit then ack** | Broker can redeliver even though business logic committed | Duplicate delivery → **requires idempotency** |
| **Ack then commit** | Broker may have deleted message even though business logic didn't commit | **Lost work**, no natural redelivery path left |
| **Auto-ack on deliver** | Broker does not wait for processing outcome | Crash after delivery can lose work |

For reliable workloads, **commit first, ack later** is usually the right choice—paired with idempotency to turn "delivered at least once" into "business side effects do not repeat for the same event."

## 6. Case C: Acking Too Early Causes Lost Work

### 6.1. Anti-Pattern: Ack Before Processing

```java
channel.basicAck(tag, false);        // WRONG: ack first
paymentService.capture(paymentId);   // application can crash here
```

If the broker received the ack, the message is marked complete. When the consumer crashes after ack yet before saving the transaction, RabbitMQ **has no unacked delivery left to redeliver**. Neither publisher confirms nor quorum queues can recover a message that the broker validly removed upon ack.

### 6.2. Anti-Pattern: Ack After Pushing to an Non-Durable Internal Buffer

```java
inMemoryExecutor.submit(() -> processBusiness(message));
channel.basicAck(tag, false); // WRONG if task only sits in RAM
```

Adding a task to an in-memory executor queue **does not equal completing business work**. If the process crashes after ack, work waiting in RAM vanishes.

You may ack earlier than final execution **only when** you have handed responsibility off to another **durable system with reliable recovery** (for example, successfully writing to a transactional job store or outbox/inbox by design). In that case, clearly define the "consumer work completed" milestone and downstream worker obligations; never assume acking at executor submission is safe.

### 6.3. Simple Rule

**Only ack when every business condition owned by the consumer is safely finished or durably handed off under an explicitly designed contract.** Merely parsing JSON, writing a log, or enqueuing in RAM is not enough.

## 7. Redelivery Flag, Duplicate Messages, and Processing Order

### 7.1. What Can `redelivered=true` Tell Us?

The Java Client provides:

```java
boolean redelivered = delivery.getEnvelope().isRedeliver();
```

It is RabbitMQ's indicator that the message **may have been delivered previously** and is now being redelivered. It **does not** prove the previous attempt committed, called an external API, or was even successfully received by the prior worker.

Principles:

- `redelivered=true` → treat **as potentially duplicate**, check idempotency.
- `redelivered=false` → **never** conclude the business event never occurred; the publisher may have sent two independent messages with the same `eventId`, or a bridge/replay system replayed it.
- After queue requeue or leader/failover, delivery order and redelivery timing can change.
- Never substitute `redelivered` for a `processed_events`/inbox table or unique constraint.

### 7.2. An Event Can Duplicate from Both Sides

| Duplicate source | Mechanism | Observable sign | How to deduplicate? |
|---|---|---|---|
| **Consumer redelivery** | Consumer unacked, connection closed, or nack requeue | Broker may set `redelivered=true` | Idempotent consumer / inbox |
| **Publisher retry** | Broker received publish yet publisher lost confirm and resent | Both publishes can have `redelivered=false` on first delivery | Keep same `eventId` on retry; consumer inbox |
| **Outbox dispatcher retry** | Event not marked sent after timeout | Multiple publishes of same business event | Unique event ID; idempotent consumer |
| **DLQ replay or bridge** | Operator/application replays message | Can be a new publish with new delivery tag | Preserve original event ID and replay metadata |

Conclusion: **delivery tag identifies a single delivery on a channel**, whereas `eventId` identifies a business action/event across multiple sends and deliveries.

### 7.3. Requeue and Prefetch Do Not Guarantee In-Order Completion

Suppose a queue has two consumers A/B with `prefetch=10`. The broker delivered messages 1–10 to A and 11–20 to B. A loses connection and its unacked deliveries are requeued; meanwhile B may be processing 11–20. **Business commit** order can differ from queue entry order.

RabbitMQ chooses requeue placement appropriate to queue state, yet in environments with multiple consumers, redeliveries, and concurrency, **queue FIFO** should never be treated as a guarantee of **strictly ordered processing/commits**.

If ordering per `orderId` is required, consider key-partitioned queues, one processing consumer per key at a time, version checks, or optimistic concurrency in the DB. Manual ack tells the broker a delivery finished, yet does not enforce application transaction order.

## 8. Designing an Idempotent Consumer with Transactional Inbox

### 8.1. Two Requirements of Idempotency

For an `OrderPaid` event, the consumer must achieve:

1. The same `eventId` delivered once, twice, or many times **executes the business side effect only once** within the chosen identity scope.
2. If the consumer crashes mid-transaction, the database **never records "processed" when the side effect did not commit**.

A common pattern is **transactional inbox**: record the processed-event marker and update business data in the **same DB transaction**. PostgreSQL example:

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID'
);
```

Notice `consumer_name` in the key: the same event can validly be **processed by multiple different services**. If `eventId` is unique only per tenant, include `tenant_id` in the key and ensure the consumer always validates tenant context. The dedup key must match the **actual business scope**.

### 8.2. Recording Marker and Business Change in the Same Transaction

Logical PostgreSQL example using `RETURNING` and a CTE so the UPDATE runs only when the inbox INSERT **actually created a new row**:

```sql
BEGIN;

WITH accepted AS (
    INSERT INTO processed_events (consumer_name, event_id)
    VALUES ('billing-order-projector', 'evt-502')
    ON CONFLICT DO NOTHING
    RETURNING event_id
)
UPDATE orders
SET payment_status = 'PAID'
WHERE order_id = 'ORD-502'
  AND EXISTS (SELECT 1 FROM accepted);

COMMIT;
```

In real code, you must also check the **UPDATE row count** when a new event is accepted: if `orderId` does not exist or schema is invalid, roll back **the inbox marker too**, rather than committing a false "processed" record. The Java example below does this and checks INSERT/UPDATE row counts. When the event was previously processed, the consumer skips the side effect and acks the new delivery.

For side effects outside that DB transaction (sending email, calling payment gateways), an inbox alone cannot make remote APIs and local DB commit atomically. You need remote-API-supported idempotency keys, an outbox for side effects, or an appropriate state machine/reconciliation.

### 8.3. Three Crash Points and Outcomes

| Crash point | Inbox state | Business state | On redelivery |
|---|---|---|---|
| Before INSERT/UPDATE | Not written | Not committed | Re-attempt processing |
| After INSERT/UPDATE yet **before COMMIT** | Transaction rolled back | Transaction rolled back | Re-attempt processing |
| After COMMIT yet **before broker ack** | Has event ID | Committed | Detect duplicate, **do not repeat**, ack |
| After broker processes ack | Has event ID | Committed | No redelivery from that ack, though publisher could still send a new duplicate |

This is why a **unique constraint** and transaction are more valuable than `if (cache.contains(eventId))`: a cache can be lost on process crash or become inconsistent across workers.

## 9. Java Client: Manual Ack After Transactional Inbox

The example below uses RabbitMQ Java Client (`com.rabbitmq:amqp-client` 5.x), Java 17+, Jackson Databind for JSON, and the PostgreSQL JDBC driver. This is an **executable example with real SQL transactions**, not just `System.out.println` pretending work finished. Prepare PostgreSQL with the two tables from section 8 and a row `orders(order_id='ORD-502')` before sending test messages.

Environment variables:

```text
RABBITMQ_URI      = amqp://<user>:<password>@localhost:5672/%2F
JDBC_URL          = jdbc:postgresql://localhost:5432/appdb
JDBC_USER         = <db-user>
JDBC_PASSWORD     = <db-password>
```

This is illustrative syntax; passwords containing special characters must be percent-encoded inside a URI. Never put real secrets in source code, logs, or lesson materials. In production, use TLS and a proper database connection pool.

### 9.1. Topology with a DLQ for Failing Messages

```text
Business exchange:     lab.payment.events      (direct, durable)
Work queue:            lab.payment.process.q   (durable)
Binding key:           payment.captured
Dead-letter exchange:  lab.payment.dlx         (direct, durable)
Dead-letter queue:     lab.payment.failed.q    (durable)
DLX binding key:       payment.failed
```

With this topology, the consumer **nacks without requeue** when an event fails; the broker can move the message to the DLQ for investigation or separate retry handling instead of infinite hot requeues. The DLQ receives messages only when the exchange, routing key, and binding are properly configured; without a valid dead-letter path, rejected messages can be discarded.

### 9.2. Transactional Java Consumer Code

Because `com.rabbitmq.client.Connection` and `java.sql.Connection` share the same simple name, the example uses **fully qualified `java.sql.Connection`** to avoid import collisions:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public final class IdempotentPaymentConsumer {
    private static final String EXCHANGE = "lab.payment.events";
    private static final String QUEUE = "lab.payment.process.q";
    private static final String DLX = "lab.payment.dlx";
    private static final String DLQ = "lab.payment.failed.q";
    private static final ObjectMapper JSON = new ObjectMapper();

    static boolean applyOnce(
        String eventId, String orderId
    ) throws Exception {
        try (java.sql.Connection sql = DriverManager.getConnection(
            System.getenv("JDBC_URL"),
            System.getenv("JDBC_USER"),
            System.getenv("JDBC_PASSWORD")
        )) {
            sql.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement inbox = sql.prepareStatement(
                    "INSERT INTO processed_events " +
                    "(consumer_name, event_id) VALUES (?, ?) " +
                    "ON CONFLICT DO NOTHING"
                )) {
                    inbox.setString(1, "billing-order-projector");
                    inbox.setString(2, eventId);
                    inserted = inbox.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement update = sql.prepareStatement(
                        "UPDATE orders SET payment_status='PAID' " +
                        "WHERE order_id=?"
                    )) {
                        update.setString(1, orderId);
                        if (update.executeUpdate() != 1) {
                            throw new IllegalStateException(
                                "Could not find orderId=" + orderId
                            );
                        }
                    }
                }
                sql.commit();
                return inserted == 1;
            } catch (Exception error) {
                sql.rollback();
                throw error;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (com.rabbitmq.client.Connection rabbit =
                 factory.newConnection("idempotent-payment-consumer");
             Channel channel = rabbit.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                DLQ, true, false, false, null
            );
            channel.queueBind(DLQ, DLX, "payment.failed");
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "payment.failed"
                )
            );
            channel.queueBind(QUEUE, EXCHANGE, "payment.captured");

            channel.basicQos(10);
            channel.basicConsume(
                QUEUE,
                false, // Manual ack
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();

                    try {
                        String eventId =
                            delivery.getProperties().getMessageId();
                        if (eventId == null || eventId.isBlank()) {
                            throw new IllegalArgumentException(
                                "Missing messageId/eventId"
                            );
                        }

                        JsonNode payload =
                            JSON.readTree(delivery.getBody());
                        String orderId = payload.path("orderId")
                            .asText("");
                        if (orderId.isBlank()) {
                            throw new IllegalArgumentException(
                                "Missing orderId"
                            );
                        }

                        boolean first = applyOnce(eventId, orderId);
                        System.out.println(
                            first ? "New commit: " + eventId
                                  : "Already processed: " + eventId
                        );
                    } catch (Exception businessError) {
                        // Never ack when transaction did not succeed.
                        // Demo chooses DLQ parking, avoiding hot requeue.
                        if (channel.isOpen()) {
                            channel.basicNack(tag, false, false);
                        }
                        return;
                    }

                    // Only ack AFTER applyOnce committed or verified
                    // the event was already processed. Ack error is not
                    // caught to blindly nack again on the same channel.
                    channel.basicAck(tag, false);
                },
                consumerTag -> { }
            );

            // Keep process/connection alive while consumer runs.
            new CountDownLatch(1).await();
        }
    }
}
```

**How to read the code:**

1. Consumer reads `messageId` as the **stable event ID across retries/redeliveries**; body contains `orderId`. Message contracts require stricter schema and business-authorization checks in production.
2. `applyOnce` writes the inbox and updates `orders` in **one PostgreSQL transaction**. If `(consumer_name,event_id)` already exists, the order is not updated again.
3. Only after `sql.commit()` succeeds does the consumer call `channel.basicAck(tag,false)`. If the broker misses the ack due to connection loss, redelivery hits the duplicate inbox entry and can safely ack.
4. On business failure before commit, the transaction rolls back; the example routes the message to the **DLQ with `basicNack(requeue=false)`** to avoid infinite loops. A real system should distinguish transient errors, backoff retries, permanent data errors, and audit requirements.
5. When `basicAck` hits a network error, **do not** attempt `basicNack` with the same tag on a possibly closed channel. After reconnect, the broker can redeliver with a new tag; the inbox resolves uncertainty.

The snippet uses `DriverManager` to open a DB connection per message for simplicity; in production use a datasource/pool, cancellation, timeouts, bounded concurrency, and metrics. The consumer **does not turn the inbox into exactly-once across external systems**: when calling a payment gateway or email outside the DB transaction, use an idempotency key or appropriate outbox/reconciliation.

### 9.3. Test Publisher with a Fixed Event ID

Once the topology above is created, the publisher can send a message with `eventId=evt-502` and matching body:

```java
String json = """
    {"orderId":"ORD-502","eventType":"PaymentCaptured"}
    """;
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .messageId("evt-502")  // kept stable across retries
    .contentType("application/json")
    .deliveryMode(2)
    .build();

channel.confirmSelect();
channel.basicPublish(
    "lab.payment.events", "payment.captured",
    true, props, json.getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5_000);
```

The publish snippet assumes a connected `Channel channel`, imports for `AMQP` and `StandardCharsets`, and a return listener for `mandatory=true` if unroutable detection is needed. **Publisher confirm does not mean the consumer finished processing**. You can republish the same `evt-502` to verify the inbox prevents duplicate business updates.

## 10. Spring AMQP: Letting the Container Ack After Transaction Completes

In Spring AMQP, `AcknowledgeMode.AUTO` normally **acks after the listener method completes cleanly**. A simple, controllable design is:

1. Listener parses and validates event ID and payload.
2. Calls a **separate service bean** with `@Transactional` to execute inbox + business update.
3. Service returns **after commit succeeds**, listener returns normally.
4. Listener container automatically acks under AUTO rules.

### 10.1. Transactional Processing Service

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingProjectionService {
    private final JdbcTemplate jdbc;

    public BillingProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name, event_id) VALUES (?, ?) " +
            "ON CONFLICT DO NOTHING",
            "billing-order-projector", eventId
        );

        if (inserted == 0) {
            return; // Event was already committed by this service previously
        }
        int updated = jdbc.update(
            "UPDATE orders SET payment_status='PAID' " +
            "WHERE order_id=?",
            orderId
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Could not find orderId=" + orderId
            );
        }
    }
}
```

`@Transactional` sits on an **independent service bean** to avoid Spring proxy self-invocation pitfalls. If UPDATE fails, the transaction (including the new inbox record) rolls back. On duplicate event ID, the service skips repeating the UPDATE. The example assumes Spring DataSource and transaction manager are properly configured for the **same database**.

### 10.2. AUTO Acknowledgement Listener

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentEventListener {
    private final BillingProjectionService service;
    private final ObjectMapper mapper;

    public PaymentEventListener(
        BillingProjectionService service,
        ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.payment.process.q")
    public void receive(Message message) throws Exception {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        JsonNode body = mapper.readTree(message.getBody());
        String orderId = body.path("orderId").asText("");
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        // @Transactional method returns after commit/rollback.
        service.applyOnce(eventId, orderId);
        // Container acks after listener returns cleanly.
    }
}
```

When the listener throws an exception, nack/requeue behavior depends on container config, error handler, and retry interceptor. Leaving infinite requeue enabled can cause a hot loop on persistent schema or DB errors. Example Spring Boot config (for suitable environments):

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

`default-requeue-rejected: false` handles exceptions by rejecting/nacking **without requeue by default** when the container applies this rule; messages only enter the DLQ if a matching DLX/binding exists. Do not apply it blindly to transient DB errors without a delayed/bounded retry design. Spring AMQP versions may vary in listener/retry config, so check your exact container.

### 10.3. Manual Ack in Spring: Ack After Service Call

When you want explicit control over exact ack timing, a `@RabbitListener` can use `ackMode="MANUAL"` with `Channel`:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualPaymentListener {
    private final BillingProjectionService service;
    private final com.fasterxml.jackson.databind.ObjectMapper mapper;

    public ManualPaymentListener(
        BillingProjectionService service,
        com.fasterxml.jackson.databind.ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "lab.payment.process.q",
        ackMode = "MANUAL"
    )
    public void receive(Message message, Channel channel)
        throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            String eventId = message.getMessageProperties().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing eventId");
            }
            String orderId = mapper.readTree(message.getBody())
                .path("orderId").asText("");
            if (orderId.isBlank()) {
                throw new IllegalArgumentException("Missing orderId");
            }
            service.applyOnce(eventId, orderId);
        } catch (Exception businessError) {
            // Assumes DLX/DLQ is configured; transient errors need
            // bounded retry at an appropriate layer.
            if (channel.isOpen()) {
                channel.basicNack(tag, false, false);
            }
            return;
        }
        channel.basicAck(tag, false); // only after commit
    }
}
```

This is an **alternative** to the AUTO listener; do not register both `PaymentEventListener` and `ManualPaymentListener` on the lab queue simultaneously if you want predictable results. When `basicAck` fails due to channel disconnect, do not run another `basicNack` with the old tag; accept redelivery and rely on the inbox.

## 11. Processing Errors, Retries, and Dead-Lettering Must Not Be Conflated with Disconnection

### 11.1. Distinguishing Three Consumer Actions

| Command on receiving channel | Meaning | What to keep in mind |
|---|---|---|
| `basicAck(tag, false)` | Consumer confirms delivery processed | Broker removes from queue after processing ack; no ack-of-ack |
| `basicNack(tag, false, true)` | Consumer rejects and requests **requeue** | Can redeliver very soon, causing hot retries and reordering |
| `basicNack(tag, false, false)` | Rejects, **does not requeue** on source queue | Can dead-letter if DLX is configured; otherwise message may be dropped |
| `basicReject(tag, true/false)` | Rejects one delivery, choosing whether to requeue | Lacks basic.nack's `multiple` mode |
| No ack because connection/channel closed | Broker can auto-requeue unacked delivery | Not equivalent to intentional consumer nack/reject; handle per connection state |

Nack **does not replace transaction rollback**. If you already committed to the DB and then nack to retry, the message can be processed again; hence idempotency is necessary even when the application deliberately retries.

### 11.2. Two Error Categories Need Different Policies

**Permanent business or data errors:** e.g., invalid schema, unauthorized `tenantId`, unsupported event type. Record the cause and route to a controlled DLQ/parking queue instead of requeuing forever.

**Transient infrastructure errors:** e.g., database unavailable, external API timeout, or rate limit. Retry **with limits and backoff**, via a retry queue, DLX, or an appropriately designed job scheduler. Never continuously fire `basicNack(requeue=true)` thousands of times per second while the database is down.

Example error orchestration flow:

```mermaid
flowchart TD
    D["Receive delivery"] --> P{"Validate message<br/>and tenant context"}
    P -->|Invalid| DL["Reject/nack no requeue<br/>DLX → DLQ if target exists"]
    P -->|Valid| T["Transaction inbox + business logic"]
    T --> OK{"Commit succeeded<br/>or event already processed?"}
    OK -->|Yes| A["basic.ack"]
    OK -->|No| R{"Transient error and retry budget left?"}
    R -->|Yes| B["Retry with backoff and idempotency"]
    R -->|No| DL
```

The diagram describes a **processing contract**, not an automatic built-in feature of `basic.ack` alone. A DLQ needs proper exchange/binding/queue setup and data cleanup policies; a retry mechanism must bound attempts and time.

### 11.3. Quorum Queues and Delivery Limits

Quorum queues maintain replicated queue state via Raft when a majority is available. They still use consumer acknowledgements like work queues, and messages **already business-committed yet unacked** can still be redelivered on connection/channel errors.

Quorum queues provide poison-message/delivery-limit handling in supporting RabbitMQ releases; in some generations, delivery limit has a default and the broker can dead-letter or drop messages exceeding the limit. **Never assume every redelivery loops infinitely**. Verify `delivery-limit`, DLX, permissions, and queue configuration on your running version.

Simply choosing quorum queues or adding replicas **does not** make the consumer's DB transaction and broker ack atomic. Message durability, node resilience, and business idempotency are **three distinct layers of guarantees**.

### 11.4. Prefetch, Concurrency, and Consumer Timeout

`basicQos(prefetch)` limits the number of unacked deliveries a consumer can hold under normal usage. If `prefetch=10`, a consumer can hold **up to roughly 10 unacked deliveries** per RabbitMQ semantics for that consumer; when blocked due to exhausted credit, the broker routes work to other capable consumers.

If processing takes unusually long or messages stay unacked too long, RabbitMQ can enforce **consumer acknowledgement timeout** per queue/broker configuration and close the channel upon breach. Unacked deliveries on that channel can be requeued. Thus a consumer running very long jobs cannot assume it can hold messages indefinitely just by keeping the TCP connection alive.

Adding concurrency without increasing downstream capacity can raise unacked counts and retries/redeliveries; measure processing duration, prefetch, timeouts, and memory before scaling up workers.

## 12. Hands-On: Simulating Crashes Before Commit, Before Ack, and After Ack

### 12.1. Preparing the Lab and Data

Execute only on an **isolated lab RabbitMQ/PostgreSQL**. Do not disrupt production services, and never delete or purge queues holding real data. The environment needs RabbitMQ Management UI (usually `http://localhost:15672` locally), Java Client, and the lab database.

Prepare the PostgreSQL schema from section 8 and seed data:

```sql
INSERT INTO orders (order_id, payment_status)
VALUES ('ORD-502', 'UNPAID')
ON CONFLICT (order_id)
DO UPDATE SET payment_status='UNPAID';

-- Execute ONLY on LAB database and while no consumer is running:
DELETE FROM processed_events
WHERE consumer_name='billing-order-projector'
  AND event_id='evt-502';
```

Set up the exchange, queue, binding, and DLX as in section 9. Ensure queue `lab.payment.process.q` has no leftover messages from earlier runs, no other consumers, and no TTL or queue overflow policy altering results.

**Do not reuse one `eventId` across different business operations.** Here `evt-502` is deliberately repeated to demonstrate duplicate handling. For independent runs, reset lab data or use a fresh event ID and matching order.

### 12.2. Experiment A — Crash Before Commit

1. Run the Java consumer with a **breakpoint right before `sql.commit()`** in `applyOnce`.
2. Publish `evt-502` once with `deliveryMode=2`, wait for publisher confirm.
3. While the debugger pauses before commit, observe the RabbitMQ queue showing **Unacked**.
4. **Force-stop the lab consumer process** before letting the transaction commit. The DB connection drops, and the uncommitted transaction must roll back under PostgreSQL semantics.
5. Wait for RabbitMQ to detect the closed connection/channel and requeue the unacked message.
6. Start a fresh consumer and let it process normally: the new transaction inserts into inbox, updates the order, and acks.

**Expected:** the database has only one inbox record after final successful processing; the order status is `PAID`. When the message is redelivered, the delivery tag may differ from the first time. Do not expect instantaneous requeue, because disconnect/heartbeat detection can have latency.

### 12.3. Experiment B — Commit Succeeded, Crash Before Ack

1. Reset lab data or use a new `eventId` with a prepared order.
2. Place a **breakpoint right before `channel.basicAck(tag,false)`**, after `applyOnce` has returned cleanly.
3. Publish the event and wait for publisher confirm.
4. When the debugger pauses, verify the database already contains the `processed_events` row and the order is updated.
5. Force-stop the consumer process **before sending ack**.
6. Wait for broker requeue; start the consumer again.
7. The consumer sees `eventId` already exists, **does not update the order again**, yet still acks the new delivery.

**Expected:** at least one redelivery can happen in this scenario, while the database side effect runs only once thanks to the inbox and transaction. This is the core test for idempotency design.

```sql
SELECT consumer_name, event_id, processed_at
FROM processed_events
WHERE event_id = 'evt-502';

SELECT order_id, payment_status
FROM orders
WHERE order_id = 'ORD-502';
```

### 12.4. Experiment C — After Broker Processes Ack

1. Ensure the consumer processed `evt-502` and returned from the ack call.
2. Observe the queue returning to **Ready=0, Unacked=0** assuming no other messages remain.
3. Give the broker time to process the ack, then shut down the consumer **gracefully**.
4. Start a new consumer: there is no unacked delivery of that event left to redeliver.

**Test limitation:** the result observes broker state after ack was processed; the Java Client itself receives no `ack-of-ack`. If you inject a network fault **right while sending ack**, the outcome may be either acked or unacked, and your design must tolerate both.

### 12.5. Experiment D — Ack Too Early

**Never perform on real data.** In an isolated lab worker, reorder to:

```java
channel.basicAck(tag, false);        // deliberately wrong for learning
// Crash here, before executing business transaction!
applyOnce(eventId, orderId);
```

If the broker processed the ack and the process dies before `applyOnce`, the database has no processed event yet the queue **has no message left to redeliver from that ack**. This test illustrates the root cause of **lost work**, not a recommended consumer pattern.

### 12.6. Lab Summary Table

| Crash point | DB committed? | Ack reached broker? | Can redeliver? | Expected outcome with inbox |
|---|---|---|---|---|
| Before commit | No | No | Yes | Reprocessed from scratch |
| After commit, before calling ack | Yes | No | Yes | Skip existing side effect and ack |
| While sending ack, connection drops | Yes | **Uncertain** | Possibly | Safe whether redelivered or not |
| After broker processes ack | Yes | Yes | Not from that delivery | No broker retry needed |
| Ack processed, before commit | No | Yes | Not from that delivery | **Work lost** — broken design |

**Testing note:** an event can have multiple distinct publishes or be redriven from a DLQ. The tests above only verify **consumer acknowledgement and redelivery for a single publish**; do not conclude that publishers never emit duplicate events.

## 13. Reconnect, Automatic Recovery, and Graceful Shutdown

### 13.1. When a Connection/Channel Is Replaced

RabbitMQ Java Client can support automatic recovery under suitable configurations. Spring AMQP has its own container management and consumer/connection recreation. Nevertheless:

- **A delivery tag from an old channel is not a valid delivery tag on a new channel**. Never stash it in a future and ack on a post-reconnect channel.
- **Outstanding deliveries are not auto-marked successful by the application** on disconnect. The broker can requeue after channel/connection close and redistribute them.
- **In-flight application transactions** may have committed before the failure. Upon receiving the event again, use the inbox/business state to decide side effects.
- The Java Client may handle delivery tag mapping during recovery, yet you should never infer that the app may treat old acks as durable confirmation. Avoid letting both framework and app drive recovery with conflicting mechanisms.
- A container/connection coming back online does not mean every failure window was "compensated" exactly once.

A good principle is tying message state to **`eventId`**, while using delivery tags strictly transiently inside the callback of the **current delivering channel**.

### 13.2. Graceful Shutdown Reduces Unnecessary Redeliveries

When deploying a new version or scaling down workers:

1. Stop accepting new work via listener container lifecycle or `basic.cancel`.
2. Give in-flight deliveries time to finish their **business transactions**.
3. Ack committed deliveries; unfinished deliveries should be handled cleanly so the broker can requeue on channel close.
4. Close the channel/connection once the steps above finish or the shutdown deadline expires.
5. Monitor queue `Ready`, `Unacked`, redeliveries, and DB commits during rollout.

`basic.cancel` does not mean all unacked deliveries were acked. If closing the connection before DB commit finishes, accept redelivery and ensure transactions roll back/recover properly. If DB commit finished yet ack did not reach the broker, the inbox handles duplicates.

Never use an unbounded `Thread.sleep` pretending you "waited enough" for every task. Use lifecycle hooks, timeouts, in-flight counters, and explicit drain procedures.

### 13.3. Acking from a Background Thread: Be Careful with Channels

In async applications, the RabbitMQ callback may hand work off to a thread pool. In that case:

- Never ack immediately after submitting a `Runnable` to an in-memory queue.
- Ensure you ack the right delivery tag on the **receiving channel**.
- Avoid sharing a `Channel` for arbitrary publishing/acking across threads. If acking from another thread, design controlled serialization of channel operations.
- When multiple messages run concurrently, never use `multiple=true` if an earlier delivery tag hasn't committed yet; accidentally acking multiple deliveries can lose work.
- When the channel closes while a background task is still running, side effects may have committed yet ack cannot be sent; accept redelivery and idempotency rather than faking an ack on a new channel.

With Spring AMQP, the simpler pattern is usually having the listener call a `@Transactional` service synchronously and return after commit. When async listeners are needed, use APIs/lifecycles supported by your Spring AMQP version and understand their acknowledgement semantics.

## 14. Monitoring and Diagnosing Ack/Redelivery Issues

### 14.1. Metrics to Monitor Together

| Metric | Observation source | Meaning |
|---|---|---|
| `messages_ready` | Queue | Messages not yet delivered to consumers |
| `messages_unacknowledged` | Queue | Delivered messages where broker hasn't processed ack |
| Deliver / ack / nack / redelivery rates | Queue and app | Rates of delivery, completion, failure, and redelivery |
| `consumer.processing.latency` p95/p99 | Application | How long consumers hold unacked, any downstream bottleneck? |
| Connection/channel closes, heartbeat failures | Client/broker | Network errors or broker closing consumer channels? |
| Database transaction commits/rollbacks | Application/DB | Did business logic commit or only start processing? |
| `consumer.inbox.duplicate` | Application | How many redeliveries/publisher duplicates were safely deduplicated? |
| `consumer.ack.error` | Application | Ack failed to send, closed channel, or wrong delivery tag? |
| DLQ depth and dead-letter reasons | Queue/DLX | Failed messages held for investigation or retry? |
| Quorum queue member/leader health | Broker cluster | Are nodes/leaders/quorum serving the queue stably? |

Names like `consumer.inbox.duplicate` are **suggested application-emitted telemetry names**, not a promise RabbitMQ exports those exact names out of the box. Avoid labeling time series with every `eventId` due to high cardinality; put event IDs in structured logs with proper access controls.

### 14.2. Symptoms to Distinguish

| Symptom | Possible cause | How to investigate |
|---|---|---|
| `Unacked` rises, `Ready` drops | Consumer receives faster than it processes; large prefetch/concurrency | Measure DB/API latency, ack rate, prefetch, and memory |
| `Unacked` drops sharply, `Ready` rises | Channel/connection closed, broker requeued unacked deliveries | Correlate connection logs, heartbeats, and redelivery |
| Many `redelivered=true` | Consumer crash, nack requeue, channel close, or failure loop | Check ack timing, exceptions, retries, reconnects |
| Inbox duplicates spike after deploy | Crash/reconnect causes repeated delivery; publisher retry can also duplicate | Cross-check eventId, publisher confirms, and ack logs |
| Broker reports `unknown delivery tag` | Double-ack, wrong-channel ack, wrong `multiple=true` | Inspect channel ID, tag, concurrency, and prior acks |
| Message disappears yet DB not updated | Premature ack/auto-ack, reject without DLX, TTL/purge | Check ack mode, DLX, policies, and transaction logs |
| Message dead-lettered despite transient DB error | Container/consumer nacks without requeue; retry policy missing | Design delayed retry/parking with finite attempts |
| Quorum queue leader changes and redeliveries appear | Deliveries unacked during failover; broker recovers state | Check quorum health, inbox, and duplicate-safe commits |
| Still redelivering after calling `basicAck` | Ack never reached broker or another duplicate publish occurred | Check timeline, eventId, and callback/connection lifecycle |

### 14.3. Practical Investigation Checklist

When a user reports "the same order was processed twice," ask in sequence:

1. **Do both executions share the same `eventId`?** If not, the publisher may have emitted two different events or the business schema generated wrong IDs.
2. **Were there two `basic.publish` calls?** Publisher confirm timeouts and retries can be the duplicate source, not necessarily consumer redelivery.
3. **Which delivery had `redelivered=true`?** This is a diagnostic hint, insufficient to conclude the database committed earlier.
4. **When did the consumer commit?** Compare DB transaction logs/inbox against disconnect timestamps, not just "Start processing" logs.
5. **On which channel was the ack sent?** Check delivery tag, `multiple`, channel shutdowns, or consumer timeout.
6. **Is there an unbounded requeue loop?** A single bad message can trigger rapid redeliveries.
7. **Do DLX/DLQ bindings match?** If messages were nacked `requeue=false`, trace where they went.
8. **Do side effects carry idempotency keys?** For remote payments/emails, inspect responses and reconcile with the external system.

Never log plaintext payloads containing payment info or secrets just to diagnose; log `eventId`, redacted/bounded `orderId`, queue name, status, timestamp, and trace ID per data policy.

## 15. Misconceptions to Avoid

| Misconception | Truth |
|---|---|
| "Message delivered means processed successfully." | Delivery only indicates the message was handed to the consumer. |
| "Calling `basicAck` guarantees the broker received it." | There is no ack-of-ack; if the connection dies right then, the outcome is uncertain. |
| "Once DB commits, RabbitMQ deletes the message itself." | Consumer still must ack; the broker cannot see DB transactions. |
| "Manual ack completely eliminates duplicates." | Manual ack + at-least-once can redeliver; idempotency is needed. |
| "`redelivered=false` means event was never processed." | Publisher can resend as a new publish with the same eventId. |
| "`redelivered=true` means event already committed." | Only hints it may have been delivered earlier; says nothing about business outcome. |
| "Quorum queues solve exactly-once DB updates." | Quorum improves queue durability/HA, without creating a transaction with external DBs. |
| "Acking before running async task gives high throughput safely." | Crash after ack loses unpersisted tasks. |
| "Nack requeue is always safe for retrying." | Can create hot loops, overload, and reordering; requires backoff/limits. |
| "Acking with an old tag after reconnect works fine." | Delivery tags are channel-scoped; only ack deliveries on their receiving channel. |
| "`multiple=true` confirms just one message." | It confirms all unacked deliveries up to that tag on the channel. |
| "Messages in a DLQ can never be lost." | DLQs require their own topology, durability, load limits, security, and retention. |

## 16. Self-Assessment, Checklist, and Conclusion

### 16.1. Scenario Questions

**Q1.** A consumer receives a message and starts a transaction, yet the RabbitMQ connection drops **before commit**. Can the broker redeliver?

**Answer:** Yes, once the broker detects the delivery was unacked and the queue remains available. The new consumer re-executes the transaction; the old uncommitted transaction must roll back/be reconciled. Do not assume external non-DB side effects roll back automatically.

**Q2.** A consumer commits DB successfully, then the process crashes **before `basicAck`**. How must you design for this?

**Answer:** The broker can redeliver. Use inbox/idempotency with a stable event ID key, detect it was already committed, skip the side effect, and ack the new delivery.

**Q3.** `channel.basicAck(tag,false)` returns and TCP immediately drops. Can you assert the broker deleted the message?

**Answer:** No. Ack is one-way; the message may or may not have been acked. The consumer must be safe under either outcome.

**Q4.** A consumer acks right upon receiving and submits the task to an in-memory executor, then the process dies. Consequence?

**Answer:** The broker may have deleted the message while the task remained unprocessed and RAM vanished; this creates work loss.

**Q5.** A message has `redelivered=false`, yet the DB shows `eventId` already exists. Is the inbox broken?

**Answer:** Not necessarily. Publisher retry after a lost confirm can produce a new published message; the first delivery's redelivery flag does not catch business duplicates.

**Q6.** A worker runs multiple tasks in parallel on one channel. When tag=20 finishes, is calling `basicAck(20,true)` safe?

**Answer:** Safe only if **every unacked delivery with tag ≤ 20 on that channel has finished**. If an earlier task hasn't committed yet, `multiple=true` can ack prematurely and lose work.

**Q7.** A quorum queue has three replicas and publisher confirm succeeded. When the consumer commits DB then loses ack, does quorum prevent redelivery?

**Answer:** No. Replication/quorum does not turn DB commit and consumer ack into a single transaction; idempotency is still required.

**Q8.** A consumer encounters a permanent error and calls `basicNack(requeue=false)`, yet no DLX exists. What happens?

**Answer:** The message can be dropped from the queue with nowhere retained for investigation. A DLX/DLQ topology or appropriate parking/retry policy is required.

### 16.2. Pre-Production Checklist

- [ ] Consumer uses **manual acknowledgement** or Spring AUTO ack with right semantics; never early auto-ack for critical work.
- [ ] Business transaction **commits successfully before ack**, or durably hands off under a clear contract.
- [ ] Stable `eventId` across retries/redeliveries; inbox unique constraint and transaction cover both processed marker and business update.
- [ ] Side effects outside DB have idempotency keys, outbox, or reconciliation workflows.
- [ ] Ack using **delivery tag on the receiving channel**, no double-ack and no uncontrolled `multiple=true` in parallel processing.
- [ ] Application knows what to do when `basicAck` errors or connection drops at that moment: treat state as uncertain, tolerate redelivery.
- [ ] Has error-classified retries, backoff, attempt limits, DLX/DLQ, and safe replay procedures.
- [ ] Prefetch, consumer count, processing timeouts, and consumer acknowledgement timeouts fit SLAs.
- [ ] Has graceful shutdown/drain, reconnect observability, and node/quorum failover monitoring.
- [ ] Monitors `Ready/Unacked`, ack/redelivery, inbox duplicates, DB commits, and DLQ.
- [ ] Uses least-privilege vhost permissions, TLS, and avoids writing sensitive info to logs.
- [ ] Practiced failure windows **in an isolated lab**: before commit, after commit before ack, after broker processes ack.

### 16.3. Reference Documentation by Version

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, delivery tags, redelivery, and two independent confirmation mechanisms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, prefetch, consumer acknowledgement timeout, and behavior on consumer cancellation.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): consequences of network/node failures, acknowledgements, and duplicate deliveries.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, redelivery/delivery-limit, and queue availability.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, ack modes, prefetch, and error handling.

**Conclusion:** RabbitMQ can **redeliver messages not yet acknowledged at the broker** when a connection/channel/consumer fails. Disconnecting **before ack** typically leads to possible redelivery; disconnecting **after commit yet before the broker processes ack** leads to a business-duplication window; acking **before commit** can lead to lost work. A reliable design is **commit first, ack later, process idempotently**, combined with publisher confirms, queue durability/quorum, retry/DLX, and monitoring. What must be guaranteed is not "the consumer sees an event only once," but rather that **even if the event is redelivered, the business outcome remains correct**.
