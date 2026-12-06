# The `redelivered` Flag and Why It Is Not Enough to Detect All Duplicates

## 1. Real-World Problem: The Same Order Is Processed Twice

Suppose Order Service emits an `OrderPaid` event to RabbitMQ so Billing Service updates an invoice. Billing receives a delivery with `redelivered=false`, processes it successfully, and ACKs. Yet afterward, **another** delivery also carrying `redelivered=false` arrives with the exact same `eventId` and invoice details.

If code is written based on the following assumption, the system can record the charge twice:

~~~java
if (!delivery.getEnvelope().isRedeliver()) {
    chargeOrApplyBusinessEffect();
}
~~~

The flaw is that **`redelivered` describes a broker message's redelivery history, not the uniqueness of a business event**. The publisher might send the same logical event twice due to a lost publisher confirm, a re-running outbox job, or an application-level retry. Two independent publications can both arrive at a consumer for the first time with `redelivered=false`.

Conversely, when the broker redelivers a message with `redelivered=true`, that **does not prove the previous consumer actually executed the business logic**: the earlier delivery may have dropped in transit over the network or crashed before the handler ever saw it.

This lesson belongs to the **Consumer Acknowledgements** chapter in the RabbitMQ module covering exchanges, queues, bindings/routing, and sending/receiving messages via Java Client or Spring AMQP. It connects directly with publisher confirms, consumer ACK/NACK, retries, dead-lettering, quorum queues, load limits, security, and operations.

After this lesson, you will be able to:

1. Distinguish **broker message redelivery** from **duplication of the same logical business event**.
2. Accurately understand what `redelivered=true/false` tells you and what it does not tell you.
3. Explain how `basicAck`, `basicNack(requeue=true)`, channel/connection loss, and consumer crashes produce redeliveries.
4. Identify duplicates that the `redelivered` flag **does not catch**, even when it is `false`.
5. Read the flag in RabbitMQ Java Client and Spring AMQP, distinguishing it from `deliveryTag`, `messageId`, `correlationId`, and `x-death`.
6. Design an **idempotent** consumer using unique constraints/transactional inbox to handle both publisher retries and consumer redeliveries safely.
7. Set up tests, metrics, and runbooks for systems using classic/quorum queues, retries, and DLQs.

> **Key Message:** You can use `redelivered` to **observe and optimize** processing, yet **never use it as a unique key or a decision to skip business logic**.

## 2. Two Types of "Duplicates" Often Conflated

When saying "duplicate message," ask **at which layer**.

| Phenomenon | Unit of repetition | Example | Does `redelivered` reflect it reliably? |
| --- | --- | --- | --- |
| **Broker redelivery** | One message already in a queue redelivered after requeue | Consumer A unacked, connection drops; broker delivers to B | Redelivery normally has `true` |
| **Logical duplicate** | Two publications/deliveries representing the **same business event or operation** | Producer sends `evt-42` twice after publisher confirm timeout | **No**; both first deliveries can be `false` |
| **Intentional fanout** | One event routed to multiple independent queues | Both Billing and Audit receive `OrderPaid` | Each queue has its own first delivery, usually `false`; not inherently a bug |
| **Retry/republish** | Creating a new publication from an old message | Worker moves a message from a retry store back to an exchange | Can be `false` at the new queue |
| **Business replay/backfill** | Replaying historical data with the same business ID | Reconciliation replays last week's event | Can be `false` even though processed earlier |

In RabbitMQ, an exchange routing **one publish** to two queues does not mean the broker created two redeliveries. Two subscribers have independent jobs and **both must process** according to their own responsibilities. Only when the same business operation executes more times than intended is it a dangerous duplicate.

### 2.1. Diagram of the Two Paths Creating Repeats

~~~mermaid
flowchart TB
    E["Logical event<br/>eventId=evt-42"] --> PUB["Publisher"]
    PUB -->|"basic.publish #1"| Q["Queue billing.events"]
    PUB -->|"re-publish same eventId"| Q
    Q -->|"broker delivery #1<br/>redelivered=false"| CA["Consumer A"]
    CA -->|"ACK or done processing"| DB["Business DB"]
    Q -->|"delivery of publication #2<br/>redelivered=false"| CB["Consumer B"]
    CB -->|"Must check eventId before side effect"| DB
    CA -.->|"If unacked and requeued"| R["Broker redelivery<br/>redelivered=true"]
    R -.-> CB
~~~

The diagram combines both branches for comparison: **publisher republishing** creates a brand-new message, whereas **broker redelivery** resends a message awaiting ACK. The two branches have different causes and metadata.

## 3. What Is `redelivered` Actually?

In AMQP 0-9-1, the `redelivered` flag (called `redeliver` in some APIs) is **delivery metadata** set by the broker in `basic.deliver`. It is **not** an application header sent by the publisher, nor is it `BasicProperties.messageId`.

RabbitMQ documentation distinguishes:

- `redelivered=true`: the broker indicates the message was previously **delivered** and **returned to the queue**, then delivered again. This is a **hint that it is likely** some consumer saw the message before; **it does not guarantee** the handler ever ran.
- `redelivered=false`: for **this specific message currently delivered within broker scope**, this is the **first delivery**, not previously delivered by the broker. Yet this **does not guarantee the business event only exists as one publication**.

The RabbitMQ Reliability Guide notes that `true` is a *hint* because the earlier delivery might never have reached the application, and `false` states **that message** was never delivered before. Conclusions stop at *message/delivery*, never extending to independent publications sharing the same `eventId` or body.

### 3.1. Four Statements to Remember

| Statement | True? | Reason |
| --- | :---: | --- |
| "`redelivered=true` means the broker is redelivering a message." | ✅ | Reflects the requeue/redelivery path |
| "`redelivered=true` means business logic succeeded last time." | ❌ | Last time may have only crossed the wire or crashed before handler |
| "`redelivered=false` means this broker message had no prior delivery." | ✅ | Per RabbitMQ semantics for that delivery |
| "`redelivered=false` means the logical event was never processed." | ❌ | Publisher may publish multiple messages for the same business event |

AMQP docs describe `redelivered` as supporting metadata, **never to be used as the sole basis** for deciding whether a business event was already processed.

### 3.2. Where Is the Flag Found?

In the Java Client:

~~~java
boolean redelivered =
    delivery.getEnvelope().isRedeliver();

long deliveryTag =
    delivery.getEnvelope().getDeliveryTag();

String messageId =
    delivery.getProperties().getMessageId();
~~~

In Spring AMQP:

~~~java
Boolean redelivered =
    message.getMessageProperties().isRedelivered();

String messageId =
    message.getMessageProperties().getMessageId();
~~~

`redelivered` is **receive-side** metadata, while `messageId` is a property **set by the publisher** if the publisher chooses to provide it. `messageId` does not guarantee uniqueness on its own.

## 4. What Causes the Broker to Redeliver the Same Message?

For consumers using **manual acknowledgement**, common causes include:

1. Consumer receives delivery and calls `basicNack(deliveryTag, false, true)`.
2. Consumer calls `basicReject(deliveryTag, true)`.
3. Channel/connection holding unacked deliveries closes or drops.
4. Process crashes/SIGKILL before ACK is processed by the broker.
5. Consumer stops while unacked deliveries remain unacked before the channel closes.
6. A broker/queue mechanism returns unacknowledged deliveries to the queue under corresponding conditions.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant B as Consumer B
    P->>Q: publish(eventId=evt-42)
    Q-->>A: basic.deliver(redelivered=false, tag=11)
    A->>A: May or may not have run handler
    Note over A,Q: Connection A drops before ACK
    Q-->>B: basic.deliver(redelivered=true, tag=3)
    B->>B: Check idempotency + process
    B->>Q: basic.ack(tag=3)
~~~

**Note:** Delivery tags `11` and `3` in the diagram belong to **different channels**. Delivery tags are freshly assigned, not business event IDs.

### 4.1. Does `basicCancel` Automatically Requeue Messages?

No. `basic.cancel(consumerTag)` stops the subscription from receiving new deliveries, **without automatically ACKing/NACKing already-received deliveries**. If the handler finishes processing and ACKs on the still-open channel, it completes normally. If the channel closes while unacked items remain, the broker can requeue them and trigger redelivery.

### 4.2. Successful ACK vs Lost ACK

If the database committed yet the ACK was lost over the network, the broker can redeliver the same message. The new consumer must check **whether the business transaction already happened**, rather than inferring solely from `redelivered`.

For a broker-requeued message, the subsequent delivery normally has `redelivered=true`. Even so, this still does not determine the **commit status** of any transaction outside RabbitMQ.

## 5. `redelivered=true` Does Not Prove Business Logic Previously Ran

Two opposite situations can produce **the exact same `true` flag**.

### Case A: Never Processed Previously

~~~text
T0 Broker writes delivery to Consumer A's socket.
T1 Network drops before A's callback receives/decodes message.
T2 Broker detects lost connection, requeues unacked.
T3 Consumer B receives redelivered=true.
T4 B is the very first consumer actually running business logic.
~~~

If B skips the message just because `redelivered=true`, the event may **never be processed**.

### Case B: Already Processed Previously

~~~text
T0 Consumer A receives message.
T1 A writes DB and COMMIT succeeds.
T2 A calls ACK, yet connection dies before broker receives it.
T3 Broker requeues unacked delivery.
T4 Consumer B receives redelivered=true.
T5 Without idempotency, B may write DB/call API a second time.
~~~

In both cases, the flag is identical. Only **durably persisted business state** or an idempotent API can tell missing execution apart from completed execution.

### 5.1. Why Must You Never Write "If True, ACK Immediately"?

Code like this is very dangerous:

~~~java
if (delivery.getEnvelope().isRedeliver()) {
    channel.basicAck(
        delivery.getEnvelope().getDeliveryTag(), false);
    return;
}
processBusinessEvent();
~~~

In Case A, the consumer will **ACK away** work that was never processed. The right approach is **checking the business key/event ID** in durable storage before deciding whether to skip side effects or execute.

## 6. `redelivered=false` Can Still Be a Business Duplicate

This is the easiest point to miss when building asynchronous messaging systems.

### 6.1. Publisher Retries After Losing Confirm

~~~mermaid
sequenceDiagram
    participant P as Order publisher
    participant B as RabbitMQ
    participant C as Billing consumer
    P->>B: publish(eventId=evt-42) attempt 1
    B-->>P: publisher confirm ACK lost on network
    B->>C: deliver publication #1, redelivered=false
    C->>C: Record evt-42 and commit
    C->>B: consumer ACK
    Note over P: Unsure if broker received publish
    P->>B: retry publish(eventId=evt-42) attempt 2
    B->>C: deliver publication #2, redelivered=false
    Note over C: Same logical event; new broker message
    C->>C: Dedupe evt-42, skip second side effect
    C->>B: consumer ACK
~~~

Both publication #1 and #2 can have initial deliveries with `redelivered=false`, because the publisher actually sent **two messages**. Hence `redelivered=false` is not a "unique event certificate."

Publisher confirms verify the broker accepted a publish, **not** that a consumer processed it. When a confirm is lost, the publisher may **not know** whether the broker received it, so safe retries require consumer-side deduplication.

### 6.2. Outbox Dispatcher Re-Running

A transactional outbox can store event `evt-42`, a worker publishes it and crashes before marking the outbox row `SENT`. After restart, the dispatcher publishes the same row again. Two independent publications can both carry `eventId=evt-42` and each first delivery carries `false`.

Transactional outbox prevents **losing events between DB commit and publish**, yet outbox alone **does not guarantee publishing only once** in all cases. Consumers still need idempotency.

### 6.3. Backfilled or Replayed Data

A reconciliation tool may resend old events to recover a service. The new publication typically has `redelivered=false` on its first delivery, even though the subscriber updated business state from that event days ago.

### 6.4. A Handler Manually Republishing a Failed Copy

If an application creates a fresh publication to a retry exchange/queue, that is a **new publish**, not the same broker delivery requeued via `basicNack(..., true)`. The `redelivered` flag on that new delivery **is not a counter of all business attempts**.

## 7. Scenario Table: Predicting the Flag and Choosing the Right Action

| Scenario | `redelivered` on current delivery | Possible business duplicate? | Correct decision |
| --- | --- | --- | --- |
| First delivery of a new publication | `false` | Possibly | Check event/business ID if side effect must run once |
| `basicNack(requeue=true)` then received again | Usually `true` | Possibly | Check state then process/ACK |
| Channel closed while unacked | Redelivery usually `true` | Possibly | Idempotency, ACK on new channel |
| Publisher retry creates a second publication | First delivery of pub #2 can be `false` | **Yes** | Deduplicate by logical event |
| Outbox row republished | First delivery of new pub can be `false` | **Yes** | Inbox unique constraint |
| Historical data replay | Usually `false` | **Yes** | Event/version-aware dedupe |
| Message dead-lettered and routed to another queue | Do not rely on flag to infer total attempts across path | Possibly | Inspect `x-death` and event ID |
| One event enters separate Audit and Billing queues | Each queue has its own first delivery, usually `false` | Not necessarily a bug | Deduplicate **per business consumer** |
| Flag true because prior delivery failed before callback | `true` | **Not necessarily** processed | Never skip based solely on flag |
| Poison message repeatedly requeued | Usually `true` on later attempts | Possibly | Bounded retry, DLQ, root-cause investigation |

**Do not turn "usually" into a hard guarantee for every plugin, protocol, or version**. The table focuses on AMQP 0-9-1 and RabbitMQ behavior; application data, DLX, and durability carry their own semantics.

## 8. Separating Four Easily Confused Identifiers

| Field | Source | Scope | Suitable as dedupe key? |
| --- | --- | --- | --- |
| `deliveryTag` | Broker, per consumer channel | One channel, changes across deliveries | **No** |
| `redelivered` | Broker delivery metadata | Broker message redelivery history | **No** |
| `messageId` | Publisher-set in AMQP BasicProperties | One publication or producer contract | **Conditionally** — only if publisher keeps it stable and unique per logical event |
| `eventId` / business operation ID | Business contract | Logical event or operation | **Recommended**, if standardized/stably unique |
| `correlationId` | Publisher/application | Request/trace group | Usually **no** — multiple messages can share correlation |
| `consumerTag` | Broker/client on consumer registration | Runtime subscription | **No** |

Illustrative log example:

~~~text
queue=billing.events
consumerTag=amq.ctag-D
deliveryTag=84
redelivered=true
messageId=pub-001
eventId=evt-42
correlationId=checkout-17
~~~

**Caution:** If a publisher generates a **fresh `messageId` on every retry**, then using `messageId` for deduplication is insufficient. The contract must specify when `eventId` is created, who owns it, whether it stays constant across retries/republishes, and its uniqueness scope.

### 8.1. Do Not Deduplicate Mechanically by Payload Hash

Two valid payment attempts can share the exact same amount, invoice, and body yet be two separate operations. Conversely, the same event can serialize to JSON with different field order or an added header/schema version.

Deduplication must rely on **logical operation identity**, not "identical body bytes" or a single delivery flag.

## 9. How Do ACK/NACK Mechanisms Affect the Flag?

### 9.1. Manual ACK

~~~java
channel.basicConsume(
    "billing.events",
    false,                 // manual ACK
    deliverCallback,
    cancelCallback
);
~~~

With `autoAck=false`, the broker waits for the consumer to call one of the appropriate operations:

- `basicAck(deliveryTag, false)`: finishes delivery.
- `basicNack(deliveryTag, false, true)`: rejects and requests **requeue**.
- `basicNack(deliveryTag, false, false)`: rejects **without requeue**; may dead-letter if DLX is configured.
- `basicReject(deliveryTag, true/false)`: rejects one delivery with requeue choice.

If ACK is processed by the broker, that delivery does not need to be redelivered. If ACK does not reach the broker due to disconnect, the broker can requeue and send a new delivery with `redelivered=true`.

### 9.2. AMQP autoAck vs Spring AUTO

| Mode | Behavior |
| --- | --- |
| Java Client `basicConsume(queue, true, ...)` | **AMQP autoAck**: broker considers delivery settled upon send, does not wait for handler ACK |
| Java Client `basicConsume(queue, false, ...)` | Application explicitly ACKs/NACKs |
| Spring listener `AcknowledgeMode.AUTO` | Framework ACKs after listener succeeds, depending on container/policy |
| Spring `AcknowledgeMode.MANUAL` | Application ACKs/NACKs on channel |
| Spring `AcknowledgeMode.NONE` | No manual ACK; close to AMQP autoAck |

`redelivered=false` cannot fix a broken ACK configuration. If using AMQP autoAck before DB commit, messages can be **lost** on process crash with zero chance of redelivery.

### 9.3. Hot Requeue Can Cause Loops

A handler repeatedly calling `basicNack(..., true)` and immediately re-receiving the same message can loop rapidly, spiking CPU/network without resolving data errors. Classify transient/permanent errors, apply backoff retries, attempt caps, and DLQs. In RabbitMQ quorum queues, delivery limits and counters provide additional dedicated mechanics.

## 10. Java Client Demo: Observing `false → true → false` for the Same Event

This example deliberately creates **three deliveries**:

1. First publication of event `evt-42`: broker delivers first time, `redelivered=false`. Consumer simulates a failure **before creating side effects**, NACKs with `requeue=true`.
2. Broker redelivers the **same message**, `redelivered=true`. Consumer processes once and ACKs.
3. Publisher sends a **second publication with the same `eventId`**. Broker delivers the new publication for the first time, `redelivered=false`. Consumer relies on `eventId` to skip the duplicate side effect and ACKs.

This is a **lab**, not a formal guarantee of callback ordering across every deployment. Under test conditions with one queue, one consumer, prefetch 1, and sequential latch-gated publishes, the output is designed to reproduce cleanly.

### 10.1. Running on RabbitMQ Java Client

Requirements:

- Java 11+ and a compatible `com.rabbitmq:amqp-client` Maven dependency.
- Lab broker at `localhost:5672`, user/password via `RABBITMQ_USER` and `RABBITMQ_PASSWORD`.
- Connection has permission to configure queues and publish to the default exchange in the lab vhost.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class RedeliveredIsNotDedupLab {
    private static final String EVENT_ID = "evt-42";

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        try (Connection connection =
                 factory.newConnection("redelivered-lab");
             Channel consumer = connection.createChannel();
             Channel publisher = connection.createChannel()) {

            // Broker-generated exclusive lab queue; cleaned up when
            // declaring connection closes.
            AMQP.Queue.DeclareOk declared =
                consumer.queueDeclare("", false, true, false, null);
            String queue = declared.getQueue();

            consumer.basicQos(1);

            AtomicInteger deliveries = new AtomicInteger();
            AtomicInteger businessExecutions = new AtomicInteger();
            Set<String> handled = ConcurrentHashMap.newKeySet();

            CountDownLatch firstFinished = new CountDownLatch(1);
            CountDownLatch duplicateFinished = new CountDownLatch(1);

            String consumerTag = consumer.basicConsume(
                queue, false,
                (tag, delivery) -> {
                    int n = deliveries.incrementAndGet();
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                    boolean redelivered =
                        delivery.getEnvelope().isRedeliver();
                    String messageId =
                        delivery.getProperties().getMessageId();

                    System.out.printf(
                        "delivery=%d id=%s redelivered=%s%n",
                        n, messageId, redelivered);

                    if (n == 1) {
                        // Simulate transient failure before business logic:
                        // broker will redeliver the SAME message.
                        consumer.basicNack(
                            deliveryTag, false, true);
                        return;
                    }

                    // DEMO ONLY: In-memory Set is NOT safe across
                    // restarts or multiple application instances.
                    if (handled.add(messageId)) {
                        businessExecutions.incrementAndGet();
                        System.out.println("BUSINESS APPLIED: " + messageId);
                    } else {
                        System.out.println("DUPLICATE SKIPPED: " + messageId);
                    }

                    consumer.basicAck(deliveryTag, false);

                    if (n == 2) {
                        firstFinished.countDown();
                    } else if (n == 3) {
                        duplicateFinished.countDown();
                    }
                },
                tag -> System.err.println("Cancelled: " + tag)
            );

            publisher.confirmSelect();

            publish(publisher, queue);
            if (!firstFinished.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "First message was not completed");
            }

            // NEW publication, same logical event ID:
            publish(publisher, queue);

            if (!duplicateFinished.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Duplicate message was not completed");
            }

            consumer.basicCancel(consumerTag);
            System.out.println(
                "deliveries=" + deliveries.get()
                + " businessExecutions=" + businessExecutions.get());
        }
    }

    private static void publish(Channel publisher, String queue)
            throws Exception {
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(EVENT_ID)
                .contentType("text/plain")
                .build();

        publisher.basicPublish(
            "",                   // Default exchange
            queue,                // Routing key = queue name
            true,                 // mandatory
            props,
            "one-logical-operation".getBytes(StandardCharsets.UTF_8)
        );
        publisher.waitForConfirmsOrDie(5_000);
    }
}
~~~

### 10.2. Expected Output

~~~text
delivery=1 id=evt-42 redelivered=false
delivery=2 id=evt-42 redelivered=true
BUSINESS APPLIED: evt-42
delivery=3 id=evt-42 redelivered=false
DUPLICATE SKIPPED: evt-42
deliveries=3 businessExecutions=1
~~~

Because console callbacks run asynchronously, auxiliary line ordering may vary, yet the core point is that **the third delivery can have `redelivered=false` even though the event was already processed**.

### 10.3. Mandatory Limitations to Understand

- `handled` is an **in-memory** `ConcurrentHashMap.newKeySet()` for demo purposes; it is lost on process restart, not shared across instances, and **must never be used as a production deduplication mechanism**.
- The broker-generated exclusive queue is a lab resource, not durable across connection closure.
- The first delivery is NACKed before any side effect; in real life, whether business work ran is uncertain if a consumer crashes mid-way.
- `messageId` is explicitly set to the same `EVENT_ID` by the publisher in both publications; RabbitMQ does not enforce uniqueness on this ID.
- The code uses one consumer and prefetch 1 for clarity, not as a high-throughput pattern.
- This snippet does not replace transactions and idempotent business operations; production patterns follow in later sections.

## 11. Java Client: Safe Handling Inside the Handler

A production callback must make decisions **based on a durable event ID**, not solely the `redelivered` flag:

~~~java
String eventId = delivery.getProperties().getMessageId();
long tag = delivery.getEnvelope().getDeliveryTag();
boolean redelivered = delivery.getEnvelope().isRedeliver();

if (eventId == null || eventId.isBlank()) {
    // Contract requires ID yet publisher omitted it.
    // Route to DLQ if configured; never ACK as success.
    consumerChannel.basicNack(tag, false, false);
    return;
}

try {
    // Separate service runs DB transaction:
    // INSERT unique inbox record + business update in SAME TX.
    processingService.processOnce("billing", eventId,
        delivery.getBody());

    // Even if processOnce returns "already processed", still ACK
    // current delivery to remove duplicate from queue.
    consumerChannel.basicAck(tag, false);
} catch (RecoverableBusinessException e) {
    // Example: per system design, use bounded retry queue/DLX.
    consumerChannel.basicNack(tag, false, false);
}
~~~

This is an **illustrative snippet inside a configured consumer**, not a standalone Java class: `consumerChannel`, `processingService`, and exception types belong to the application. Specifically:

1. **Do not wrap `basicAck` in a catch that NACKs the same delivery when ACK throws IOException**: the broker may have received the ACK with the network response lost, or the channel is no longer valid. Let lifecycle/recovery handle it; committed business logic must be idempotent.
2. Never use `redelivered=true` as a condition to skip the handler.
3. On processing failure, decide transient/permanent and retry/DLQ separately.
4. Never ACK on another channel because delivery tags are scoped to the receiving channel.
5. You may log the flag for observability, yet logs are not the source of truth for processed business state.

## 12. Spring AMQP: Reading redelivered and ACKing at the Right Time

Spring AMQP exposes redelivery info via `MessageProperties.isRedelivered()` / `getRedelivered()` and can map it to framework message headers. The example uses the `Message` object to read metadata explicitly.

### 12.1. Listener Using Manual Acknowledgement

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@Component
public class BillingInboxListener {
    private final BillingInboxService inbox;

    public BillingInboxListener(BillingInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(
        id = "billingInbox",
        queues = "billing.invoice.paid",
        ackMode = "MANUAL"
    )
    public void onMessage(Message message, Channel channel)
            throws IOException {

        MessageProperties meta = message.getMessageProperties();
        long deliveryTag = meta.getDeliveryTag();

        boolean redelivered =
            Boolean.TRUE.equals(meta.isRedelivered());
        String eventId = meta.getMessageId();

        // Log metadata only for observation; never use
        // redelivered as a condition to skip business logic.
        System.out.println(
            "eventId=" + eventId
            + " redelivered=" + redelivered
            + " routingKey=" + meta.getReceivedRoutingKey());

        if (eventId == null || eventId.isBlank()) {
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        try {
            String invoiceId = new String(
                message.getBody(), StandardCharsets.UTF_8);

            // @Transactional in separate service bean guarantees
            // unique inbox + business UPDATE are atomic in DB.
            inbox.applyOnce(eventId, invoiceId);

        } catch (Exception problem) {
            // Lab policy: permanent/failed delivery goes to DLX
            // if queue is configured. Production must classify
            // transient errors before NACKing.
            System.err.println("Processing failed: " + problem);
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        // DO NOT catch IOException on ACK and then NACK the same tag.
        // If ACK is lost, redelivery will be deduped in DB.
        channel.basicAck(deliveryTag, false);
    }
}
~~~

**Note:** Queue `billing.invoice.paid` must exist; Spring `@RabbitListener` does not automatically guarantee valid topology. With `ackMode="MANUAL"`, code is responsible for settling every delivery, including duplicates. If NACKing `requeue=false` on a queue without a DLX, the broker may drop the message; configure a DLQ before production.

### 12.2. Can You Use Spring `AcknowledgeMode.AUTO`?

Yes, provided the listener performs a **synchronous transaction** or an async mode properly managed by the framework:

~~~java
@RabbitListener(queues = "billing.invoice.paid")
public void handle(Message message) {
    inbox.applyOnce(
        message.getMessageProperties().getMessageId(),
        new String(message.getBody(), StandardCharsets.UTF_8)
    );
    // Spring AUTO normally ACKs when method completes cleanly.
}
~~~

Distinguish Spring `AUTO` (container ACKs **after** handler) from AMQP `autoAck=true` (does not wait for handler). If a listener submits work to a thread pool and **returns immediately**, the container can ACK prematurely unless using the framework's proper async consumer mechanics.

## 13. Transactional Inbox: Detecting Duplicates with Durable Data

A common mechanism when business logic uses a relational database is an **inbox table** with a unique constraint.

### 13.1. Example PostgreSQL Schema

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY,
    paid       BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

The composite key `(consumer_name, event_id)` ensures:

- A Billing subscriber processes each event once within its business scope.
- An Audit subscriber can still process the **same event** in its own scope.
- Two Billing instances racing on the same event ID cannot both insert inbox records if sharing a database with a unique constraint.

### 13.2. Spring Service with Real Transactions

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingInboxService {
    private final JdbcTemplate jdbc;

    public BillingInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId, String invoiceId) {
        int claimed = jdbc.update(
            """
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            "billing.invoice.paid", eventId
        );

        if (claimed == 0) {
            // Committed previously: this is a logical duplicate.
            return;
        }

        int updated = jdbc.update(
            "UPDATE invoices SET paid = TRUE WHERE invoice_id = ?",
            invoiceId
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Unknown invoice: " + invoiceId);
        }

        // When method succeeds, @Transactional commits
        // both inbox record and business state.
    }
}
~~~

This example uses **Java text blocks** (Java 15+), Spring JDBC, a PostgreSQL transaction manager, and tables matching the schema above. `@Transactional` must be invoked via a **separate bean's Spring proxy** (like the listener calling `BillingInboxService`), not via self-invocation which bypasses transactions.

If the update fails and the transaction rolls back, the **inbox insert also rolls back**. There is no "marked processed yet business logic never ran" state when both operations share one DB transaction.

### 13.3. Why Is `SELECT exists` Then `INSERT` Insufficient?

Two consumers can run concurrently:

~~~text
Consumer A: SELECT -> doesn't see evt-42
Consumer B: SELECT -> doesn't see evt-42
Consumer A: executes side effect
Consumer B: executes side effect
~~~

Checking only with `SELECT` and executing outside a transaction allows both to run. **Unique constraint + transactional insert** is the actual coordination boundary across instances. Locking/transaction/isolation mechanics must fit the chosen database.

### 13.4. Dedupe Keys Must Have Clear Scope and Retention

`eventId` must be generated from a reliable source and preserved across retries. In multi-tenant systems, scope by `tenantId + consumerName + eventId` or an equivalent identifier structure. Never use untrusted external input as a key without validation.

If inbox records are purged after 7 days while event replays can occur for 30 days, an old event can be reprocessed. **Inbox retention must cover** the meaningful business duplicate/replay window, or rely on more durable business state/idempotency keys.

## 14. Business State and Effects Outside the Database

Transactional inbox works well when **the inbox record and state update live in the same database transaction**. Yet if a handler calls a payment gateway, sends an email, or uploads to object storage, external side effects **usually sit outside the DB transaction**.

Example:

~~~text
BEGIN DB TRANSACTION
  INSERT processed_events(evt-42)
COMMIT
CALL payment gateway
Process crashes before recording payment result
~~~

The retry sees the inbox record exists and skips, while the payment may never have executed or its result is unknown. This is an example of **broken inbox design**: marking completion too early.

### 14.1. Safer Approach

- For payment APIs, send a stable **idempotency key** supported by the payment gateway.
- Persist **operation states** like `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED` with clear state transition/lease rules.
- Use a transactional outbox to request another worker perform the side effect, never ACKing the message before durably saving that request.
- Implement reconciliation to verify external state after timeouts/connection loss.
- Never use `redelivered` or untrusted client `messageId` as proof that funds were captured.

### 14.2. Exactly-Once Business Effect Is a Multi-Layer Design

RabbitMQ provides publisher confirms and consumer acknowledgements, yet they do not form an atomic transaction spanning **publisher → broker → consumer → database → external API**. Design *effectively once* per business operation rather than claiming an AMQP flag proves exactly-once processing.

## 15. Publisher Side: Outbox, Confirms, and Why Two Publications Occur

A publisher may use an outbox:

~~~text
Inside DB transaction:
  UPDATE order SET status=PAID
  INSERT outbox(eventId=evt-42, payload=...)
  COMMIT

Dispatcher:
  publish evt-42
  wait for publisher confirm
  mark outbox row sent
~~~

If the dispatcher receives the confirm yet crashes **before** marking the row as sent, after restart it can publish the event again. Then the consumer can receive a fresh publication with `redelivered=false` even though `eventId=evt-42` was already processed.

**Important points:**

1. Keep the event ID stable inside the outbox row.
2. Enable publisher confirms and handle uncertain outcomes on timeout.
3. When business logic requires routing into a queue, enable mandatory returns/alternate exchange monitoring.
4. Never treat a publisher confirm ACK as a consumer ACK.
5. Design consumers to be idempotent even when outbox is properly implemented.

## 16. DLX, Retry, and `x-death`: These Are Different Signals

When a consumer calls `basicNack(requeue=false)` or a message hits TTL/related limits, the queue can **dead-letter** the message to a dead-letter exchange if configured. RabbitMQ records dead-letter history via the `x-death` header in AMQP 0-9-1.

~~~mermaid
flowchart LR
    P["Publisher"] --> EX["Main exchange"]
    EX --> Q["Work queue"]
    Q -->|"NACK requeue=false"| DLX["Dead-letter exchange"]
    DLX --> R["Retry queue with TTL / DLQ"]
    R -->|"TTL / route back"| EX
~~~

Along this path there can be **multiple enqueues/deliveries across multiple queues**. `redelivered` on the current delivery is not "total business attempts across the entire path."

### 16.1. What Is `x-death` Used For?

`x-death` can contain information such as:

- Queue name where the message was dead-lettered.
- Reason: `rejected`, `expired`, `maxlen`, `delivery_limit` depending on conditions.
- Count per queue/reason pair.
- Exchange/routing info and corresponding timestamps.

**However:** `x-death` only records **dead-letter** events; it does not count every `basicNack(requeue=true)`, does not count publisher retries, and does not prove a business side effect finished.

RabbitMQ docs note that `x-death` entries are **collapsed by queue and reason**, so do not treat it as a raw chronological log of every individual attempt.

### 16.2. Republish Differs from Broker Requeue

| Mechanism | New publication created? | Metadata to read | Meaning |
| --- | :---: | --- | --- |
| `basicNack(..., requeue=true)` | Does not create a new client publish | `redelivered`, new delivery tag | Broker redelivers pending message |
| Internal DLX routes message to another exchange | Performs internal republish step | `x-death`, post-DLX routing key | Retry/dead-letter journey |
| Application consumes then calls `basicPublish` again | **Yes** | Event ID, message ID, application attempt header | New publication, can be `redelivered=false` |
| Outbox dispatcher runs again | **Yes** | Stable event ID, publisher confirms | Duplicate logical event, flag can be false |

Because DLX/republish has its own semantics, **never infer business processing attempts solely from `redelivered` or `x-death`**.

### 16.3. DLQ Should Retain Original Context for Investigation

When a message enters a DLQ, keep `eventId`, schema version, error type, firstSeenAt, and relevant original routing metadata. Avoid dumping payloads containing PII/secrets indiscriminately into DLQ dashboards or logs; control read permissions on the DLQ.

## 17. Quorum Queues: Delivery Counters Do Not Replace Idempotency

RabbitMQ quorum queues support **poison message handling** and redelivery/requeue counters, such as `x-delivery-count`. Yet these serve **attempt counting and capping at the broker**, not providing unique keys for logical business events.

### 17.1. RabbitMQ 4.3 Differences

RabbitMQ 4.3 documentation describes two separate counters:

- `acquired-count`: reflects how many times the message returned/requeued under quorum semantics.
- `delivery-count`: increments for **delivery attempts considered failed** under broker criteria.

Compared to earlier versions, **returns/requeues** are not always counted identically to failed deliveries; consult **version-specific docs** and quorum queue policies. Metadata/headers visible to clients can depend on protocol and broker version.

Invariant: whether the quorum counter is 0, 1, or 20, **a publisher can still publish the same event ID multiple times as distinct messages**. Never use counters as dedupe keys.

### 17.2. Delivery Limit and Dead-Lettering

When a quorum queue exceeds its configured delivery attempt limit, the message can be dead-lettered (if a matching DLX exists) or dropped per configuration. This stops infinite poison-message requeues yet **does not guarantee exactly-once business effects**.

With quorum queue at-least-once dead-lettering, RabbitMQ docs also note the possibility of **duplicates in the DLX target queue** during certain confirmation retry scenarios. This makes keeping stable event IDs and idempotent consumers even more essential.

## 18. Two Queues Receiving One Event: Do Not Deduplicate at the Wrong Scope

Suppose a publisher emits `OrderPaid(evt-42)` to a topic exchange:

~~~mermaid
flowchart LR
    O["Order Publisher<br/>evt-42"] --> E["commerce.events"]
    E -->|"order.paid"| B["billing.events"]
    E -->|"order.#"| A["audit.events"]
    B --> CB["Billing consumer"]
    A --> CA["Audit consumer"]
    CB --> DB["Billing DB / inbox"]
    CA --> AD["Audit DB / inbox"]
~~~

One event can validly be **processed by both Billing and Audit**. Deduplicating as "if any service saw eventId, nobody else processes it" is wrong.

Use the scope **(consumer name, event ID)** in the inbox:

~~~text
("billing.order-paid", "evt-42") -> Billing already processed
("audit.order-events", "evt-42")  -> Audit still needs to process
~~~

Conversely, if three Billing instances consume **one queue**, they are competing consumers. An inbox sharing consumerName and eventId prevents repeated side effects on broker redelivery or publisher duplicates.

### 18.1. Idempotency Boundaries by Business Action

The same event might trigger **two different side effects** within the same service, such as updating a ledger and sending a notification. If they have independent lifecycles/retries, they may need two operation keys or two inbox consumers. Never force a single `redelivered` flag into deciding "every action is done."

## 19. Should You Optimize Based on `redelivered`?

The RabbitMQ Reliability Guide notes that the `redelivered` flag can be used as a **hint**. A high-volume application might use the flag to **prioritize duplicate checks** on a cheaper path, while clearly understanding the scope of guarantees.

### 19.1. When Must You Never Skip Checking?

If the system has any of the following possibilities, **never bypass the inbox based on `redelivered=false`**:

- Publisher retries when confirms are lost.
- Outbox may republish.
- Periodic replay/backfill.
- Consumer manually republishes messages.
- DLX/retry may route events through other queues.
- Multiple producer sources may emit the same business operation.
- Strict side-effect control is required across multiple instances.

This describes the vast majority of business-critical messaging systems.

### 19.2. When Is the Flag Still Useful?

- Logging, tracing, and redelivery metrics.
- Distinguishing common broker requeues during incidents.
- Adjusting diagnostics/logging verbosity (without logging sensitive payloads).
- Signaling analysis of queue ACK timeouts, consumer crashes, or requeue storms.

**Never use `true` to ACK away a message. Never use `false` to waive event ID checks in systems with duplicate logical events.**

## 20. Checking the Processing Path by Event State

A business state machine should reflect true state rather than a single transport boolean:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> DUPLICATE: Inbox key already committed
    RECEIVED --> PROCESSING: Claim new key
    PROCESSING --> SUCCEEDED: Business transaction commits
    PROCESSING --> RETRYABLE: Transient failure
    PROCESSING --> FAILED: Permanent invalid data
    DUPLICATE --> ACKED: ACK without repeating side effect
    SUCCEEDED --> ACKED: ACK after commit
    RETRYABLE --> RETRY: Bounded retry / DLX
    FAILED --> DLQ: NACK requeue=false if DLX exists
    ACKED --> [*]
    RETRY --> [*]
    DLQ --> [*]
~~~

**Important:** An event can be `SUCCEEDED` in the DB while its ACK never reached RabbitMQ. The broker can still redeliver; the next receive follows **DUPLICATE → ACKED** based on the committed inbox.

### 20.1. Do Not Conflate "Delivered," "Processed," and "Published"

- Publisher confirm confirms the broker accepted the publish per broker/queue semantics.
- `redelivered` describes a message's redelivery history.
- Consumer ACK confirms broker-side delivery.
- DB transaction/outbox describes business state.
- External gateway state must be reconciled independently.

These layers can diverge during network/process faults. No single flag represents full end-to-end state.

## 21. Observability and Alerting in Production

### 21.1. Suggested Application Metrics

| Suggested metric | Meaning | What to investigate when rising |
| --- | --- | --- |
| `consumer_redelivered_total` | Deliveries with flag true | Channel crashes, NACK requeues, un-drained shutdowns |
| `consumer_duplicate_event_total` | Inbox received already-committed event ID | Publisher retries, outbox replays, duplicate publications |
| `consumer_process_once_total` | Event IDs business-processed first time in scope | Cross-check against business operation counts |
| `consumer_ack_failures_total` | Failed to send ACK or channel closed | Risk of redelivery |
| `consumer_nack_requeue_total` | Direct requeues | Hot loops, downstream failures |
| `consumer_dlq_total` | Failed messages routed to DLQ | Poison messages, schema mismatches |
| `publisher_confirm_timeout_total` | Producer uncertain of publish result | Risk of republishing |
| `publisher_returns_total` | Unroutable mandatory publications | Wrong exchange/binding, topology migration |
| `inbox_conflict_total` | Unique constraint detected logical duplicate | Deduplication working or producer resending |
| `queue_messages_unacked` | Deliveries awaiting ACK | Slow handlers, prefetch too high |
| `queue_messages_ready` | Undelivered backlog | Consumer lacks capacity |
| `quorum_delivery_limit_total` | Messages exceeding delivery limit (if instrumented) | Poison messages/loops |

These are **suggested metric names**, not necessarily all default RabbitMQ/Prometheus metric names. Map them to your actual exporter, tracing, and broker version.

**A system can have very few `redelivered=true` yet many `inbox_conflict` events** if duplicates mostly originate from producers. Hence never use redelivery rate alone as a KPI for "no business duplicates."

### 21.2. Minimum Logs for Investigation

~~~text
service=billing
queue=billing.invoice.paid
consumerTag=amq.ctag-123
deliveryTag=55
redelivered=false
eventId=evt-42
messageId=evt-42
routingKey=order.paid
inboxOutcome=DUPLICATE
ackOutcome=SENT
~~~

`inboxOutcome=DUPLICATE` alongside `redelivered=false` is **not contradictory**: the event was processed previously via another publication.

### 21.3. Do Not Treat Metrics as Absolute Proof

An ACK sent does not guarantee broker receipt if the connection fails; in-memory duplicate counts might not have flushed; messages may be retrying in another queue. During incidents, reconcile event IDs across the publisher outbox, consumer inbox DB, queue/DLQ, and business records.

## 22. Investigating with Management UI and RabbitMQ CLI

If RabbitMQ Management Plugin is at `http://localhost:15672`:

1. Open **Queues and Streams**, inspect the consumed queue.
2. Observe `Ready`, `Unacked`, consumer count, delivery/ack rates, and redeliveries in the UI.
3. Check for multiple consumers on the same queue, prefetch/concurrency, and abnormal consumer shutdowns.
4. Inspect `Exchanges` and bindings to rule out fanout or multiple queues receiving **by design**.
5. If using DLX, inspect retry queues/DLQ, `x-death`, and TTL/delivery-limit policies.
6. Correlate producer confirm/timeout logs with consumer inbox conflicts.
7. When suspecting publisher duplicates, search publications with the **same event ID**, not only deliveries with `redelivered=true`.

With Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Select the right **virtual host** if not using `/`. CLI fields may vary by version; consult `rabbitmqctl ... --help`.

Never run queue purge/delete to "clear duplicates" in production: that also deletes messages still needing processing.

## 23. Deterministic Testing: Proving Both Sides of the Problem

### 23.1. Test A: Broker Requeue → `redelivered=true`

1. Create an isolated lab queue, manual ACK, prefetch=1.
2. Publish event `evt-A` to the queue.
3. Consumer receives `evt-A` first time with `redelivered=false`.
4. Before applying side effects, call `basicNack(deliveryTag, false, true)`.
5. Broker redelivers message. Observe `redelivered=true`.
6. Process idempotently and ACK.

**Conclusion:** `true` does not prove the first delivery ran business logic; in this test we **deliberately skipped processing**.

### 23.2. Test B: Two Publishes with Same Event ID → Both `false`

1. Start with a fresh lab queue, no other consumers.
2. Publish `evt-B` once, receive and ACK, record inbox.
3. Publish `evt-B` a second time with a separate publish command, **keeping the same eventId/messageId**.
4. Receive first delivery of publication #2.
5. Verify `redelivered=false` yet inbox unique constraint shows `evt-B` already processed.
6. ACK the duplicate without creating new side effects.

**Conclusion:** A logical duplicate does not require `redelivered` to be true.

### 23.3. Test C: Commit Succeeded, Yet ACK Lost

1. Consumer uses DB transactional inbox.
2. Publish `evt-C`.
3. Consumer commits inbox + business update cleanly.
4. In the lab, close channel/connection **before ACK**.
5. Start a new consumer; broker redelivers the delivery.
6. Consumer sees `redelivered=true` and inbox already contains `evt-C`.
7. Skip side effect, ACK the redelivered copy.

This is a normal at-least-once scenario. Use a dedicated durable queue and publisher confirms/persistent messages when testing across broker restarts; never use an ephemeral exclusive queue expecting it to survive.

### 23.4. Test D: Replay and Fanout

1. Create two queues `audit.events` and `billing.events` bound to the same event.
2. Publish `evt-D`, verify each queue receives an independent copy.
3. Ensure Billing's inbox does not block Audit from processing `evt-D`.
4. Republish `evt-D` as an outbox replay; each service must deduplicate within **its own scope**.
5. Verify `redelivered` flag on the new publication and inbox conflicts.

### 23.5. Result Recording Table

| Case | Same old broker message? | Event ID processed before? | Expected `redelivered` | Business effect this time |
| --- | --- | --- | --- | --- |
| A: requeued before processing | Yes | No | `true` on redelivery | Executes once |
| B: publisher republished | **No** | Yes | `false` on first delivery of new copy | Skipped |
| C: committed then lost ACK | Yes | Yes | `true` on redelivery | Skipped |
| D: another subscriber for same event | Separate copy in other queue | Depends on scope | Usually `false` | Audit and Billing each process validly |

**Never run connection-loss, requeue, queue-deletion, or real-payment replay tests in production.** Use dedicated lab vhosts, queues, databases, and event IDs.

## 24. Troubleshooting by Symptom

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Duplicates in DB yet all delivery logs show `redelivered=false` | Publisher retry, outbox republish, replay | Search same `eventId` in publisher/outbox; add inbox |
| `redelivered=true` yet inbox lacks event | Prior delivery did not run/commit | Process normally, do not skip |
| `redelivered=true` and inbox already has event | Lost ACK after commit or already processed earlier | ACK current copy, do not repeat side effect |
| Duplicates occur after consumer restart | Unacked requeue or publisher rerun | Trace ACK, publisher confirms, inbox |
| `redelivered` always false across many retries | Retrying by republishing new publications | Track event ID + application attempt |
| `redelivered=true` continuously | Requeue hot loop, consumer failing/crashing | Bounded retry + backoff + DLQ |
| Inbox record exists yet external API never ran | Marked processed too early | Fix operation state/outbox, reconciliation |
| Two different services deduped each other's events | Inbox key lacks consumer scope | Key by `consumer_name + event_id` |
| Two instances both ran side effect | Check-then-act without transaction/unique constraint | DB unique insert + atomic business update |
| Quorum message dropped into DLQ after several tries | Delivery limit, poison message | Check x-delivery-count/x-death and version policy |
| ACK on different channel reports unknown delivery tag | Delivery tag is channel-scoped | ACK on right channel; never use tag as event ID |
| Message has `messageId=null` | Publisher omitted property | Enforce required event ID, validate and reject invalid |

### 24.1. Never Use redelivered as a Retry Counter

Enforcing "maximum 5 attempts" requires an explicit strategy:

- Application retry attempts in event metadata/DB.
- Quorum queue delivery count/limit under matching version semantics.
- DLX/retry queue and `x-death` within dead-letter history scope.
- Bounded retries, backoff, DLQ, and poison-message alerts.

The `redelivered` flag is only a **boolean**; it cannot count attempts and cannot tell whether business logic previously committed.

## 25. Common Mistakes

| Misconception | Correct understanding |
| --- | --- |
| "`redelivered=true` means already processed." | Only hints broker delivered/requeued before; handler may not have run |
| "`redelivered=false` means event never existed." | A new publication can be a logical duplicate |
| "If true, ACK immediately to avoid double charge." | Can ACK away an unprocessed event |
| "If false, skip inbox check." | Publisher retries/outbox replays create duplicates with false |
| "`redelivered` is set by publisher." | It is broker-provided delivery metadata |
| "`messageId` is always auto-generated unique by RabbitMQ." | Publishers usually must supply and stabilize it |
| "`deliveryTag` deduplicates across restarts." | Only used for ACK/NACK on current channel |
| "`correlationId` is always business event ID." | Correlation can span multiple events/requests |
| "All retries make `redelivered=true`." | Republish creates a new publication; first delivery can be false |
| "`x-death` counts consumer processing runs." | Only records dead-letter history per queue/reason |
| "Publisher confirms prevent duplicates completely." | Lost confirm can cause producer to retry an already-accepted publication |
| "ACK after commit guarantees never duplicating." | Crash window exists between commit and broker receiving ACK |
| "In-memory HashSet inbox is enough." | Crashes/multiple instances lose state |
| "One global event ID table blocks both Billing and Audit." | Must deduplicate per business consumer |
| "Quorum replication eliminates logical duplicates." | Quorum improves storage durability; does not replace idempotency |
| "Zero redeliveries in metrics means zero business duplicates." | Must also track inbox conflicts/outbox retries |

## 26. Self-Check Questions

1. Does `redelivered` belong to the delivery envelope or `AMQP.BasicProperties` filled by the publisher?
2. Why does `redelivered=true` not prove the callback ran?
3. When a publisher loses a confirm and republishes the same event ID, what can the second publication's flag be?
4. What is the difference between broker requeue and application republish?
5. Why is an event going into two different queues not automatically considered a duplicate bug?
6. Can `deliveryTag` serve as the primary key of `processed_events`? Why or why not?
7. What contract do `messageId` and `eventId` need for safe deduplication?
8. Why does `SELECT exists` before a side effect fail to protect two concurrent consumers?
9. Why should `INSERT ... ON CONFLICT DO NOTHING` and business update live in the same transaction?
10. If DB commit finishes yet ACK fails, how must the next consumer behave?
11. When an external payment API succeeded yet the DB record remains `PENDING`, how do you reconcile?
12. Does `x-death` count every `basicNack(requeue=true)`?
13. Can quorum delivery counters replace the event ID key?
14. Why does stopping a consumer with `basicCancel` not automatically settle unacked deliveries?
15. How do Spring `AcknowledgeMode.AUTO` and AMQP `autoAck=true` differ?
16. When a handler catches an ACK error and tries NACKing the same tag, what risk arises?
17. Why can `redelivered=false` appear together with inbox outcome `DUPLICATE`?
18. If inbox records are kept 7 days while event replays span 30 days, what is the risk?
19. How do you distinguish rising broker redeliveries due to crashes from duplicate publications due to outbox?
20. Which metrics/log fields are needed when investigating an event processed twice?

## 27. Pre-Deployment Checklist

- [ ] Producer creates a stable **eventId/business operation ID**, unique per contract.
- [ ] Every retry/republish of the same logical event **preserves the same ID**.
- [ ] Consumer never uses `redelivered` to decide whether work was already processed.
- [ ] Uses **transactional inbox/unique constraint** or an equivalent durable idempotency mechanism.
- [ ] Dedupe key has **consumer scope**, tenant scope, and appropriate retention.
- [ ] Business update and processed marker live in the **same transaction** when using the same DB.
- [ ] If calling external APIs, uses idempotency keys, operation state, and reconciliation.
- [ ] ACKs only after processing/persisting succeeds; ACKs the right delivery tag on the receiving channel.
- [ ] Transient errors have retry/backoff/limits; permanent errors go to DLQ per policy.
- [ ] Never infinitely hot-requeues poison messages.
- [ ] Publisher confirms and mandatory returns are handled, never equating confirm to consumer ACK.
- [ ] Distinguishes broker redelivery, producer duplicate publish, outbox replay, and valid fanout.
- [ ] DLX/`x-death` and quorum delivery counters are understood per broker version.
- [ ] Metrics track both `redelivered` **and** `inbox_conflict`, ACK failures, queue Ready/Unacked.
- [ ] Never logs PII, tokens, or full payloads in duplicate warnings.
- [ ] Tests cover both "`true` yet unprocessed" and "`false` yet already processed."
- [ ] Tested shutdown/recovery, lost confirms, republishes, and multiple consumers in a lab.

## 28. Summary

RabbitMQ's **`redelivered`** flag answers **"is the broker redelivering this message?"**, **not** **"has this business event already produced its side effect successfully?"**

- `redelivered=true` signals redelivery after requeue, yet **the previous delivery may never have reached the handler**.
- `redelivered=false` tells you this is the first delivery of this broker message, yet **the publisher may have published the same logical event in another message**.
- Both directions show **the flag cannot be used as a complete deduplication mechanism**.
- Production deduplication must bind to a **durable event/business ID**, consumer scope, and proper transactional/idempotent operations.
- Publisher confirms, consumer ACK/NACK, retry/DLX, quorum queues, and load protection solve their own specific problems; they do not replace committed business state.

In Java Client, read `delivery.getEnvelope().isRedeliver()` for observability; in Spring AMQP, use `MessageProperties.isRedelivered()`. To decide whether to run business logic again, inspect **inbox/operation state** and only ACK after the processing result has been recorded per contract.

### Official References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumers: Delivery Metadata](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [RabbitMQ — AMQP 0-9-1 Conformance](https://www.rabbitmq.com/docs/specification)
- [RabbitMQ — RabbitMQ 4.3 Release Notes](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [Spring AMQP — MessageProperties API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/MessageProperties.html)
- [Spring AMQP — Resilience and Broker Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
