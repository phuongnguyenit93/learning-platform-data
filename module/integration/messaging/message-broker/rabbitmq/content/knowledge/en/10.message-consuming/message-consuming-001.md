# `basic.consume` and the Broker Push Messaging Model

## Learning Objectives

After this lesson, you will be able to:

- Explain the **broker push** model of AMQP 0-9-1: a consumer **subscribes** to a queue using `basic.consume`, and RabbitMQ **proactively sends deliveries** when messages are available and the consumer has capacity to receive them.
- Distinguish `basic.consume` from `basic.get`, while understanding why push does not mean the broker sends infinitely, every message arrives immediately, or every instance receives a copy.
- Read delivery metadata such as **consumer tag**, **delivery tag**, **envelope**, **properties**, **body**, and the `redeliver` flag.
- Use **manual acknowledgement**, `basic.ack`, `basic.nack`/`basic.reject`, and **prefetch (`basic.qos`)** for controlled processing.
- Practice continuous consumers with the **RabbitMQ Java Client**, and compare them with **Spring AMQP** listener containers.
- Design consumer lifecycle, error handling, competing-consumers scaling, retry/DLQ, idempotency, security, and system observability.

## 1. Context: Publisher Sends to a Queue, Consumer Receives from the Queue

In an asynchronous messaging system, Order Service may publish an invoice-issuance command to exchange `lab.consume.commands` with routing key `invoice.issue`. Based on its binding, the exchange routes the message to queue `lab.consume.invoice-jobs`. Billing Service needs to receive jobs from this queue without continuously asking RabbitMQ "is there anything new?".

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"basic.publish"| E{"Direct exchange<br/>lab.consume.commands"}
    E -->|"binding: invoice.issue"| Q[("Queue<br/>lab.consume.invoice-jobs")]
    Q -->|"basic.deliver<br/>when credit remains"| C["Billing consumer<br/>subscribed via basic.consume"]
    C -->|"basic.ack after processing"| Q
```

The **broker push model** addresses this need: the client sends a **single** subscription request using `basic.consume`, and RabbitMQ **proactively pushes matching deliveries** over the open connection and channel. The Java Client library invokes the application's callback when a message arrives.

**A single `basic.consume` call does not fetch just one message and finish.** It creates a **stateful subscription** (a consumer) that the broker maintains until the client or broker cancels the consumer, the channel or connection closes, or a failure requires recovery.

### 1.1. Sequence at the AMQP 0-9-1 Level

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    participant Q as Queue
    participant C as Java Consumer
    C->>Q: basic.consume(queue, autoAck=false)
    Q-->>C: basic.consume-ok(consumerTag)
    P->>E: basic.publish(exchange, routingKey, body)
    E->>Q: Route if binding matches
    Q-->>C: basic.deliver + properties + body
    Note over C: Parse, validate, execute business logic
    C->>Q: basic.ack(deliveryTag)
    Note over Q: Delivery acknowledged on this queue
```

**Distinguish three types of confirmations**:

| Signal | Direction | What does it indicate? |
|---|---|---|
| `basic.consume-ok` | Broker → consumer client | The broker accepted the consumer registration and returned a consumer tag |
| **Publisher confirm** | Broker → publisher | The broker confirms the publish operation according to the corresponding conditions |
| `basic.ack` from **consumer** | Consumer → broker | The consumer confirms it has processed the delivery per application policy |

`basic.consume-ok` **does not prove a message exists**, publisher confirm **does not prove a consumer has finished processing**, and consumer ack does not replace database transaction guarantees.

## 2. What Does `basic.consume` Do?

At the AMQP 0-9-1 level, the client sends the `basic.consume` method on a **channel** and specifies the queue to subscribe to. The broker responds with `basic.consume-ok`, then uses `basic.deliver` to send messages whenever possible.

In the RabbitMQ Java Client, the common way is:

```java
String consumerTag = channel.basicConsume(
        "lab.consume.invoice-jobs",
        false,                // autoAck = false
        deliverCallback,      // Callback when a delivery arrives
        cancelCallback        // Callback when the consumer is cancelled by the broker
);
```

Notable components:

| Component | Meaning |
|---|---|
| `channel` | The AMQP channel on which the consumer is registered; **delivery tags are scoped to the channel** |
| `queue` | An existing queue in the right virtual host; the consumer needs read permission |
| `autoAck` | `true` automatically acknowledges upon delivery in no-ack mode; `false` requires the client to ack/nack/reject |
| `deliverCallback` | Application function invoked by the Java Client when a delivery arrives |
| `cancelCallback` | Receives notification when the consumer is cancelled by the broker in supported cases |
| Return value `consumerTag` | Subscription identifier, which can be used to call `basicCancel` |

Java Client versions also provide overloads and the `Consumer`/`DefaultConsumer` interface. Do not confuse **consumer tag** with **delivery tag**:

- **Consumer tag:** identifies an active consumer subscription; usually assigned by the broker if the client does not specify one. Used when unsubscribing via `basic.cancel`.
- **Delivery tag:** an incrementing number per delivery on a **channel**; used to acknowledge a delivery via `basicAck`, `basicNack`, or `basicReject`.
- **Message ID:** an application property that can be set when publishing; used for tracing/idempotency according to application design. The broker does not replace the delivery tag with the message ID.

### 2.1. What Does the Consumer Receive?

With a callback:

```java
DeliverCallback deliverCallback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    boolean redelivered = delivery.getEnvelope().isRedeliver();
    String exchange = delivery.getEnvelope().getExchange();
    String routingKey = delivery.getEnvelope().getRoutingKey();
    String messageId = delivery.getProperties().getMessageId();
    byte[] body = delivery.getBody();

    // Parse and process body according to the agreed contentType/schema.
};
```

In AMQP 0-9-1, a delivery consists of the following parts:

```text
Delivery
├── consumerTag          : consumer identifier used by the broker
├── Envelope
│   ├── deliveryTag      : delivery identifier on the channel
│   ├── redeliver        : flag indicating prior delivery
│   ├── exchange         : exchange published to
│   └── routingKey       : routing key included in publish
├── BasicProperties
│   ├── contentType      : application/json
│   ├── messageId        : evt-101
│   └── headers          : additional metadata
└── Body                 : byte[] (UTF-8 JSON, Protobuf, ...)
```

**RabbitMQ does not automatically parse JSON into a Java DTO.** The consumer or a Spring AMQP converter must decode and validate the payload against the contract. `messageId` may be absent because publishers are not forced to set it; do not use a potentially null value as an idempotency key without a validation policy.

### 2.2. `redeliver` Is Not a Retry Count

`delivery.getEnvelope().isRedeliver()` may be `true` if the message was delivered previously and replayed. However:

- It does **not** carry a delivery count or a reliable business retry counter.
- `false` does not let you conclude the business message is completely new, because a publisher could have published a duplicate with the same `eventId`.
- `true` does not prove business logic completed the previous time; the consumer might have disconnected **before** committing.

If you need to evaluate the redelivery count for a quorum queue, inspect the corresponding metadata and delivery limits for your RabbitMQ version, and design bounded retries instead of using the `redeliver` flag as a counter.

## 3. How Does Push Differ from Polling with `basic.get`?

RabbitMQ provides a way to read individual messages on demand via `basic.get`:

```java
GetResponse response = channel.basicGet(
        "lab.consume.invoice-jobs", false);
// If no message is ready: response == null.
```

With `basic.get`, the application must actively **call repeatedly** to check for new messages. With `basic.consume`, the application registers a consumer and the broker **pushes deliveries** when data is available and the consumer can receive.

| Characteristic | `basic.consume` | `basic.get` |
|---|---|---|
| Model | **Push**, long-lived callback registration | **Pull/poll**, each call asks once |
| When queue is temporarily empty | Consumer stays registered; broker sends when a message arrives | Returns null/`basic.get-empty` |
| Continuous operational cost | No polling loop needed; generally more efficient | Continuous polling adds round-trips and empty checks |
| Delivery throttling via prefetch | **Yes** for registered consumers | `basic.get` is not governed by push-consumer prefetch |
| When to use | Continuously processing workers/services | Labs, diagnostics, inspecting a single message, or special workflows |
| Acknowledgement style | Auto/manual per registration | Auto/manual per `basic.get` call |

**Recommendation:** services that process jobs continuously should use `basic.consume` or a Spring AMQP listener container—do not write a `while(true) basicGet(...)` loop to "simulate push". If polling is forced by a specific requirement, control backoff and call rate so you do not add useless load to the broker.

A consumer is **not an HTTP webhook**: RabbitMQ sends AMQP frames over an **open connection**, and the Java Client dispatches callbacks. The broker does not invoke a REST endpoint on your application just because you named a queue.

## 4. Push Does Not Mean Unlimited: Prefetch and Credit

When a consumer uses **manual ack**, RabbitMQ tracks **unacknowledged** deliveries. If the broker sends without limit while the app processes slowly, messages can pile up in client memory and increase processing pressure.

**Prefetch** (`basic.qos`) is a critical mechanism:

```java
channel.basicQos(10);
channel.basicConsume(
        "lab.consume.invoice-jobs", false,
        deliverCallback, cancelCallback);
```

In typical RabbitMQ configurations, `basicQos(10)` sets a maximum of about **10 unacked deliveries per registered consumer** according to RabbitMQ semantics. RabbitMQ applies prefetch **per consumer** in common usage, which differs from a strict per-channel interpretation in pure AMQP 0-9-1. If you use the `global` variant or channel-wide limits, you must check its specific behavior and performance impact.

### 4.1. Unacked Limit Example

```text
Queue: 50 messages ready
Consumer: manual ack, prefetch = 3

Broker pushes: M1, M2, M3
   ↳ unacked = 3 → pauses pushing more to this consumer
Consumer acks M1
   ↳ unacked = 2 → broker can push M4
Consumer acks M2
   ↳ broker can push M5
```

**Data is not lost** simply because the broker pauses pushing: undelivered messages remain waiting in the queue, while delivered-but-unacked messages remain in the **unacked** state (as tracked by the broker). If the consumer dies, unacked deliveries can be requeued/redelivered according to AMQP mechanisms and queue conditions.

### 4.2. How Much Prefetch Should You Choose?

| Context | Suggested starting point | What to observe |
|---|---|---|
| Heavy tasks, slow DB transactions | Low prefetch, e.g., 1–10 | Unacked count, processing time, throughput |
| Many independent I/O operations | Moderate prefetch with bounded concurrency | Memory, DB pool, network, latency |
| Batch/consumer with true parallel processing | Prefetch sufficient for controlled in-flight work | Backpressure and accurate acks |
| Consumer using `autoAck=true` | Prefetch does not bound unacked via manual-ack mechanism | Risk of overload/losing deliveries after dispatch |

These are only **starting benchmarks**, not mandatory constants. Too low a prefetch can cap throughput; too high a prefetch can leave messages **stuck on one slow consumer**, reducing fairness across workers.

**Note:** `basicQos(0)` typically indicates **unlimited prefetch**. In systems with finite processing capacity, do not use `0` assuming "the broker will pause sending".

### 4.3. Broker Push and Competing Consumers

If three Billing Service instances all call `basic.consume` on the same queue, they are **competing consumers**. The broker distributes deliveries to eligible consumers based on state, prefetch, and load:

```mermaid
flowchart LR
    Q[("Queue billing.jobs")] -->|"push M1/M4..."| C1["Billing 1"]
    Q -->|"push M2/M5..."| C2["Billing 2"]
    Q -->|"push M3/M6..."| C3["Billing 3"]
```

The diagram only illustrates splitting work; **there is no guarantee of an exact even split or that every instance receives every message**. Add instances to the **same queue** to share load. If Billing and Notification **both need a copy of every event**, use **separate queues per consumer group** bound to the same exchange, rather than having two services compete on one queue.

### 4.4. Single Active Consumer Is Another Option

A queue can be declared with the optional argument `x-single-active-consumer=true` (for supported queue types). Only one consumer is **active** to receive deliveries at a time; other consumers can register as standbys for failover according to queue rules.

This is a **queue-side configuration**, not a secret parameter of `basic.consume`, and it does not replace ack/retry. Choose it when the application needs to reduce contention or preserve processing order within a specific design scope, while understanding that redelivery can still occur during active-consumer failover.

## 5. Manual Acknowledgement: Delivery Does Not Mean Business Success

In `basic.consume`, the `autoAck` parameter determines whether the application **manually acknowledges** each delivery.

### 5.1. `autoAck=true`: Broker Considers the Delivery Acknowledged When Sent

```java
channel.basicConsume(
        "lab.consume.invoice-jobs",
        true,   // autoAck: no need to call basicAck
        deliverCallback, cancelCallback);
```

This is simple but **unsuitable for important jobs that need protection when a consumer fails**. Once a message is delivered in no-ack mode, if the JVM crashes before writing to the database, the broker is no longer waiting for `basicAck` to confirm task completion, so you cannot rely on redelivery of that delivery to redo the work.

Do not confuse **AMQP `autoAck=true`** with **Spring AMQP listener container `acknowledge-mode: auto`**. In Spring, `AUTO` mode typically **waits for the listener to succeed before the container sends an ack**; it is not AMQP no-ack.

### 5.2. `autoAck=false`: Acknowledge After Processing

```java
channel.basicConsume(
        "lab.consume.invoice-jobs",
        false, // manual ack
        deliverCallback, cancelCallback);
```

For a delivery:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

// Call only after processing succeeds, data is committed, and
// required steps per the application contract are complete.
channel.basicAck(tag, false);
```

The second parameter `multiple=false` means acknowledging **only the delivery with this tag**. If set to `multiple=true`, the broker acknowledges **all unacked deliveries with a tag less than or equal to the specified tag on that channel**; this is not safe when callbacks process concurrently and work finishes out of order.

**A delivery tag is only valid on the channel that received the message.** Do not receive on channel A and ack with the same tag number on channel B. Acking the wrong tag, double-acking, or acking a tag that is no longer outstanding can cause an AMQP error such as `PRECONDITION_FAILED` and close the channel.

### 5.3. Handling Failures with Reject/Nack

Common operations:

```java
// Success: acknowledge this delivery.
channel.basicAck(tag, false);

// Failure, ask broker to requeue as supported by the queue:
channel.basicNack(tag, false, true);

// Permanent failure: do not requeue.
channel.basicReject(tag, false);

// Do not requeue; operation can apply to multiple deliveries.
channel.basicNack(tag, false, false);
```

| Operation | Meaning | When to use |
|---|---|---|
| `basicAck(tag, false)` | Delivery processed per application policy | Confirmed commit/idempotent completion |
| `basicNack(tag, false, true)` | Ask to put the message back in the queue for redelivery | Transient errors with appropriate backoff/limits |
| `basicReject(tag, false)` | Reject delivery, do not requeue | Invalid schema payload, unsupported format |
| `basicNack(tag, false, false)` | Reject one delivery, do not requeue | Similar to reject for a single message |

**Do not requeue directly without bounds** for invalid JSON or an unknown schema version. `basicNack(..., requeue=true)` can cause the broker to redeliver immediately to the same or another consumer, creating a hot loop.

If the queue has a **dead-letter exchange (DLX)** configured, a message rejected/nacked with `requeue=false` can be dead-lettered per RabbitMQ's mechanism. If **there is no DLX or matching route**, the message may be dropped; calling `basicReject` **does not automatically create a DLQ**.

### 5.4. Why Does "At-Least-Once" Processing Require Idempotency?

Suppose Billing Service writes an invoice to the database, but the connection to RabbitMQ drops before the broker receives `basicAck`. RabbitMQ can return the delivery to the queue and deliver it to another consumer. **The invoice is already recorded**, yet the message can still be processed again.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C as Billing Consumer
    participant DB as Database
    Q-->>C: basic.deliver eventId=evt-101
    C->>DB: INSERT invoice + processed_event
    DB-->>C: Commit succeeded
    C--xQ: basic.ack lost due to connection error
    Note over Q: Message not yet acked
    Q-->>C: Redelivery eventId=evt-101
    C->>DB: Check processed_event
    DB-->>C: Event already processed → do not issue invoice twice
    C->>Q: basic.ack
```

**Correct design:** store the `eventId` marker or reliable business key alongside the business data in the same transaction whenever feasible. Upon redelivery, the consumer checks if it has already been processed, avoids repeating side effects, and then acks. Simply having `basic.consume` registered **does not** provide exactly-once semantics for databases or external systems.

## 6. Complete Example with the RabbitMQ Java Client

The Java 17+ example below uses these dependencies:

- `com.rabbitmq:amqp-client` — RabbitMQ Java Client.
- `com.fasterxml.jackson.core:jackson-databind` — parses JSON into a DTO (matching your Java/Jackson version).

Lab environment:

- RabbitMQ at `localhost:5672`.
- Virtual host `rabbitmq_lab`, user `lab_student` with required permissions on resources named `lab.*`.
- Password stored in environment variable `RABBITMQ_PASSWORD`, not hardcoded.
- Direct exchange `lab.consume.commands`; queue `lab.consume.invoice-jobs`, routing key `invoice.issue`.

For clarity, the publisher and consumer are **two separate Java programs**. You can use a shared helper class to create connections/topology in production, but here both paths are shown explicitly.

### 6.1. Publisher Creates a Job for the Consumer to Receive

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class InvoiceJobPublisher {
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

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.exchangeDeclare(
                    "lab.consume.commands", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.consume.invoice-jobs", true, false, false, null);
            channel.queueBind(
                    "lab.consume.invoice-jobs",
                    "lab.consume.commands", "invoice.issue");

            String event = """
                    {"eventId":"evt-101",
                     "invoiceId":"inv-101",
                     "schemaVersion":1}
                    """;

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-101")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(
                    "lab.consume.commands", "invoice.issue",
                    true, props, event.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish evt-101");
        }
    }
}
```

The publisher declares the exchange, queue, and binding **before sending**. The code enables publisher confirms and `mandatory=true` but **does not register a return callback**; in production systems you must handle returned messages if you need to detect unroutable publishes. A confirmed publish **does not** prove the invoice has been issued.

Run the producer once in the lab after granting permissions and configuring dependencies; the message will sit in the queue if no consumer is listening yet. If you publish multiple times with the same `eventId`, RabbitMQ does not deduplicate them simply because `messageId` is identical.

### 6.2. Consumer Uses `basic.consume`, Callbacks, and Manual Ack

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Delivery;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class InvoiceJobConsumer {
    record InvoiceJob(
            String eventId,
            String invoiceId,
            int schemaVersion
    ) {}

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

        ObjectMapper mapper = new ObjectMapper();
        CountDownLatch finished = new CountDownLatch(1);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            // Queue must exist: can be created beforehand by infra/Publisher.
            // Example uses matching declare to keep the lab self-contained.
            channel.queueDeclare(
                    "lab.consume.invoice-jobs", true, false, false, null);

            // Before consuming: at most 5 unacked messages/consumer.
            channel.basicQos(5);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    if (!"application/json".equals(
                            delivery.getProperties().getContentType())) {
                        throw new IllegalArgumentException(
                                "Unsupported content type");
                    }

                    InvoiceJob job = mapper.readValue(
                            delivery.getBody(), InvoiceJob.class);
                    if (job.schemaVersion() != 1
                            || job.eventId() == null
                            || job.eventId().isBlank()
                            || job.invoiceId() == null
                            || job.invoiceId().isBlank()) {
                        throw new IllegalArgumentException(
                                "Invalid invoice job schema");
                    }

                    // DEMO: in practice, process idempotently and commit DB.
                    System.out.printf(
                            "Received tag=%d redeliver=%s invoice=%s%n",
                            tag, delivery.getEnvelope().isRedeliver(),
                            job.invoiceId());

                    channel.basicAck(tag, false);
                } catch (com.fasterxml.jackson.core.JsonProcessingException
                         | IllegalArgumentException ex) {
                    System.err.println(
                            "Cannot process delivery tag " + tag
                            + ": " + ex.getMessage());
                    // Demo treats callback error as one needing investigation.
                    // Enters DLQ only if the queue has a DLX configured.
                    channel.basicReject(tag, false);
                } finally {
                    finished.countDown();
                }
            };

            CancelCallback onCancel = consumerTag -> {
                System.err.println(
                        "Broker cancelled consumer: " + consumerTag);
                finished.countDown();
            };

            String consumerTag = channel.basicConsume(
                    "lab.consume.invoice-jobs",
                    false, // manual acknowledgement
                    onDelivery, onCancel);
            System.out.println("Subscribed consumerTag=" + consumerTag);

            // For lab only: receive at most one delivery or timeout.
            // In production, keep the consumer running via service lifecycle.
            boolean observed = finished.await(30, TimeUnit.SECONDS);
            System.out.println("Observed delivery/cancel=" + observed);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Reading the consumer step-by-step:**

1. `factory.newConnection()` creates the connection; `conn.createChannel()` creates the AMQP channel.
2. `channel.queueDeclare(...)` ensures the queue exists in the lab. In production, a topology-management component can create queues beforehand and grant read-only access to the consumer.
3. `channel.basicQos(5)` limits the number of unacked messages the consumer can hold, preventing the broker from pushing excessively.
4. `channel.basicConsume(..., false, onDelivery, onCancel)` registers the consumer with **manual ack** and returns `consumerTag`.
5. When RabbitMQ pushes a message, the Java Client invokes `onDelivery`, parses JSON, validates the schema, simulates processing, and calls `basicAck`.
6. When an error occurs, the example uses `basicReject(..., false)` to avoid immediate requeue; a DLX must be configured separately if failed messages must be retained.
7. `CountDownLatch` keeps the demo program's connection/channel open long enough to receive one delivery or reach the illustration timeout. A production worker should not terminate just because of a 30-second timeout.
8. `basicCancel(consumerTag)` cancels the subscription; **it does not delete the queue** or purge any unprocessed messages.

**Two limitations of this example:** this is a single-delivery demo; the callback counts down even on a parse error. The `catch` branch only handles JSON/validation errors; errors in the ACK operation itself or channel errors must be handled separately at the lifecycle layer—**never catch an ACK failure and send a second reject for a delivery that may already have been acked**. In production, you must **distinguish permanent errors** (schema/format) from **transient errors** (database/network) and choose ack/nack/retry/DLQ accordingly.

**Thread-safety limitation:** inside the client's dispatch callback, the example calls ack on the **channel that received the delivery**. If you offload processing to a thread pool and want workers to ack, you must manage **channel access, ack ordering, and delivery lifecycle**. The RabbitMQ Java Client does not recommend arbitrarily sharing a single `Channel` across multiple threads; in particular, `basicAck(tag, true)` from workers completing out of order can double-ack and close the channel. A safe design coordinates acks per channel or uses framework-managed listener containers and concurrency.

### 6.3. Trying a Second Consumer on the Same Queue

Run two instances of `InvoiceJobConsumer` on queue `lab.consume.invoice-jobs`, then publish multiple jobs with different `eventId` values. Observe:

- Each instance gets its own **consumer tag**.
- Messages are delivered by the broker across eligible consumers. There is no guarantee each instance receives exactly half.
- If one instance terminates or loses its connection before acking, an unacked message can be redelivered to another consumer.
- If both services need to **receive every event**, do not have them consume from the same queue; create **a separate queue per consumer group** with appropriate bindings.

### 6.4. Inspecting RabbitMQ in the Lab

If the broker is running in container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count prefetch_count messages_unacknowledged
```

What to look for:

- `consumers` increases when an active `basic.consume` subscription is running.
- `messages_ready` is the count of messages waiting to be delivered; `messages_unacknowledged` reflects delivered-but-unacked messages.
- After the callback acks, unacked drops; if the consumer does not ack or is slow, unacked can rise up to the prefetch limit.
- `list_consumers` shows consumer tags and prefetch/ack details depending on your RabbitMQ version.

Results depend on timing because messages can be pushed and acked very quickly. **Do not conclude a consumer never received messages just because `messages_ready=0`.**

## 7. Spring AMQP: `@RabbitListener` Is Managed Broker Push

Spring AMQP relieves the application from manually managing most `Connection`, `Channel`, subscription, and callback lifecycles. With **`@RabbitListener`**, the listener container creates AMQP 0-9-1 consumers on the queue, receives broker-pushed deliveries, and invokes the application method.

**The underlying model is still broker push.** Spring does not turn the queue into an HTTP polling endpoint; the container maintains `basic.consume` consumers underneath and coordinates threads, consumer count, prefetch, and acks per configuration.

### 7.1. Declaring Queue/Exchange/Binding with Spring

A Spring Boot application includes the `spring-boot-starter-amqp` dependency. Example shared configuration for the lab:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceConsumeTopology {
    @Bean
    Declarables invoiceJobTopology() {
        DirectExchange exchange =
                new DirectExchange("lab.consume.commands", true, false);
        Queue queue =
                QueueBuilder.durable("lab.consume.invoice-jobs").build();
        return new Declarables(
                exchange, queue,
                BindingBuilder.bind(queue).to(exchange)
                        .with("invoice.issue"));
    }
}
```

If you already created the topology with the Java Client, the declarations in Spring must **match** in type, durability, and arguments. When a queue/exchange with the same name already exists with different attributes, the broker can return `PRECONDITION_FAILED` and close the channel. In production systems, designate a single component/infrastructure owner responsible for managing topology and granting appropriate usage permissions to applications.

### 7.2. Listener Processing Events with Spring Auto Acknowledgement

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceJobListener {
    record InvoiceJob(
            String eventId,
            String invoiceId,
            int schemaVersion
    ) {}

    private final ObjectMapper mapper;

    InvoiceJobListener(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.consume.invoice-jobs")
    public void handle(Message message) throws Exception {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException(
                    "Unsupported content type");
        }

        InvoiceJob job =
                mapper.readValue(message.getBody(), InvoiceJob.class);
        if (job.schemaVersion() != 1
                || job.eventId() == null
                || job.eventId().isBlank()
                || job.invoiceId() == null
                || job.invoiceId().isBlank()) {
            throw new IllegalArgumentException("Invalid invoice job");
        }

        // Production: check whether eventId was already processed;
        // execute business logic and commit data before returning.
        System.out.println("Invoice job: " + job.invoiceId());
    }
}
```

When a listener runs under the Spring container's **AUTO acknowledge mode**:

1. RabbitMQ pushes a delivery to the listener container's consumer.
2. Spring invokes `handle`.
3. If the method completes successfully, the container generally **sends an AMQP ack** per the configured policy.
4. If the method throws an exception, the container applies the configured error handler and retry/requeue/reject behavior; it does not blindly treat every exception as processed.

**Spring `AUTO` is not AMQP `autoAck=true`.** By default, Spring uses manual acks underneath to ensure the listener finishes before acknowledging. For critical business workflows, verify the container's actual mode and when transactions commit.

### 7.3. `application.yml`: Connection, Prefetch, and Concurrency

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
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
```

With **SimpleMessageListenerContainer** configured in Spring Boot via these properties, the application can have **2 to 4 consumers** for the listener according to the container's concurrency scaling mechanism. Each consumer receives deliveries from the **same queue** and shares the workload. `prefetch: 10` limits unacked deliveries per the applicable container/broker semantics.

**Watch out for `default-requeue-rejected: false`:** this setting helps prevent infinite immediate requeues for unhandled errors, but if **no DLX/dead-letter queue is designed**, rejected messages can be dropped. Do not copy this configuration to production without adding transient-error classification, bounded retries, and proper dead-lettering.

Depending on the version/framework, a listener may use a **direct container** instead of a simple container; concurrency properties and configuration keys may differ. Always verify the actual container factory/type in use rather than blindly applying one YAML snippet to every listener type.

### 7.4. Manual Ack in Spring When Explicit Control Is Needed

If you want the method itself to decide when to ack, use **MANUAL acknowledgement**:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ManualInvoiceListener {
    static class PermanentPayloadException extends Exception {}
    static class TransientDependencyException extends Exception {}

    @RabbitListener(queues = "lab.consume.invoice-jobs",
                    containerFactory = "manualInvoiceFactory")
    public void handle(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            // Validate, record idempotency, and commit business work.
            processBusiness(message);
            channel.basicAck(tag, false);
        } catch (PermanentPayloadException ex) {
            // Dead-letters only when the queue has an appropriate DLX.
            channel.basicReject(tag, false);
        } catch (TransientDependencyException ex) {
            // Illustration only: production needs delayed/bounded retry.
            channel.basicNack(tag, false, true);
        }
    }

    private void processBusiness(Message message)
            throws PermanentPayloadException,
                   TransientDependencyException {
        // Implement actual business processing.
    }
}
```

This snippet illustrates **a listener signature that also accepts `Channel`**. `PermanentPayloadException` and `TransientDependencyException` are **two application-defined exceptions**, not built-in Spring or Java classes. `manualInvoiceFactory` must also be configured with `AcknowledgeMode.MANUAL`, for example:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ManualListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory manualInvoiceFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

**Note:** this is an **illustrative configuration sample**, not Spring's complete exception/retry system. In MANUAL mode, an error escaping the listener without ack/nack can leave the delivery unacked until the channel closes or an appropriate timeout/shutdown occurs; ensure every delivery-handling branch makes an explicit disposition decision. Never both manually ack inside the listener and let the container also ack the same delivery.

### 7.5. When to Use Spring Instead of the Direct Java Client?

| Need | Java Client with `basic.consume` | Spring AMQP `@RabbitListener` |
|---|---|---|
| Clear visibility into AMQP protocol and channels | Very direct | Container abstracts away details |
| Managing `consumerTag`, callbacks, acks | Application implements manually | Framework manages most of it; MANUAL mode available |
| Tuning concurrency | Manually organize channels/consumers/threads | Built-in container properties/factories |
| Retry/error handlers | Application designs manually | Built-in mechanisms, still must be configured properly |
| Spring Boot/DI/metrics integration | Wire manually | More convenient |
| When to use | Protocol labs, plain Java services, custom tuning | Spring Boot services with multiple listeners/business workflows |

Whichever you choose, **schema validation, idempotency, DB transactions, DLQs, security, and operations** remain application design responsibilities.

## 8. Consumer Lifecycle: Subscription, Cancellation, and Recovery

### 8.1. `basicCancel` Cancels the Subscription, Does Not Delete the Queue

When you want to stop receiving **new deliveries** from a registered consumer:

```java
String consumerTag = channel.basicConsume(
        "lab.consume.invoice-jobs", false,
        deliverCallback, cancelCallback);

// After finishing work or during graceful shutdown:
channel.basicCancel(consumerTag);
```

In AMQP, `basic.cancel` asks the broker to cancel the **consumer subscription**. It **does not delete the queue**, does not automatically ack unprocessed deliveries, and does not guarantee in-flight callbacks/deliveries are already finished at the moment the application initiates cancellation.

**Graceful shutdown** requires:

1. Stop accepting new work by cancelling the consumer or stopping the container.
2. Give in-flight tasks time to complete within the deployment deadline.
3. Ack committed tasks; for incomplete tasks, decide between controlled nack/requeue or letting channel/connection closure trigger broker redelivery.
4. Close channels/connections and release resources in the proper order.

Never "ack everything to clean up" during shutdown if business work has not committed. Terminating the process can allow the broker to redeliver unacked deliveries to another consumer; therefore idempotency remains essential.

### 8.2. A Consumer Can Be Cancelled by the Broker

RabbitMQ can emit a **consumer cancellation notification**, for example when a queue is deleted while a consumer is active (and in other situations depending on queue/server behavior). The Java Client provides `CancelCallback` and related methods so the application knows the subscription is no longer valid.

```java
CancelCallback cancelCallback = tag -> {
    System.err.println("Consumer cancelled by broker: " + tag);
    // Notify supervisor/lifecycle manager: consumer needs attention.
};
```

If a listener stops being invoked, **do not simply assume the queue is empty**. Check consumer count, connections, channel exceptions, authentication/permissions, whether the queue was deleted, and broker logs.

### 8.3. When Connection Drops, How Does Automatic Recovery Help?

The RabbitMQ Java Client supports **automatic connection recovery** and **topology recovery** according to your configuration and version:

```java
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);
```

With appropriate settings, the client can recover connections, channels, and consumer registrations after certain connection failures. However:

- **It does not replay** already-committed application data, nor guarantee unique outcomes for in-flight publishes or deliveries during a failure.
- **It does not turn a failed subscription caused by declaring a nonexistent queue** into a valid topology.
- Not every error (especially protocol errors that close a channel due to invalid operations) is fixed by connection recovery.
- Consumer callbacks must still tolerate **redelivery**, duplicate messages, and channel/consumer lifecycle changes.
- If the application uses a Spring AMQP listener container, let **the container manage recovery**; avoid configuring two overlapping recovery layers without verifying their behavior.

### 8.4. Heartbeat and Detecting Dead Connections

AMQP 0-9-1 connections have heartbeats (when enabled), allowing both sides to detect unresponsive connections, including "half-open" network failures. Heartbeats operate at the **connection** level, not as a separate heartbeat per consumer.

A consumer not processing messages can be caused by:

- An empty queue or incorrect routing/binding.
- A cancelled consumer or closed channel/connection.
- Exhausted prefetch credit due to **unacked** deliveries.
- Application callbacks blocked on database/I/O.
- Broker memory/disk alarms or resource limits.
- An unhealthy network connection.

Therefore, reliable operation requires **combining queue/consumer metrics, heartbeats, logs, channel state, and business outcomes**, rather than relying solely on whether a callback is firing.

## 9. Reliability and Error Classification Under Broker Push

**Broker push does not mean a delivery was processed successfully.** A sound processing pipeline separates these layers:

```mermaid
flowchart TD
    A["Broker pushes delivery to consumer"] --> B["Validate contentType / schema / eventId"]
    B -->|Permanent error| C["Reject without requeue<br/>DLQ if configured"]
    B -->|Valid| D["Check idempotency"]
    D -->|Already processed| E["Ack safely"]
    D -->|Not yet processed| F["Execute business logic + commit"]
    F -->|Success| E
    F -->|Transient error| G["Bounded retry / backoff"]
    G -->|Retries exhausted| H["Error branch / DLQ"]
```

### 9.1. Distinguishing Permanent Errors from Transient Errors

| Situation | Error category | Suggested handling |
|---|---|---|
| Malformed JSON syntax | Incompatible/permanent format error | Reject/investigate; do not requeue immediately forever |
| `schemaVersion=99` while consumer only knows V1 | Unsupported contract | DLQ or parking queue; upgrade consumer or migrate data |
| Missing `invoiceId` | Business validation | Reject or follow clear data-remediation policy |
| Database temporarily disconnected | Transient | Bounded retry with backoff |
| Invoice API timed out; unclear if data was written | Indeterminate business outcome | Idempotency by business key; safe retry |
| Consumer died after DB commit but before ack | Redelivery possible | Deduplicate by `eventId`, ack if already processed |
| Consumer cancelled because queue was deleted | Lifecycle/topology | Restore topology/permissions cleanly, alert; do not just retry JSON |
| `unknown delivery tag` error | Incorrect channel/ack usage | Fix tag/channel logic; do not retry infinitely |

RabbitMQ provides several error-handling mechanisms such as **dead-letter exchanges (DLX)** and delivery limits on quorum queues, but these are configured independently of `basic.consume`. A push subscription itself **does not create a DLQ, classify exceptions automatically, or guarantee exactly-once**.

### 9.2. A DLQ Must Be Designed Ahead of Time

Suppose queue `lab.consume.invoice-jobs` has a policy or optional argument pointing to dead-letter exchange `lab.consume.dlx`, which is bound to `lab.consume.invoice-dlq`. When the consumer rejects with `requeue=false`, the broker can route the message to the DLQ via dead-lettering.

If no DLX/target queue exists, rejected messages can be dropped. For important invoice data, before using `basicReject(tag, false)`, verify **DLX configuration, permissions, bindings, and behavior when the DLX has no route**. You can consider **at-least-once quorum DLX** under appropriate version/configuration conditions when higher dead-letter reliability is required, while checking its specific requirements and resource impact.

### 9.3. Do Not Mix Retry Semantics with Consumer Push

Consumer push delivers messages when the broker can dispatch them; **retry** answers "what to do after a failure". An immediate `basicNack(tag, false, true)` loop can send the exact same message back repeatedly, burning CPU, flooding logs, and blocking valid work.

To implement retry with backoff:

1. Identify **recoverable** errors and a maximum attempt limit.
2. Use a delay/retry queue, TTL/DLX, or scheduler according to your architecture—do not assume `requeue=true` waits automatically.
3. Keep the event ID stable; if publishing a new retry message, establish conventions for `retryCount`, tracing, and publish confirms.
4. When attempts are exhausted, move the message to an investigation branch instead of looping forever.

**Be careful when republishing from inside a consumer:** if the application publishes a new retry message and then acks the old one, handle uncertain republish outcomes with confirms/idempotency. If you ack the old message before the new retry message is confirmed by the broker, you risk losing the job.

## 10. Operating Push Consumers Under Load and Security Controls

### 10.1. Metrics to Monitor

| Metric / Signal | Interpretation hint | Action when abnormal |
|---|---|---|
| `messages_ready` rising | Queued messages exceed receive/ack capacity | Check consumer count, prefetch, concurrency |
| `messages_unacknowledged` high | Consumers received messages but have not acked | Check slow DB/I/O, deadlocks, consumer timeout |
| Sudden drop in consumer count | Consumer lost subscription/connection | Check cancellations, channel errors, network, deploys |
| Low ack rate with high delivery rate | Many messages in processing or stuck | Check callbacks, DB pool, and prefetch |
| Rising redelivery rate | Disconnections or error/nack handling | Investigate root errors, retry loops, idempotency |
| DLQ growing | Many messages failing per policy | Categorize schema issues, transient failures, topology |
| Connection/channel churn | Connections closing/reopening repeatedly | Check heartbeats, network, permissions, protocol errors |
| Memory/disk alarms | Broker low on resources | Capacity planning, backpressure, deliberate queue limits |

**Note:** `messages_ready=0` does not prove a queue never received messages; consumers may have received and acked them very fast. Conversely, high `messages_unacknowledged` does not necessarily mean data loss: messages may simply be in flight, though you should monitor unacked age.

### 10.2. Capacity Limits That Must Be Coordinated

A consumer can be constrained simultaneously by:

- **Prefetch** — unacked deliveries the broker may send to the consumer.
- **Concurrency** — number of consumers/channels or actual worker threads in the application.
- **Database connection pool** — concurrent transactions allowed.
- **External service rate limits** — such as an invoicing or email API.
- **Application CPU/RAM** — JSON parsing, decompression, and business logic time.
- **Broker resource limits** — memory/disk alarms, queue depth, durability/quorum replication.

For example, if a service has 4 consumers, each with prefetch 20, the application can hold **more in-flight deliveries** than the DB workers can actually process. Do not raise prefetch to 1,000 when you only have two DB connections and expect throughput to scale linearly.

**Approach:** start with moderate prefetch and concurrency, measure ack rate, latency, and backlog, then tune. Broker push only works well when **consumers actually process and acknowledge** deliveries at a matching pace.

### 10.3. Queue/Consumer Naming and Permissions

Dedicate queues to consumer groups, for example:

```text
exchange : lab.consume.commands
routing  : invoice.issue
queue    : lab.consume.invoice-jobs
consumer : billing-worker-01 (consumerTag for observability)
```

Restrict permissions following least privilege:

- Publishers need **write** permission on allowed exchanges, plus topology-configuration permission only if the application is genuinely responsible for creating resources.
- Consumers need **read** permission on their queues; they do not need broad permission to delete arbitrary exchanges or queues.
- A topology-management account can be granted **configure** on the designed resources.
- Use **virtual hosts** to isolate resource namespaces and permissions; never store secrets in Git.
- Over untrusted networks, use TLS and per-service credential management.

In RabbitMQ, permissions are checked per **vhost**, resource name, and operation. If a consumer fails with `ACCESS_REFUSED` on `basic.consume`, verify read permission on the exact queue; do not grant `.*` across the entire broker just to silence a lab error.

### 10.4. Connections, Channels, and Callback Threads

When implementing with the Java Client:

1. Reuse connections sensibly; avoid creating **a new connection per message**.
2. Manage channels per thread/lifecycle; do not recklessly share a single channel across multiple threads publishing and acking.
3. Do not let consumer callbacks block indefinitely on tasks without timeouts; when offloading work, design ack and channel access safely.
4. Configure heartbeats and recovery sensibly; log consumer cancellations, channel shutdowns, and connection shutdowns.
5. When scaling, prefer **multiple consumers on the same queue for the same task group**; use separate queues when each group must receive its own copy of events.

**Consumer push does not automatically guarantee business processing order when using multiple consumers, large prefetch, or retries/redelivery.** If ordering is critical, design key-based partitioning, a single active consumer, or application-level serialization/sequencing; do not rely solely on a queue being "FIFO".

## 11. Common Pitfalls When Using `basic.consume`

| Symptom | Possible cause | Check / Resolution |
|---|---|---|
| `basic.consume` fails with `404 NOT_FOUND` | Queue not created in the connected vhost | Check `queueDeclare`/topology and exact vhost |
| `ACCESS_REFUSED` on subscribe | User lacks `read` permission on queue | Check permission regex, user, and vhost |
| Consumer subscribes successfully but receives nothing | Empty queue, wrong routing, or another consumer took messages | Check exchange/binding, queue depth, and consumer count |
| Queue `ready` is high but callback does not run | Consumer cancelled, connection lost, or credit exhausted | Check logs, channel/connection state, unacked/prefetch |
| Unacked grows and never drops | Callback stuck or missing ack | Check DB commit timing and every ack/nack branch |
| Message loops infinitely | Permanent error being requeued immediately | Classify errors, use bounded retry/DLQ |
| Messages "lost" after consumer crash | Using AMQP `autoAck=true` before completion | Use manual ack appropriately |
| Channel closes with `unknown delivery tag` | Ack on wrong channel, wrong tag, double-ack, or wrong `multiple` | Ack exact tag on receiving channel; avoid double-ack |
| Only one instance receives most messages | Unbalanced prefetch/concurrency or other workers slow | Tune prefetch, measure throughput and fairness |
| One event creates two invoices | Message redelivery or publisher retry | Idempotency by event ID/business key |
| Consumer cancelled when queue deleted | Topology changed | Restore queue/binding carefully and re-subscribe |
| Spring listener throws error and queue stalls | Error handler/requeue loop or permanently invalid data | Configure retry/backoff/DLQ and monitor error counts |

### 11.1. Troubleshoot Layer by Layer Instead of Guessing

When "the publisher says it sent the message, but the consumer doesn't see it":

1. **Publisher:** were publisher confirms enabled? Any `basic.return`/unroutable events?
2. **Topology:** do exchange/queue/binding/routing key match? Right vhost?
3. **Queue:** are there `ready`/`unacked` messages? Did TTL/overflow/DLX move messages out?
4. **Subscription:** was `basic.consume-ok` received? Does the consumer tag still exist?
5. **Flow control:** is prefetch full due to unacked deliveries?
6. **Application:** is the callback executing? Can JSON/schema be parsed? Is DB/API slow or failing?
7. **Acknowledgement:** are ack/nack sent on the right channel and delivery tag?

An error in **exchange/binding** cannot be fixed by adding more consumers; a **missing ack** cannot be fixed by republishing repeatedly.

## 12. Hands-On Self-Check Exercises

### Exercise 1 — Observe Broker Push

Start `InvoiceJobConsumer` first while the queue is empty. Then run `InvoiceJobPublisher` to send one job.

**Expected result:** the consumer subscribes first, then its callback is invoked when the broker receives a message. No `basicGet` polling loop is needed.

### Exercise 2 — Observe Ready/Unacked

In a dedicated lab consumer, add a simulated delay before `basicAck`, set `basicQos(2)`, and publish several messages.

**Observation:** the broker only pushes up to the prefetch limit of unacked messages to this consumer; the rest remain ready. Once acked, the broker can push more. Do not run this on a production queue or intentionally build an unbounded backlog.

### Exercise 3 — Two Consumers on the Same Queue

Run two instances of the Billing consumer on `lab.consume.invoice-jobs` and publish 10 distinct event IDs.

**Question:** does each instance receive all 10 events?

**Answer:** No. Instances in the same group compete for deliveries; the total jobs are distributed based on consumer availability and broker conditions. For two independent business groups to each receive every event, give each group its own queue.

### Exercise 4 — Schema Error and Reject

Publish a non-JSON body with `contentType=application/json`. The consumer tries to parse it and must not requeue infinitely.

**Expected result:** the error is classified as invalid, logged safely/counted in metrics; if a DLX is configured, the message is dead-lettered accordingly. If no DLX exists, understand that `basicReject(tag, false)` can drop the message.

### Exercise 5 — Disconnection After Commit

Simulate Billing writing `eventId=evt-101` to the database and losing its connection before sending the ack. When the message is redelivered, run the `processed_events` check before issuing the invoice.

**Expected result:** no duplicate invoice is created, and the delivery is safely acked after confirming business state.

### Exercise 6 — Compare Spring AUTO vs. AMQP `autoAck`

In a Spring listener, set `acknowledge-mode: auto` and intentionally throw an exception while processing a test message. Compare with a Java Client consumer using `autoAck=true`.

**Result to explain:** Spring AUTO applies ack/nack policy after the listener call returns; AMQP `autoAck=true` does not wait for the business callback to return. Whether the message is requeued/sent to DLQ in Spring depends on container configuration, retries, and policies.

## 13. Quick Review Questions

**Q1.** When a queue is empty, does `basic.consume` automatically terminate the subscription?

**A:** No. The consumer remains subscribed; the broker can send new deliveries when messages arrive and the consumer has capacity.

**Q2.** What is the main difference between `basic.consume` and `basic.get`?

**A:** `basic.consume` creates a long-lived subscription for broker push; `basic.get` is a one-time request to fetch a message, requiring the application to poll to receive continuously.

**Q3.** Are `consumerTag` and `deliveryTag` the same value?

**A:** No. The consumer tag identifies the subscription; the delivery tag identifies a delivery on a channel for ack/nack/reject.

**Q4.** Does `basicQos(5)` mean the broker can only send 5 messages during the consumer's entire lifetime?

**A:** No. It limits the number of **concurrently unacked** deliveries per prefetch semantics; once acked, the broker can send more.

**Q5.** If using AMQP `autoAck=true` and the process crashes before writing to the DB, does the broker automatically know the DB write failed?

**A:** No. Therefore, do not use no-ack for business tasks that require failure protection.

**Q6.** If one consumer acks a message and another callback needs that same message, can they share that single queue?

**A:** A shared queue does not provide separate copies for every group. If two services must receive the same event, each consumer group needs its own queue/binding.

**Q7.** Why is `basicNack(tag, false, true)` not a suitable retry solution for every error?

**A:** It can requeue immediately and create a hot loop on permanent errors. You need error classification, backoff, bounded retries, and a DLQ.

**Q8.** Is Spring AMQP `acknowledge-mode: auto` the same as AMQP `autoAck=true`?

**A:** No. Spring AUTO typically acknowledges the delivery after the listener succeeds, rather than immediately when the broker dispatches it.

**Q9.** Does `basicCancel(consumerTag)` delete the queue?

**A:** No. It cancels the consumer subscription; the queue continues to exist according to its attributes and resource lifecycle.

**Q10.** Why does receiving `redeliver=false` not guarantee that an event ID has never been processed?

**A:** A publisher can publish duplicates of the same event ID as new messages. You need business-level idempotency rather than inferring uniqueness from the `redeliver` flag.

## 14. References

To cross-check version-dependent details:

- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer registrations, tags, acknowledgements, prefetch, and cancellation.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, delivery tags, publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): how RabbitMQ applies prefetch per consumer.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, callbacks, concurrency, and recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering and DLX configuration.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, acknowledgement modes, concurrency, and error handling.

## 15. Summary

**`basic.consume` is the API for registering a long-lived consumer**, not a call that fetches one message and finishes. Under AMQP 0-9-1, RabbitMQ **proactively pushes `basic.deliver`** to registered consumers when the queue has messages, the consumer has credit, and the connection/channel is active. The application receives deliveries via callbacks, decodes `byte[]`, executes business logic, and sends acknowledgements according to policy.

To use broker push reliably, you must coordinate **manual ack, prefetch, concurrency, consumer lifecycle, idempotency, error classification, retry/dead-lettering, and queue monitoring**. The Java Client lets you work directly with `basic.consume` and channels; Spring AMQP provides `@RabbitListener`/listener containers that manage many details but **do not replace your responsibility** for schema validation, data commits, deduplication, security, and operating the RabbitMQ cluster.
