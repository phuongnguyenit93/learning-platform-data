# `unknown delivery tag` Errors from ACKing the Wrong Channel or Double ACKing

In RabbitMQ, when a consumer receives a delivery under manual acknowledgement mode, the broker attaches a **delivery tag**. The consumer must reply using that tag via `basic.ack`, `basic.nack`, or `basic.reject` on **the exact channel that received the delivery**. Using a different channel, acknowledging an already-settled message, or mixing Spring AMQP's auto-ack container mode with manual ACK calls improperly causes the broker to close the channel and report:

```text
PRECONDITION_FAILED - unknown delivery tag 1
reply-code=406
```

In the **Consumer Acknowledgments** chapter of the **SPRING_AMQP** module, this lesson analyzes the technical root causes, how to reproduce them, and how to prevent **unknown delivery tag** errors when using `@RabbitListener`, `Channel`, `RabbitTemplate`, exchanges, queues, and bindings. We will also connect acknowledgement errors to **redelivery, idempotency, retries, DLQs, and observability**, since a single bad ACK can affect multiple in-flight messages on the same channel.

## 1. What is a delivery tag and what is its scope?

Every delivery RabbitMQ pushes to a consumer on an AMQP 0-9-1 channel carries a **delivery tag**. The tag is an incrementing integer **scoped to that channel**; it is **not a broker-wide unique ID**, not `messageId`, and not a business key.

```mermaid
flowchart TD
    Q[("orders.ack.work")] --> C1["Channel A"]
    Q --> C2["Channel B"]
    C1 --> A1["Delivery tag = 1<br/>Message X"]
    C1 --> A2["Delivery tag = 2<br/>Message Y"]
    C2 --> B1["Delivery tag = 1<br/>Message Z"]
    A1 -->|"basicAck(1,false) on A"| OK1["Confirms X"]
    B1 -->|"basicAck(1,false) on B"| OK2["Confirms Z"]
    A2 -. "ACKing tag=2 on B is wrong channel" .-> ERR["Unknown tag or confirms wrong delivery"]
```

In this diagram, **Channel A and Channel B can both see tag `1`**, because tags have no global meaning. Passing a tag from one channel to another is therefore a design flaw:

| Value | Scope | Can it be used to ACK? |
| --- | --- | --- |
| `deliveryTag` from `MessageProperties` | **Channel delivering the message** | Yes, on **the exact same channel** |
| `consumerTag` | Consumer subscription at broker | No; identifies the consumer, not the delivery |
| AMQP `messageId` | Metadata set by producer | No; broker doesn't use it in place of delivery tag |
| `eventId` | Business identifier | No; used for idempotency/tracing |
| `correlationId` | Request/workflow link | No; not an acknowledgement tag |
| Channel number | Channel number within a connection | No; one channel carries many delivery tags |

**Each delivery can receive a different tag upon redelivery.** If a consumer is processing `eventId=evt-42`, loses its channel, and gets the message redelivered on a new channel, the new tag need not match the old one. Business logic must rely on `eventId` or a DB key, never on a delivery tag.

## 2. How does RabbitMQ detect `unknown delivery tag`?

RabbitMQ tracks the set of **unacknowledged deliveries** per channel. When receiving `basic.ack`, `basic.nack`, or `basic.reject`, the broker checks whether the tag is valid within that channel's active delivery set.

Common scenarios:

1. **Double ACK:** the same `deliveryTag` was already ACKed, yet code calls `basicAck(tag, false)` a second time.
2. **Wrong-channel ACK:** the consumer received on channel A yet calls `basicAck(tag, false)` on channel B.
3. **Both auto ACK and manual ACK:** the Spring listener container already ACKed the delivery under `AUTO`, and code sends a manual ACK too.
4. **Consumer in no-ack mode:** the broker treated the delivery as accepted upon send (`AcknowledgeMode.NONE`), yet the app still tries to ACK by tag.
5. **Overlapping with `multiple=true`:** a batch ACK already confirmed a group of deliveries, and code later ACKs an individual tag from that group.
6. **Settling after channel change:** an async callback holds onto an old tag or uses a new channel after reconnect, outside the original delivery's scope.

Typical error in RabbitMQ broker logs or Java client logs:

```text
channel error; protocol method: #method<channel.close>
reply-code=406
reply-text=PRECONDITION_FAILED - unknown delivery tag 7
class-id=60
method-id=80
```

This is a **typical log format example**; tag number, class/method IDs, and log formatting vary depending on the failing operation and client version. Code `406 PRECONDITION_FAILED` typically causes RabbitMQ to close **the affected channel**, not necessarily the entire TCP connection.

### The error doesn't always surface on the `basicAck` line immediately

`basicAck` sends a one-way AMQP frame; often the client returns from the send call before receiving the **`channel.close`** response back from the broker. As a result, the stack trace may surface on **the next AMQP call**, when the listener container runs recovery, or inside a `ShutdownSignalException` callback.

**Do not blame whichever Java statement happened to be logged right before the exception** without auditing delivery tags, channels, and actual ACK paths.

### Warning: wrong-channel ACKs can be even more dangerous than 406

If channel B **happens to hold an unacked delivery with the same numeric value**, mistakenly calling `basicAck(tag, false)` on B can **confirm B's message by mistake** instead of throwing unknown tag. Never treat "no 406 error" as proof you used the right channel.

## 3. Three acknowledgement modes in Spring AMQP

Spring AMQP's `AcknowledgeMode` decides **who sends the consumer ACK** and when.

| Mode | Who ACKs? | Primary behavior | Call `channel.basicAck` manually in listener? |
| --- | --- | --- | --- |
| `AcknowledgeMode.AUTO` | **Spring listener container** | Typically ACKs after listener succeeds; failures handled by error handler | **No**, due to double-ACK risk |
| `AcknowledgeMode.MANUAL` | **Application code** | App must issue a valid ACK/NACK/reject | **Yes**, using that delivery's channel and tag |
| `AcknowledgeMode.NONE` | Broker handles as no-ack | Delivery does not wait for consumer confirmation | **No**, because broker tracks no outstanding ACK for it |

**Important:** Spring's `AUTO` is **not** AMQP's `autoAck=true` (no-ack). `AUTO` means Spring decides ACK based on the method result; `NONE` is the mode that skips consumer confirmation.

### Choosing the right mode

- For ordinary business flows, prefer `@RabbitListener` in **AUTO** mode and let error handlers/retries manage failures.
- When you need **explicit** acknowledgement, multi-step coordination, or specialized batch handling, pick **MANUAL** and tightly control a single final ACK path.
- Never mix manual `basicAck` calls into an **AUTO** listener just because the method signature accepts a `Channel` parameter. Declaring `Channel` on a method does not switch ack mode to `MANUAL`.
- When integrating async APIs, verify how the listener container supports asynchronous returns/acks and channel lifecycles in **your exact Spring AMQP version**; never stash a channel inside a standalone task without a lifetime contract.

## 4. Cause A: ACKing the same delivery twice

**Incorrect** example in a MANUAL listener:

```java
@RabbitListener(queues = "orders.ack.work", ackMode = "MANUAL")
public void broken(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    processOrder(message);
    channel.basicAck(tag, false);

    // WRONG: this tag has already been acknowledged.
    channel.basicAck(tag, false);
}
```

This snippet is **solely for error analysis or experimenting on an isolated queue**—never deploy it. The second ACK can trigger `PRECONDITION_FAILED - unknown delivery tag`. When the channel closes, **other unacked deliveries** on that same channel can be redelivered by the broker.

In practice, double ACKs don't always appear as two adjacent lines:

```java
try {
    processOrder(message);
    channel.basicAck(tag, false); // Already ACKed
    publishResult();             // Might throw exception
} catch (Exception ex) {
    channel.basicNack(tag, false, true); // WRONG: settling a second time
}
```

If `publishResult()` throws an exception **after ACK**, the `catch` block tries to NACK the exact same tag. Furthermore, if `basicAck` itself throws `IOException`, the application **cannot know for sure** whether the broker recorded the ACK; calling NACK afterward on that tag can be wrong.

### How to fix it: separate business logic from settlement

A safe rule of thumb:

```text
Receive delivery
    |
    +--> validate + execute business logic
             |
             +--> Success --> basicAck(tag, false) --> return
             |
             +--> Non-retryable error --> basicReject(tag, false) --> return
             |
             +--> Transient error --> retry/backoff strategy
                                        |
                                        +--> Success --> basicAck(tag, false)
                                        +--> Retries exhausted --> policy reject/nack --> return
```

Once a **settlement** command has been sent, never fall through to a shared block that ACKs or NACKs again. Avoid wrapping **ACK + publish + DB call** in a single `try/catch` where `catch` unconditionally calls NACK; you must know whether a failure occurred **before or after** settlement was issued.

## 5. Cause B: ACKing via another channel or after reconnect

Consider two channels sharing one connection:

```text
Channel A:
    receives message X, deliveryTag=9
    awaiting ACK for X

Channel B:
    has never received deliveryTag=9

Application calls Channel B.basicAck(9, false)
    -> RabbitMQ checks tag 9 on B
    -> 406 PRECONDITION_FAILED - unknown delivery tag 9
```

This bug often happens when a developer thinks `deliveryTag` is a message ID and grabs **any random channel** from `RabbitTemplate` or `ConnectionFactory` to ACK.

**Anti-pattern—never use in real systems:**

```java
long tag = incomingMessage.getMessageProperties().getDeliveryTag();

// WRONG: a channel borrowed by RabbitTemplate is not the consumer delivery channel.
rabbitTemplate.execute(otherChannel -> {
    otherChannel.basicAck(tag, false);
    return null;
});
```

`RabbitTemplate` is designed primarily for publishing/request-reply and borrows channels as needed; **a channel borrowed for publishing has no authority to ACK deliveries on a consumer channel**. Under load, an errant ACK can even confirm an unrelated delivery if tags happen to collide.

### Problems with asynchronous callbacks

Suppose a listener grabs the tag, pushes the payload into a `CompletableFuture`, and **returns immediately**, while another thread creates a fresh channel to ACK. Then:

1. The original channel may be closed by the listener container, returned to cache, or replaced after recovery.
2. The old delivery tag **is invalid** on the new channel.
3. Races can happen between container acknowledgement and application callbacks.
4. A RabbitMQ Java client `Channel` must not be arbitrarily shared across threads without obeying client/framework channel-threading rules.

When async processing is needed, use your Spring AMQP version's **async listener support** (e.g., listeners returning `CompletableFuture`/reactive types where supported), or design a stateful worker pipeline. Never pass a detached `deliveryTag` over to a different channel to "ACK later."

## 6. Cause C: `multiple=true` and competing settlement paths

`basicAck(deliveryTag, multiple)` takes a second argument:

```java
channel.basicAck(tag, false); // ACKs strictly one delivery tag.
channel.basicAck(tag, true);  // ACKs all UNACKED deliveries with tag <= tag
                              // on the same channel.
```

`multiple=true` does **not** mean "ACK one message faster"; it confirms **multiple deliveries**. Suppose the channel holds:

```text
Unacked: tag 10, tag 11, tag 12

basicAck(12, true)
  -> Confirms 10, 11, 12

basicAck(11, false)
  -> Wrong: tag 11 was already confirmed
  -> Can trigger unknown delivery tag 11
```

If messages process concurrently on the same channel and a task finishes tag 12 before tag 11 and calls `basicAck(12, true)`, it can confirm **delivery 11 whose business work hasn't finished yet**. That is a correctness bug even if the broker **never raises 406**.

Therefore:

- Use `multiple=false` per delivery unless you have a carefully designed batch-acknowledgement requirement.
- Use `multiple=true` only when a coordinator **knows for sure every delivery ≤ tag has finished**, shares the same channel, and hasn't been settled yet.
- Never mix batch ACKs with individual per-delivery ACK/NACK calls on the same set without state tracking.
- **`basicReject` has no `multiple` parameter**; `basicNack` supports both `multiple` and `requeue`, still strictly scoped to the channel's outstanding deliveries.

## 7. Spring Boot example: proper `MANUAL` ACK

This section targets a local/test setup with `spring-boot-starter-amqp`. It assumes RabbitMQ already has an appropriate user and virtual host; never hardcode credentials for production.

### 7.1. Dependency and connection

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```yaml
# application-local.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

Spring Boot manages dependencies via parent/BOM; never manually mismatch Spring AMQP and RabbitMQ Java client versions. In production, use secret managers, TLS, and least-privilege permissions.

### 7.2. Exchange, work queue, DLX, and DLQ

We declare a `DirectExchange` for business messages, a work queue `orders.ack.work`, and dead-letter topology so messages **rejected without requeue** have a place to inspect.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AckDemoTopology {
    public static final String EXCHANGE = "orders.ack.exchange";
    public static final String WORK_QUEUE = "orders.ack.work";
    public static final String WORK_KEY = "orders.execute";
    public static final String DLX = "orders.ack.dlx";
    public static final String DLQ = "orders.ack.dlq";
    public static final String DL_KEY = "orders.failed";

    @Bean
    public DirectExchange ackWorkExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public DirectExchange ackDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    public Queue ackWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                // Local demo. Production typically prefers policies for DLX.
                .withArgument("x-dead-letter-exchange", DLX)
                .withArgument("x-dead-letter-routing-key", DL_KEY)
                .build();
    }

    @Bean
    public Queue ackDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    public Binding ackWorkBinding(
            @Qualifier("ackWorkQueue") Queue queue,
            @Qualifier("ackWorkExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(WORK_KEY);
    }

    @Bean
    public Binding ackDeadLetterBinding(
            @Qualifier("ackDeadLetterQueue") Queue queue,
            @Qualifier("ackDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DL_KEY);
    }
}
```

When Spring Boot configures `RabbitAdmin` with sufficient permissions, these topology beans are declared on the broker. **Declaring beans does not guarantee queues actually exist**; verify exchanges, queues, bindings, and vhost in RabbitMQ Management. If a queue already exists with mismatched arguments, redeclaring raises a `PRECONDITION_FAILED` **distinct** from unknown delivery tag: fix the topology config, not the ACK logic.

### 7.3. MANUAL listener: settling each delivery once

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import com.rabbitmq.client.Channel;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("ack-local")
public class SafeManualAckListener {
    private static final Logger log =
            LoggerFactory.getLogger(SafeManualAckListener.class);

    @RabbitListener(
            id = "safeManualAckConsumer",
            queues = AckDemoTopology.WORK_QUEUE,
            ackMode = "MANUAL"
    )
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String payload = new String(message.getBody(), StandardCharsets.UTF_8);

        log.info("received tag={}, channelNo={}, redelivered={}",
                tag, channel.getChannelNumber(),
                message.getMessageProperties().isRedelivered());

        try {
            processOrder(payload);
        } catch (IllegalArgumentException invalid) {
            // Invalid payload: route to DLX/DLQ if configured.
            channel.basicReject(tag, false);
            return; // Do not fall through to basicAck below.
        } catch (IllegalStateException dependencyFailure) {
            // Demo: send message to DLQ for triage.
            // Production: classify errors and apply bounded retry/backoff.
            channel.basicNack(tag, false, false);
            return;
        }

        // Only ACK after business processing safely finishes.
        // Do not wrap basicAck inside a catch that would NACK the same tag.
        channel.basicAck(tag, false);
    }

    private void processOrder(String payload) {
        if ("BAD_DATA".equals(payload)) {
            throw new IllegalArgumentException("Unsupported message payload");
        }
        if ("DOWNSTREAM_UNAVAILABLE".equals(payload)) {
            throw new IllegalStateException("Temporary dependency failure");
        }
        // In reality: validate, update DB in a transaction, and deduplicate.
    }
}
```

**Why does this code avoid double ACKs?**

1. The listener specifies `ackMode = "MANUAL"`, preventing the container from auto-ACKing the same delivery under AUTO.
2. `tag` comes from **the current message**, and `channel` is the channel **passed in by the listener container for that invocation**.
3. Each error branch sends **one** `basicReject` or `basicNack`, then executes `return`.
4. The success branch reaches **one** `basicAck(tag, false)` after processing.
5. The ACK call sits outside the business `try/catch`, so an exception while sending ACK cannot trigger NACK for that same tag.

**Example limitations:** `DOWNSTREAM_UNAVAILABLE` goes straight to the DLQ for easy lab verification—it is **not** a production retry strategy. Transient errors normally need bounded retries with backoff or a retry queue; never reject every timeout permanently. If `basicAck`/`basicNack` throws `IOException`, broker state may be **uncertain**; the Spring container handles connection/channel recovery per config, while business logic must remain idempotent.

### 7.4. Producer sending three sample messages

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AckDemoPublisher {
    private final RabbitTemplate template;

    public AckDemoPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String payload) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(
                AckDemoTopology.EXCHANGE,
                AckDemoTopology.WORK_KEY,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                });
    }
}
```

Test calls:

```java
publisher.publish("OK");
publisher.publish("BAD_DATA");
publisher.publish("DOWNSTREAM_UNAVAILABLE");
```

This snippet assumes an injected `AckDemoPublisher` bean. Running with profile `ack-local` and matching topology:

- `OK` is processed by the listener and `basicAck`ed once.
- `BAD_DATA` gets `basicReject(requeue=false)`, moving to DLX/DLQ if topology is active.
- `DOWNSTREAM_UNAVAILABLE` gets `basicNack(requeue=false)` in the **demo**, also going to the DLQ if bound properly.

Do not run another AUTO/MANUAL listener concurrently on the same `orders.ack.work` queue when verifying which listener receives a message. Consumers on one queue are **competing consumers**, not broadcast subscribers.

## 8. Reproducing the error locally/in tests without risking live data

### 8.1. Reproducing double ACK

In an **isolated RabbitMQ environment**, temporarily modify the demo listener strictly for payload `TEST_DOUBLE_ACK`:

```java
if ("TEST_DOUBLE_ACK".equals(payload)) {
    channel.basicAck(tag, false); // First time.
    channel.basicAck(tag, false); // Deliberate error: never use in production.
    return;
}
```

Watch application and RabbitMQ logs. Typically the broker closes the channel with `406 PRECONDITION_FAILED - unknown delivery tag <n>`. If no exception surfaces immediately on the second line, check `ShutdownSignalException`/consumer recovery because protocol errors can arrive asynchronously.

After testing, **remove the broken branch**, restart the listener if needed, and verify `Ready`/`Unacked` counts and consumer count. Never leave broken test branches triggerable in production.

### 8.2. Reproducing wrong-channel ACK

Instead of grabbing another connection/channel in business code, run a **controlled experiment** using two separate channels on a test broker:

1. Channel A receives a delivery awaiting ACK with tag `n`.
2. Channel B **has no outstanding delivery** with tag `n`.
3. Call `basicAck(n, false)` on B.
4. Observe channel B closing with unknown delivery tag; channel A still holds A's delivery and needs proper settlement.

This test requires controlling B's state beforehand; if B happens to hold tag `n`, you will **accidentally ACK wrong data** instead of triggering the expected error. Therefore, **never run this on queues or connections serving real business traffic**.

### 8.3. Reproducing AUTO + manual conflict

If you delete `ackMode="MANUAL"` while keeping `channel.basicAck(tag,false)`, the listener may revert to **AUTO**, so the container also ACKs after the method succeeds. The same tag gets acknowledged twice and the broker can close the channel. Restore `MANUAL` after observing.

**Note:** if a custom `RabbitListenerContainerFactory` is active, inspect its actual acknowledge mode rather than guessing from YAML properties meant for a different factory.

## 9. What does a 406 error do to the channel and unacked messages?

RabbitMQ treats an invalid ACK as a **channel-level protocol error**. The offending channel closes; any deliveries on that channel without final settlement can be **returned for redelivery** according to queue/connection rules, even if they weren't the message that caused the bad command.

```mermaid
flowchart TD
    A["Channel A holds delivery tags 21,22,23"] --> B["Tag 21 already ACKed"]
    B --> C["Tag 22 still unacked"]
    C --> D["Code double-ACKs tag 21"]
    D --> E["Broker closes Channel A<br/>406 unknown delivery tag"]
    E --> F["Unacked tags 22,23 can redeliver"]
    F --> G["New consumer channel reprocesses"]
    G --> H["Requires idempotency by eventId"]
```

Do not conflate:

- **Wrong ACK / channel close:** primarily a lifecycle/protocol error; can trigger redelivery of other outstanding messages.
- **Reject without requeue:** consumer deliberately refuses a delivery; if the queue has a valid DLX, the message can enter the DLQ.
- **Quorum queue delivery limit:** broker tracks failed deliveries per RabbitMQ version semantics; can dead-letter once exceeded.
- **Publisher NACK:** producer-side signal for a publish attempt, not an outcome of consumer `basicAck`.

Channel closure from unknown tag **does not automatically route all messages to a DLQ**. For classic vs. quorum queues, outcomes depend on queue type, DLX, delivery limits, redelivery counts, and policies. If a consumer keeps crashing or ACKing wrong, messages can cycle and eventually hit quorum delivery limits, yet you should never rely on that as a substitute for fixing your code.

## 10. Evidence-driven production diagnostics

When seeing `unknown delivery tag`, follow a repeatable checklist:

1. **Locate error code and scope:** `406 PRECONDITION_FAILED`, channel number, connection, vhost, and timestamp. Distinguish from `406` caused by redeclaring a queue/exchange with mismatched properties.
2. **Identify the involved listener:** `@RabbitListener(id=...)`, queue, consumer tag, container type (`SMLC`/`DMLC`), concurrency, and ack mode.
3. **Locate every settlement site:** `basicAck`, `basicNack`, `basicReject`, retry recoverers, manual error handlers, and async callbacks.
4. **Verify tag and channel pairing:** did the tag come from **the message currently handled on the same channel**? Was the tag queued elsewhere or ACKed using a `RabbitTemplate` channel?
5. **Check how many times one delivery is settled:** is there a `finally { basicAck(...); }` after a nack/reject branch? Is `multiple=true` or a callback firing twice?
6. **Correlate channel closure timing:** did consumer recovery, a spike in redelivery rate, a sudden drop in `Unacked`, or backlog growth follow?
7. **Verify idempotency:** check whether the same `eventId` was reprocessed, double-invoiced, or sent duplicate notifications.
8. **Fix and verify:** patch the code, canary in test, and confirm zero channel errors, healthy `Ready`/`Unacked`, and stable DLQ depth.

### Quick symptom table

| Symptom | Likely cause | Action |
| --- | --- | --- |
| `unknown delivery tag 1` on every message | AUTO + manual ACK, or double ACK | Pick a single ACK mechanism; audit all settlement paths |
| 406 when calling `RabbitTemplate.execute(...basicAck...)` | ACKing on a publish channel instead of the consumer channel | ACK on the `Channel` passed to the listener |
| Error appears only as concurrency/prefetch rises | Race condition or `multiple=true` ACKing unfinished tags | Use `multiple=false`, track in-flight state per delivery |
| Error after `CompletableFuture` callback | Stale tag used on a new/closed channel | Use version-appropriate async listener support; avoid sharing channels |
| Consumer keeps restarting, messages reprocess | Channel closed by protocol error; unacked redeliver | Fix ACK bug and enforce idempotency |
| Failing payload loops forever with no 406 | Infinite retry/requeue, not necessarily wrong tag | Configure retry with backoff and DLX/DLQ |
| 406 mentioning `inequivalent arg` | Redeclared mismatched topology, **not** unknown delivery tag | Fix arguments/policies and migrate queue cleanly |
| Broker didn't record ACK yet app committed DB | Link dropped in the gap between commit and ACK | Guard redelivery via `eventId`/business key |

### Logging enough to debug without leaking sensitive data

A solid log entry includes:

```text
listenerId=safeManualAckConsumer
queue=orders.ack.work
eventId=evt-2042
channelNo=3
deliveryTag=21
redelivered=false
decision=ACK
processingMs=42
```

**Never use channel number alone as a unique ID**: channel numbers collide across connections and get reused after reconnects. For troubleshooting, combine channel, connection, instance, consumer tag, and timestamp; avoid logging raw `payload` or secrets. Never attach high-cardinality `eventId` or tag values as metric labels; keep them in structured logs/traces.

## 11. Combining retries, dead-lettering, and idempotency

A consumer can succeed in the DB yet crash before ACKing. RabbitMQ sees an **unacknowledged delivery** and can redeliver it. Thus, even with bug-free ACK code, **at-least-once processing** can still cause duplicate effects:

```text
1. @RabbitListener receives eventId=evt-42, deliveryTag=9 on channel A.
2. DB write succeeds and commits.
3. TCP connection drops before broker records ACK.
4. Broker redelivers eventId=evt-42 on a new channel with a new tag.
5. Consumer receives it again and must recognize the work already completed.
```

Protection layers:

- **Idempotent consumer:** store `eventId` or business key in a database table with a unique constraint; perform the check and business write **inside the right transaction** to prevent races.
- **Bounded retries:** separate transient errors from permanent payload errors. Avoid looping `basicNack(tag,false,true)` without backoff.
- **DLX/DLQ:** isolate unprocessable messages when rejected without requeue or after retries exhaust, with valid exchange, bindings, and permissions. Have an analysis/replay process for the DLQ.
- **Quorum delivery limit:** a broker-side guard against poison messages, not a replacement for Spring settlement rules and idempotency; delivery-count increment semantics vary by RabbitMQ version.
- **Publisher confirms:** producer confirms publish acceptance at the broker; says nothing about whether a consumer called `basicAck` or committed a DB row. When writing DB + publishing events together, design explicitly (e.g., transactional outbox).
- **Transactions:** `channel.basicAck` does not merge with a JDBC commit into an atomic distributed transaction. Wherever duplicates pose risk, prefer idempotency/outbox over relying on ACK timing.

**Never "fix" unknown tag by turning off acknowledgements** (`AcknowledgeMode.NONE`). No-ack risks losing messages if a consumer dies mid-flight; it only hides a protocol bug by stripping away vital reliability guarantees.

## 12. Exercises and comprehension checks

### Exercise A — ACKing exactly once

1. Configure local profile `ack-local`, ensuring only one demo listener runs on the queue.
2. Publish `OK` and observe `deliveryTag`, channel number, and `Ready`/`Unacked` states.
3. Verify the listener sends one `basicAck(tag,false)` with zero 406 channel errors.
4. Restart the application, send another `eventId`, and compare tags across channels/connections.

### Exercise B — Double ACK causing error

1. On an isolated test broker, add the `TEST_DOUBLE_ACK` branch from section 8.1.
2. Send a single test message and observe `PRECONDITION_FAILED` in RabbitMQ/server logs.
3. Verify the container/consumer recovers properly after the channel closes.
4. Remove the broken branch, restart, and confirm zero unknown tag errors remain.

### Exercise C — Multiple unacked messages

1. Raise prefetch in a test setup so the consumer holds several unacked deliveries on the same channel.
2. Test `basicAck(tag,true)` only after proving all deliveries ≤ tag finished.
3. Contrast with per-message `basicAck(tag,false)`; note what happens if you individually ACK a tag already covered by a batch ACK.
4. Explain the risk of **prematurely ACKing a message whose DB work hasn't finished** even before any 406 error occurs.

### Exercise D — Incident postmortem

Suppose a producer publishes `evt-52`, a consumer receives tag `12` on channel A, code sends ACK via channel B, and then 406 appears in logs alongside queue redelivery. Answer:

- Why can't tag `12` serve as a system-wide ID?
- Which channel closes, and what happens to the message on channel A?
- If channel B also holds an outstanding tag `12`, what dangerous mistake can happen?
- How must channel selection, ack mode, and the idempotency key be fixed?

### Pull request review checklist

- [ ] `@RabbitListener` explicitly uses `AUTO` or `MANUAL`; never mixes both ACK sources.
- [ ] Under MANUAL, tag comes from **the current delivery**, and ACK/NACK/reject runs on **the receiving channel**.
- [ ] Every execution branch has **exactly one** settlement point; no extra ACK/NACK in `finally`.
- [ ] Never passes old tags onto new channels or borrows a `RabbitTemplate` channel to ACK consumer deliveries.
- [ ] `multiple=true` is used only when all prior deliveries on the same channel have finished and remain unsettled.
- [ ] Does not access the channel concurrently across threads without obeying RabbitMQ client/Spring contracts.
- [ ] Includes tests for consumer crash/redelivery, DB idempotency, and DLQ in an isolated environment.
- [ ] Monitors channel errors, consumer recovery, `Ready`/`Unacked`, redeliveries, and DLQ depth.
- [ ] Cleanly separates publisher confirms, consumer acknowledgements, and business transactions.

## 13. References

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): channel-scoped delivery tags, double acknowledgement, unknown delivery tag, `multiple`, `basic.ack`, `basic.nack`, `basic.reject`.
- [RabbitMQ – Channels](https://www.rabbitmq.com/docs/channels): channel error scope, `PRECONDITION_FAILED`, how the broker closes channels on protocol misuse.
- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, prefetch, and redelivery.
- [Spring AMQP – Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/containerAttributes.html): `AcknowledgeMode.AUTO`, `MANUAL`, `NONE`, error handling, retries, and prefetch.
- [Spring AMQP – Annotation-Driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, method arguments, listener container factories.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): exception/reject policies and listener error handling.

**Key takeaway:** RabbitMQ delivery tags **are meaningful only on the channel that delivered the message**. `unknown delivery tag` errors usually come from **ACKing on the wrong channel**, **double ACKing**, mixing `AUTO` and `MANUAL`, or uncoordinated `multiple=true`; the broker responds with `406 PRECONDITION_FAILED` and closes the channel. Pick one clear acknowledgement strategy, settle each delivery once on its original channel, test redeliveries, and protect business integrity with idempotency, retry/backoff, DLQs, and operational observability.
