# `basic.ack` and Delivery Tag Scope Within a Channel

## Learning Objectives

After this lesson, you will be able to:

- Explain **consumer acknowledgement** in RabbitMQ and distinguish it from **publisher confirm**.
- Understand that `delivery tag` is a delivery identifier **scoped to a single AMQP channel**, not a global ID for a message, queue, or consumer.
- Properly use `basic.ack(deliveryTag, multiple)`, especially the difference between `multiple=false` and `multiple=true`.
- Detect errors such as **wrong-channel ack**, **double ack**, **unknown delivery tag**, acking before business commit, and acking multiple deliveries during parallel processing.
- Write RabbitMQ **Java Client** or **Spring AMQP** consumers with manual acknowledgement, prefetch, error handling, and proper shutdown.
- Predict redeliveries on connection/channel errors and design idempotency, retry/DLQ, logging, and metrics for reliable operations.

## 1. Why Is Delivery Acknowledgement Needed?

A publisher produces the `commerce.order.created.v1` event and sends it to an exchange. RabbitMQ routes it to Billing Service's queue, and then **pushes the delivery** to a consumer registered via `basic.consume`.

If the message is delivered yet Billing Service crashes right before recording the invoice, RabbitMQ must know whether the delivery **completed** or not. Consumer acknowledgement allows the application to notify: *"I have processed this delivery to the point where the system may remove it from the queue under my processing contract."*

```mermaid
sequenceDiagram
    participant P as Order Service
    participant E as Exchange
    participant Q as Billing Queue
    participant C as Billing Consumer
    participant DB as Database
    P->>E: basic.publish(order.created.v1)
    E->>Q: Route via binding
    Q-->>C: basic.deliver, deliveryTag=12
    C->>DB: Validate, check duplicate, commit invoice
    DB-->>C: Commit succeeded
    C->>Q: basic.ack(deliveryTag=12, multiple=false)
    Note over Q,C: Delivery 12 has been acknowledged on this channel
```

Three points to separate:

1. **Publish confirmed by the broker** does not mean the consumer received it.
2. **Message delivered to the consumer** does not mean business processing finished.
3. **Consumer sending ACK** does not create a shared transaction between RabbitMQ and the database; the application must ensure commit-then-ACK ordering and prevent duplicate processing.

In AMQP 0-9-1, a consumer can use **automatic acknowledgements** or **manual acknowledgements**. This lesson focuses on manual ACK to explain `basic.ack` and `delivery tag` accurately.

## 2. What Is `basic.ack`?

In manual acknowledgement mode, the broker sends a delivery without **considering the delivery finished yet**. The client acknowledges using the AMQP method:

```text
basic.ack(delivery-tag, multiple)
```

The RabbitMQ Java Client represents this as:

```java
channel.basicAck(deliveryTag, false);
```

| Component | Meaning |
|---|---|
| `channel` | The exact AMQP channel that received the delivery |
| `deliveryTag` | Delivery number **assigned by the broker on that channel** |
| `multiple=false` | ACKs only the delivery whose tag equals `deliveryTag` |
| `multiple=true` | ACKs **outstanding deliveries with tag not exceeding** `deliveryTag` on the same channel |

ACK here is the **consumer's assertion**, not RabbitMQ verifying on its own that the database committed or an email was sent. Application behavior after DB writes, HTTP calls, outbox writes, etc., must be explicitly designed.

### 2.1. When Is a Message in the Unacked State?

```text
Queue: M1 M2 M3 M4
    │
    ├── deliver M1 (tag=1) ──> consumer processing
    ├── deliver M2 (tag=2) ──> consumer processing
    └── deliver M3 (tag=3) ──> consumer processing

Broker tracks: unacked = {1, 2, 3}
Queue remaining ready: M4
```

If the client sends `basicAck(2, false)`, only delivery tag 2 is acknowledged:

```text
Before ACK : {1, 2, 3}
ACK(2,false)
After ACK  : {1, 3}
```

If the client sends `basicAck(2, true)` while both tags 1 and 2 are outstanding:

```text
Before ACK : {1, 2, 3}
ACK(2,true)
After ACK  : {3}
```

**Common misconception:** `multiple=true` **does not mean "ACK all deliveries with the same message ID," "ACK all queues," or "ACK all consumers."** It only refers to delivery tags already delivered and not yet ACKed **on a single channel**.

### 2.2. ACK Is Not Tied Only to One Receive Mechanism

`basic.consume` registers a consumer for the broker to push deliveries; `basic.get` polls the queue once. Both methods **support manual ACK** if the `autoAck` parameter is set to `false`.

```java
// Pull one message; must ACK if response != null.
GetResponse response =
        channel.basicGet("lab.ack.billing", false);

if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();
    // Business processing...
    channel.basicAck(tag, false);
}
```

Just because `basic.get` is a pull does not mean the message needs no ACK. The deciding factor is the **acknowledgement mode** of that delivery.

## 3. Delivery Tag Is Scoped to a **Channel**, Not System-Wide

This is the most important rule of this lesson: **a delivery tag is an incrementing number along the sequence of deliveries sent by the broker on one AMQP channel**.

It is not:

- A system-wide message ID attached by the publisher.
- A queue identifier.
- A consumer tag used to cancel a subscription.
- A correlation ID in request/reply.
- A RabbitMQ Stream offset.
- An ID you can save to the database to recognize the same event after redelivery.

### 3.1. Two Channels Can Share the Same Tag Numbers

Suppose the same connection creates **Channel A** and **Channel B**:

| Delivery event | Channel | Queue/consumer | Delivery tag |
|---|---|---|---:|
| A receives first delivery | A | Billing worker 1 | 1 |
| B receives first delivery | B | Billing worker 2 | 1 |
| A receives next delivery | A | Billing worker 1 | 2 |
| B receives next delivery | B | Billing worker 2 | 2 |

The numbers `1` and `2` on the two channels **do not refer to the same delivery**. You cannot receive a message on A and send:

```java
channelB.basicAck(deliveryTagFromChannelA, false);
```

If Channel B has no outstanding delivery with that tag, RabbitMQ can return **`PRECONDITION_FAILED - unknown delivery tag`** and close Channel B. If B happens to have a **different** delivery with the same tag number, the call is even more dangerous: it can ACK **the wrong delivery on B**, causing B's work to be marked complete before processing.

**Conclusion:** always ACK via **the exact Channel that received the delivery**. Never pass a lone numeric `deliveryTag` across threads, internal queues, or other services without preserving the link to the channel owning the delivery.

### 3.2. One Channel Can Serve Multiple Consumers

If the application registers **two consumers on one Channel A**, deliveries sent on that channel **share the delivery tag space**:

```text
Channel A
  Consumer Billing      receives tag=21
  Consumer Notification receives tag=22
  Consumer Billing      receives tag=23
```

Thus `basicAck(23, true)` on Channel A can ACK **all three outstanding deliveries** (and any lower tags still outstanding on the channel), **not only Consumer Billing's messages**. Whether it is the same channel or a different channel **matters more than consumer names** when discussing ACK scope.

In applications with multiple independent services, each group normally has its own queue and consumer; Java Client/Spring containers should manage channels so they do not accidentally confirm another flow's deliveries.

### 3.3. Comparing Delivery Tag with Other IDs

| ID or tag | Issued by? | Scope | Used for what? |
|---|---|---|---|
| **Delivery tag** | RabbitMQ broker | **Channel** receiving delivery | ACK/NACK/reject delivery |
| **Consumer tag** | Broker or client-proposed | Subscription on channel | `basic.cancel`, observing consumer |
| **Message ID** | Usually set by publisher | Application contract, **not inherently guaranteed unique** | Tracing, deduplication if validated |
| **Event ID** | Business system | Event per contract | Idempotency across sends/deliveries |
| **Correlation ID** | Application | A workflow/request | Linking logs and request/reply |
| **Publisher confirm sequence number** | Publisher-side broker/channel | Publishing channel in confirm mode | Correlating confirmed publishes |

Several fields use the same integer type, yet **their meanings must never be swapped**. For instance, an ACK sent by the **broker to the publisher** in publisher confirm mode also uses a delivery-tag-like sequence, but that is the **publish sequence number on the publisher's channel**, not the tag that the Billing consumer uses to ACK a message from a queue.

## 4. `multiple=false` and `multiple=true` in Practice

### 4.1. `multiple=false`: Safe Default for Independent Processing

When individual callbacks finish independently and completion order **is not guaranteed to match receive order**, use:

```java
channel.basicAck(tag, false);
```

For example, three jobs are delivered by the broker in order tags 7, 8, 9, and the lightest job 9 finishes first:

| Time | Event | Unacked tags |
|---|---|---|
| T0 | Broker delivers 7, 8, 9 | 7, 8, 9 |
| T1 | Job 9 finishes → `basicAck(9,false)` | 7, 8 |
| T2 | Job 7 finishes → `basicAck(7,false)` | 8 |
| T3 | Job 8 finishes → `basicAck(8,false)` | None |

Each ACK applies only to the completed job. This is the easiest option to reason about in most workers.

### 4.2. `multiple=true`: Cumulative ACK, Only When Prior Jobs Are Known Done

```java
channel.basicAck(tag, true);
```

Suppose tags 7, 8, 9 have all been processed and committed. Instead of three commands, the application can use `basicAck(9,true)` to ACK all outstanding deliveries with tags up to 9.

**Mandatory condition:** all prior outstanding deliveries covered by the command **must have reached an ACK-ready state**. If tag 7 is still writing to the DB, `basicAck(9,true)` can make the broker treat tag 7 as finished before its transaction commits.

### 4.3. Severe Bug Example During Parallel Processing

```text
T0: Broker delivers A(tag=41), B(tag=42) on same channel
T1: Worker B finishes first
T2: Worker B calls basicAck(42, true)
T3: Broker marks both A(tag=41) and B(tag=42) complete
T4: Worker A crashes before committing data
Result: A was ACKed early and will no longer be redelivered under this delivery
```

**Fix:** Worker B uses `basicAck(42,false)`; Worker A only ACKs tag 41 after committing. Or design a contiguous-sequence ACK coordinator if batch ACK is genuinely required. Never use `multiple=true` to "save a few commands" without knowing the exact state of every delivery.

### 4.4. The Case of deliveryTag=0 with `multiple=true`

In AMQP 0-9-1, `deliveryTag=0` combined with `multiple=true` has a special meaning: ACK **all outstanding deliveries on the channel**. This is a blanket operation, **not ACKing "tag number 0."**

Do not use it arbitrarily in workers with multiple in-flight messages or multiple consumers on one channel. Only consider it when the system has verified **every outstanding delivery on the channel is complete**, and tested the behavior with the library/broker in use.

## 5. Does ACK Go Before or After the Transaction?

In an invoicing consumer:

```text
1. basic.deliver(eventId=evt-1001, tag=18)
2. Parse JSON, validate schema/totalVnd
3. Check if eventId was already processed
4. Begin DB transaction
5. Create invoice + save processed_event
6. Commit DB
7. basic.ack(tag=18, multiple=false)
```

**Only ACK after commit succeeds** or after definitively verifying the event can be skipped (for example, already processed and verified by business state).

### 5.1. Losing Connection in the Commit → ACK Gap

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Billing Consumer
    participant DB as Billing Database
    Q-->>C: Delivery tag=18, eventId=evt-1001
    C->>DB: Commit invoice + processed_event
    DB-->>C: OK
    C--xQ: basic.ack(tag=18) lost due to disconnect
    Note over Q: Message may still be unacked
    Q-->>C: Redelivery same eventId, new tag
    C->>DB: Check processed_event
    DB-->>C: Previously committed
    C->>Q: ACK new delivery, do not re-create invoice
```

**Delivery tag can change upon redelivery**, even though body and `eventId` remain identical. Therefore, never use delivery tag for deduplication in the database.

### 5.2. Idempotency with Business Keys

One implementation with PostgreSQL:

```sql
CREATE TABLE processed_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE invoices (
    invoice_id BIGSERIAL PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0)
);
```

In the same transaction: insert marker `(billing, eventId)` (with unique constraint mechanics); if new, insert the invoice; commit both. On duplicate event, do not create further side effects and ACK the new delivery. If an error occurs before commit, roll back both the processed marker and invoice, **never ACK early**.

A unique key on `order_id` also protects against **two different event IDs both requesting an invoice for the same order**. If the two events' data conflicts, route to an investigation flow instead of silently overwriting wrong data.

**You cannot achieve exactly-once across RabbitMQ + database + HTTP services using `basicAck` alone.** External side effects (sending email, payments) need idempotency keys, transactional outbox, or reconciliation by design.

## 6. Wrong-Channel ACK, Double ACK, and `PRECONDITION_FAILED`

RabbitMQ validates the delivery tags that a channel holds in the **outstanding/unacked** state. Invalid ACK operations can cause the broker to return a channel-level error, typically formatted like:

```text
PRECONDITION_FAILED - unknown delivery tag 7
```

Common causes:

| Bug in code | Why is it wrong? | Risk or symptom |
|---|---|---|
| Receive on Channel A, ACK on Channel B | Tag belongs to channel A | Wrongly ACK a delivery on B or `unknown delivery tag` |
| Call `basicAck(tag,false)` **twice** | Tag is no longer outstanding the second time | Can close channel |
| Consumer registered with `autoAck=true` yet still calls `basicAck` | Broker is not waiting for manual ack | Tag is not in the unacked set |
| ACK a tag never delivered | No corresponding delivery | `unknown delivery tag` |
| Use a tag from a channel before reconnect after channel loss | Old tag does not belong to new channel/lifecycle | Wrong or invalid ACK |
| Call `basicAck(tag,true)` after workers finish out of order | ACKs lower tags even though jobs haven't finished | **Loses redelivery** for uncommitted work |
| Same code lets container AUTO ack and also ACKs on channel itself | Risk of double ack | Channel exception and broken behavior |

### 6.1. Double ACK Example

```java
long tag = delivery.getEnvelope().getDeliveryTag();

channel.basicAck(tag, false);  // Valid if delivery is still unacked
channel.basicAck(tag, false);  // WRONG: tag was already ACKed
```

The second call can cause a protocol error. Calling the method without seeing a synchronous exception right away **does not guarantee the broker accepted it**: AMQP is an asynchronous protocol; the broker can close the channel and the error surfaces via a shutdown listener or the next operation.

### 6.2. Why Is ACKing the Wrong Channel Sometimes More Dangerous Than an Exception?

Suppose:

```text
Channel A: holding order-101 (tag=5)
Channel B: holding order-202 (tag=5)

Code processing order-101 finishes, but calls:
channelB.basicAck(5, false)
```

On Channel B, tag 5 **can be completely valid** and represent order-202. The broker will treat order-202's delivery as ACKed **even though order-202 has not been processed**. In that scenario, there is not necessarily an `unknown delivery tag` to warn you.

This is why you must preserve the **(receiving channel, delivery tag of that delivery)** pair; passing a bare tag number to an ack API that uses another channel can create silent data loss bugs.

### 6.3. One ACK Error Can Affect Other Deliveries on the Channel

When the broker closes a channel due to a protocol error, deliveries **not yet successfully ACKed** on that channel can be put back in the queue/redelivered per RabbitMQ's mechanics. One double-ACK bug in a single job can therefore cause other jobs on the same channel to be redelivered, increasing duplicates.

In a real program:

1. Log **channel/consumer context**, delivery tag, event ID, and protocol error.
2. Audit **every ACK/NACK path**; especially error handlers, thread pools, retry wrappers, and shutdown.
3. Never catch an error and keep calling ACK/NACK on a closed channel.
4. Use idempotency to prevent duplicate processing when the broker redelivers unconfirmed deliveries.
5. Only recover/re-subscribe after fixing the root cause; do not create an infinite reconnect loop masking a programming bug.

## 7. How Do Prefetch and Unacked State Relate to `basic.ack`?

With manual acknowledgement, **prefetch** (`basic.qos`) caps the number of delivered but unacknowledged messages per RabbitMQ semantics.

```java
channel.basicQos(3);
channel.basicConsume(
        "lab.ack.billing",
        false,                 // manual ack
        deliveryCallback,
        cancelCallback);
```

Example of a consumer with prefetch=3:

```text
RabbitMQ pushes: tags 1, 2, 3
Outstanding: {1, 2, 3} → limit reached

Consumer finishes tag=2 → basicAck(2, false)
Outstanding: {1, 3}

RabbitMQ has credit → can push tag=4
Outstanding: {1, 3, 4}

Consumer finishes tag=1 → basicAck(1, false)
Outstanding: {3, 4}
```

This is why a queue can have `ready` messages while the broker pushes no more to a consumer: the consumer may have exhausted its **prefetch credit** due to slow callbacks or **forgotten ACKs**.

### 7.1. What to Avoid When Increasing Throughput

- **Prefetch too small:** few in-flight messages, may underutilize CPU/I/O.
- **Prefetch too large:** many unacked messages held at one consumer; consumes memory, stalls work on slow workers, and can hurt fairness across competing workers.
- **Missing ACK:** with finite prefetch, once enough deliveries are outstanding, the consumer can stop receiving new ones.
- **`basicAck(tag,true)` to "flush credit" quickly:** valid only when every lower tag in the ACK range is complete; never use it to bypass processing steps.

In RabbitMQ, `basicQos(n)` typically applies **per consumer** for subsequent registrations, unlike the per-channel interpretation in original AMQP 0-9-1. If multiple consumers share a channel, you must understand the QoS and `global` settings used; however, **ACK multiple remains channel-scoped**, never becoming "multiple per consumer."

### 7.2. `basic.get` Does Not Share the Push Consumer Prefetch Mechanism

With `basic.get` polling, each call fetches at most one delivery; `basic.qos` does not throttle `basic.get` calls the same way it limits messages pushed to a `basic.consume` consumer. Nevertheless, if `basicGet(queue,false)` returns a delivery, it **still requires ACK/NACK with the right tag on the receiving channel**.

## 8. When to Use ACK, NACK, or Reject?

`basicAck` confirms **success** (or a safely/idempotently already-processed message). When unable to complete, there are other choices:

```java
// Success; one delivery.
channel.basicAck(tag, false);

// Transient failure; request requeue (no automatic delay).
channel.basicNack(tag, false, true);

// Permanent failure; do not requeue.
channel.basicReject(tag, false);

// NACK one delivery, do not requeue.
channel.basicNack(tag, false, false);
```

| Processing result | Typical decision | Explanation |
|---|---|---|
| DB transaction committed | `basicAck(tag,false)` | Delivery can complete |
| Event ID already processed by consumer group | `basicAck(tag,false)` | Avoid duplicate side effects |
| Malformed JSON or unsupported schema | `basicReject(tag,false)` | Do not hot-requeue; needs DLQ/parking per policy |
| DB temporarily disconnected | Bounded/backoff retry | Can use retry queue/scheduler; do not infinitely NACK-requeue immediately |
| Payment/HTTP outcome unknown | Check status, idempotency | Do not treat timeout as proof the operation never happened |
| ACK failed due to channel loss | Let lifecycle/recovery handle unconfirmed delivery | **Never** re-ACK old tag on new channel |

When a message receives `basicReject(..., requeue=false)` or `basicNack(..., requeue=false)`, it is **only** dead-lettered if the queue and broker have an appropriate DLX/routing path configured. **`basic.reject` does not create a dead-letter queue automatically.**

### 8.1. Do Not Put `basicAck` Inside a Catch-All Error Handler

An anti-pattern:

```java
// WRONG: this catch can also intercept errors from basicAck.
try {
    processAndCommit(delivery);
    channel.basicAck(tag, false);
} catch (Exception ex) {
    channel.basicReject(tag, false);
}
```

If business logic committed yet `basicAck` throws due to channel closure or an uncertain outcome, the catch branch will try to reject **a delivery that may already have been ACKed by the broker or is no longer valid**.

Separate **payload/business errors** from **errors of the ACK operation itself**:

```java
try {
    processAndCommit(delivery);
} catch (InvalidPayloadException ex) {
    channel.basicReject(tag, false);
    return;
}

// Outside the business processing catch:
channel.basicAck(tag, false);
```

`processAndCommit` and `InvalidPayloadException` are illustrative application components; real implementations must have a separate strategy for transient errors rather than catching only payload errors.

### 8.2. Why Is `requeue=true` Not Retry with Backoff?

`basicNack(tag,false,true)` asks the broker to return the message to the queue. The broker can redeliver it almost immediately, creating a **hot loop** if the code consistently fails.

A safer retry typically includes:

1. Separating transient vs permanent failures.
2. Maximum attempt count, delay/backoff/jitter.
3. Appropriate retry exchange/queue, TTL/DLX, or scheduler.
4. Confirmed retry publish state before ACKing the original message if the application republishes manually.
5. Idempotency by event ID/business key when messages are resent or redelivered.
6. Parking/DLQ for investigation when attempts are exhausted.

## 9. Java Client Practice: Proper ACK on the Receiving Channel

The lab uses Java 17+, `com.rabbitmq:amqp-client`, and `com.fasterxml.jackson.core:jackson-databind` (for JSON parsing). Assumed environment:

- RabbitMQ at `localhost:5672`.
- Virtual host `rabbitmq_lab`, user `lab_student` granted permissions on `lab.`-prefixed resources.
- Password stored in environment variable `RABBITMQ_PASSWORD`.
- Direct exchange `lab.ack.events`, queue `lab.ack.billing`, routing key `order.created`.

To avoid deleting or overwriting messages from other lessons, the example **does not purge queues** and makes no policy changes outside lab scope.

### 9.1. Publisher Creating a Test Message

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class AckLabPublisher {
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

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "lab.ack.events", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.ack.billing", true, false, false, null);
            channel.queueBind(
                    "lab.ack.billing", "lab.ack.events", "order.created");

            String payload = """
                    {"eventId":"evt-101","orderId":"ord-9001",
                     "schemaVersion":1,"totalVnd":125000}
                    """;
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-101")
                            .deliveryMode(2)
                            .build();

            // Broker-to-PUBLISHER confirmation is a separate mechanism.
            channel.confirmSelect();
            channel.basicPublish(
                    "lab.ack.events", "order.created", true,
                    properties, payload.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish evt-101");
        }
    }
}
```

Here the publisher uses confirm mode, yet **it does not directly ACK Billing's delivery**. To catch unroutable messages, the producer must also register a `basic.return` callback and handle returns when using `mandatory=true`. The next part focuses on the consumer side and does not substitute publisher confirms for business outcomes.

### 9.2. Consumer Receiving Delivery and ACKing on the Right Channel

The following code uses Java Client and Jackson. To focus on syntax, the consumer handles **at most one delivery** and exits; a production service must keep the listener long-lived, with recovery/graceful shutdown and **database-backed idempotency**.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AckLabConsumer {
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

        CountDownLatch finished = new CountDownLatch(1);

        try (Connection connection = factory.newConnection();
             Channel receivingChannel = connection.createChannel()) {

            // Queue should be pre-created by Publisher/topology.
            // No need to redeclare if consumer only has read permission.
            receivingChannel.basicQos(5);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                // Tag is tied to THIS receivingChannel.
                long tag = delivery.getEnvelope().getDeliveryTag();
                OrderEvent event;

                try {
                    event = decodeAndValidate(
                            delivery.getBody(),
                            delivery.getProperties().getContentType());
                } catch (JsonProcessingException
                         | IllegalArgumentException invalidPayload) {
                    System.err.println(
                            "Invalid delivery tag=" + tag
                            + ", reason=" + invalidPayload.getMessage());

                    // Demo: reject and DO NOT requeue immediately.
                    // Queue must have a DLX to retain invalid messages.
                    try {
                        receivingChannel.basicReject(tag, false);
                    } finally {
                        finished.countDown();
                    }
                    return;
                }

                try {
                    // DEMO: symbolizes completed business work.
                    // Production: write DB + idempotency in same transaction.
                    System.out.printf(
                            "eventId=%s orderId=%s tag=%d redeliver=%s%n",
                            event.eventId(), event.orderId(), tag,
                            delivery.getEnvelope().isRedeliver());

                    // Only ACK the current delivery on the right channel.
                    receivingChannel.basicAck(tag, false);
                } finally {
                    finished.countDown();
                }
            };

            String consumerTag = receivingChannel.basicConsume(
                    "lab.ack.billing",
                    false, // manual acknowledgement
                    onDelivery,
                    tag -> {
                        System.err.println("Consumer cancelled: " + tag);
                        finished.countDown();
                    }
            );

            System.out.println("Subscribed consumerTag=" + consumerTag);
            finished.await(30, TimeUnit.SECONDS);

            if (receivingChannel.isOpen()) {
                receivingChannel.basicCancel(consumerTag);
            }
        }
    }

    private static OrderEvent decodeAndValidate(
            byte[] body, String contentType) throws JsonProcessingException {
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException("Unexpected contentType");
        }
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body length");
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
            throw new IllegalArgumentException("Invalid event schema");
        }

        return new OrderEvent(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

Reading the code in sequence:

1. `receivingChannel` is the channel that creates the consumer and receives deliveries. **Use this exact variable when ACKing**.
2. `basicConsume(queue,false,...)` registers manual ACK. The client returns the **consumer tag**, not a delivery tag.
3. `onDelivery` receives `delivery.getEnvelope().getDeliveryTag()` each time the broker delivers.
4. JSON is validated before processing; the invalid-payload branch calls `basicReject(tag,false)`. If the queue has no DLX, invalid messages may be discarded: **practice only on lab queues**.
5. The success branch calls `basicAck(tag,false)` **outside the parse/validation catch**, avoiding mistakenly catching an ACK error and rejecting a delivery that may already have been confirmed.
6. `CountDownLatch` only keeps the connection open in the example. Never set a 30-second timeout as the termination condition for a production worker.

**Intentional limitation:** the program only logs instead of executing an invoicing transaction. In a real application, never treat `System.out.printf` as a business commit; you need a service with transactions, unique constraints/deduplication, and transient error handling. If the callback fails to finish due to a channel/ACK error, the broker can redeliver unacked messages; observe channel shutdowns and unacked/redelivery metrics, not only console logs.

### 9.3. Observing Delivery Tag and Prefetch in RabbitMQ

If the lab RabbitMQ runs in container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

While the consumer is running, observe:

- `messages_ready`: undelivered messages.
- `messages_unacknowledged`: deliveries awaiting ACK.
- `consumers`: active consumer registrations.
- `list_channels`: unacked/consumer counts per channel.

These numbers can change very quickly. A queue with `messages_ready=0` **does not mean** the producer never sent messages; the consumer may have already received/ACKed them. To observe the unacked state, add simulated slow processing **on an isolated lab vhost**, rather than deliberately clogging a production queue.

### 9.4. Safely Practicing the Two-Channel Scenario

**There is no need to send bad ACKs to a broker holding real data** to prove the bug. Simply run two consumers on **two channels** and print:

```java
System.out.printf(
        "channel=%s consumer=%s deliveryTag=%d messageId=%s%n",
        channelLabel,
        consumerTag,
        delivery.getEnvelope().getDeliveryTag(),
        delivery.getProperties().getMessageId());
```

You can observe both Channel A and Channel B having delivery tags 1, 2… even for different messages. Then verify that code calls ACK **via the corresponding channel**, never taking A's tag and passing it to B.

In production, never use `System.identityHashCode(channel)` or delivery tags as persistent job identifiers; they only serve debugging within a process/channel lifetime. To correlate events across retries, use `eventId`/`messageId` per contract.

## 10. Spring AMQP: `MANUAL` Listener and Channel Scope

Spring Boot with `spring-boot-starter-amqp` uses listener containers to maintain consumers. The container manages channels; when choosing `AcknowledgeMode.MANUAL`, the listener method can accept `Channel` and call `basicAck` using the delivery tag provided by the message.

### 10.1. Configuring a Queue and Listener Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ManualAckListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory manualAckFactory(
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

Notes:

- This is `SimpleRabbitListenerContainerFactory`. If the application uses **DirectMessageListenerContainer**, consumer-count properties and settings may differ.
- With `MANUAL`, **the application is responsible for acknowledging deliveries**. Do not both manually ACK in code and assume the container AUTO-ACKs a delivery.
- Multiple consumers on the same queue **share deliveries**, rather than multiplying each message across instances.
- Prefetch and concurrency affect how many messages can be in-flight; **they do not turn delivery tags into shared IDs across channels**.

### 10.2. Distinguishing Spring `AUTO` from AMQP `autoAck=true`

| Mode | Who decides ACK? | When does ACK typically happen? |
|---|---|---|
| Java Client `basicConsume(..., true, ...)` | AMQP no-ack | Message is treated as acked upon delivery; does not wait for callback |
| Java Client `basicConsume(..., false, ...)` | Application calls `basicAck` | When the application decides |
| Spring `AcknowledgeMode.AUTO` | Listener container | Usually after method succeeds per policy |
| Spring `AcknowledgeMode.MANUAL` | Listener application | When listener calls ACK/NACK |
| Spring `AcknowledgeMode.NONE` | AMQP no-ack | Does not require manual application ACK |

**Spring AUTO does not mean AMQP autoAck=true.** Never change Spring's ACK mode just from seeing the word `AUTO` without understanding how the container confirms deliveries.

### 10.3. Manual ACK Listener After Service Completion

The example below uses Jackson and `JdbcTemplate` (requires `spring-jdbc` with PostgreSQL driver). Assume the two tables `processed_events` and `invoices` have been created per the DDL in section 5. The transactional service is a **separate bean** so `@Transactional` takes effect via the Spring proxy:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreated(String eventId, String orderId, long totalVnd) {}

class InvalidPayloadException extends RuntimeException {
    InvalidPayloadException(String reason) { super(reason); }
    InvalidPayloadException(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Service
class BillingService {
    private final JdbcTemplate jdbc;

    BillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processAndCommit(OrderCreated event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_events (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "billing", event.eventId());

        if (inserted == 0) {
            // Duplicate already processed by Billing group; do not create invoice again.
            return;
        }
        jdbc.update(
                "INSERT INTO invoices (order_id, total_vnd) VALUES (?, ?)",
                event.orderId(), event.totalVnd());
        // If INSERT invoice fails, transaction rolls back
        // processed_events too, avoiding false processed markers.
    }
}

@Component
class BillingAckListener {
    private final ObjectMapper mapper;
    private final BillingService service;

    BillingAckListener(ObjectMapper mapper, BillingService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.ack.billing",
            containerFactory = "manualAckFactory")
    public void receive(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();

        OrderCreated event;
        try {
            event = parseAndValidate(message);
        } catch (InvalidPayloadException ex) {
            // Use non-requeue reject only when an appropriate DLX/parking exists.
            channel.basicReject(tag, false);
            return;
        }

        // Separate @Service bean: transaction finishes/commits before returning.
        // On DB error, execution does not reach basicAck; container error policy
        // must be configured to avoid hot requeue or unbounded unacked.
        service.processAndCommit(event);

        // Tag of THIS delivery, ACK on THIS passed-in channel.
        channel.basicAck(tag, false);
    }

    private OrderCreated parseAndValidate(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new InvalidPayloadException("Unsupported content format");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidPayloadException("Invalid body length");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidPayloadException("Malformed JSON", ex);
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
            throw new InvalidPayloadException("Invalid event schema");
        }

        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText(),
                json.path("totalVnd").longValue());
    }
}
```

In this pattern, `BillingService.processAndCommit` lives in another bean and has a DB transaction. Each new event creates only one invoice; duplicate `eventId` is handled idempotently, **and then both cases ACK on the right channel**. Before running, prepare PostgreSQL, the unique constraints from section 5, Jackson, JDBC driver, transaction manager, topology, and appropriate permissions.

The invalid-payload branch uses `basicReject(tag,false)` to illustrate negative acknowledgement; **if queue `lab.ack.billing` has no DLX configured, the message may be discarded**. In production, configure DLX/parking and error handlers/retries for transient DB errors before applying; do not use this standalone snippet to process real invoice data.

If the service throws an exception before the method reaches `basicAck`, the delivery has not been manually ACKed. Depending on the listener container and exception handling, the channel/consumer may be recovered or the delivery handled per policy; **never leave deliveries unacked indefinitely**. For critical data, cleanly separate permanent errors → DLQ and transient errors → retry with backoff.

### 10.4. Java/Spring Does Not Automatically Fix Wrong-Channel ACK Bugs

Spring listener containers normally bind one consumer to its channel. However, if you take the delivery tag, pass it to another thread, and ACK via a channel obtained from `RabbitTemplate` or another connection factory, **that is still wrong**.

**Rule:** use the `Channel` provided in the listener invocation that received the message (or let the container AUTO ACK); do not create a new channel just to call `basicAck` with an old delivery's tag.

### 10.5. Connection Configuration for the Lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

Only use `lab_student` on the vhost granted for the lab; in production each application should use dedicated credentials with `read` permission on the exact queue it consumes. If Spring Boot runs in another container, `localhost` is the application container, not necessarily the RabbitMQ broker.

**Do not configure both `manualAckFactory` and this YAML with conflicting values** without checking which factory `@RabbitListener` uses. The factory specified directly on the annotation determines how that listener's subscription/ACK is managed.

## 11. Redelivery, Closed Channels, and Automatic Recovery

When a consumer has received a delivery that is **not yet ACKed**, RabbitMQ can redeliver the message if the consumer's channel or connection closes. In other scenarios, a consumer can also explicitly call `basicNack(...,requeue=true)` to request redelivery.

### 11.1. Same Message, Different Delivery Tags

```text
Attempt 1:
  Channel A
  messageId=evt-101, deliveryTag=23
  processing succeeds but channel drops before ACK

Attempt 2:
  Channel B (recovered connection)
  messageId=evt-101, deliveryTag=4
  redeliver may be true
  consumer checks idempotency then ACKs(tag=4) on Channel B
```

On the second attempt, **do not use Channel A's tag 23 to ACK the delivery on Channel B**. If the deduplication ID is `evt-101`, the consumer can recognize this as the same business event despite the different delivery tag.

**Do not treat `redeliver` as absolute proof of a business duplicate:** the publisher may publish the same `eventId` twice as two new messages; the first delivery of the second message can still carry `redeliver=false`. This flag is also **not a reliable retry count**.

### 11.2. Automatic Recovery Does Not Make Old ACKs Valid

RabbitMQ Java Client supports automatic connection recovery and topology recovery in appropriate configurations/versions:

```java
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);
```

Recovery can reopen connections/channels and re-register consumers, but **does not turn database commit and ACK into a single transaction**. Deliveries in-flight when the failure occurred can redeliver; code must tolerate uncertainty in ACK outcomes.

Some Java Client versions have mechanisms for handling/mapping delivery tags when a channel recovers automatically. That **does not permit the application to save an old tag and manually ACK on another channel after reconnect**. The safe approach is to handle **the new delivery with its new tag in the new callback**, combined with event ID to identify the business event.

### 11.3. `basic.cancel` and Graceful Shutdown

When stopping a subscription:

```java
String consumerTag = channel.basicConsume(
        "lab.ack.billing", false,
        onDelivery, onCancel);

// During controlled shutdown:
channel.basicCancel(consumerTag);
```

`basicCancel` cancels registration for new deliveries, **without automatically ACKing all unfinished deliveries**. A controlled shutdown should stop receiving new work, wait within bounds for in-flight processing to finish, ACK committed transactions, and then close the channel/connection. If you must close while unacked deliveries remain, the broker can route them into redelivery.

Do not call `basicAck(0,true)` on shutdown just to "clear unacked" if any job remains unprocessed.

## 12. Threads, Channels, and ACK During Parallel Processing

A Java application often wants to decouple message reception from work execution:

```text
RabbitMQ callback (Channel A)
    ├── submit job tag=31 → Worker pool 1
    ├── submit job tag=32 → Worker pool 2
    └── submit job tag=33 → Worker pool 3
```

This is where two mistakes easily happen:

1. A worker takes tag 32 yet calls ACK on **Channel B** created for another purpose.
2. The tag 33 worker finishes first and calls `basicAck(33,true)`, causing tags 31/32 to be ACKed early while their workers are still running.

### 12.1. Safe Design Guidelines

- **Prefer per-delivery ACK** via `basicAck(tag,false)`.
- Maintain the **proper channel–delivery tag association**; do not pass just a `long` across processing layers and grab an arbitrary channel to ACK.
- If ACKing from multiple threads, design a component that **coordinates operations on the receiving channel** to avoid races and guarantee thread safety.
- Keep in-flight message counts aligned with prefetch, worker pool, DB connection pool, and processing duration.
- If batch ACKing is needed, only ACK a **contiguous prefix of completed deliveries**, never relying on the largest tag of a recently finished job when unprocessed gaps exist.
- With Spring AMQP, use listener container concurrency through its proper API rather than sharing channels across threads in an uncontrolled manner.

### 12.2. Contiguous Prefix ACK Coordination Example

Suppose Channel A receives tags 10, 11, 12, 13; workers complete in order 12, 10, 13, 11.

```text
T0: Outstanding {10, 11, 12, 13}
T1: 12 finishes → cannot cumulatively ACK up to 12 yet
T2: 10 finishes → can ACK 10 (if not already ACKed)
T3: 13 finishes → cannot cumulatively ACK up to 13 because 11 is unfinished
T4: 11 finishes → now can ACK up to 13 with proper
    coordination of outstanding state
```

Remember: tags previously ACKed individually are no longer outstanding; `multiple=true` confirms **still-outstanding** deliveries with tags less than or equal to the watermark. However, implementing a coordinator is more complex than per-job ACKs; **for many business services, `multiple=false` is simpler and less risky**.

### 12.3. One Channel for Multiple Different Consumers?

Technically, one channel can hold multiple consumer registrations. Yet when designing two independent groups (Billing and Notification), use **two separate queues** so each side receives its own copy of the event. Do not try to use `multiple=true` to ACK by consumer group on the same channel: `multiple` has no awareness of which business group processed what.

## 13. Checking ACK Errors Layer by Layer

### 13.1. Diagnostic Table

| Symptom | Possible cause | What to check |
|---|---|---|
| `PRECONDITION_FAILED - unknown delivery tag` | Wrong-channel ACK, double ACK, non-outstanding tag | `basicAck` calls, receiving channel, auto/manual mode |
| Channel repeatedly closing/reopening | Bad ACK or other protocol exception | Shutdown listener, protocol close reason, logs |
| Message redelivered even though DB wrote | Lost ACK after commit, consumer crash | DB idempotency, event ID, connection lifecycle |
| `messages_unacknowledged` climbing high | Forgotten ACK or stuck work | Callbacks, transaction timeouts, prefetch |
| `messages_ready` rising, consumer still connected | Consumer out of credit, slow processing | Unacked, prefetch, DB/API latency |
| Messages seem "lost" after JVM crash | AMQP `autoAck=true` or ACK before commit | Check ack mode and operation order |
| A job reprocessed after ACK error | Broker may not have received ACK | Deduplicate by event ID, not delivery tag |
| Worker B finishes first, job A lost | `multiple=true` ACKed lower tags too | Switch to single-delivery ACK, safe batch coordination |
| Rejected message missing from DLQ | Missing DLX/route or wrong policy | Queue arguments, policies, DLX binding, limits |
| Spring listener auto-ACKs and code also ACKs | Confusing `AUTO` with `MANUAL` | Container factory, listener method, logs |
| Multiple channels have tag=1 | Completely normal | Per-channel scope, not global |

### 13.2. Steps to Investigate `unknown delivery tag`

1. Identify **which channel** the broker closed and the `406 PRECONDITION_FAILED` error (if present).
2. Record the delivery tag, consumer tag, and event ID of the callback just executed.
3. Check if **two places call ACK** for the same delivery: main callback, error handler, finally, shutdown, or retry wrapper.
4. Confirm whether the consumer actually uses `autoAck=false`/Spring MANUAL.
5. Find code calling ACK with a different channel or reusing an old tag after recovery.
6. Check whether `multiple=true` was used while unfinished jobs remained.
7. Fix and test with multiple in-flight deliveries, **not just a single message**.

Do not mask this error by catching it and opening a new channel to resend the old tag: a new channel does not own the previous channel's deliveries.

### 13.3. Observing Broker and Database Together

In operations, combine:

- RabbitMQ: `messages_ready`, `messages_unacknowledged`, consumer count, ack rate, redelivery rate.
- Application: callbacks received, processing latency, ACK attempts, ACK failures, deduplicated events.
- Database: transaction latency, rollback rate, unique-constraint violations, actual invoice count.
- Cluster: connection churn, channel shutdowns, heartbeats, disk/memory alarms, health of quorum queues when used.

Never log only `deliveryTag` and treat it as a system-wide trace key. Log **`eventId`/`messageId`**, queue, consumer tag, channel context, and delivery tag for local tracing. Keep sensitive data safe in payloads/logs/DLQs.

## 14. ACK and Delivery Tag Test Matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| T1 | Receive one message, commit then `basicAck(tag,false)` | Delivery completes, unacked decreases |
| T2 | Consumer reads same queue with `autoAck=true` | Do not send manual ACK for no-ack delivery |
| T3 | Channel A and B both receive tag=1 | Two independent tags, ACK on respective channels |
| T4 | ACK A's tag on B when B lacks that tag | May raise `unknown delivery tag` and close B |
| T5 | ACK A's tag on B when B also has that tag | Risk of ACKing **B's job by mistake**, not necessarily with an error |
| T6 | ACK same tag twice | May raise `PRECONDITION_FAILED` |
| T7 | Tag 12 finishes before 10, 11; call `basicAck(12,true)` | **Wrong**: early ACK of 10/11 |
| T8 | Tag 12 finishes first; call `basicAck(12,false)` | Only tag 12 acknowledged |
| T9 | Tags 10–12 all committed; `basicAck(12,true)` | ACKs outstanding deliveries up to 12 |
| T10 | Channel closes while tag 10 is unacked | Message may be redelivered, new tag |
| T11 | DB commits but connection drops before ACK | Redelivery; dedupe prevents duplicate invoice |
| T12 | Prefetch=2, two deliveries unacked | Broker normally pauses pushing more to that consumer |
| T13 | Consumer has two subscriptions on same channel | Tags share channel scope, `multiple` does not group |
| T14 | Spring container AUTO and listener manually calls `basicAck` | Risk of double ACK, misconfiguration |
| T15 | Spring MANUAL, transaction commits then ACK | Proper order; DB error must have handling policy |
| T16 | Schema error → reject `requeue=false` | Enters DLQ only when appropriate DLX and binding exist |

When testing failure cases (T4, T5, T6, T7), **simulate using state tables or completely isolated lab queues**; never deliberately mis-ACK real pending financial messages. Such mistakes can mark jobs complete or close channels.

## 15. Hands-On Exercises

### Exercise 1 — Distinguishing Channel Scope

Channel A receives three messages with tags 1, 2, 3. Channel B receives two messages with tags 1, 2.

**Question:** can `channelB.basicAck(2,true)` be used to acknowledge tags 1 and 2 on Channel A?

**Answer:** No. The command acts only on Channel B, potentially ACKing B's deliveries 1 and 2.

### Exercise 2 — Determining Unacked State

Channel A holds outstanding `{5, 6, 7, 8}`. Execute sequentially:

```text
basicAck(7, false)
basicAck(6, true)
```

**Answer:** after the first command `{5,6,8}` remains. After the second command, ACKing all outstanding with tags up to 6 leaves **`{8}`**.

### Exercise 3 — Why Is Batch ACK Dangerous?

Three workers process tags 21, 22, 23 on the same channel. Worker for tag 23 finishes first and calls `basicAck(23,true)`. Worker for tag 21 crashes before committing.

**Question:** will RabbitMQ redeliver job 21 due to incomplete processing?

**Answer:** You cannot rely on that: the cumulative ACK covered tag 21 if it was still outstanding, so the broker may treat job 21 as complete. Fix by ACKing each delivery individually or using a coordinator that only ACKs a completed prefix.

### Exercise 4 — Finding Bugs from Logs

Suppose the log shows:

```text
Channel A received eventId=evt-101 deliveryTag=4
Channel B received eventId=evt-202 deliveryTag=4
App sent basicAck(4,false) using Channel B for evt-101
```

**Question:** will the broker definitely return `unknown delivery tag`?

**Answer:** No. Channel B holds a valid delivery with tag 4, so the command can ACK **evt-202** before B finishes processing. This is a dangerous bug even though the broker throws no exception.

### Exercise 5 — Commit/ACK and Idempotency

Billing records an invoice for `evt-101` and then loses connection before ACK. The broker redelivers the message over a new Channel with tag 1.

**Question:** should you ACK the old tag or the new tag? Will a second invoice be created?

**Answer:** Use the **new tag on the redelivering channel**. Check `eventId`/business key so no second invoice is created, then ACK the new delivery.

### Exercise 6 — Spring AUTO and MANUAL

Compare two listeners consuming one queue in two **separate** lab programs:

- Program A uses Spring `AUTO` without calling `channel.basicAck`.
- Program B uses Spring `MANUAL` and calls `basicAck(tag,false)` after the transaction.

**Question:** why not let both the AUTO container and your code ACK?

**Answer:** It can lead to double ACK or channel errors. Only one layer may own delivery acknowledgement according to the selected mode.

### Exercise 7 — Prefetch and Multiple Instances

Two consumers on the same queue, each with prefetch=2, processing slowly. Publish 12 messages.

**Prediction:** up to roughly 4 outstanding deliveries can exist across the two consumers once each has exhausted its credit, with remaining messages staying ready until ACKs occur. Actual results also depend on container mechanics, queue, and how many messages each consumer received.

## 16. Review Questions

**Q1.** Is `deliveryTag` unique across an entire RabbitMQ cluster?

**Answer:** No. Delivery tags are scoped only to a **channel**.

**Q2.** Can Channel A's message be ACKed via Channel B when both tags have the same number?

**Answer:** No. That can wrongly ACK B's delivery or trigger `unknown delivery tag`.

**Q3.** What does `basicAck(tag,true)` mean?

**Answer:** ACK all outstanding deliveries with tags less than or equal to `tag` **on the same channel**, not just one message.

**Q4.** When should `multiple=false` be used?

**Answer:** When confirming individual deliveries, especially during parallel processing that may complete out of order.

**Q5.** Can a delivery tag be used as an idempotency key in the database?

**Answer:** No. The same event can redeliver with a different tag, and different channels can both have tag 1.

**Q6.** Does `basicAck` guarantee the database committed?

**Answer:** No. The application must commit first and only ACK once properly processed.

**Q7.** Why can a message be redelivered after the consumer already wrote to the DB successfully?

**Answer:** The ACK may not have reached the broker when the connection/channel failed; idempotency is required.

**Q8.** If you forget to ACK in manual mode with prefetch=10, what happens?

**Answer:** The consumer can accumulate 10 outstanding deliveries and stop receiving more until an ACK/NACK or channel state change occurs.

**Q9.** Does `basicReject(tag,false)` automatically create a DLQ?

**Answer:** No. You must configure a DLX, binding, destination queue, and proper permissions.

**Q10.** When a Spring listener uses `AcknowledgeMode.AUTO`, should you manually call `basicAck`?

**Answer:** Normally no. The container acknowledges per processing policy; to ACK manually, use properly configured MANUAL mode.

## 17. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, positive/negative acknowledgements, `multiple`, publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): how RabbitMQ applies prefetch to consumers.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): subscriptions, consumer lifecycle, and redelivery.
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `basicConsume`, manual ACK, channel/thread safety, and automatic recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): handling rejected messages and dead-lettering.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener containers, acknowledgement modes, concurrency, and error handling.

## 18. Summary

In RabbitMQ, **`basic.ack(deliveryTag,multiple)` acknowledges deliveries sent by the broker on a single AMQP channel**. `deliveryTag` is a **channel-scoped** identifier, not a global ID and not a deduplication key. With `multiple=false`, the application acknowledges one delivery; with `multiple=true`, the ACK covers outstanding deliveries with tags not exceeding that mark **on that same channel**. Using cumulative ACK when parallel processing has not finished in order can cost a job its chance at redelivery.

To ensure business data accuracy in RabbitMQ systems using Java or Spring AMQP, follow **validate → process idempotently → commit → ACK on the right channel and right delivery tag**; separate ACK errors from business errors and never reject a delivery whose ACK outcome is uncertain. Combine prefetch, retry/dead-lettering, publisher confirms, quorum queues when needed, least-privilege access, monitoring, and recovery plans so consumers operate reliably even across disconnects or repeated events.
