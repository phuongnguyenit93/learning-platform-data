# What Consumer Acknowledgement Confirms and What It Does Not Confirm

Suppose `Payment Consumer` receives the `payment.authorized` event from RabbitMQ, updates the order, and then sends the **ack** command. When is RabbitMQ allowed to remove the message from the queue? If the consumer has already written to the database but loses connection before the ack reaches the broker, can the message be redelivered? And if the consumer acks before processing, is there a guarantee that the business logic succeeded?

These questions are central to **consumer acknowledgement (consumer ack)**: a signal that the **consumer sends back to RabbitMQ** to confirm **one or more deliveries**, not a certificate that all business side effects have completed exactly once.

This lesson belongs to the **Consumer Acknowledgements** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. Throughout our journey of building asynchronous messaging systems with Java or Spring AMQP, we will systematically explore ack, nack/reject, requeue, redelivery, publisher confirm, retry/dead-letter, quorum queues, load limiting, and operations. The examples use RabbitMQ with **AMQP 0-9-1**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State **precisely what consumer ack confirms** and the guarantees it does **not** provide.
2. Distinguish between **auto acknowledgement** and **manual acknowledgement**, along with the consequences when a process crashes.
3. Explain the roles of `deliveryTag`, channel, `multiple`, `requeue`, and `redelivered`.
4. Distinguish **consumer ack** from **publisher confirm**, **publisher return**, and business confirmation.
5. Build a Java/Spring AMQP consumer that acks **after processing**, avoiding wrong-channel acks, double-acks, and retry loops.
6. Design deduplication with **idempotency**, database transactions, and monitoring `messages_unacknowledged`.

## 2. Where Does Consumer Ack Sit in the Message Path?

The publisher sends a message **to an exchange**; the exchange uses bindings to route it to a queue. The broker then delivers the message from the queue to the consumer. In **manual ack** mode, the broker keeps the delivery in an unacknowledged state until it receives an appropriate signal or handles the departure of the consumer/channel.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    participant DB as Database
    P->>B: basic.publish(exchange, routingKey, body)
    B->>Q: Route message via binding
    B->>C: basic.deliver(deliveryTag=12)
    Note over B,C: Delivery is not yet acked
    C->>DB: Write business result
    DB-->>C: Transaction committed successfully
    C->>B: basic.ack(deliveryTag=12, multiple=false)
    Note over B: Broker processes ACK and ends this delivery
~~~

**Ack is the consumer's confirmation to the broker** that the delivery is considered processed by the consumer and that the broker can release its responsibility to redeliver that message copy in the queue **for that consumer**. The broker does not inspect the consumer's database transaction or external API calls on its own.

### Easily Observable States

| State | Explanation | Is consumer ack involved? |
| --- | --- | --- |
| `messages_ready` | Messages ready to be delivered in the queue | No delivery waiting for ack yet |
| `messages_unacknowledged` | Messages delivered but not yet acknowledged at the broker | Yes: ack/nack/reject or closing the channel changes this state |
| Acked | The broker has processed the acknowledgement command for a delivery | The message is no longer waiting in that queue because the delivery was acknowledged |
| Requeued | The message is returned to a deliverable state | Can result from nack/reject with requeue or channel loss |
| Dead-lettered | The message is routed along the DLX path if conditions and configuration are met | Can result from nack/reject without requeue, but not from `basicAck` |

**Note:** A queue is not a history table storing every processing attempt. After an ack, the message can leave the queue; to audit business outcomes, the application must store state in its own business system.

## 3. What Does Consumer Acknowledgement Actually Confirm?

With **manual acknowledgement** and a valid `deliveryTag`, `basicAck(tag, false)` sends RabbitMQ the message:

> The consumer confirms the delivery with this tag on the receiving channel, and the broker may treat that delivery as complete.

From the broker's perspective, once a valid ACK has been **processed by the broker**:

- The corresponding delivery is no longer in the channel's **unacknowledged** list.
- The broker no longer needs to retain that delivery to **redeliver from that queue** due to a missing ack.
- Resources associated with the delivery (for example, part of the prefetch limit) can be freed to deliver new messages.
- The queue may delete the message once delivery/ack is complete according to the queue's semantics and related replicas; you cannot rely on the old `ready` state to retrieve an already acked message.

**This is a delivery lifecycle control mechanism.** RabbitMQ trusts the consumer's signal; it does not run queries against the application's database to verify the outcome.

### Crucial Condition: "Consumer Calls Ack" Differs from "Broker Has Processed Ack"

`basicAck` in AMQP 0-9-1 is a **one-way command** from the consumer to the broker; there is **no separate consumer-ack confirmation** for each ack command. If the connection drops right after the client calls `basicAck`, the consumer may **not know for sure** whether the ACK frame reached the broker or not.

Therefore, distinguish between:

~~~text
Application calls channel.basicAck(tag, false) -> ACK_REQUESTED
Broker receives and processes ACK              -> DELIVERY_ACKNOWLEDGED
Application records business success           -> BUSINESS_COMMITTED (separate evidence)
~~~

These states are not fields that RabbitMQ publishes per message; this is a mental model and a log-naming convention.

## 4. What Does Consumer Ack **Not** Confirm?

| Misconception | Reality |
| --- | --- |
| "Ack means the database has committed." | The broker cannot know whether the DB transaction succeeded; the consumer must execute and verify before acking. |
| "Ack means the email/payment was executed exactly once." | Side effects in other systems can fail or be duplicated; idempotency and appropriate transactional mechanisms are required. |
| "Ack is a confirmation returned to the publisher." | Consumer ack goes **consumer → broker**, not broker → publisher. |
| "Ack proves the message was routed to the right business queue." | Having a delivery means the message reached the **consumed queue**, not that it was the intended business destination across the whole topology. |
| "Ack keeps the message forever." | On the contrary: ack allows the broker to end responsibility for the delivery and remove the message from the queue according to processing semantics. |
| "Ack guarantees exactly-once." | No. The failure window between business commit and ack can still cause redelivery. |
| "Ack on queue A also confirms the copy on queue B." | No. Queues receiving separate copies have independent consumer acknowledgement lifecycles. |
| "Once acked, all downstream steps have succeeded." | If the consumer merely sent an HTTP request and then acked, downstream could fail afterward; a clear outcome contract is needed. |
| "No error when calling ack proves the broker saved the ack." | The ACK command has no per-ack confirm; connection loss can create an uncertain state. |

**Practical rule:** only ack after a **clearly defined completion condition** has been met. For example, for a consumer writing to a database, the condition is usually that the transaction has committed. For a consumer orchestrating a subsequent asynchronous task, the condition may be that **a follow-up job has been durably persisted**, rather than that the final job has finished running.

## 5. How Do Auto Ack and Manual Ack Differ?

AMQP 0-9-1 lets consumers choose an acknowledgement mode when receiving messages:

| Criterion | **Auto acknowledgement** (`autoAck=true`) | **Manual acknowledgement** (`autoAck=false`) |
| --- | --- | --- |
| When the broker considers delivery complete | Upon delivering the message under auto-ack mechanics; does not wait for the application to process | When the broker processes the ack sent by the consumer |
| Does the consumer call `basicAck`? | **No** | **Yes**, after the completion condition is met |
| If the application crashes after delivery but before processing | Work may be lost because the delivery was already automatically acknowledged | Unacked messages can be put back for delivery |
| Unacked count to manage | No manual ack management for that delivery | Yes, and affected by prefetch/timeout |
| Typically desired protection level | Suitable for droppable work; close to **at-most-once delivery** | Suitable for **at-least-once processing** when combined with storage/retry/idempotency |
| Main risk | Lost processing if the consumer fails | Duplicate processing when the broker must redeliver |

RabbitMQ Java Client example:

~~~java
// Auto ack: broker does not wait for consumer to call basicAck.
channel.basicConsume(queueName, true, deliverCallback, cancelCallback);

// Manual ack: consumer must decide ACK/NACK.
channel.basicConsume(queueName, false, deliverCallback, cancelCallback);
~~~

**Do not call `basicAck` for a delivery in `autoAck=true` mode** as if it were still waiting for an ack. Sending an ACK with an invalid tag can cause a protocol error and close the channel.

### Manual Ack Does Not Create Exactly-Once by Itself

Manual ack prevents the broker from **completing a delivery before the consumer explicitly confirms**. It **does not provide an automatic distributed transaction** across RabbitMQ, databases, HTTP APIs, or email. Therefore, manual ack is typically the foundation for **at-least-once**, not a guarantee that "every business action happens only once."

## 6. Publisher Confirm Differs from Consumer Ack

Both mechanisms contain the word `ack`, yet they are completely different:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant C as Consumer
    P->>B: basic.publish
    B-->>P: publisher confirm ACK (if confirms enabled)
    B->>C: basic.deliver
    C->>C: Business processing
    C->>B: consumer basic.ack
~~~

| Criterion | **Publisher confirm** | **Consumer acknowledgement** |
| --- | --- | --- |
| Signal direction | **Broker → Publisher** | **Consumer → Broker** |
| Enabled by | `channel.confirmSelect()` / Spring publisher confirms | `autoAck=false`, manual acknowledgement / Spring listener ack mode |
| Focuses on | Outcome of the broker handling the publish | Lifecycle of the delivery to the consumer |
| Protocol identifier | Publish sequence number per publishing channel | Delivery tag per consuming channel |
| Means the message was business-processed? | **No** | **Does not prove it on its own**; it is only the consumer's confirmation |
| Means the message definitely routed to the intended queue? | No: an unroutable publish can still be confirmed | Proves there was a delivery to the queue the consumer reads, not that it matched business routing expectations |
| Are they interchangeable? | **No** | **No** |

Publishers can also use `mandatory=true` and **publisher returns** to detect messages with no destination queue (under appropriate routing conditions), or an **alternate exchange** to route to a fallback queue. These mechanisms do not determine whether the consumer sends an ack after processing.

**Example:** `Order Service` receives a publisher confirm ACK for `order.created`, while `Notification Service` is down. The message can wait in a durable queue; publisher confirm does not replace the consumer's confirmation. Conversely, a consumer can ack a previously received message while the original publisher is no longer connected.

## 7. Delivery Tag: ACK Must Go on the Correct Channel

When the broker delivers a message in manual ack mode, it assigns a **`deliveryTag`** to the delivery on the **consuming channel**. The tag is a monotonically increasing number scoped to the channel; it is **not a global message ID**.

~~~mermaid
flowchart LR
    Q[("orders.created.q")] -->|"tag=1"| A["Consumer A<br/>Channel A"]
    Q -->|"tag=1"| C["Consumer B<br/>Channel B"]
    A -.->|"basicAck(1,false)"| B["RabbitMQ broker<br/>processes ACK for channel A"]
    C -.->|"basicAck(1,false)"| D["RabbitMQ broker<br/>processes ACK for channel B"]
~~~

Two different channels **can both have tag=1**, yet those are **two different deliveries**. The broker distinguishes them by channel.

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// Use the exact channel that delivered this message:
channel.basicAck(tag, false);
~~~

### `multiple=false` vs `multiple=true`

| Command | Meaning |
| --- | --- |
| `basicAck(tag, false)` | Ack **one delivery** with that tag |
| `basicAck(tag, true)` | Ack **all unacked deliveries with tag ≤ that tag** on the same channel |
| `basicNack(tag, false, requeue)` | Nack one delivery, choosing whether to requeue |
| `basicNack(tag, true, requeue)` | Nack multiple unacked deliveries up to and including that tag |
| `basicReject(tag, requeue)` | Reject **one** delivery; has no `multiple` |

**Do not use `multiple=true` just to speed things up** if tasks complete out of order. For example, tag 10 finishes processing while tag 8 is still writing to the database: `basicAck(10,true)` could acknowledge tag 8 **prematurely**, causing task loss if tag 8 later fails.

If you ack on the wrong channel, double-ack, or use a tag that is no longer outstanding, the broker may close the channel with an error such as **`PRECONDITION_FAILED - unknown delivery tag`**. When the channel closes, other unacked deliveries may be requeued and redelivered.

## 8. NACK, Reject, Requeue, and Dead-Letter Are Not Successful ACKs

Consumers **do not always succeed in processing**. There are two ways to reject a delivery:

- `basicNack(tag, multiple, requeue)`: allows nacking one or multiple deliveries.
- `basicReject(tag, requeue)`: rejects **one** delivery.

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// SUCCESS: choose one of the options as appropriate.
channel.basicAck(tag, false);

// TRANSIENT ERROR: alternative option, ask broker to requeue.
// channel.basicNack(tag, false, true);

// NON-REQUEUEABLE ERROR: alternative option, may dead-letter.
// channel.basicNack(tag, false, false);
// channel.basicReject(tag, false);
~~~

**These commands are mutually exclusive alternatives; do not call them consecutively for the same tag.** Once the broker processes one choice, the delivery is no longer waiting for acknowledgement in its prior state.

| Action | After broker processing | Impact to note |
| --- | --- | --- |
| `basicAck(tag,false)` | Delivery is confirmed and removed from the unacked list | No retry just because the consumer reported completion |
| `basicNack(tag,false,true)` | Broker may put the message back into the queue for redelivery | Can create a **requeue loop** and redeliveries |
| `basicReject(tag,true)` | Requeue one delivery | Has no `multiple` |
| `basicNack(tag,false,false)` | Do not requeue; may route to DLX if appropriately configured | Without a DLX or route, the message may be discarded |
| `basicReject(tag,false)` | Similar to non-requeued reject for a single delivery | Must have a DLQ strategy to retain errors for investigation |
| Neither ack nor nack while channel remains open | Delivery remains unacked, subject to timeout/limits | Can hold prefetch slots and stop the consumer from receiving more |

### Dead-Letter Exchange (DLX) vs Alternate Exchange (AE)

- **DLX** is configured on a **queue**; a message already in the queue can be dead-lettered when a consumer rejects/nacks without requeue, TTL expires, or other conditions occur.
- **AE** is configured on an **exchange**; it attempts routing when a message **has no destination queue** during the routing step.

Do not treat `nack(requeue=false)` as "guaranteed to be in the DLQ" if the queue lacks a valid DLX/binding or the dead-lettering path does not meet the required reliability level.

## 9. What Happens When a Consumer Disconnects Before ACK?

Suppose `Payment Consumer` is processing `eventId=E-1001` with `autoAck=false`:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C1 as Consumer A
    participant DB as Database
    participant C2 as Consumer B
    B->>C1: Deliver E-1001, tag=7
    C1->>DB: Commit payment status
    DB-->>C1: COMMIT OK
    Note over C1,B: Connection lost before ACK reaches broker
    B->>C2: Redeliver E-1001, tag=3, redelivered=true
    C2->>DB: Check if eventId E-1001 is already processed
    DB-->>C2: Already processed: skip side effects
    C2->>B: basicAck(tag=3)
~~~

RabbitMQ **can redeliver** unacked messages when a consumer's channel/connection closes; the next consumer does not have to be the old instance. The new delivery has the **tag of the new consuming channel**.

**Core point:** Consumer A may have committed successfully without having time to ack. Consumer B must detect duplicates itself; `redelivered=true` is only an indicator that the delivery was redelivered, **not proof that business logic was executed**.

### What If No Ack Is Sent While the Connection Remains Open?

The message can remain in the `unacknowledged` state, consuming receive capacity up to the prefetch limit. RabbitMQ supports **delivery acknowledgement timeout / consumer timeout** on certain configurations and versions: keeping a delivery unacked for too long can cause the broker to close the channel and requeue the affected deliveries. Check your broker's policy/version; do not assume a fixed deadline across every system.

## 10. Three "Failure Windows" to Understand Before Choosing Where to ACK

Suppose the consumer's goal is to update the order status in the database.

| Failure timing | With proper manual ack | Risk / mitigation |
| --- | --- | --- |
| **Before business processing** | Not yet acked; broker can redeliver after channel close | Can be processed later; avoid silently dropping messages |
| **During transaction, before commit** | Not yet acked; can roll back and nack/requeue per policy | Use DB transactions, bounded retries |
| **After commit but before broker receives ACK** | Broker may redeliver the message | **Idempotency** to avoid updating twice |
| **After broker processes ACK** | Broker is no longer responsible for redelivering from that queue | If logic did not actually finish, the message may no longer be recoverable |

### Acking Too Early: Risk of Losing Business Work

~~~text
1. Consumer receives payment.authorized
2. Consumer calls basicAck(tag, false)
3. Application begins writing to database
4. Database fails / application crashes

=> The broker was already asked to end the delivery before the work succeeded.
=> There is no basis to expect the broker to redeliver an already acked message.
~~~

### Acking Too Late or Lost Ack: Risk of Duplicate Business Work

~~~text
1. Consumer receives payment.authorized
2. Database commit succeeds
3. Consumer sends basicAck, but the connection fails
4. Broker does not receive the ACK
5. Message is redelivered

=> Work may be executed twice if idempotency is missing.
~~~

**You cannot solve both problems merely by shifting the timing of ACK.** The standard pattern is **idempotent business processing inside a transaction**, followed by acking after the transaction commits.

## 11. Idempotency: Preventing Redelivery from Becoming a Business Bug

Under the **at-least-once** model, an event can reach a consumer multiple times even when the system works as designed. The solution is to ensure the business effect of the same event is applied **at most once per application key**.

For example, the publisher sets a stable `eventId`:

~~~json
{
  "eventId": "evt-payment-1001",
  "eventType": "payment.authorized",
  "paymentId": "PAY-1001",
  "orderId": "ORD-1001",
  "amount": 550000
}
~~~

An idempotency table can use a composite key of the consumer name and `eventId`:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### Transaction Pattern That Must Preserve Atomicity

~~~text
BEGIN TRANSACTION
    INSERT processed_message(consumer_name, event_id)
        -- If it already exists: detect duplicate via unique constraint
    UPDATE orders SET payment_status = 'AUTHORIZED'
        WHERE order_id = :orderId
COMMIT

After commit succeeds:
    basicAck(deliveryTag, false)
~~~

**The deduplication record and business change should belong to the same database transaction** when sharing the same DB. If you set the "processed" flag first and update data later in a separate transaction, an intermediate failure can leave the event marked as processed **when the business logic never completed**.

Once a duplicate is reliably confirmed (for example, a unique constraint indicates this event was already processed and the original transaction committed), the consumer can **ack the redelivered copy** without applying the side effect again.

### Note on Side Effects Outside the Database

Sending emails, calling payment services, or invoking other HTTP APIs are not automatically part of the application database transaction. Consider:

- **Outbox** to durably persist follow-up work before acking.
- **Idempotency key** when calling downstream APIs that support it.
- **Reconciliation/compensation** workflows for tasks that cannot guarantee distributed transactions.
- Tracking separate `PENDING`, `COMPLETED`, `UNKNOWN` business states.

Consumer ack only ends RabbitMQ's delivery; it does not turn a chain of distributed systems into an atomic transaction.

## 12. RabbitMQ Java Client: Complete Manual Ack Consumer

The example below uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) with Java 11+, broker at `localhost:5672`, and vhost `ack-lab` already created. The user has permission to declare exchanges/queues/bindings and consume in this vhost. The code runs in a **lab** environment; `processBusiness` only validates data and prints logs, and is **not yet a real idempotent transaction**.

To avoid discarding failed messages on `nack(requeue=false)`, the example creates a dedicated **fanout DLX + DLQ**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.CancelCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class AckLabConsumer {
    private static final String QUEUE = "lab.ack.q";
    private static final String DLX = "lab.ack.dlx";
    private static final String DLQ = "lab.ack.dlq";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("ack-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(DLX, "fanout", true);
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, "");
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-dead-letter-exchange", DLX));
            channel.basicQos(5); // Limit unacked deliveries.

            DeliverCallback handler = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                AMQP.BasicProperties props = delivery.getProperties();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);

                System.out.printf(
                    "tag=%d redelivered=%s messageId=%s body=%s%n",
                    tag, delivery.getEnvelope().isRedeliver(),
                    props.getMessageId(), body);

                try {
                    processBusiness(body);
                } catch (IllegalArgumentException badMessage) {
                    System.err.println(
                        "Invalid message: " + badMessage.getMessage());
                    // Do not requeue; if DLX/binding valid, goes to DLQ.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // Reached only when simulated processing succeeds.
                channel.basicAck(tag, false);
            };

            CancelCallback cancelled = consumerTag ->
                System.err.println("Cancelled: " + consumerTag);

            channel.basicConsume(QUEUE, false, handler, cancelled);
            System.out.println("Receiving; press Enter to exit...");
            System.in.read();
        }
    }

    private static void processBusiness(String body) {
        // Lab: simulate data validation outcome.
        if (body.isBlank() || body.contains("invalid")) {
            throw new IllegalArgumentException("Invalid payload");
        }
        System.out.println("Processed in lab: " + body);
    }
}
~~~

### Analysis of Common Pitfalls

1. `basicConsume(QUEUE, false, ...)` enables **manual ack**; `true` in this position would invalidate the manual ack example.
2. `delivery.getEnvelope().getDeliveryTag()` returns the tag of the **consuming channel**.
3. `processBusiness` runs before `basicAck`. In production, this function must ensure transactions/idempotency rather than just logging.
4. When a **data error identified as permanent** occurs, the example chooses `basicNack(..., requeue=false)` and uses a DLX. Do not apply this policy blindly to all transient errors such as database connection drops.
5. If sending `basicAck` fails after processing, do not call `basicNack` for the same tag in a catch branch assuming the state is restored; the channel may already be closed.
6. A single Java Client channel should not be used concurrently by multiple threads without coordination. If offloading processing to a thread pool, you need a safe ack strategy on the channel that owns the delivery.
7. The code may hit `PRECONDITION_FAILED` if a queue named `lab.ack.q` already exists with different arguments/properties. Use a fresh lab vhost/queue instead of deleting production data.

**This snippet does not generate messages itself**, but waits for a publisher to send to the queue. If you publish from another program before running the consumer, you must declare the queue/DLX first (you can run the consumer once to create the topology).

## 13. Java Client: Test Publisher and Consumer ACK Outcome

The following lab publisher declares the same topology before publishing (so it can run standalone), sends a **persistent** message via the **default exchange**, and waits for a **publisher confirm**. It uses an illustrative `messageId` and does not confuse confirm with consumer ACK.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class AckLabPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("ack-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare("lab.ack.dlx", "fanout", true);
            channel.queueDeclare(
                "lab.ack.dlq", true, false, false, null);
            channel.queueBind(
                "lab.ack.dlq", "lab.ack.dlx", "");
            channel.queueDeclare(
                "lab.ack.q", true, false, false,
                Map.of("x-dead-letter-exchange", "lab.ack.dlx"));

            String eventId = "evt-ack-1001";
            byte[] body =
                "{\"eventId\":\"evt-ack-1001\",\"type\":\"order.created\"}"
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

            channel.confirmSelect();
            channel.basicPublish(
                "", "lab.ack.q", props, body);
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publisher confirmed " + eventId);
        }
    }
}
~~~

When running the publisher first and then the consumer:

- The publisher can print **`Publisher confirmed evt-ack-1001`** before any consumer is active.
- The consumer logs the delivery, calls `processBusiness`, and then asks the broker to **ack the delivery**.
- Once the consumer finishes processing and the ack is processed by the broker, the queue can return to `messages_ready=0`, `messages_unacknowledged=0`.

**Publisher confirm is determined independently of consumer ack.** The publisher code only proves the broker confirmed the publish under RabbitMQ semantics; it cannot assert that the consumer's `processBusiness` ran.

## 14. Spring AMQP: AUTO and MANUAL Acknowledgement

Spring AMQP supports consumers via `@RabbitListener`, along with listener container ack modes. The name `AUTO` in Spring **is not synonymous** with `autoAck=true` in the Java Client:

| Spring listener mode | Typical behavior |
| --- | --- |
| **`AUTO`** (usually the default) | The container acknowledges based on the listener's outcome: after the handler method completes successfully, the framework sends ack; on error, retry/reject/requeue policy depends on configuration. |
| **`MANUAL`** | The application explicitly calls `basicAck`, `basicNack`, or `basicReject` on the channel/delivery tag. |
| **`NONE`** | Does not use consumer acknowledgements at the container layer; corresponds to the broker's auto-ack style. |

**Key takeaway:** Spring's `AUTO` does not mean "the broker treats the message as acked as soon as it is delivered." Spring listener `AUTO` means **the framework manages when to ACK**, unlike AMQP `autoAck=true` and Spring `NONE`.

### 14.1. Spring Listener in AUTO Mode

Example `application.yml` configuration:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: ack-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

Listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AutoAckOrderListener {
    @RabbitListener(queues = "lab.ack.q")
    public void onMessage(String body) {
        // Framework will ACK when method completes successfully per config.
        // Production: requires transaction/idempotency.
        System.out.println("Handled by AUTO listener: " + body);
    }
}
~~~

When the listener throws an exception, the framework handles it according to the configured retry/requeue/reject policy; **do not swallow exceptions and return normally** if the work has not actually completed.

### 14.2. Spring Listener in MANUAL Mode

Switch to `acknowledge-mode: manual` (and **do not enable both AUTO and MANUAL listeners on the same queue simultaneously in the lab**):

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
~~~

Example listener:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckOrderListener {
    @RabbitListener(queues = "lab.ack.q")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        try {
            // Lab: replace with an idempotent business transaction.
            if (body.isBlank()) {
                throw new IllegalArgumentException("Empty body");
            }
            System.out.println("Processed: " + body);
        } catch (IllegalArgumentException invalid) {
            channel.basicNack(tag, false, false);
            return;
        }

        // Only ACK after business logic truly completes.
        channel.basicAck(tag, false);
    }
}
~~~

If you use manual ack, you need a policy for **every failure**: transient errors, data errors, unexpected exceptions, and failures when sending the ACK/NACK command itself. The example only catches known data errors; for other errors, let the container/channel mechanism handle the failure, while designing appropriate retries and observability. Do not assume the framework will ACK deliveries in MANUAL mode when the method returns.

**Do not use manual ACK while also letting the Spring container ACK the same delivery.** In `AUTO` mode, manually calling `basicAck` can create a **double-ack**, leading to an unknown delivery tag error and channel closure.

### 14.3. Factors Affecting Spring Behavior

- **Listener container type**: `simple` and `direct` have different concurrency/prefetch configurations.
- **Transaction management**: if the listener calls a `@Transactional` service, ensure ACK is only sent after the transaction truly commits per the designed contract; do not swallow errors that compromise the transaction.
- **Retry/interceptor/error handler**: Spring may retry before deciding to reject/requeue. Avoid unbounded configuration that lets a failing message consume resources.
- **DLX/DLQ**: is the path for handling dead-lettered messages, not automatically replaced by consumer ACK.
- **Access permissions**: the listener account needs `read` permission on the queue, and does not necessarily need `configure` permission when topology is pre-provisioned.

## 15. Lab Verifying 5 Consumer Ack Scenarios

**Scope:** `ack-lab` vhost and lesson-specific queues; do not execute on production. You can use the two Java programs from sections 12–13 or an equivalent Spring configuration. Monitor `messages_ready` and `messages_unacknowledged` in the Management UI.

### Case A — Consumer ACK After Successful Processing

1. Ensure the lab queue is empty with no other consumers.
2. Publish one persistent message to `lab.ack.q`.
3. Run the manual ACK consumer.
4. Observe the message being delivered; during processing `unacknowledged` may increase, and after the broker receives the ack this metric drops.

**Expected:** an acked message is not automatically redelivered merely because you restart the consumer afterward.

### Case B — Crash or Close Channel Before ACK

In a separate test copy, modify the lab code to receive the message **without calling `basicAck`**; keep the channel open long enough to observe `unacknowledged=1`, then close the connection/channel. Start a new consumer.

**Expected:** the broker can requeue the unacked message and redeliver it; `redelivered` is typically `true`. The `deliveryTag` on the new channel is **not** the message's unique ID. Do not test by trying to ack on an already closed channel.

### Case C — ACK Before Processing and Simulating Failure

In an isolated lab, reverse the order to call `basicAck` first and then have `processBusiness` throw an exception.

**Expected:** once the ACK is processed by the broker, the message can **disappear from the queue** even though the business logic failed. This is why you should not ack early for critical work.

### Case D — Data Error and `nack(requeue=false)`

Send a body containing the word `invalid` (for the Java Client example in section 12). The program will nack without requeue. Because the topology attaches a DLX and binding to `lab.ack.dlq`:

**Expected:** the failing message is dead-lettered to the DLQ if the broker processes it under that configuration. If the DLQ does not receive it, check the DLX, binding, policy, queue, and logs; **do not treat nack alone as a guarantee that it was saved to the DLQ**.

### Case E — Same eventId Published Twice

Publish two messages with the same `eventId` using two separate `basicPublish` calls. Each copy can be delivered by the broker with `redelivered=false` on its first delivery, because **these are two separate messages**, not a redelivery of one unacked delivery.

**Expected:** the consumer uses the idempotency table to confirm the first one and skip business side effects on the second copy, while **still acking the duplicate delivery** after safe verification.

### Summary Table

| Case | Business outcome | Delivery state | Takeaway |
| --- | --- | --- | --- |
| A | Succeeded | ACK after processing | Broker does not need to redeliver |
| B | Unknown | Unacked, channel lost | Redelivery possible |
| C | Failed after ACK | Early ACK | Risk of losing work |
| D | Invalid data | NACK without requeue | Can go to DLQ |
| E | Same eventId appears twice | Two separate deliveries | Must deduplicate by business ID |

## 16. Prefetch, Timeout, and the "Ever-Growing Unacked" Problem

**Prefetch** is the maximum number of unacked deliveries the broker can provide under the configured QoS semantics. For example, a consumer with `prefetch=5` can hold roughly up to 5 deliveries awaiting ack under the corresponding limit:

~~~mermaid
flowchart LR
    Q[("Queue<br/>100 messages ready")] -->|"prefetch=5"| C["Consumer A<br/>at most 5 unacked"]
    Q -->|"prefetch=5"| D["Consumer B<br/>at most 5 unacked"]
    C -.->|"ACK/NACK"| B["RabbitMQ broker"]
    D -.->|"ACK/NACK"| B
~~~

If a consumer receives messages **without acking/nacking**, it can gradually hit the prefetch limit; the broker stops delivering more messages to that consumer until slots free up. A large backlog can build up in the queue even while the application remains connected.

| Metric/symptom | Possible reflection | What to check |
| --- | --- | --- |
| Increasing `messages_ready` | Consumer lacks throughput or no consumers attached | Consumer count, processing capacity, routing |
| Increasing `messages_unacknowledged` | Consumer holding many unacked deliveries | Prefetch, slow transactions, deadlocks, missing-ack bugs |
| `consumers=0` | No registered consumers | Connection, permissions, deployment, queue name |
| Increasing `redeliver` rate | Messages being redelivered frequently | Requeue loop, crashes, timeouts, retries |
| Increasing DLQ | Many messages removed from normal processing path | Data errors, mapping, DLX, policy |
| Channel closed due to timeout or unknown tag | Improper consumer processing/ack | Timeout, wrong channel, double-ack, very late ack |

**Do not increase prefetch infinitely to "clear" a backlog**: doing so can keep many unacked messages in consumer RAM/processes and prolong recovery after a crash. Benchmark throughput, memory, latency, and fairness across consumers.

## 17. Quorum Queues, Delivery Limits, and Dead-Lettering Under Real Load

**Quorum queues** use quorum-based replication to improve node fault tolerance and provide poison-message handling features depending on version/configuration, such as **delivery limit** and corresponding delivery-count metadata. However:

- Consumers must still **ACK/NACK on the right channel**; queue type does not change delivery tag rules.
- `redelivered=true` is a **boolean**, not a count of business processing attempts.
- When exceeding the delivery limit, a message may be dead-lettered or dropped depending on configuration; test and monitor the queue/DLQ.
- A message acknowledged by a consumer is not retained just because a quorum queue has multiple replicas.
- Publisher confirms, consumer idempotency, and node/replica loss recovery procedures are still needed; quorum queues **do not automatically provide exactly-once processing**.

**The DLQ also needs its own durability design.** If using dead-lettering for critical events, consider reliable dead-letter forwarding mechanisms, destination queues, persistence/replication, storage limits, and alerting when a DLX fails to route.

## 18. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| ACK as soon as callback starts | Work is not finished; a crash will lose processing | Ack after commit/completion condition |
| "Broker receiving ACK means DB committed" | The broker does not observe transactions | DB transactions and business logs |
| Using `autoAck=true` for mandatory tasks | Consumer crash can lose messages | Manual ack or appropriate framework mode |
| Confusing Spring `AUTO` with AMQP autoAck | Spring `AUTO` manages ack after listener; Spring `NONE` is broker auto-ack | Select and verify the right mode |
| Acking a tag from another channel | Tags are only valid on the consuming channel | Keep the channel owning the delivery |
| Double-acking or acking after channel closed | Tag is no longer valid | No double-ack, manage lifecycle |
| Using `multiple=true` when parallel processing out of order | Accidentally acks unprocessed deliveries | `multiple=false` or safe coordination |
| Continuous `nack(requeue=true)` | Poison message hot loop, congestion | Bounded retry/backoff/DLQ |
| Nacking without requeue when no DLX exists | Message may be discarded | Design and verify DLX/binding |
| Trusting `redelivered=false` means no duplicate | Publisher can republish the same eventId | Idempotency by business key |
| Only having publisher confirms | Does not indicate whether consumer finished | Monitor consumers, ACK, and business outcomes |
| Only checking queue `ready=0` | Messages may be `unacknowledged` or already processed | Inspect ready, unacked, ack rate, and logs |

### A Particularly Dangerous Anti-Pattern

~~~java
try {
    processPayment(message);
} catch (Exception ex) {
    logger.error("Failed", ex);
}
channel.basicAck(tag, false); // Wrong if payment still failed!
~~~

**Swallowing an exception and then ACKing** makes the broker believe the delivery succeeded even though the business logic failed. Instead, classify errors, only ACK upon success or verified duplicate, and NACK/reject per policy on failure.

## 19. Pre-Production Consumer Checklist

- [ ] Clearly define **what condition counts as completed processing**; send ACK only after that condition.
- [ ] Choose `autoAck`/Spring `AUTO`, `MANUAL`, `NONE` by actual semantics, not intuitive naming.
- [ ] ACK on the right **channel** and right `deliveryTag`; no double-ack.
- [ ] Do not use `multiple=true` for uncoordinated parallel deliveries.
- [ ] Handle crashes **after commit but before ACK** with idempotency.
- [ ] Have a stable `eventId` or business key; never use `deliveryTag` as an idempotency key.
- [ ] Have bounded retry policy, backoff, transient/permanent error classification, and DLX/DLQ.
- [ ] Test `nack(requeue=true)`, `nack(requeue=false)`, consumer crash, and redelivery in a lab environment.
- [ ] Distinguish publisher confirm/return from consumer acknowledgement.
- [ ] Have metrics for `ready`, `unacknowledged`, consumer count, ack/redelivery rate, DLQ, and processing duration.
- [ ] Set prefetch, concurrency, and timeouts according to actual capacity.
- [ ] Check queue type, persistence, quorum/replica, disk/memory alarms, and recovery plans.
- [ ] Apply least-privilege vhost/ACL, TLS when needed, protect secrets, and limit logging payloads containing PII.

## 20. Self-Assessment Questions

1. What does consumer `basicAck` tell the broker? Does the broker verify the database transaction itself?
2. Why does `channel.basicAck(tag,false)` returning normally still not constitute a separate per-ack confirmation from the broker?
3. If you ACK before sending an email and the application crashes, what can happen to the message and business work?
4. If the DB commits successfully but the RabbitMQ connection drops before the broker receives the ACK, what must the subsequent consumer do?
5. What is the difference between AMQP `autoAck=true` and Spring listener `AUTO`? Which Spring mode is close to broker auto-ack?
6. When `deliveryTag=7` on channel A, can it be used to ack a message received on channel B?
7. How can `basicAck(tag,true)` cause lost processing when deliveries finish out of order?
8. Does `nack(requeue=false)` guarantee the message enters the DLQ? Which resources need to be checked?
9. Does a publisher confirm ACK prove the consumer has processed or acked?
10. Why does `redelivered=false` not rule out that the same `eventId` was already processed previously?
11. In a Spring consumer, why should you not call `basicAck` manually when the container uses `AUTO`?
12. Design a transaction with `processed_message(consumer_name,event_id)`, order status update, and ACK; if a crash occurs after commit before ACK, what will the result be?

## 21. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): semantics of ACK/NACK, delivery tags, publisher confirms, and consumer acknowledgements.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, acknowledgement timeout, prefetch, and delivery.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue, and the `multiple` parameter.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering conditions and DLX configuration.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, replication, and poison-message handling.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure windows and recovery approaches.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.basicAck`, `basicNack`, `basicConsume`, and `Envelope`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener containers, acknowledgement modes, exception handling, and `@RabbitListener`.

### Key Takeaway

**Consumer acknowledgement is a signal sent by the consumer to RabbitMQ to confirm a delivery on the proper consuming channel; when the broker processes the ACK, the delivery can be ended and the message does not need to be redelivered from that queue due to missing confirmation.** ACK **does not prove on its own** database commit, downstream success, publisher receipt, or exactly-once business execution. For critical work, use manual ack or a Spring listener with an appropriate ACK policy, **idempotent processing and committing before ACK**, combined with bounded retry/DLQ. Distinguish consumer ACK from publisher confirm, manage `deliveryTag` on the right channel, monitor `unacknowledged`/redelivery, and test failure windows before going to production.
