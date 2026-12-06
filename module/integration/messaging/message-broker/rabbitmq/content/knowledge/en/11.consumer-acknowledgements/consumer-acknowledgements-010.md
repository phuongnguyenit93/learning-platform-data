# `unknown delivery tag`, Double Acknowledgement, and Wrong-Channel Errors

When processing messages asynchronously with RabbitMQ, consumers typically need to notify the broker **which delivery has finished processing**. In manual acknowledgement mode (*manual acknowledgements*), the application calls `basicAck`, `basicNack`, or `basicReject` with a **delivery tag** issued by RabbitMQ. These operations look straightforward, yet a common error is:

```text
PRECONDITION_FAILED - unknown delivery tag 7
```

This error can occur when the application **ACKs the same delivery twice**, uses a tag from **another channel**, ACKs after the old channel was lost and recreated, or mis-mixes automatic and manual ACK modes. RabbitMQ typically responds with **`406 PRECONDITION_FAILED` and closes the affected AMQP channel**. Worse yet, using a tag on the wrong channel **does not always raise an error**: if an unacked delivery with the same tag number happens to exist on the wrong channel, the application can accidentally acknowledge **a completely different message**.

This lesson belongs to the **Consumer Acknowledgements** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, within the scope of building asynchronous messaging systems with RabbitMQ, Java client, and Spring AMQP. It explains acknowledgement mechanics, error diagnosis, Java/Spring examples, concurrent consumer handling, retries/dead-lettering, idempotency, observability, and testing.

> **Core Rule:** A delivery must be acknowledged **strictly once, on the channel that received the delivery, while that channel remains valid**, under a consistent ACK/NACK policy. **Delivery tag is not a message ID, not a business key, and has no broker-wide meaning.**

## 1. Where Does the Delivery Tag Come From?

A publisher sends a message to an **exchange**, RabbitMQ routes via **bindings/routing keys** to one or more **queues**, and delivers each message to a subscribed consumer. Every delivery on an AMQP channel is tagged with a positive integer called a **delivery tag**.

```mermaid
flowchart LR
    P[Publisher] -->|basic.publish| EX[Exchange]
    EX -->|binding| Q[Queue: orders.jobs]
    Q -->|basic.deliver| C["Consumer on Channel A<br/>deliveryTag=17"]
    C -->|basic.ack 17 on Channel A| Q
```

Under RabbitMQ AMQP 0-9-1:

- The broker assigns **monotonically increasing delivery tags per channel** throughout that channel's lifetime.
- **Each channel has its own tag sequence**. Channel A has tags `1`, `2`, `3` and Channel B can also have tags `1`, `2`, `3`.
- `basicAck`, `basicNack`, and `basicReject` apply to **outstanding deliveries on the current channel**, carrying no channel ID for the broker to look up elsewhere.
- Tags do not identify an event across **requeue/redelivery**, across **restarts**, or between queues.
- When a new channel is created, its tag sequence has its own lifecycle; tag numbers can start over from small values.

### Distinguishing Four Easily Confused Identifiers

| Identifier | Issued by / stored where | Scope | Used to ACK? |
| --- | --- | --- | --- |
| `deliveryTag` | RabbitMQ per delivery | **One AMQP channel** | **Yes**, on the exact channel that received the delivery |
| `consumerTag` | Broker/client on `basic.consume` | Consumer registration within channel | **No**; used to manage `basic.cancel` |
| `messageId` | Publisher-set in message properties | Application contract, depending on source reliability | No; can be used for reconciliation |
| `eventId`/`orderId` | Business application | Across publish, retry, and redelivery when kept stable | No; used for idempotency/tracing |

For example, a publisher sends `eventId=evt-42`. First the consumer sees `deliveryTag=9` on Channel A; after Channel A closes, the same message may be redelivered with `deliveryTag=1` on Channel B. Having a different tag **does not mean a different business message**; conversely, two deliveries with tag `1` on two channels **do not mean the same message**.

### ACK Differs from Publisher Confirm

| Signal | What it confirms | Protocol direction | Which tag/number? |
| --- | --- | --- | --- |
| **Publisher confirm** | Broker handled one publish per corresponding guarantees | Broker → publisher | Publish sequence number on **publishing channel** |
| **Consumer acknowledgement** | Consumer confirms delivery processed per application policy | Consumer → broker | **Delivery tag on consuming channel** |

Never take a publisher confirm sequence number to call `basicAck` for a consumer. Likewise, never infer that a publisher confirm ACK means the consumer finished processing. The two stages operate independently.

## 2. When Does RabbitMQ Report `unknown delivery tag`?

If RabbitMQ receives an ACK/NACK/reject with a tag invalid within the **set of unsettled deliveries on the command-sending channel**, the broker cannot locate the delivery to settle. A typical response:

```text
channel error; protocol method: #method<channel.close>
(reply-code=406, reply-text=PRECONDITION_FAILED -
unknown delivery tag 7, class-id=60, method-id=80)
```

Log formatting, `class-id`, and `method-id` can vary by invoked API and broker version; do not write handlers depending on exact character-for-character log strings. What matters is the **channel-level protocol exception**:

1. The broker sends `channel.close` with error `406 PRECONDITION_FAILED`.
2. **That channel is closed** and can no longer be used to ACK, consume, or publish.
3. The TCP/AMQP connection may stay open and **other channels continue working**.
4. Unacked deliveries on the closed channel **can be requeued/redelivered if the queue still exists and mechanics allow**.
5. The application must fix the **cause of the invalid ACK**, not merely open a new channel and repeat the bug.

### Three Things You Should **Not** Infer from the Error

- **The queue was not automatically deleted.** A `406` on a channel does not mean exchanges, queues, or bindings vanished.
- **It is not a publisher confirm NACK.** This is a **consumer delivery** confirmation error, not a publish outcome signal.
- **It is not standalone proof that messages were lost.** If the durable queue remains and unacked deliveries were requeued, messages can be redelivered; however, business effects executed prior to the error might repeat.

## 3. Situations That Cause Invalid ACKs

| Situation | Broken call | Typical consequence | Fix |
| --- | --- | --- | --- |
| **Double ACK** | `basicAck(tag, false)` then `basicAck(tag, false)` | Second call triggers unknown tag, closes channel | Single decision point for ACK/NACK |
| ACK then NACK | `basicAck(tag, false)` then `basicNack(tag, false, true)` | Tag already settled; second command invalid | Remove overlapping error-handling logic |
| NACK/reject then ACK | `basicReject(tag, false)` then `basicAck(tag, false)` | Tag no longer outstanding | Return immediately after one terminal decision |
| **ACK on another channel** | Received on A, called `B.basicAck(tag, false)` | `406` **or wrongly confirms a delivery on B** | Keep the `(channel, deliveryTag)` pair together |
| ACK after reconnect | Using old channel's tag on new channel | `406` or wrongly ACKs a delivery with the same tag number | Never pass delivery tags across channel generations |
| **Mixing auto ACK and manual ACK** | Consume `autoAck=true` yet still call `basicAck` | Broker already treated delivery as settled on send | Choose strictly one ACK mode |
| Spring `AUTO` yet listener calls `basicAck` | Spring container auto-ACKs when method succeeds | Double ACK or race, possibly `406` | Use `MANUAL` if app ACKs itself |
| Uncoordinated `multiple=true` | Batch-ACKs lower tags, then another handler ACKs again | Duplicate ACK or premature ACK | Default `multiple=false`; synchronize batch ACKs |
| ACKing a number that isn't delivery tag | Passing message ID, index, or custom counter | Tag does not exist on channel | Read from `getEnvelope().getDeliveryTag()` |
| Same channel for async tasks without lifecycle tracking | Callback arrives after channel close/recovery | Unknown tag/`AlreadyClosedException` or duplicate run | Enforce channel ownership and generation guard |

### 3.1. Double ACK: A Tiny Bug in Code

```java
long tag = delivery.getEnvelope().getDeliveryTag();

channel.basicAck(tag, false); // First ACK: valid
channel.basicAck(tag, false); // Second ACK: bug
```

After the first ACK succeeds, the tag is no longer in the channel's unacknowledged set. The second call does not make it "safer"; it causes a **protocol error and closes the channel**.

Often the two calls are not right next to each other as above, but happen because two places have permission to ACK:

```java
try {
    processMessage(message);
    channel.basicAck(tag, false);      // Success branch
} finally {
    channel.basicAck(tag, false);      // ❌ ACKs again even on success
}
```

Never place ACK inside `finally` when logic already ACKs/NACKs in other branches. `finally` is meant for **closing application resources**, not "making sure" a delivery is confirmed without classifying the business outcome.

### 3.2. ACKing and Still Entering the Error Branch

A subtle bug occurs when a `try` block wraps **both business processing and the ACK command**:

```java
try {
    processMessage(message);       // May have committed DB
    channel.basicAck(tag, false);   // May fail due to network/channel
} catch (Exception exception) {
    channel.basicNack(tag, false, true); // ❌ Unknown whether ACK reached broker
}
```

If `basicAck` already reached the broker yet the client hit an error afterward, the subsequent `basicNack` becomes a second command for the same tag. If the channel closed, NACK cannot execute either. A safer approach is **separating business `try/catch` from ACK** and treating ACK errors as **uncertain outcomes**, letting redelivery/idempotency resolve them.

### 3.3. Wrong Channel: Sometimes More Dangerous Than a 406

```text
Channel A: deliveryTag=1 -> eventId=evt-order-100  (unacked)
Channel B: deliveryTag=1 -> eventId=evt-order-200  (unacked)

Handler A: B.basicAck(1, false)   <-- WRONG CHANNEL
```

The broker sees an outstanding delivery with tag `1` on **Channel B**, so the call can confirm **`evt-order-200`**, even though the handler only processed `evt-order-100`. No `unknown delivery tag` warns you here. The delivery on A remains unacked, while B was ACKed **prematurely or for the wrong item**.

If Channel B has no outstanding delivery with tag `1`, RabbitMQ normally reports `406 unknown delivery tag`. Therefore, **never treat "no 406 error seen" as proof that ACK used the right channel**.

### 3.4. Channel Recreated After Failure

```text
T0: Channel A receives deliveryTag=8, eventId=evt-42.
T1: Async handler is processing evt-42.
T2: Channel A closes, connection recovers, creates Channel B.
T3: Old callback calls Channel B.basicAck(8, false).
```

Tag `8` belongs to Channel A and **must not be used on B**. If B has no tag `8`, `406` occurs; if B already has tag `8`, it can accidentally ACK another delivery. Handlers must keep the **exact source channel**, check that the channel generation is still active, and accept that work might finish without the ACK reaching the broker; the new consumer needs **idempotency** when the event is redelivered.

## 4. `basicAck`, `basicNack`, `basicReject`, and the `multiple` Parameter

| Method | Meaning | Supports `multiple`? | Notes |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | ACK **one** outstanding delivery | Yes (`true` ACKs multiple) | Standard safe pattern for independent processing |
| `basicAck(tag, true)` | ACK outstanding deliveries **up to and including tag** on channel | Yes | Do not use if earlier deliveries haven't finished |
| `basicNack(tag, false, requeue)` | NACK **one** delivery | Yes | `requeue=true` requests return; `false` may dead-letter or drop |
| `basicNack(tag, true, requeue)` | NACK multiple deliveries up to tag | Yes | Can impact other in-flight items |
| `basicReject(tag, requeue)` | Reject **one** delivery | No | No bulk mode |

**`multiple=true` does not mean "ACK only the deliveries that finished."** It applies to a **range of delivery tags** on the channel. If message tag `10` finishes before running tags `8` and `9`, calling `basicAck(10, true)` can ACK **deliveries 8 and 9 too even though their business work is incomplete**.

With `basicNack(..., requeue=false)`, messages can route to a **dead-letter exchange (DLX)** if configured; otherwise they can be discarded. DLX is not an automatic safety net for buggy ACK code.

### Why Is Bulk ACK Error-Prone in Parallel Processing?

```text
Channel A receives: tag=21, 22, 23, 24

Worker 1 handles tag=21: finished, basicAck(21, false)
Worker 2 handles tag=22: still running
Worker 3 handles tag=23: finished, basicAck(23, true)   ❌

Dangerous outcome:
- Tag 22 can be ACKed before Worker 2 finishes.
- Tag 23 is ACKed, though the intent was only to confirm 23.
- When Worker 2 later ACKs 22: tag already settled, possible 406.
```

This is a **concurrency logic bug**, not RabbitMQ "delivering duplicate messages." With multiple parallel workers, the default choice is **`multiple=false`**, acknowledging each delivery independently through a safe channel-coordination mechanism.

### When Does `multiple=true` Make Sense?

When a single flow on a channel processes **strictly in order** and proves every delivery in a prefix succeeded, batch ACKs can reduce frame count. For example, a single-threaded consumer processes tags 1 through 100 sequentially and ACKs after every 10 deliveries.

Even then, ensure no other branch already ACKed/NACKed/rejected a tag inside that range in conflict, and no callbacks remain in flight. Batch ACKing is a **conditional optimization**, never a fix for `unknown delivery tag`.

## 5. Every Delivery Must Pass Through Exactly One Terminal Decision

To reduce bugs, design an **acknowledgement state machine** per delivery:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: basic.deliver(channel, tag)
    RECEIVED --> PROCESSING: Start handler
    PROCESSING --> BUSINESS_SUCCESS: Business commit succeeded
    PROCESSING --> BUSINESS_FAILED: Handler failed
    BUSINESS_SUCCESS --> ACK_REQUESTED: Send basic.ack(tag, false)
    BUSINESS_FAILED --> NACK_REQUESTED: Reject/Nack per policy
    ACK_REQUESTED --> DONE: ACK processed
    NACK_REQUESTED --> DONE: NACK/Reject processed
    ACK_REQUESTED --> UNKNOWN: Channel/connection error
    NACK_REQUESTED --> UNKNOWN: Channel/connection error
    PROCESSING --> UNKNOWN: Channel closed mid-processing
```

`DONE` here describes **consumer-side delivery settlement state with valid evidence**. AMQP consumer acknowledgements have no separate "ack of ack" message letting the app always know the broker received ACK. If TCP/channel fails right after sending ACK, the outcome is uncertain and the message may be redelivered.

**Design invariant:** only one component decides one final outcome (`ACK`, `NACK`, or `REJECT`) per `(channel generation, deliveryTag)` pair. Once a terminal action has been requested, **never retry another action on the same tag** merely because I/O reported an uncertain failure.

### Auditable Pseudocode

```text
onDelivery(channel, delivery):
  tag = delivery.deliveryTag
  try:
      processIdempotently(delivery.eventId, delivery.payload)
  catch permanentInvalidPayload:
      requestRejectOnce(channel, tag, requeue=false)
      return
  catch retryableBusinessError:
      scheduleRetryOrDeadLetterOnce(channel, tag)
      return

  requestAckOnce(channel, tag, multiple=false)

onAckTransportError:
  recordUnknownOutcome(eventId, channelGeneration, tag)
  do not nack same tag "just in case"
  let redelivery + idempotency handle uncertainty
```

If `processIdempotently` commits to the DB and then the ACK is lost, **the same message can come back**. `eventId` and durable business state distinguish "already processed successfully" from "needs first-time processing."

## 6. RabbitMQ Java Client Example: One-Time ACK on the Right Channel

The Java client sample below maintains **one consuming channel**, enables manual acknowledgement (`autoAck=false`), and uses the **delivery tag from that exact channel's callback**. The handler runs sequentially inside the callback to focus on ACK safety; high-throughput systems can scale via separate channels/consumers or an ACK serialization mechanism for async work.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class SafeManualAckConsumer {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("orders-worker/manual-ack");
             Channel channel = connection.createChannel()) {

            channel.basicQos(16); // Cap unacked deliveries.
            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String messageId = delivery.getProperties().getMessageId();

                try {
                    String payload = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);

                    // Replace with transactional/idempotent business logic.
                    processOnce(messageId, payload);
                } catch (InvalidPayloadException badPayload) {
                    // Reject without requeue only when DLX/quarantine exists.
                    channel.basicReject(tag, false);
                    return;
                } catch (Exception processingFailure) {
                    // Needs DLX + backoff retry; without DLX,
                    // requeue=false can discard the message.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // ACK sits OUTSIDE business-processing catch:
                // an ACK error must not turn into a NACK for same tag.
                channel.basicAck(tag, false);
            };

            channel.basicConsume(
                    "orders.jobs", false, onDelivery,
                    consumerTag -> System.err.println(
                            "Consumer cancelled by broker: " + consumerTag));

            // In real services, lifecycle manager orchestrates shutdown.
            new CountDownLatch(1).await();
        }
    }

    private static void processOnce(String messageId, String payload)
            throws InvalidPayloadException {
        if (payload.isBlank()) {
            throw new InvalidPayloadException("Empty message");
        }
        System.out.println("Process " + messageId);
    }

    private static class InvalidPayloadException extends Exception {
        InvalidPayloadException(String message) { super(message); }
    }
}
```

**Reading the snippet accurately:**

1. `basicConsume("orders.jobs", false, ...)` uses **manual ACK**, not `autoAck=true`.
2. `tag` comes from the **delivery envelope on the consuming channel**. Every ACK/NACK branch uses that same `channel` variable.
3. On business success, `basicAck(tag, false)` runs **once**. Error branches reject/nack and **`return`**, never falling through to ACK.
4. Exceptions from `basicAck` stay **outside** the business `try/catch`, avoiding accidental NACK after an ACK that may already have reached the broker.
5. `basicQos(16)` caps outstanding unacked deliveries within QoS scope for the consumer/channel. It does not guarantee each message is processed only once.

This example requires **bounded shutdown, credentials/TLS, retry policy/DLX, error handler, database transactions, and health checks** before real use. `processOnce` is only a placeholder with **no durable idempotency**. `basicNack(..., requeue=false)` in the example **will drop messages from the main queue** if no DLX/retry path is configured; never copy that into production without error handling.

### Never ACK Immediately Upon Receiving

The following code often gives the illusion of great throughput yet lacks processing guarantees:

```java
DeliverCallback wrong = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    channel.basicAck(tag, false); // ❌ ACK before executing business work.
    processOrder(delivery.getBody()); // On crash, broker won't redeliver.
};
```

Once ACKed, RabbitMQ removes the delivery from unacknowledged tracking. If the handler subsequently fails, the broker cannot rely on ACK to recover work. Only ACK after the **intended business effect** committed or a durable processing intent was stored.

## 7. Working Asynchronously: Never Separate Tag from Channel

Consumers often want to receive messages fast and dispatch work to an `ExecutorService`. The problem is that tasks can complete **out of order** and the channel may close/recreate before a task returns.

### Dangerous Pattern: Using a Global Channel Reference

```java
// Reassigned on reconnect.
volatile Channel currentChannel;

DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    executor.submit(() -> {
        processOrder(delivery.getBody());
        currentChannel.basicAck(tag, false); // ❌ Might be the NEW channel.
    });
};
```

After reconnect, `currentChannel` can point to a different channel. The old task ACKs an old channel's tag on the new channel: **unknown delivery tag error or wrongly ACKing another message**.

### Safe Coordination Principles

An asynchronous implementation should:

1. Capture the **exact channel reference that received the delivery**, along with a distinct **generation ID** per channel creation.
2. Bump generation on channel shutdown/recovery; old callbacks must never issue ACKs on a new channel.
3. Funnel ACK/NACK through a **single coordination point** per channel to avoid uncoordinated concurrent channel access.
4. Default to `multiple=false`. Bulk ACK only with a verified **completed-prefix** algorithm and zero double-ACKs.
5. Cap concurrent tasks and unacked deliveries via prefetch/backpressure; avoid unbounded queuing of tags in RAM.
6. When the channel closes, treat delivery outcomes as **unknown at the broker**; rely on redelivery and idempotency rather than carrying old tags to a new channel.

Pseudocode for a **channel-generation** coordinator:

```text
generation = newGeneration()
channel = openConsumerChannel()
ackCoordinator = createSerializedCoordinator(channel, generation)

onDelivery(delivery):
  tag = delivery.deliveryTag
  capturedGeneration = generation
  submitBusinessWork(
      onSuccess: ackCoordinator.enqueue(ACK, tag, capturedGeneration),
      onFailure: ackCoordinator.enqueue(NACK, tag, capturedGeneration))

ackCoordinator.process(action):
  if action.generation != generation or not channel.isOpen():
      recordUncertainOutcome(action)
      return
  if action already terminal for this delivery:
      reject duplicate locally and log programming defect
      return
  if action.type == ACK:  channel.basicAck(action.tag, false)
  if action.type == NACK: channel.basicNack(action.tag, false, false)
```

This is **design pseudocode**, not standalone Java client code. The coordinator must handle transactions, callback failures, shutdown mid-task, and state updates by event ID. Generation checks only reduce mis-sends: races with broker channel closure still happen, so **never treat an `isOpen()` check as proof an ACK reached the broker**.

### Sharing a Channel Across Multiple Consumers

One AMQP channel can hold multiple consumer registrations, yet **delivery tags still belong to the whole channel**, not per consumer tag. If consumers A and B share a channel:

```text
Channel C:
  Consumer A receives tag=31
  Consumer B receives tag=32
  Consumer A receives tag=33
```

If A calls `basicAck(33, true)` while B has not finished tag `32`, RabbitMQ can ACK **B's delivery too**. Thus `multiple=true` is especially hazardous when multiple consumers/workers share one channel; use `multiple=false` or strictly manage the channel-wide prefix.

## 8. Spring AMQP: `AUTO`, `MANUAL`, and `NONE` Are Not the Same

In Spring AMQP, listener containers (such as `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`) coordinate receiving and acknowledging deliveries. `AcknowledgeMode` is a **Spring property**, distinct from the RabbitMQ Java client's `autoAck` boolean.

| Spring `AcknowledgeMode` | Who ACKs delivery? | Should application call `channel.basicAck`? |
| --- | --- | --- |
| `AUTO` | Listener container ACKs after listener finishes cleanly; handles errors per config | **No**. High risk of double ACK if called manually |
| `MANUAL` | **Application code** decides ACK/NACK/REJECT | **Yes**, must use right channel/tag and cover all branches |
| `NONE` | Uses AMQP automatic acknowledgement (*noAck*) | **No**. Broker considers delivery settled under this mode |

**Common pitfall:** Spring's `AcknowledgeMode.AUTO` is **not AMQP `autoAck=true`**. With Spring `AUTO`, the container normally uses manual protocol acknowledgement after the listener succeeds; `NONE` is what disables broker-side manual ACKs.

### 8.1. Wrong: `@RabbitListener` in AUTO Yet Manually ACKing

```java
// Listener container configured in AcknowledgeMode.AUTO.
@RabbitListener(queues = "orders.jobs")
public void onOrder(Message message, Channel channel) throws IOException {
    processOrder(message.getBody());
    channel.basicAck(
            message.getMessageProperties().getDeliveryTag(), false); // ❌
}
```

When the method returns, the container in `AUTO` can **ACK a second time**. That is **double acknowledgement**. Another variant: application explicitly NACKs and returns normally, then the container sends ACK anyway; still two decisions on the same delivery.

**Fix:** choose one of two options:

- Let the `AUTO` container manage ACK: **remove all manual `basicAck/basicNack` calls** and rely on framework exceptions/error handlers/retries.
- Switch the container to `MANUAL`: listener code takes **sole responsibility** for all ACK/NACKs, including error paths and async work.

### 8.2. Deliberate MANUAL Configuration

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualAckConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory manualAckListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

`ConcurrentConsumers` and `prefetch` are **illustrative values**; pick based on downstream latency, RAM, connection/channel count, and ordering requirements. In Spring Boot, ensure the listener explicitly references this bean via `containerFactory` rather than assuming every listener uses it automatically.

### 8.3. Listener Using the Exact Channel Supplied by the Container

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderListener {
    private final OrderProcessingService service;

    public ManualOrderListener(OrderProcessingService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.jobs",
            containerFactory = "manualAckListenerContainerFactory")
    public void onOrder(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            service.processOnce(eventId, message.getBody());
        } catch (IllegalArgumentException invalidPayload) {
            // Needs DLQ/quarantine to avoid silently dropping data.
            channel.basicReject(tag, false);
            return;
        } catch (Exception processingFailure) {
            // Route to DLX/bounded retry if topology is configured.
            channel.basicNack(tag, false, false);
            return;
        }

        // Kept outside business-processing catch.
        channel.basicAck(tag, false);
    }
}
```

`OrderProcessingService` is a business component **you must implement**. `processOnce` must handle idempotency and transaction boundaries; throwing `IllegalArgumentException` only illustrates clear payload errors, not a full production error-classification policy.

Notes:

1. The listener receives the **current `Channel`** from the container; never look up an unrelated global `Channel` bean/field to ACK.
2. Read the **delivery tag from that invocation's `Message`**, never a custom counter.
3. Error branches `return`; the success branch ACKs once. **Never put ACK in `finally`.**
4. When `basicAck` throws `IOException`, the outcome is uncertain; never NACK that tag in a catch-all. Idempotency must absorb redeliveries.
5. `requeue=false` is suitable only if DLX/retry/quarantine is designed. Without it, messages can be discarded; immediate `requeue=true` risks hot loops.
6. If a listener runs asynchronously and returns before business logic finishes, use proper async ACK/lifecycle APIs. Never switch to `@Async void` while keeping `AUTO` assuming the container waits for background work.

### 8.4. Impact of Retry Interceptors, Error Handlers, and Transactions

A listener can be wrapped by several layers:

```text
RabbitMQ delivery
    |
    v
Spring listener container (ACK mode)
    |
    +--> Advice / retry interceptor
    |
    +--> @RabbitListener handler
    |
    +--> Error handler / recoverer
    |
    v
Container decides ACK/NACK if in AUTO
```

If `MANUAL` code ACKs once, and an advice/recoverer or another callback tries to ACK/NACK the same tag again, errors still happen. Establish clear **ACK ownership**:

- With `AUTO`, let the **container/retry/error handler** control delivery outcomes; handlers only express success/failure via clean return or exceptions per contract.
- With `MANUAL`, the application owns terminal points; verify retry interceptors and error handlers do not emit conflicting ACK/NACKs.
- If the container uses channel transactions, inspect interactions between `tx.commit`, rollbacks, ACKs, and database transactions. Never assume AMQP transactions form a distributed transaction with the database.

When changing `AcknowledgeMode` in production, test success, retryable failure, poison message, and shutdown so no branch forgets to ACK and drives `messages_unacknowledged` up indefinitely.

## 9. Channels and Delivery Tags After Recovery, Cancel, and Shutdown

`unknown delivery tag` errors frequently appear right after a **rolling deployment**, reconnect, or concurrency change. The root cause is usually an async processing thread holding a reference/tag from an **old channel generation**.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant A as Channel A / old consumer
    participant W as Business worker
    participant C as Channel B / new consumer
    B->>A: basic.deliver(evt-42, tag=12)
    A->>W: Process evt-42
    Note over A: Connection fails, Channel A closes
    B->>C: basic.deliver(evt-42, tag=1) (redelivery)
    C->>W: Reprocess, check eventId
    W-->>A: ACK tag 12 on A (channel closed)
    W-->>C: ACK tag 1 on C after processing/idempotency
```

A **closed Channel A** cannot be reused; calling methods on it causes the Java client to throw `AlreadyClosedException` or similar. Silently **replacing A with B** while still using old tag `12` is a wrong-channel bug, causing `406` or wrong-message ACK.

### Does Broker Consumer Cancellation Immediately Invalidate All Delivery Tags?

**Not necessarily.** When a registration is cancelled by the broker (`basic.cancel`) while the channel stays open, previously delivered messages may still require ACK/NACK and can be settled under the channel/queue lifecycle. Never conclude "if the consumer was cancelled, ACKing any prior tag is always invalid." Distinguish:

- **Consumer registration cancelled:** no new deliveries arrive on that registration; check outstanding deliveries and whether the channel is still open.
- **Channel closed:** cannot ACK on that channel; unacked items can be requeued while the queue exists.
- **Queue deleted:** deliveries/messages in the old queue may be gone; creating a new queue does not restore old messages.

With Spring listener containers, let the framework coordinate shutdown/recovery rather than re-subscribing manually and passing old tags to a new channel. With Java client automatic recovery, still ensure stale business callbacks cannot touch a replaced channel.

### `redelivered` Is Not an Idempotency Key

The `redelivered` flag on a delivery can hint that a message was delivered before, yet **does not replace a durable `eventId`**. For example, a publisher resending an event after a lost confirm creates a brand-new message that can have `redelivered=false` even though business work ran previously. Idempotency must be decided by business key/event ID and durable persisted state.

## 10. Reading Logs and Isolating `unknown delivery tag` Errors

Good logs must correlate the **channel error** with the **delivery handled in code**. Do not rely solely on tag numbers because those repeat across channels and connections.

### 10.1. Required Fields

| Field | Example | Purpose |
| --- | --- | --- |
| Application instance / pod | `orders-worker-07` | Identify failing instance |
| Client-provided connection name | `orders-worker-07/consumer` | Locate connection in RabbitMQ Management |
| Vhost / queue / consumer tag | `/orders`, `orders.jobs`, `ctag-19` | Pinpoint consumer/queue |
| Channel identity / generation | `channelNumber=3`, `generation=12` | Prove which generation owns the tag |
| Delivery tag / event ID | `tag=42`, `evt-1008` | Link delivery to business event |
| ACK mode | `MANUAL`, `autoAck=false` | Spot mixed ACK modes |
| Requested terminal decision | `ACK`, `NACK`, `REJECT` | Find duplicate or out-of-order ACK/NACK |
| Thread / callback origin | `listener-2`, `async-worker-7` | Identify parallel processing races |
| Reply code, reason | `406`, `unknown delivery tag 42` | Confirm channel-level protocol exception |
| Timestamp and deployment revision | timestamp, build version | Correlate with rolling deploys/recovery |

**Minimalist, sensitive-data-free** application log example:

```text
INFO delivery-received queue=orders.jobs channelGen=12 channelNo=3
     tag=42 eventId=evt-1008 thread=listener-2
INFO business-commit eventId=evt-1008 result=SUCCESS
INFO delivery-terminal-request channelGen=12 tag=42 action=ACK
WARN duplicate-terminal-request channelGen=12 tag=42 action=ACK
ERROR rabbitmq-channel-closed replyCode=406
     reason="PRECONDITION_FAILED - unknown delivery tag 42"
```

These are **illustrative logs**, not lines RabbitMQ automatically prints for `duplicate-terminal-request`. Applications should instrument a **local acknowledgement decision registry** in debug environments when hunting hard-to-reproduce races. Never log raw message bodies, passwords, secrets, or personal data just to trace an ACK tag.

### 10.2. Capturing Channel Closure Events in Java

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ShutdownSignalException;

channel.addShutdownListener((ShutdownSignalException signal) -> {
    Object reason = signal.getReason();
    if (reason instanceof AMQP.Channel.Close close) {
        System.err.printf(
                "AMQP channel closed replyCode=%d replyText=%s%n",
                close.getReplyCode(), close.getReplyText());
    } else {
        System.err.println("Channel shutdown: " + signal);
    }
});
```

**Usage:** attach the listener when creating the channel, tagged with generation/connection name from its owner. If `replyCode=406` and the reason mentions `unknown delivery tag`, inspect ACK/NACK code paths rather than immediately deleting queues or resetting the cluster. `ShutdownListener` runs on the library's callback thread, so only record metrics/emit events to a coordinator; never run lengthy diagnostics directly inside the callback.

### 10.3. Inspecting with RabbitMQ CLI

In environments with access, e.g., vhost `/orders`:

```bash
# Backlog and unacked deliveries per queue.
rabbitmqctl list_queues -p /orders \
  name consumers messages_ready messages_unacknowledged

# Consumer and unacked count per channel.
rabbitmqctl list_channels connection number consumer_count \
  messages_unacknowledged

# Is connection still open after channel error?
rabbitmqctl list_connections name user vhost state
```

Backslash `\` line continuations follow POSIX shell syntax; in PowerShell, put each command on a single line. Verify field names against the deployed RabbitMQ version. **A closed channel may no longer appear in `list_channels`**; diagnosing wrong tags requires app and broker logs around the incident time, not just a post-incident CLI snapshot.

### 10.4. Using RabbitMQ Management

In **RabbitMQ Management UI**, select the proper vhost/queue/connection to inspect:

- Do the channel and connection still exist?
- Did consumer count drop unexpectedly right after a channel exception?
- Did `messages_unacknowledged` drop because the channel closed while `messages_ready` rose from redelivery?
- Is there an elevated redelivery rate or consumers repeatedly reconnecting?
- Is the queue classic/quorum, and are there leader/quorum issues?

Do not assume **every** `ready`/`unacked` shift stems from a wrong tag; metrics also reflect other consumers, TTL, policies, and ingress/egress rates. Use timestamps and event IDs to correlate.

## 11. Remediation Runbook by Root Cause

When detecting `PRECONDITION_FAILED - unknown delivery tag`, prioritize **stopping recurrence** and preserving business data.

```mermaid
flowchart TD
    A["406 unknown delivery tag"] --> B[Collect channel, tag, eventId, thread, ACK mode logs]
    B --> C{Consumer managed by Spring?}
    C -->|Yes| D{ACK mode?}
    D -->|AUTO/NONE| E[Remove manual ACK/NACK or choose MANUAL]
    D -->|MANUAL| F[Audit handler, retry advice, and ACK paths]
    C -->|No| G[Check Java client autoAck and channel reference]
    E --> H[Check double decision, async race, reconnect]
    F --> H
    G --> H
    H --> I[Fix logic, open new channel via valid lifecycle]
    I --> J[Verify redelivery and idempotency]
    J --> K[Monitor unacked, 406, consumer stability]
```

### Incident Handling Sequence

1. **Identify scope:** which service, queue, and build hit the channel error? Is the connection alive? Did the closed channel host multiple consumers?
2. **Stop the error loop:** if the service keeps opening channels → bad ACK → closing channels, curb restart/recovery loops; temporarily reduce concurrency or roll back the faulty build.
3. **Confirm ACK mode:** Java `autoAck` true/false; Spring `AUTO`/`MANUAL`/`NONE`; verify actual container configuration, not just annotations.
4. **Trace all ACK paths:** success, catch, finally, retry interceptor, `CompletableFuture`, timeout callbacks, and shutdown handlers. Find cases where the same `(channel generation, tag)` gets more than one terminal action.
5. **Find wrong-channel usage:** where does the `Channel` object come from? Is a `volatile currentChannel` changing on reconnect? Shared across handlers/threads? Is each tag bound to its source channel?
6. **Check bulk ACK:** where is `multiple=true` used? Are workers completing out of order or sharing a channel with unfinished consumers?
7. **Fix code and test reproduction** on a test vhost, especially the case where two channels have identical tag numbers (no 406 error yet still wrong ACK).
8. **Recover channel/consumer** through a reliable lifecycle without reusing closed channels. Watch consumer count and backlog.
9. **Reconcile business effects** from the source of truth; unacked messages may redeliver, requiring idempotency.
10. **Monitor post-deploy:** channel exception rates, redeliveries, ACK/NACK, and backlog; add a regression test for the fixed bug.

### What Not to Do

Never run `queuePurge`, `queueDelete`, or delete/redeclare exchanges to "fix" unknown tag errors: the bug lives in the **consumer's ACK protocol handling**, and deleting data worsens the incident. Never flip on AMQP autoAck just to silence `406` errors if business logic requires crash recovery.

## 12. Retry Policy, DLX, and Idempotency After a Channel Exception

One wrong ACK can trigger a chain reaction:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Channel A / consumer
    participant DB as Database
    participant N as Channel B / new consumer
    Q->>C: Deliver evt-42, tag=9
    C->>DB: Commit processing evt-42
    C->>Q: basic.ack(9)
    C->>Q: second basic.ack(9)
    Q-->>C: 406 unknown delivery tag, closes channel
    Note over Q: Other unacked deliveries may be redelivered
    Q->>N: Deliver evt-43, new tag=1
    N->>DB: Check if evt-43 already processed
    N->>Q: basic.ack(1) after processing/idempotency
```

Because RabbitMQ supports **at-least-once under proper deployment conditions**, consumers must tolerate messages being reprocessed when ACK is not reliably confirmed. To avoid doubling business effects, use transactional idempotency:

```sql
-- PostgreSQL example, conceptual; requires business transaction.
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', 'evt-42')
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Execute balance/business state update ONLY
-- if INSERT actually added a new row.
-- The update must share the same transaction as the processed marker.

COMMIT;
-- Only after commit succeeds, ACK delivery on the source channel.
```

You must have a **unique constraint `(consumer_group, event_id)`** and inspect row count/`RETURNING` to identify new events. The SQL is illustrative; never run business work outside the transaction and record the duplicate marker afterward, as a crash window would duplicate effects. For external-service side effects (transfers/emails), use idempotency keys or outbox/reconciliation at the target.

### Invalid ACK Differs from Processing Errors Needing Dead-Lettering

- **Payload/handler errors:** can use `basicReject`/`basicNack` per policy to enter retry or DLQ.
- **`unknown delivery tag` errors:** the broker closes the channel due to an invalid settlement command; not a normal dead-letter trigger and **does not guarantee** unacked deliveries move to a DLQ.
- **Message wrongly ACKed on another channel:** it may not redeliver at all; RabbitMQ believes the consumer confirmed delivery. Business monitoring and reconciliation are required to spot processing gaps.
- **Channel lost before ACK:** unacked deliveries can requeue while the queue exists; the app must be idempotent.

With quorum queues, delivery limits and dead-letter policies can affect requeuing/redelivery of repeatedly failing messages. That does not change the rule that **deliveryTag is valid only on the source channel**. Invalid ACK handling cannot be fixed by raising retry limits or extending TTL.

## 13. Controlled Error Reproduction Labs

The following exercises **intentionally trigger protocol errors**; run them strictly on **development/test** RabbitMQ, an isolated vhost, and queues without real user messages. Prepare Java client, RabbitMQ Management UI, and permissions to create exchanges/queues/bindings in the test vhost. Each exercise should open a fresh connection/channel or clean session; never reuse a `406`-closed channel for the next lab.

### Lab A — Reproducing Double ACK

1. Create test queue `lab.ack.double` and publish a message with `eventId=lab-double-01`.
2. Register a consumer with `autoAck=false`.
3. On receiving the delivery, save `tag = delivery.getEnvelope().getDeliveryTag()` and call `basicAck(tag, false)`.
4. Intentionally call `basicAck(tag, false)` a **second time** on the same channel.
5. Observe the channel shutdown signal/logs: expect **`406 PRECONDITION_FAILED - unknown delivery tag ...`**.
6. Verify the connection may stay open while the errored channel is unusable; fix the code to ACK strictly once.

**What to explain:** two ACKs do not create "exactly-once." The second command references a tag that is no longer outstanding.

### Lab B — ACK Then NACK in a Broken Error-Handling Path

1. Create a test handler that runs mock business logic and ACKs.
2. Throw an exception **after** ACK so a broad catch calls `basicNack(tag, false, true)`.
3. Observe the channel exception and check which messages were ACKed or redelivered.
4. Refactor: wrap **only business processing** in the catch, returning after NACK/REJECT; keep ACK outside the catch.
5. Repeat to verify there is no second terminal action for one tag.

**What to explain:** catching errors around an ACK call cannot blindly turn every error into a NACK for the same tag.

### Lab C — Wrong Channel Without a `406` Error

This experiment is crucial because it exposes **silent wrong acknowledgement**:

1. Open Channel A and Channel B on the same test connection.
2. Have A receive an unacked delivery with tag `1`, and B receive a **different** unacked delivery also with tag `1`.
3. Inside A's handler, **intentionally call** `B.basicAck(1, false)` instead of `A.basicAck(1, false)`.
4. Observe that B loses its outstanding delivery because tag `1` on B is valid; A still holds its unacked delivery.
5. Record both `eventId`s and check business state to see B was acknowledged **without ever being processed**.
6. Fix the code to keep `(Channel A, tag=1)` and `(Channel B, tag=1)` as **two independent pairs**; never use a global channel field.

**What to explain:** testing only for `406` is insufficient. Wrong-channel bugs can silently lose business work **with zero protocol errors**.

### Lab D — `multiple=true` in Parallel Processing

1. On one channel, receive three deliveries tags `1`, `2`, `3`; keep tag `2`'s task unfinished.
2. Finish tag `1` and tag `3` first.
3. Intentionally call `basicAck(3, true)` while tag `2` is still running.
4. Observe that tag `2` can be acknowledged prematurely because it falls within `multiple=true`.
5. When tag `2`'s task finishes and attempts to ACK as well, a `406` error can occur.
6. Switch to `basicAck(tag, false)` per delivery and a per-channel ACK coordinator; repeat to verify no early ACKs happen.

**What to explain:** bulk ACK follows **tag order**, not **task completion order**.

### Lab E — Spring `AUTO` Plus Manual ACK

1. In a Spring Boot test, create a `@RabbitListener` with container `AcknowledgeMode.AUTO`.
2. Inside the handler, intentionally call `channel.basicAck(tag, false)` before returning.
3. Observe the container attempting a second ACK and triggering `406`; measure channel exceptions.
4. Fix option 1: remove manual ACK, keep Spring `AUTO`.
5. Fix option 2: switch container to `MANUAL` and write explicit ACK/NACK branches.
6. Test success, handler exceptions, and returned messages so no branch misses settlement.

**What to explain:** Spring `AUTO` means container-managed ACK; the application must not share ACK ownership with the container unless under a specialized contract.

### Lab F — Old Channel and New Channel After Reconnect

1. Channel A receives a message and offloads work to an executor; store A's tag.
2. Before the worker finishes, close Channel A to simulate failure.
3. Create Channel B and re-register the consumer so RabbitMQ can redeliver the unacked message.
4. Intentionally pass A's tag on B in test mode; observe unknown tag risk or silent mis-ACK if B already holds the same tag number.
5. Add a generation ID and guard; old workers **must never ACK on B**.
6. Verify the new consumer handles idempotency by `eventId`.

**What to explain:** delivery tags are valid only for the **original channel lifecycle**, never transferable across reconnects.

### Lab G — Valid ACK Yet Business Logic Still Unsafe

1. Consumer receives `evt-42` and commits a change to a test DB.
2. Close connection before being sure the ACK reached the broker.
3. Observe redelivery when the queue persists and recovery runs cleanly.
4. Add a unique constraint on `(consumerGroup, eventId)` and write the processed marker in the same transaction.
5. Receive `evt-42` again, verify no second side effect is written while ACKing the new delivery on **new channel/new tag**.

**What to explain:** fixing `406` errors alone does not deliver exactly-once processing. Business-layer idempotency is required.

### Lab H — Observing and Isolating Errors from Logs

Reproduce double ACK, wrong channel, and closed channel cases; log `eventId`, `deliveryTag`, `channelGeneration`, `consumerTag`, and `ackMode` in test logs. Build a correlation table matching logs against `messages_unacknowledged`, `messages_ready`, shutdown reasons, and redeliveries. Assign root causes only with evidence; never guess from a lone tag `1`.

**What to explain:** accurate diagnostics require **channel context**, not just a bare delivery tag number.

## 14. Case Study: Rolling Deployment Causes 406 Errors and Duplicate Processing

An order system uses durable queue `orders.jobs` with three Spring Boot replicas. Consumers use `MANUAL`, each replica handling 10 deliveries in parallel. The team optimized throughput by caching a `Channel currentChannel` and having multiple workers call `basicAck(tag, true)`.

### Timeline

```text
10:00  System healthy, each channel has multiple unacked deliveries.
10:05  Rolling deployment begins; an old channel closes.
10:05  Old callback still processing eventId=evt-301, tag=12.
10:05  currentChannel is updated to point to the new channel.
10:05  Old worker calls currentChannel.basicAck(12, true).
10:05  Broker reports 406 unknown delivery tag or wrongly ACKs valid tag.
10:06  Consumer on errored channel stops; backlog grows, redeliveries occur.
10:07  Several already-committed events get processed again.
```

### Diagnosis

The issue **was not in exchanges/bindings**, nor fixed by increasing quorum size. Root causes:

1. **Channel reference changed** after reconnect, while `deliveryTag` belonged to the old channel.
2. **Bulk ACK `multiple=true`** with parallel execution and out-of-order completion.
3. **Missing durable idempotency**, allowing the same event to trigger business effects repeatedly on redelivery.
4. Health checks looked only at connections, ignoring channel exceptions and actual ACK rates.

### Implemented Solution

- Revert to `basicAck(tag, false)` per delivery; bind ACKs to the **source channel**.
- Attach a generation ID and reject any ACK request carrying an old generation; never use `currentChannel` inside callbacks spawned from another channel.
- With Spring AMQP, prefer **listener-container-managed channels** without manually opening/caching channels for ACK.
- Persist `eventId` in the same transaction as business effects; ensure consumers on redelivery never duplicate outcomes.
- Bound prefetch/concurrency to fit downstream and shutdown windows; wait for in-flight tasks or allow idempotent redeliveries.
- Add regression tests for double ACK, wrong channel, and late callbacks after reconnect.

**Lesson:** fixing a `406` exception merely by reconnecting can create an endless failure loop. With wrong-channel collisions sharing valid tags, **errors can occur silently without exceptions**; therefore always measure **business effect accuracy** as well.

## 15. Review Questions

1. **Who issues delivery tags and what is their scope?** If two different channels both have tag `1`, are they the same message?
2. **What object does `PRECONDITION_FAILED - unknown delivery tag` normally close?** Must the connection and queues necessarily vanish?
3. A handler calls `basicAck(tag, false)` in `try`, then calls it again in `finally`. What bug is this and how do you fix it?
4. A consumer receives on Channel A yet calls `B.basicAck(tag, false)`. Why might **no 406 error appear** while data is still lost?
5. Compare `basicAck(tag, false)` and `basicAck(tag, true)` on a channel processing multiple deliveries concurrently.
6. In Spring AMQP, how do `AcknowledgeMode.AUTO` and `AcknowledgeMode.NONE` differ? When is manual ACK allowed?
7. Why shouldn't you call `basicNack` right inside a `catch` block that also wraps `basicAck`?
8. Once Channel A closes, can code use A's `deliveryTag` on Channel B after reconnect?
9. A delivery committed to the DB yet its ACK was lost due to a connection drop. What mechanism prevents double-charging or duplicate invoicing?
10. Does `messages_unacknowledged` dropping after a channel closes guarantee every message succeeded?
11. Is an unknown tag error a dead-letter trigger equivalent to `basicReject(requeue=false)`?
12. When multiple consumers share one channel, can one consumer batch-ACK a higher tag without affecting the other consumers?

**Suggested Answers:**

- (1) Broker assigns per channel; equal tags on two channels are independent.
- (2) Channel-level `406` error; connection and queues can remain intact.
- (3) Double ACK; keep one terminal action and never ACK inside `finally`.
- (4) B can hold an outstanding delivery with the same tag and get wrongly ACKed.
- (5) `false` targets one delivery; `true` ACKs the outstanding prefix, hazardous under out-of-order execution.
- (6) Spring `AUTO` lets the container ACK; `NONE` uses auto acknowledgement; only ACK manually in `MANUAL`.
- (7) ACK may have already reached the broker; NACKing again creates conflicting decisions.
- (8) No, the tag belongs to the old channel.
- (9) Unique event ID and idempotent transactions/reconciliation.
- (10) No; it may be due to requeue upon channel close.
- (11) No; it is an acknowledgement protocol error.
- (12) No, delivery tags belong to the entire channel, not separated by consumer.

## 16. Production Deployment Checklist

| Question | Passing criteria |
| --- | --- |
| Selected the exact Java/Spring ACK mode? | `autoAck=false` or `MANUAL` when manually ACKing |
| Is there a **single owner** responsible for terminal ACK/NACK? | No ACK in `finally`, duplicate advice/callbacks |
| Does each ACK use `deliveryTag` from the right envelope/message? | Yes, never message ID or custom counter |
| Are channel/generation bound to delivery when async? | Yes, no mutable global `currentChannel` |
| Checked risk of matching tags across channels being mis-ACKed? | Scenario tested explicitly |
| Avoided `multiple=true` during parallel processing? | Default `false` or safe completed-prefix algorithm |
| Is ACK sent **after business commit**? | Yes, unless an explicitly designed contract specifies otherwise |
| Does an ACK error avoid immediately becoming a NACK for the same tag? | Yes; treats state as uncertain and relies on redelivery |
| Is idempotency enforced via event ID/business key? | Yes, durably persisted in transaction |
| Are retry/DLX/quarantine configured properly? | Yes; `requeue=false` does not silently drop data |
| Are channel-level `406` and redeliveries monitored? | Metrics/logs include channel/generation context |
| Are prefetch, concurrency, and shutdown policies defined? | Yes, never hold unbounded unacked deliveries |
| Tested Spring AUTO/MANUAL and reconnects? | Yes, including late async callbacks |
| Have a runbook for investigating silent wrong-channel ACKs? | Yes, combining ACK logs and business reconciliation |

## 17. Summary

**`PRECONDITION_FAILED - unknown delivery tag`** typically occurs when a consumer uses a **delivery tag no longer valid on the ACK/NACK-sending channel**: double-ACK, ACK after reject, using another channel's tag, holding stale tags across reconnects, or misconfiguring auto/manual modes. RabbitMQ normally **closes the errored channel with code `406`**, while the connection and other queues can continue operating.

The safe rule is **one delivery → one terminal decision → on the exact source channel**. With the Java client, read the tag from `delivery.getEnvelope()`, ACK after business logic succeeds, and default to `multiple=false`; with Spring AMQP, **never mix container `AUTO` with manual ACKs**, using `MANUAL` when the application manages confirmation itself. Under concurrent execution and reconnects, preserve channel ownership, generation guards, and in-flight limits.

Do not merely silence exceptions. **Wrong-channel ACKs can silently confirm the wrong message**, and ACKs lost before reaching the broker can cause redeliveries after business commits. Therefore, combine channel-exception monitoring, `eventId` reconciliation, idempotent database transactions, retries/dead-lettering, and proactive fault testing to keep asynchronous messaging reliable.

### References

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK/REJECT, `multiple`, and publisher confirms.
- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, consumer tags, prefetch, and cancellation.
- [RabbitMQ – Channels](https://www.rabbitmq.com/docs/channels): channel exceptions, protocol errors, and channel lifecycle.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue, and bulk negative acknowledgement.
- [RabbitMQ – Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): manual ACK, channel thread safety, and recovery.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers and acknowledgement modes.
- [Spring AMQP – Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): container configuration, prefetch, and listener lifecycle.
