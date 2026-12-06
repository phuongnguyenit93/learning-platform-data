# Unknown Delivery Tag and Multi-Threaded Channel Sharing Errors in RabbitMQ

## 1. Opening Scenario and Objectives

This lesson belongs to the **Troubleshooting** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. The module's goal is to build asynchronous messaging systems with RabbitMQ—mastering exchanges, queues, bindings, routing, and Java/Spring AMQP sending and receiving—while practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

Suppose a payment service runs four Spring Boot consumers, each processing a message and ACKing. The development team adds `CompletableFuture.runAsync()` to boost throughput. Right after deployment:

```text
2026-11-28 10:04:12.947 [broker] channel error on connection ...,
  channel 7: operation basic.ack caused a channel exception:
  precondition_failed: unknown delivery tag 42

2026-11-28 10:04:12.951 [client] ShutdownSignalException:
  channel error; protocol method: #method<channel.close>(reply-code=406,
  reply-text=PRECONDITION_FAILED - unknown delivery tag 42, ...)

2026-11-28 10:04:13.003 [app] Consumer cancelled, reconnect scheduled
2026-11-28 10:04:13.113 [broker] messages_unacknowledged fell; redeliveries rose
```

The lines above are **illustrative**, not real production logs from a specific cluster. Key questions:

- Is delivery tag `42` a message ID or a sequence number scoped to one AMQP channel?
- Why did channel `7` close even though the TCP connection stayed open?
- Why can a message already written to the DB reappear?
- Is the root cause inside the RabbitMQ cluster, quorum queues, disk, or routing?
- If multiple worker threads share one `Channel`, how should `basicAck(tag, true)` be analyzed?

**Goal:** pinpoint exact channel ownership of deliveries, understand the protocol exception, safely fix Java/Spring AMQP code, and prove via tests that zero duplicate business effects occur.

### 1.1. Learning Outcomes

After completing this lesson, you will be able to:

1. Interpret `PRECONDITION_FAILED - unknown delivery tag N` accurately and distinguish channel closures from connection closures.
2. Understand delivery tags as **monotonically increasing per-channel numbers**, never business IDs or publisher-confirm sequences.
3. Diagnose **double ACK/NACK**, wrong-channel ACK/NACK, ACKing on auto-ack deliveries, stale ACKs post-recovery, and misuse of `multiple=true`.
4. Explain why sharing one RabbitMQ Java `Channel` concurrently across threads is hazardous—especially frame interleaving during publishing and out-of-order ACKs.
5. Write a correct synchronous Java Client manual-ACK consumer with clean error paths and channel shutdown handling.
6. Design async worker completion with coordinated ACKs, `multiple=false`, channel/epoch tracking, and idempotency.
7. Distinguish Spring AMQP `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE`, avoiding manual ACKs colliding with container settlements.
8. Investigate using broker/client logs, `rabbitmqctl list_channels`, Ready/Unacked, consumer registrations, traces, and event IDs.
9. Write deterministic unit/integration/concurrency tests reproducing double-ack, wrong-channel ack, out-of-order completion, and recovery.
10. Evaluate downstream effects on publisher confirms, consumer redeliveries, DLX/DLQs, and committed database rows.

> **Version & scope:** Covers RabbitMQ AMQP **0-9-1**, RabbitMQ Java Client, and current Spring AMQP releases (aligned with RabbitMQ 4.4 guidance). Do not apply this delivery-tag model one-to-one to RabbitMQ Stream Protocol or AMQP 1.0. Starting in RabbitMQ 4.3, acknowledgement timeout semantics changed; verify the dedicated section rather than inferring 4.3+ behavior from 3.x/4.1 docs.

## 2. Delivery Tag: A Delivery Identifier Within *One Channel*

### 2.1. Minimal Architecture

```mermaid
flowchart LR
    Q["Queue orders.work"] --> C["TCP Connection #1"]
    C --> CH1["Channel 1"]
    C --> CH2["Channel 2"]
    CH1 --> D1["Consumer A: tag=1,2,3,..."]
    CH2 --> D2["Consumer B: tag=1,2,3,..."]
    D1 -->|"basic.ack on Channel 1"| CH1
    D2 -->|"basic.ack on Channel 2"| CH2
```

When the broker sends `basic.deliver`, the frame carries a `delivery_tag`. Per RabbitMQ rules:

- Delivery tags are positive ascending integers **meaningful only on the channel that received the delivery**.
- Every channel maintains its own tag space; tag `1` can exist simultaneously on Channel A and Channel B.
- Valid ACKs or NACKs must be transmitted **on the exact same channel that delivered the message**.
- `basicAck(tag, false)` settles only that single tag on the channel.
- `basicAck(tag, true)` settles **every unacknowledged delivery up to and including `tag`** on that channel.
- `basicNack(tag, multiple, requeue)` is likewise channel-scoped; `basicReject(tag, requeue)` settles one delivery.
- Once a tag is ACKed/NACKed/rejected, it is **no longer outstanding** and cannot be settled again.
- When a channel closes and a new one opens, delivery tags start over from low numbers; never reuse an old tag to settle a new delivery.

**A tag is not a `messageId`.** Redelivered messages get new tags, a single `messageId` can be processed multiple times, and two channels can both have tag `7`. Applications need separate `eventId`/idempotency keys to track business state.

### 2.2. Tabular Walkthrough

| Event | Channel A | Channel B | Valid? |
| --- | --- | --- | --- |
| A receives delivery `tag=11` | A holds tag 11 outstanding | B unrelated | Yes |
| A sends `basicAck(11, false)` | Tag 11 settled | Unchanged | Yes |
| A sends `basicAck(11, false)` again | Tag 11 no longer outstanding | Unchanged | **Error 406** |
| B sends `basicAck(11, false)` without ever receiving tag 11 | Unchanged | Tag 11 nonexistent | **Error 406** |
| B happens to hold *a different delivery* with `tag=11` and ACKs for A by mistake | Delivery A remains unACKed | Wrong delivery B gets ACKed | **Dangerous; may not raise 406** |
| A receives tags 12, 13, 14 then calls `basicAck(14, true)` | All 12–14 settled | Unchanged | Yes, **if all business work committed** |
| A later ACKs 12 individually | Tag 12 already batch-ACKed | Unchanged | **Error 406** |

Key takeaway when tracing cross-channel ACKs: **a wrong channel often throws 406, yet if that numeric tag happens to match another outstanding delivery on the wrong channel, the broker silently ACKs the wrong message**. Never treat "no 406 errors" as proof that channel ACK logic is sound.

### 2.3. Consumer ACK vs. Publisher Confirm

```text
Consumer side:
  Broker  --> client: basic.deliver(delivery_tag=42) on channel X
  Client  --> broker: basic.ack(delivery_tag=42) on channel X

Publisher confirm side:
  Client  --> broker: basic.publish(sequence=... in confirm mode)
  Broker  --> client: basic.ack(sequence=...) on publisher channel Y

Both confirmation flows share the protocol method basic.ack,
but differ in semantics, tag space, ownership, and direction.
```

Publisher sequence `Channel.getNextPublishSeqNo()` is never a consumer delivery tag. Never feed publisher-confirm sequence numbers into `Channel.basicAck`, and never pass `eventId` as a delivery tag.

## 3. What Happens When RabbitMQ Reports `unknown delivery tag`?

### 3.1. Channel-Level Protocol Exception

Typical log:

```text
channel.close(reply-code=406,
              reply-text="PRECONDITION_FAILED - unknown delivery tag 42")
```

The broker found no matching outstanding delivery on the **channel sending the ACK/NACK**. This is a **channel-level protocol exception**, typically triggering:

1. Broker sends `channel.close`, rendering that channel unusable.
2. The underlying TCP connection usually stays open; sibling channels keep operating.
3. Any remaining unacknowledged deliveries on the closed channel automatically requeue when the channel closes.
4. Consumers on that channel are disrupted/cancelled; frameworks/clients may open a replacement channel.
5. Messages already committed to the DB whose ACKs failed to reach the broker may **redeliver**.
6. Subsequent operations on the closed channel throw `AlreadyClosedException`/`ShutdownSignalException`/I/O errors client-side.

**Do not conclude the broker crashed or the queue lost data.** `406 PRECONDITION_FAILED` almost always stems from a client protocol error—though channel churn and requeues spike load and cause duplicate work if the app isn't idempotent.

### 3.2. Asynchronous Broker Feedback

`channel.basicAck(...)` sends an AMQP method requiring no synchronous broker RPC response. Consequently, the offending line of code may **not throw immediately**, while a `ShutdownListener` or container log captures `channel.close` moments later:

```java
// Catch closure asynchronously instead of expecting basicAck() to throw inline:
channel.addShutdownListener(signal -> {
    System.err.println("Channel closed: " + signal.getReason());
});
```

Keep logging privacy-safe in production: omit payloads, secrets, and tokens, logging connection name, channel identity, consumer tag, safe event IDs, and delivery tags for correlation.

### 3.3. Do Not Confuse Related Error Codes

| Log / Error Code | Nature | Top Hypothesis |
| --- | --- | --- |
| `406 PRECONDITION_FAILED - unknown delivery tag N` | Invalid ACK/NACK state or channel | Duplicate, wrong channel, autoAck, batch race, stale tag |
| `406 PRECONDITION_FAILED - inequivalent arg x-queue-type` | Queue declared with conflicting args | Topology mismatch; **not** delivery ACK |
| `406 ... delivery acknowledgement timed out` | Delivery held unACKed too long (version/queue-type dependent) | Slow consumer/timeout, not necessarily double ACK |
| `403 ACCESS_REFUSED` | Resource/vhost authorization | User permissions |
| `404 NOT_FOUND` | Missing queue/exchange | Topology/provisioning race |
| `405 RESOURCE_LOCKED` | Exclusive queue accessed by wrong connection | Queue ownership |
| Connection-level frame error | Often concurrent publishing on a shared `Channel` | Frame interleaving, not just consumer ACK |
| Client `AlreadyClosedException` | Downstream effect of an already-closed channel | Find the *first causal error* in broker logs |

Always read the **full `reply-text`**, not just `PRECONDITION_FAILED`. Two 406 errors with different texts require entirely different runbooks.

### 3.4. Acknowledgement Timeout Differences from RabbitMQ 4.3 Onward

Per current consumer docs for RabbitMQ 4.3+, **delivery acknowledgement timeouts apply strictly to quorum queues**. Upon expiration:

- On **AMQP 0-9-1**, the broker can **cancel the consumer** if the client supports cancel notifications; otherwise it closes the channel with `PRECONDITION_FAILED`.
- In RabbitMQ 4.2 and earlier, docs described channel closure across broader queue scopes.
- Default timeout is normally **30 minutes**, configurable per node/policy/queue per docs.
- That reflects an **overdue ACK**, distinct from an `unknown delivery tag` caused by buggy ACK code.

Always record **RabbitMQ version**, queue type, timeout policy, and exact log text before claiming "the channel closed from duplicate ACKs."

## 4. Seven Root Cause Categories to Check First

| Priority | Bug | Core Cause | How to Confirm |
| --- | --- | --- | --- |
| 1 | **Double ACK/NACK** | Same tag settled twice | Trace whether any delivery executes >1 terminal action |
| 2 | **Wrong Channel** | Delivered on A, ACKed on B | Log connection/channel identities at receive and ACK |
| 3 | **`autoAck=true` yet code still ACKs** | Broker already marked delivery settled | Check `basicConsume(...autoAck...)` or Spring `NONE` |
| 4 | **`multiple=true` + async out-of-order** | Batch ACK sweeps unfinished lower tags | Log completion order and batch ACK calls |
| 5 | **Spring `AUTO` + manual ACK** | Container ACKs and listener also ACKs | Check factory `AcknowledgeMode` and listener signature |
| 6 | **Stale ACK after reconnect / new channel** | Old task settles prior-epoch tag/channel | Track recovery generation and shutdown/recreate timeline |
| 7 | **Concurrent `Channel` sharing** | Threads share publish/ACK/close, causing frame interleaving or ACK races | Search codebase for singleton `Channel` or pool usage |

Remember `basicNack` and `basicReject` are also **terminal settlements**: once sent, never follow with an ACK on that tag. Double-settlement frequently happens when `basicAck` throws an `IOException` and a catch block reflexively calls `basicNack`.

### 4.1. Double-ACK Example

```java
// WRONG: demo only — never copy into production.
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false); // tag settled
channel.basicAck(tag, false); // broker throws unknown delivery tag
```

Audit every path:

- `try` block ACKs, then `finally` ACKs again;
- Error handler NACKs, then an interceptor ACKs;
- Listener ACKs manually under Spring `AUTO`;
- Both a retry helper and callback settle the same tag;
- Early `return` forgets to bypass shared `finally` settlement.

### 4.2. Wrong-Channel Example

```java
// WRONG: received on consumerChannel, ACKed on anotherChannel.
long tag = delivery.getEnvelope().getDeliveryTag();
anotherChannel.basicAck(tag, false);
```

Some apps allocate a shared `Channel ackChannel` at startup and try ACKing all consumers through it. That breaks because tags are not global. Keep the receiving channel paired with each delivery and ACK on that **exact** channel.

### 4.3. `autoAck` Leaves Zero Outstanding Deliveries

```java
// WRONG:
boolean autoAck = true;
consumerChannel.basicConsume("orders.work", autoAck, callback, tag -> {});

// Inside callback:
consumerChannel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
```

Under `autoAck`, the broker marks the delivery settled as it dispatches it; zero pending acknowledgements exist. Pass `autoAck=false` whenever manual ACKs are required.

### 4.4. Out-of-Order Multiple ACK Example

```text
One channel delivers tags: 41, 42, 43, 44.

Task #44 finishes fast.
Thread D calls basicAck(44, multiple=true).
=> Broker ACKs 41/42/43/44, including still-running 41/42/43.

Task #41 finishes later.
Thread A calls basicAck(41, multiple=false).
=> unknown delivery tag 41 -> broker closes channel.

Secondary damage:
  if #42/#43 subsequently fail, the broker already marked them ACKed,
  causing silent business loss without redelivery.
```

**Wrapping in `synchronized(channel)` does not fix this.** Locking prevents frame interleaving, not premature settlement under `multiple=true`: ACKing a higher tag still wipes lower unfinished tags. Use `multiple=false` per independent completion, or build a verified **contiguous completed-prefix** batch ACK coordinator.

## 5. Java Client `Channel` and Thread Safety: Safe Patterns

### 5.1. One Connection Holds Many Channels; Never Share One Channel Casually

```mermaid
flowchart TB
    CN["Single TCP Connection (long-lived)"] --> P1["Publisher channel P1"]
    CN --> P2["Publisher channel P2"]
    CN --> C1["Consumer channel C1"]
    CN --> C2["Consumer channel C2"]
    P1 --> T1["Publisher thread / pool lease"]
    P2 --> T2["Publisher thread / pool lease"]
    C1 --> H1["Consumer callback + ACK coordination C1"]
    C2 --> H2["Consumer callback + ACK coordination C2"]
```

Per the RabbitMQ Java Client guide:

- Share a **Connection** across threads, giving each logical consumer/publisher path its own channel or an **exclusively leased** pooled channel.
- `Channel` is not meant as an application-wide multithreaded singleton.
- Narrow operations may tolerate concurrency, yet general channel calls are not thread-safe.
- Concurrent `basicPublish` on a shared channel can **interleave AMQP frames**, triggering connection-level protocol errors; either synchronize explicitly or—far better—use separate channels.
- Keep channels reasonably long-lived; **never open a fresh channel per message**.
- Java Client dispatches consumer callbacks via a Connection executor (not necessarily the thread that created the Channel); callbacks per channel fire in delivery order, while user-spawned worker threads finish unpredictably.
- Single-message `multiple=false` ACKs from another worker thread **can be safe** while the channel lifecycle stays valid; `multiple=true` from unordered concurrent workers is **unsafe**.

### 5.2. Anti-Pattern: Singleton Channel Shared Across a Pool

```java
// WRONG: sharedChannel is a singleton used concurrently by worker threads.
class UnsafePublisher {
    private final Channel sharedChannel;

    UnsafePublisher(Channel sharedChannel) {
        this.sharedChannel = sharedChannel;
    }

    void publish(String key, byte[] body) throws Exception {
        sharedChannel.basicPublish("orders.events", key, null, body);
        // Concurrent calls from other threads can interleave frames.
    }
}
```

Use **one channel per publishing thread** or a channel pool leasing exclusive ownership at any moment. In Spring AMQP, rely on `RabbitTemplate`/`CachingConnectionFactory` rather than holding a raw global `Channel`.

### 5.3. Offloading Callbacks to Worker Pools

Suppose callbacks on a channel execute quickly and offload work:

```java
executor.submit(() -> processAndAck(sharedChannel, tag, body));
```

Completion order decouples immediately from delivery order; `handleDelivery` returns fast and keeps pulling newer tags while workers churn on older ones. Safe async offloading requires:

- Never calling `multiple=true` unless contiguous lower tags are verified settled.
- Never dropping `deliveryTag` into a global queue stripped of channel/epoch identity.
- Bounding concurrent in-flight tasks with `basicQos(prefetch)` and DB capacity.
- Blocking stale worker completions from ACKing after channel shutdown/recovery.
- Draining/synchronizing pools and ACK dispatchers cleanly during consumer cancellation.

### 5.4. Publisher Confirm Callbacks vs. Consumer ACK Dispatchers

A shared `Channel` doing both publishing and consuming receives:

- Broker publisher confirm callbacks tracking **outbound publish sequences**.
- Consumer delivery callbacks carrying **inbound delivery tags**.

Never mix them inside one `Map<Long, Message>` keyed solely by `long tag`. Even if handled in one component, enforce distinct types, channel sessions, and correlation IDs—better yet, **separate publisher and consumer channels completely**.

## 6. Java Client: Correct Synchronous Single-Message ACK Consumer

### 6.1. Structural Rules

```mermaid
flowchart TD
    R["basic.deliver(tag, channel)"] --> TRY["Business process"]
    TRY --> OK{"Outcome"}
    OK -- Success --> DB["DB transaction committed"]
    DB --> ACK["basicAck(tag, false) - SAME channel"]
    OK -- Permanent failure --> NACK["basicNack(tag, false, false) - DLX if configured"]
    OK -- Transient failure --> REQ["Retry/backoff, no hot infinite requeue"]
    ACK --> E["No second settle"]
    NACK --> E
    REQ --> E
```

**Avoid:** wrapping both `process()` and `basicAck()` inside one `try/catch(Exception)` that calls `basicNack()` on catch. If `basicAck` transmitted partially or threw an `IOException`, falling back to `basicNack` double-settles or runs on a broken channel.

### 6.2. Simple Java Client Example

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class SafeManualAckConsumer {

    interface Processor {
        // Applies business DB changes and idempotency inside one transaction.
        void commitIdempotently(String json) throws Exception;
    }

    static void start(ConnectionFactory factory, Processor processor)
            throws Exception {

        Connection connection = factory.newConnection("orders-consumer");
        Channel channel = connection.createChannel();

        channel.basicQos(16);
        channel.addShutdownListener(
            signal -> System.err.println("consumer channel closed: "
                                          + signal.getReason()));

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String json = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

            try {
                processor.commitIdempotently(json);
            } catch (Exception businessFailure) {
                // Demo: permanent failures route to DLX if configured.
                // Production must classify transient vs. permanent.
                channel.basicNack(tag, false, false);
                return; // NEVER ACK afterward
            }

            // ACK I/O sits outside the businessFailure catch block.
            // Never call NACK as a "fallback" if basicAck throws I/O:
            // broker settlement state may be UNKNOWN.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
            "orders.work", false, callback, consumerTag -> {});

        // Simple demo lifecycle; real apps need shutdown hooks,
        // graceful draining, and in-flight checks before closing.
        new CountDownLatch(1).await();
    }
}
```

**Explanation:**

- `false` in `basicConsume` selects **manual-ack mode**.
- `tag` comes from the delivery envelope; `channel` is the consumer's channel.
- `basicAck(tag, false)` settles **one** delivery without accidental batching.
- On business failures, `basicNack(tag, false, false)` dead-letters if a DLX exists, or drops otherwise—so always configure a DLQ.
- If DB commit finishes before a lost ACK, the broker redelivers; `processor` relies on an `eventId` unique constraint.
- `CountDownLatch(1).await()` keeps the demo alive rather than representing production lifecycle management.
- Add retry/backoff/poison circuit breakers per module policy.

### 6.3. Never Use `finally` to Blanket-ACK

```java
// WRONG:
try {
    processor.process(body);
    channel.basicAck(tag, false);
} catch (Exception e) {
    channel.basicNack(tag, false, false);
} finally {
    channel.basicAck(tag, false); // double settle
}
```

Settlement requires **exactly one terminal decision**. An app-side FSM (`RECEIVED → PROCESSING → ACK_SENT / NACK_SENT / UNKNOWN`) guards against firing >1 settlement locally, though it does not replace broker-side checks or resolve network uncertainty.

## 7. Multithreaded Processing: Decoupling Work from Settlement

### 7.1. Two Viable Strategies

**Strategy A — Multiple Independent Consumer Channels:**

- Each consumer/channel runs synchronously or scales via framework concurrency.
- Scale by spinning up multiple consumer channels instead of sharing one global singleton channel.
- In Spring `SimpleRabbitListenerContainerFactory`, tune `concurrentConsumers`/`maxConcurrentConsumers` carefully; the container manages each consumer's channel lifecycle.
- Size prefetch to DB throughput rather than cranking concurrency blindly.

**Strategy B — One Channel Feeding a Worker Pool with Serialized ACKs:**

- Consumer callback captures `deliveryTag` and payload paired with `channelIdentity + generation`.
- Worker threads execute business transactions and emit immutable outcomes.
- A dedicated per-channel ACK coordinator checks lifecycle, generation, and DB outcome before calling `basicAck(tag, false)` or `basicNack(tag, false, ...)`.
- Never send `multiple=true` when workers finish out of order.
- On channel closure, the coordinator **discards stale outcomes rather than ACKing on a new channel**, letting broker redelivery + idempotent consumers reconcile cleanly.
- Enforce bounded executor queues and backpressure to stop unbounded memory growth.

### 7.2. ACK Coordinator Pseudocode with Channel Generations

```text
onDelivery(channel, generation, delivery):
    tag = delivery.envelope.deliveryTag
    workerPool.submit(() -> {
        result = processBusinessIdempotently(delivery.body)
        completionQueue.put({
            sameChannel: channel,
            generation: generation,
            tag: tag,
            outcome: result
        })
    })

ackCoordinator(single-thread per-channel):
    completion = completionQueue.take()
    if channel closed OR generation != currentGeneration:
        mark "stale outcome; broker redelivery will reconcile"
        do NOT ack/nack on new channel
    else if outcome == BUSINESS_COMMITTED:
        channel.basicAck(tag, multiple=false)
    else if outcome == PERMANENT_FAILURE:
        channel.basicNack(tag, multiple=false, requeue=false)
    else:
        retry per explicit bounded/backoff policy

onChannelShutdown:
    increment generation
    stop accepting stale completions
    close/replace channel via lifecycle owner
    rely on broker redelivery + idempotent DB
```

This is **architectural pseudocode**, not verbatim Java Client API. Synchronize epoch checks atomically with ACK dispatch so a recovery event cannot race between checking `generation` and calling `basicAck`. Tie ownership and shutdown/recovery into one serialized lifecycle instead of merely checking `channel.isOpen()`.

### 7.3. Hazardous Concurrent ACK Pattern

```java
// WRONG: workers complete out of tag order while batch-ACKing a range.
pool.submit(() -> {
    businessWork(body);
    consumerChannel.basicAck(tag, true);
});
```

Even wrapping `basicAck` in `synchronized (consumerChannel)` leaves completions arriving in order `44, 41, 43, 42`; batch-ACKing 44 still clears unfinished tasks 41–43. Minimal fix: `multiple=false` per task paired with strict channel lifecycle tracking.

### 7.4. Publisher Channel Pools vs. Consumer Channels

Publishers can safely borrow **exclusively leased channels** from a pool, returning a channel **after** handling its correlated confirms. Never copy that design into "borrow any random pooled channel to ACK a consumer delivery"—consumer ACKs **must go over the exact delivery channel**.

A consumer channel must remain bound to its subscription/deliveries until settlement or shutdown. Borrowing another pooled channel—even one bearing the same numeric ID after a reconnect—is broken by design.

## 8. Spring AMQP: Who Owns Acknowledgement?

### 8.1. Three Listener Container Modes

Spring AMQP defines `AcknowledgeMode` as **`AUTO`, `MANUAL`, `NONE`**. Notice Spring `AUTO` is completely different from broker `autoAck`:

| Spring Mode | Who Sends Consumer ACK? | What Listener Code Should Do | Risk When Misused |
| --- | --- | --- | --- |
| `AUTO` | **Container** upon clean listener return; rejects/nacks on exceptions per config | Run business logic, return or throw; **never call `basicAck`** | Manual ACK + container ACK → unknown tag |
| `MANUAL` | **Listener code or framework async return support** | Settle tag explicitly on the injected channel; never double-ACK if async future owns it | Forgotten ACK → Unacked/timeout; double ACK |
| `NONE` | **Broker auto-ack** upon dispatch; zero pending ACKs | Never call `basicAck`; accept at-most-once trade-off | Manual ACK → unknown tag or invalid state |

Spring `AUTO` means *container-managed manual AMQP ack*, **not** `basicConsume(autoAck=true)`. Under Spring `MANUAL`, enforce clear ownership—never let listener code, error handlers, async callbacks, and retry interceptors settle the same delivery independently.

### 8.2. Explicit `MANUAL` Container Configuration

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderAckConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory orderManualAckFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(3);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(16);
        return factory;
    }
}
```

This creates a **dedicated factory** for manual-ACK listeners. In Spring Boot, custom factory beans may bypass auto-configured customizations unless configured explicitly—verify versions, connection factories, retries, advice chains, and error handlers.

### 8.3. `MANUAL` Listener Using Container-Supplied Tag and Channel

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderManualAckListener {

    private final OrderProcessor processor;

    public OrderManualAckListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        id = "orders-manual-consumer",
        queues = "orders.work",
        containerFactory = "orderManualAckFactory"
    )
    public void handle(
            String json,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag)
            throws IOException {

        try {
            processor.commitIdempotently(json);
        } catch (NonRetryableOrderException error) {
            channel.basicReject(tag, false); // DLX if configured
            return; // Prevent any subsequent ACK
        } catch (TransientOrderException error) {
            // Production: bounded retry/backoff, never a hot loop.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK strictly this delivery tag on the container-provided channel.
        channel.basicAck(tag, false);
    }
}
```

`OrderProcessor` and both exception classes represent **application components** to implement. Here transient failures NACK `requeue=false` to a DLQ managed by a delayed retry policy rather than hot-requeuing; tailor retry delays and DLX routing to your SLA.

**Operational rule:** An `IOException` on `basicAck` must not fall back into `basicNack` with the same tag. The settlement state is unknown and the channel may already be closed; let reconnect, redelivery, and idempotency resolve it.

### 8.4. `AUTO` Listener: Let Spring Handle ACKs

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderAutoAckListener {

    private final OrderProcessor processor;

    OrderAutoAckListener(OrderProcessor processor) {
        this.processor = processor;
    }

    // Factory must actually run in AcknowledgeMode.AUTO (Spring default).
    @RabbitListener(
        id = "orders-auto-consumer",
        queues = "orders.work",
        ackMode = "AUTO"
    )
    void handle(String json) {
        processor.commitIdempotently(json);
        // DO NOT call Channel.basicAck; container ACKs on clean return.
    }
}
```

In `AUTO`:

- Thrown exceptions pass through container advice and error handling (`defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, retries, recoverers).
- Catching exceptions and **returning normally** fools the container into ACKing failed business work.
- Annotating `@Async void` lets the method return before DB work finishes, ACKing prematurely; use Spring-supported async return types instead of fire-and-forget.
- Never mix manual ACKs into `AUTO` just because a method injects `Channel`.

### 8.5. Anti-Pattern: Manual ACK Inside an `AUTO` Factory

```java
// WRONG when factory runs in AcknowledgeMode.AUTO:
@RabbitListener(queues = "orders.work")
public void handle(String json, Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

    processor.commitIdempotently(json);
    channel.basicAck(tag, false); // listener ACKs once
    // Container AUTO ACKs again on method return -> double settle.
}
```

**Fix:** pick one owner:

1. **`AUTO`:** remove `Channel.basicAck`/`basicNack`/`basicReject` and let the container settle.
2. **`MANUAL`:** set `AcknowledgeMode.MANUAL` (on factory or `@RabbitListener(ackMode="MANUAL")`) and settle once.
3. **Async return type:** let the framework settle upon completion; **never** add manual `basicAck` calls.

### 8.6. Async `@RabbitListener` Return Types: Framework-Coordinated Settlement

Spring AMQP supports listeners returning `CompletableFuture<?>`, `Mono<?>`, and Kotlin `suspend`. Per Spring docs, async returns require `MANUAL` so the consumer thread never ACKs prematurely; starting around Spring AMQP 2.2.21 / 2.3.13 / 2.4.1, the framework automatically switches to `MANUAL` upon detecting async return types.

**Conceptual example:**

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderAsyncListener {

    private final OrderProcessor processor;
    private final Executor boundedWorkerExecutor;

    OrderAsyncListener(OrderProcessor processor, Executor boundedWorkerExecutor) {
        this.processor = processor;
        this.boundedWorkerExecutor = boundedWorkerExecutor;
    }

    @RabbitListener(
        id = "orders-async-consumer",
        queues = "orders.async",
        ackMode = "MANUAL"
    )
    CompletableFuture<Void> handle(String json) {
        // Spring handles ACK/NACK once the future finishes.
        // NEVER call Channel.basicAck() inside the future.
        return CompletableFuture.runAsync(
            () -> processor.commitIdempotently(json),
            boundedWorkerExecutor);
    }
}
```

- `OrderProcessor` applies DB changes idempotently; `Executor` must enforce bounded queues, concurrency, and rejection policies.
- Catch errors thrown *prior to future construction* and return a failed future rather than throwing synchronously outside the async contract, per Spring AMQP docs.
- Spring ACKs/NACKs upon completion; **never** let another callback settle the same tag.
- Requeue semantics on failed futures depend on error type, `defaultRequeueRejected`, and container config—guard against infinite poison retries.
- Test on your exact Spring AMQP version, as async return semantics evolved across releases.

### 8.7. Multiple Listener Containers Do Not Mean Sharing One Consumer Channel

With `SimpleMessageListenerContainer`/`DirectMessageListenerContainer`, the framework manages channel/consumer lifecycles. `concurrency=8` creates multiple isolated consumers/channels—it **never** justifies grabbing delivery A's `Channel` and passing it globally for other threads to ACK sibling consumers' tags.

Never store container-managed `Channel`s in static fields, global `ConcurrentHashMap<Long, Channel>` maps keyed only by tag, or borrow random publisher channels via `RabbitTemplate.execute(...)` to ACK consumer deliveries.

## 9. Recovery: Stale ACKs from Old Channels and Java Client Semantics

### 9.1. Disconnect Timeline Between DB Commit and ACK

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant CH as Channel epoch N
    participant DB as Business DB
    participant RK as Recovered Channel epoch N+1
    MQ->>CH: Deliver event E-83, tag 17
    CH->>DB: Commit E-83
    Note over CH,MQ: TCP resets before ACK confirms
    MQ->>MQ: Channel lost; outstanding delivery requeued
    CH-->>RK: Client automatic connection/channel recovery
    MQ->>RK: Redeliver E-83, new delivery tag
    RK->>DB: Check idempotency -> already committed
    RK->>MQ: ACK new delivery tag
```

Once a channel recreates, the delivery tag counter resets. **Never** take tag `17` from the dead epoch and send it over the recovered channel.

### 9.2. Java Client Automatic Recovery Has Built-In Safeguards

Per the Java Client guide:

- On automatic recovery, the client recreates channels, consumers, and topologies as configured.
- Broker-side delivery tags reset post-recovery.
- The library tracks, offsets, and remaps delivery tags monotonically from the client's perspective.
- `Channel.basicAck/basicNack/basicReject` translates adjusted tags back to live broker tags.
- **Stale acknowledgements from prior epochs are silently suppressed** once detected as belonging to an old session.
- Applications must still tolerate redelivery via idempotency.

Hence **never claim every late ACK after reconnect guarantees `unknown delivery tag`**. Behavior depends on client version and whether code uses recovered channels vs. manual channel creation; best practice remains never reusing old tags across lifecycle transitions.

### 9.3. Protocol Channel Errors Are Not Auto-Recovered by Java Client

The RabbitMQ Java Client docs explicitly emphasize:

- Automatic recovery targets connection/I/O failures, missed heartbeats, and network drops.
- **A channel-level protocol exception (such as `unknown delivery tag`) does NOT trigger automatic connection recovery.**
- A channel closed by a protocol error stays closed even while the TCP connection lives on.
- Application code or framework containers must reopen consumers **only after fixing the protocol bug**.

**Never write a retry loop calling `basicAck(tag)` on a closed channel**—that merely spams `AlreadyClosedException`. Likewise, never restart broker nodes to fix a client protocol mistake.

### 9.4. Spring Listener Container vs. Raw Java Client Recovery

- In **raw Java Client**, your app owns channel/consumer recovery via shutdown/recovery listeners and protocol error handling.
- In **Spring AMQP**, listener containers and `CachingConnectionFactory` manage consumer restarts; avoid mixing raw Java Client automatic recovery with Spring's own recovery without careful design.
- In-flight invocations (especially async completions) may finish after a container restart; guard against settling deliveries from dead generations.
- Log listener IDs, channel generations, and consumer tags when debugging—never trust raw channel number `7` alone since channel numbers reuse after reconnects.

### 9.5. Non-Tag 406 Channel Closures

If `AlreadyClosedException` strikes right after deployment, trace the **causal broker shutdown reason**:

```text
PRECONDITION_FAILED - inequivalent arg 'x-queue-type' for queue orders.work
```

That is a topology mismatch (often triggered by `RabbitAdmin` auto-declaring on startup), not double ACKing. Never alter `ackMode` when queue arguments conflict.

## 10. Production Investigation Runbook: Follow Evidence in Order

### 10.1. First Ten Minutes: Don't Rush to Restart RabbitMQ

1. Record exact **timestamp, node, vhost, connection name, channel number, consumer tag, delivery tag, and error reply-text**.
2. Inspect broker and app logs to isolate **the very first failing operation** (ACK/NACK/reject vs. declare/timeout).
3. Chart channel close/reopen rates, consumer count, Ready/Unacked, redeliveries, and DLQ depth.
4. Confirm active listener settings: Java `basicConsume(autoAck)` or Spring `AUTO`/`MANUAL`/`NONE`.
5. Check recent deployments for newly added `ExecutorService`, `CompletableFuture`, parallel streams, or ACK changes.
6. Audit channel sharing: static `Channel` singletons, global ACK pools, or wrong-channel ACKs.
7. If `basicAck(tag, true)` appears, inspect completion order and lower outstanding tags.
8. Check reconnect/restart timelines for stale completions crossing epochs.
9. Protect business state: outbox/`UNKNOWN` confirms, consumer DB idempotency, DLX/poison handling.
10. Canary fixes in test environments rather than sparking prod restart storms or breaking quorum.

### 10.2. Read-Only Broker CLI Inspection

```bash
# RabbitMQ cluster topology and node health:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics status

# Queue backlog and consumer count per vhost:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers

# Channel outstanding deliveries; columns per RabbitMQ CLI docs:
rabbitmqctl list_channels \
  connection consumer_count messages_unacknowledged messages_unconfirmed prefetch_count

# Connected clients and channel/consumer counts:
rabbitmqctl list_connections name user state peer_host channels

# Consumer metadata:
rabbitmqctl list_consumers -p /shop

# For quorum queues:
rabbitmq-queues quorum_status -p /shop orders.work
```

**Notes:**

- CLI queries target the contacted node; aggregate across nodes/vhosts for cluster-wide views.
- `messages_unacknowledged` counts unACKed deliveries, **not** uncommitted business events.
- Channel `messages_unconfirmed` counts outbound publisher confirms, **not** consumer ACKs.
- Closed channels disappear from `list_channels`; rely on historical logs and metrics around failure time.
- Never log message bodies, passwords, or tokens just to trace tags; delivery tag + privacy-safe `eventId` suffices.

### 10.3. Structured Application Log Schema

```json
{
  "event": "rabbitmq.consumer.settlement",
  "application": "orders-worker",
  "listenerId": "orders-manual-consumer",
  "connectionName": "orders-worker-pod-07",
  "channelId": "CH-SESSION-93",
  "consumerTag": "orders-ctag-1",
  "deliveryTag": 42,
  "eventId": "E-5832",
  "settlement": "ACK",
  "multiple": false,
  "businessCommit": "COMMITTED",
  "thread": "listener-3",
  "epoch": 93
}
```

`channelId` and `epoch` are **application instrumentation fields** (not emitted in this form by RabbitMQ). Hash/redact sensitive `eventId`s and **never** put `eventId` or `deliveryTag` into Prometheus labels.

### 10.4. Correlating Three Evidence Sources

| Source | What to Collect | Blind Spot |
| --- | --- | --- |
| Broker logs | `channel.close 406`, full `reply-text`, channel/connection | Cannot see whether DB committed |
| Java/Spring logs | Delivery receive time, ACK/NACK call, thread, listener config | App logging "ACK sent" doesn't prove broker received it |
| DB / outbox / inbox | Unique event IDs, commit timestamps, pending/confirmed | Knows nothing of broker tags or channels |
| Metrics | Rates/latencies, channel closures, Ready/Unacked, redeliveries | Aggregates can mask single-event bugs |
| Distributed traces | Consumer invocations, DB spans, outbound publishes | Sampling may drop failing events |

Accurate RCA links **delivery lifecycle** to **business transaction state**, never stopping at a stack trace.

### 10.5. Cascading Failures After One 406

When a channel shuts down, every in-flight task on it fails, throwing hundreds of `AlreadyClosedException` stack traces. **Focus on the initial causal exception**, then check whether unACKed messages requeued and processed idempotently.

Never page "RabbitMQ outage" for a client-triggered 406 while cluster nodes remain healthy; alert on consumer quality, redelivery/retry rates, and business SLOs.

## 11. Impact on Data Consistency and Integrity

### 11.1. Three States to Distinguish

| State | Possible After Unknown Tag? | Risk |
| --- | --- | --- |
| DB uncommitted; delivery requeued | Yes | Normal redelivery; handled by retry/failure flow |
| DB committed; ACK lost/unsent; delivery requeued | Yes | Duplicate processing unless idempotent |
| Message batch-ACKed (`multiple=true`) before DB commit | Yes | **Silent business loss** since broker won't redeliver settled tags |
| `UNKNOWN` publisher confirm from network failure | Can co-occur in incident | Duplicate publishes on retry unless outboxed |
| Queue/DLX deleted by 406 | Not a direct effect | If topology vanished, investigate separate cause |
| Channel closed and consumer restarted | Depends on client/container | Redelivery/lag spikes; doesn't prove full data recovery |

### 11.2. Database Idempotency

Standard SQL pattern:

```sql
-- Inbox table lives in the app DB, never inside RabbitMQ.
CREATE TABLE consumer_inbox (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Inside the SAME DB transaction as business changes:
-- INSERT event_id (unique) -> if conflict/exists, skip side effect.
-- APPLY business changes.
-- COMMIT.
-- ONLY after COMMIT succeeds, send RabbitMQ ACK.
```

Depending on SQL engine, use `INSERT ... ON CONFLICT DO NOTHING` (PostgreSQL), `MERGE`, or unique constraints. Always wrap **inbox insertion and business writes** in the exact same transaction; recording an inbox row in a separate autocommit transaction loses work if the business write crashes.

### 11.3. DLX/DLQ + NACK Does Not Guarantee Permanent Storage

With `basicNack(tag, false, false)`:

- Valid DLX/binding routes the message to a destination queue.
- Missing DLX or broken routing discards or drops the message per queue type/safety settings.
- Quorum queues implement distinct dead-lettering strategies and delivery limits—verify for your exact release.
- Never call `basicNack(tag, true, true)` from worker pools: batch-nacking requeues unrelated deliveries improperly.
- Never infinite-loop `basicNack(requeue=true)` on poison messages.

Broker requeuing caused by a 406 channel close differs from intentional app `basicNack(requeue=false)`—track both separately in monitoring.

## 12. Two-Axis Error Diagnosis Flowchart

```mermaid
flowchart TD
    ERR["PRECONDITION_FAILED - unknown delivery tag N"] --> MODE{"Consumer ACK mode?"}
    MODE -- "Java autoAck=true / Spring NONE" --> A["Code manually ACKed an auto-acked delivery"]
    MODE -- "Spring AUTO" --> B["Check manual basicAck/Nack + container ACK"]
    MODE -- "Manual" --> CH{"ACK on same channel + same epoch?"}
    CH -- No --> W["Cross-channel or stale delivery tag"]
    CH -- Yes --> COUNT{"How many settlements per tag?"}
    COUNT -- ">=2" --> DOUBLE["Double ACK/NACK/Reject, finally/interceptors"]
    COUNT -- "1 time" --> MULTI{"Any basicAck(multiple=true) in pool?"}
    MULTI -- Yes --> BATCH["Batch ACK swept lower outstanding tags"]
    MULTI -- No --> REC["Compare broker/client logs, recovery, tag collisions"]
    A --> FIX["Fix ownership; test consumer restarts and redeliveries"]
    B --> FIX
    W --> FIX
    DOUBLE --> FIX
    BATCH --> FIX
    REC --> FIX
```

Treat this diagram as a **diagnostic guide**, not an exhaustive oracle: a cross-channel ACK whose numeric tag collides with an active delivery on the wrong channel skips 406 completely while silently ACKing the wrong item. Only negative testing and event-ID auditing catch silent mis-ACKs.

## 13. JUnit 5 Integration Tests: Reproducing `unknown delivery tag` Deterministically

### 13.1. Test Environment Rules

Run strictly against an isolated test broker, never production queues:

- RabbitMQ 4.3+/4.4 or your target production version;
- JUnit Jupiter + supported RabbitMQ Java Client;
- Dedicated Testcontainers `RabbitMQContainer` (pin exact image version, never `latest`) or local broker;
- Random/exclusive test queues so parallel workers stay isolated;
- Zero mutations to production broker configuration;
- Dedicated connections/channels opened and cleanly closed per test.

For Testcontainers, pass the container's mapped AMQP host/port into `ConnectionFactory`. The class below targets `localhost:5672` to stay independent of a specific Testcontainers major version; swap in your Testcontainers factory in CI.

### 13.2. Testing ACK on a Channel That Never Received the Delivery

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.ShutdownSignalException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class AckProtocolIT {

    static ConnectionFactory testFactory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("localhost"); // Lab only; CI uses Testcontainers host/port
        f.setPort(5672);
        return f;
    }

    @Test
    void ackOnWrongChannelClosesOnlyThatChannel() throws Exception {
        try (Connection conn = testFactory().newConnection("ack-wrong-channel-it")) {
            Channel receiver = conn.createChannel();
            Channel other = conn.createChannel();

            String q = receiver.queueDeclare(
                "", false, true, true, null).getQueue();

            receiver.basicPublish(
                "", q, null, "E-001".getBytes(StandardCharsets.UTF_8));

            GetResponse delivery = receiver.basicGet(q, false);
            assertNotNull(delivery);
            long tagFromReceiver = delivery.getEnvelope().getDeliveryTag();

            CountDownLatch shutdown = new CountDownLatch(1);
            AtomicReference<ShutdownSignalException> cause =
                new AtomicReference<>();

            other.addShutdownListener(signal -> {
                cause.set(signal);
                shutdown.countDown();
            });

            // WRONG ON PURPOSE: other never received any delivery.
            other.basicAck(tagFromReceiver, false);

            assertTrue(shutdown.await(10, TimeUnit.SECONDS));
            assertNotNull(cause.get());
            AMQP.Channel.Close reason =
                (AMQP.Channel.Close) cause.get().getReason();

            assertEquals(406, reason.getReplyCode());
            assertTrue(reason.getReplyText().contains("unknown delivery tag"));

            // receiver stays healthy despite wrong ACK on other.
            assertTrue(receiver.isOpen());
            receiver.basicAck(tagFromReceiver, false);
        }
    }
}
```

What this demonstrates:

- `other` holds zero deliveries, making the tag unknown on `other`.
- RabbitMQ closes **only `other`** with 406, leaving the connection open.
- `receiver` stays open and ACKs its own delivery cleanly.
- `CountDownLatch` awaits asynchronous shutdown rather than assuming `basicAck` throws inline.
- Because the queue is exclusive to the test connection, cleanup is automatic without touching production data.

### 13.3. Testing Double ACK on the Same Channel

```java
@Test
void doubleAckClosesConsumerChannel() throws Exception {
    try (Connection conn = testFactory().newConnection("double-ack-it")) {
        Channel ch = conn.createChannel();
        String q = ch.queueDeclare("", false, true, true, null).getQueue();
        ch.basicPublish("", q, null, new byte[] {1});

        GetResponse delivery = ch.basicGet(q, false);
        assertNotNull(delivery);
        long tag = delivery.getEnvelope().getDeliveryTag();

        CountDownLatch shutdown = new CountDownLatch(1);
        AtomicReference<ShutdownSignalException> cause =
            new AtomicReference<>();

        ch.addShutdownListener(s -> {
            cause.set(s);
            shutdown.countDown();
        });

        ch.basicAck(tag, false); // First ACK valid.
        ch.basicAck(tag, false); // WRONG ON PURPOSE.

        assertTrue(shutdown.await(10, TimeUnit.SECONDS));
        assertNotNull(cause.get());
        AMQP.Channel.Close reason =
            (AMQP.Channel.Close) cause.get().getReason();

        assertEquals(406, reason.getReplyCode());
        assertTrue(reason.getReplyText().contains("unknown delivery tag"));
    }
}
```

Add this method directly inside `AckProtocolIT` above, reusing imports. Async shutdown assertions catch the asynchronous `channel.close` method cleanly.

### 13.4. Testing ACK After an Auto-Ack Delivery

Verify the same 406 error using `basicGet(queue, true)`:

```java
// WRONG ON PURPOSE, integration test only:
GetResponse delivery = ch.basicGet(q, true); // broker auto-acks immediately
long tag = delivery.getEnvelope().getDeliveryTag();
ch.basicAck(tag, false); // zero unsettled deliveries remain
// Assert channel.close 406 via ShutdownListener/CountDownLatch.
```

**Never run this on a shared production queue**, as `autoAck=true` removes messages immediately before business processing.

### 13.5. Cross-Channel Collision Test — Even Worse Than 406

Test wrong-channel ACKs when numeric tags **collide**:

```text
Channel A (consumer A) receives A-1 with tag=1.
Channel B (consumer B) receives B-1 with tag=1.

Business A-1 finishes, yet code sends:
    Channel B.basicAck(1, false)

RabbitMQ finds valid tag=1 on B:
    B-1 gets ACKed before processing completes.
    A-1 stays unACKed on A.
    Zero unknown delivery tag 406 errors occur.

If A closes later:
    A-1 redelivers, B-1 never redelivers.
```

**This bug can only be caught by asserting business event IDs**, never channel exceptions. In a test broker, create colliding tags on A and B, mistakenly ACK on B, verify `B-1` disappears from Ready/Unacked while `A-1` stays outstanding, and confirm business state invariant checks catch the gap.

## 14. Concurrency Tests: Batch ACKs and Out-of-Order Completion

### 14.1. Use Latches Instead of `Thread.sleep`

Deterministic concurrency tests enforce completion order via `CountDownLatch` or `CompletableFuture`:

```text
1. Broker delivers tags 1, 2, 3 on Channel C.
2. Worker for tag 1 blocks on latch WAIT.
3. Workers for tag 2 and tag 3 complete.
4. Unsafe code calls basicAck(3, multiple=true).
5. Release latch for worker tag 1.
6. Unsafe code calls basicAck(1, multiple=false).
7. Await channel.shutdown 406 (do not expect synchronous IOException).
8. Observe that tag 1 was prematurely ACKed at step 4.
9. Fix code: call basicAck(tag, multiple=false) per completion.
10. Re-run: zero 406 errors and zero ACKs prior to DB commit.
```

Confirm all deliveries arrive on **the exact same channel**—if your test accidentally gives each worker its own channel, `multiple=true` won't span sibling tags and the test passes falsely.

### 14.2. Unit Testing an ACK Settlement Policy

Guard settlement transitions with an app-side tracker:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class SettlementTracker {
    private final ConcurrentMap<String, Boolean> settled =
        new ConcurrentHashMap<>();

    // ownerSession may be an opaque channel epoch;
    // NEVER key globally on deliveryTag alone.
    boolean firstDecision(String ownerSession, long deliveryTag) {
        String key = ownerSession + ":" + deliveryTag;
        return settled.putIfAbsent(key, Boolean.TRUE) == null;
    }
}
```

Test assertions:

- Two callbacks for the same `(ownerSession, tag)`: only one returns `true`.
- Two channels sharing numeric tags: keys stay distinct with zero collisions.
- Recovery increments `ownerSession`: old completions never settle new tags.
- Track business metrics by `eventId`, separate from channel-delivery trackers.

**Warning:** Unit trackers validate app-side guards only—they **never prove** the broker received the ACK or survived network drops. Pair `firstDecision(...)` with epoch lifecycle checks and never mark business outcomes completed prematurely when `basicAck` hits a network fault.

### 14.3. Testing Worker Pool Backpressure

When consumers pull 1,000 deliveries faster than pools execute:

- Size `prefetch` per consumer to bound in-flight load.
- Enforce bounded worker queues rather than buffering infinite bodies/channels/tags.
- On pool rejection, execute NACK/retry policies on the **right channel**—never silently drop ACKs.
- Gracefully pause/drain containers if downstream DB stalls.
- In Spring, remember `concurrentConsumers` creates isolated channels rather than pooling tags across one shared channel.

### 14.4. Testing Recovery Epochs

Critical race condition:

```text
T0 Callback receives E-23/tag=17 on Channel session S1.
T1 Worker runs a slow DB transaction.
T2 TCP drops; client begins automatic recovery.
T3 Broker requeues E-23.
T4 Worker S1 commits DB, prepares to ACK tag=17.
T5 Connection recovers as session S2; broker resets tags.
T6 Callback S2 receives E-23 with a fresh tag.
```

Expected behavior:

1. Never try ACKing S1's tag on S2.
2. Java Client automatic recovery suppresses stale ACKs per docs; test against your exact client release.
3. S2 receives the redelivery and verifies DB/inbox idempotently.
4. Zero double charges or duplicate DB commits.
5. Stale S1 completion never triggers 406 on S2.
6. If a protocol error closes a channel permanently without auto-recovery, app/container logic rebuilds a fresh consumer rather than reusing the dead channel.

### 14.5. Keep Channel Tests Separate from Publisher Confirm Tests

Maintain independent test suites:

- Consumer tests: `basicAck(deliveryTag, false)` runs on the exact delivery channel.
- Producer tests: `ConfirmListener` correlates publisher sequence numbers (`getNextPublishSeqNo()` / `CorrelationData`) strictly on publisher channels—never mixing them into consumer tags.

Never share a `Map<Long, Boolean>` between publisher confirms and consumer tags; both hold ascending numbers scoped to completely unrelated protocols.

## 15. Regression Test Matrix: 47 Scenarios

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| ACK-01 | Manual ACK tag on exact receiving channel | Delivery settles, channel stays open |
| ACK-02 | Double ACK same tag | Channel closes 406 unknown tag |
| ACK-03 | NACK followed by ACK on same tag | Channel closes 406 / settlement conflict |
| ACK-04 | Reject followed by ACK on same tag | Channel closes 406 |
| ACK-05 | ACK on channel B lacking that tag | B closes 406, A keeps its delivery |
| ACK-06 | Wrong ACK on B when numeric tag collides | B's message mis-ACKed; 406 may not fire |
| ACK-07 | `autoAck=true` followed by manual ACK | No outstanding tag → 406 |
| ACK-08 | `basicAck(tag, true)` then ACK lower tag | 406; risks premature business ACK |
| ACK-09 | Concurrent workers finish out of order | `multiple=false` settles each cleanly |
| ACK-10 | Concurrent workers use `multiple=true` | Regression catches premature lower-tag ACK |
| ACK-11 | Two consumers sharing one channel | Same tag space, sequential callbacks, out-of-order pool work |
| ACK-12 | Two channels on one connection | Isolated tag spaces; never share settlements |
| ACK-13 | Callback runs on thread different from channel creator | Never infer channel ownership from thread ID |
| ACK-14 | `finally` ACKs after catch NACK | Test fails until single settlement is enforced |
| ACK-15 | `IOException` during `basicAck` | Never fall back to NACK; mark outcome `UNKNOWN` |
| ACK-16 | Both error handler and listener NACK | Second terminal action blocked |
| ACK-17 | Channel closed while worker finishes | Stale tag never ACKed on dead or new channel |
| ACK-18 | Automatic connection recovery | Adjusted/stale ACK handling + idempotent redelivery |
| ACK-19 | Channel-level 406 | Connection stays up; channel does not auto-recover |
| ACK-20 | Broker reconnect and tag reuse | Epoch/session ID separates old vs. new deliveries |
| ACK-21 | Unknown tag error arrives asynchronously | `ShutdownListener` catches 406 before deadline |
| ACK-22 | Concurrent publishers sharing Java Client channel | Detects frame interleaving/connection failure; isolates channels |
| ACK-23 | Pooled publisher exclusive channel lease | Zero concurrent threads publishing on same channel |
| ACK-24 | Opening a new channel per publish | Works functionally yet hurts throughput; banned |
| ACK-25 | Broker/consumer restart post-DB commit | Redelivery deduplicated cleanly via inbox |
| SPR-01 | Spring `AUTO` without manual ACK | Container ACKs on listener success |
| SPR-02 | Spring `AUTO` + manual ACK in listener | Double settle caught by test |
| SPR-03 | Spring `MANUAL` + single `basicAck` | Succeeds on right channel |
| SPR-04 | Spring `MANUAL` forgets ACK | Unacked climbs, timeout/close per version |
| SPR-05 | Spring `NONE` + `basicAck` | Invalid ACK state |
| SPR-06 | Listener throws in `AUTO` | Container rejects/requeues per policy |
| SPR-07 | Listener catches exception and returns in `AUTO` | Wrongly ACKs failed business work; caught by test |
| SPR-08 | Async `CompletableFuture` return | Framework settles once; no manual ACK |
| SPR-09 | Async method throws before returning Future | Verify failed future / error handler behavior |
| SPR-10 | `@Async void` listener returns early | Risks premature ACK before DB commit |
| SPR-11 | Static singleton storing listener `Channel` | Regression catches cross-channel leaks |
| SPR-12 | `concurrency=8` | 8 isolated consumers/channels, no shared tag map |
| OPS-01 | 406 unknown tag vs. inequivalent queue args | Logs distinguish exact `reply-text` |
| OPS-02 | ACK timeout vs. unknown tag in RabbitMQ 4.3 | Quorum queue cancel semantics differentiated |
| OPS-03 | Poison payload in DLQ | `NACK(requeue=false)` routed via valid DLX |
| OPS-04 | Unbounded requeue loop | Redelivery spike alerts trigger retry policy fix |
| OPS-05 | Rising channel closures post-deploy | Audits ACK paths before restarting brokers |
| OPS-06 | DB commit succeeds + ACK lost | Zero duplicate side effects |
| OPS-07 | Co-occurring `UNKNOWN` publisher confirms | Outbox retries instead of assuming data loss |
| OPS-08 | Broker `Ready=0`, high `Unacked` | Inspects consumer handlers and ACKs |
| OPS-09 | Broker logs lack correlation | Adds connection name, channel, consumer tag, safe event ID |
| OPS-10 | Negative test touching prod queue | Blocked; runs strictly on isolated lab broker |

**Testing discipline:** every test tracks correlation IDs, expected broker settlements, expected app DB state, and bounded deadlines. Never assert merely "no exceptions"—verify **exact messages committed and settled accurately**.

## 16. Seven Progressive Hands-On Labs

### 16.1. Lab A — Reading Protocol Logs to Classify 406 Causes

**Goal:** Separate unknown tag, queue declaration mismatch, and ACK timeout.

1. Collect three log samples from a test RabbitMQ instance (or the samples above).
2. Extract reply code, reply text, connection/channel, and consumer tag.
3. Formulate a root-cause hypothesis for each.
4. For unknown tags, cross-check app logs by delivery tag and channel identity.
5. For inequivalent args, inspect queue arguments and queue type.
6. For ACK timeouts, check RabbitMQ version, queue type, and handler duration.
7. Never lump every `406` under "RabbitMQ cluster instability."

**Pass:** Picks the right runbook using the **exact `reply-text`**.

### 16.2. Lab B — Correct vs. Wrong Channel ACK

1. Create an exclusive test queue.
2. Publish `E-01` and fetch on Channel A with manual ACK.
3. Attempt to ACK that tag on idle Channel B.
4. Confirm via `ShutdownListener` that Channel B closes with 406.
5. Verify Channel A stays open with `E-01` still unACKed.
6. ACK `E-01` on Channel A and confirm Unacked hits 0.
7. Repeat with colliding numeric tags on A and B to witness silent mis-ACK risk.

**Pass:** Explains why delivery tags require channel identity.

### 16.3. Lab C — Double ACK and `finally`

1. Publish `E-02` and manually consume on Channel A.
2. Call `basicAck(tag, false)` twice in the lab.
3. Observe asynchronous 406 channel close.
4. Write a test variant ACKing inside `finally`.
5. Fix using a single decision branch and early returns.
6. Re-run verifying the channel stays open with one settlement per delivery.
7. Ensure client recovery never conceals protocol mistakes.

**Pass:** Eliminates double settlement completely.

### 16.4. Lab D — Out-of-Order Workers and `multiple=true`

1. Receive tags `1..4` on one channel, using latches so tag 4 finishes before tag 1.
2. Have an unsafe handler call `basicAck(4, true)`.
3. Show tags `1..3` settled before committing DB.
4. Release tag 1, attempt `basicAck(1, false)`, and observe 406 closure.
5. Switch to `multiple=false` with channel/epoch guards.
6. Verify every event commits once with zero premature ACKs.
7. Observe worker pool memory/backpressure as prefetch rises.

**Pass:** Demonstrates **correctness outweighs reducing ACK frame counts**.

### 16.5. Lab E — Spring `AUTO`, `MANUAL`, and `NONE`

1. Build an `AUTO` listener never touching `Channel`; test success and exception paths.
2. Build a `MANUAL` listener with `ackMode="MANUAL"`, ACKing post-commit.
3. Deliberately inject `basicAck` inside an `AUTO` listener and catch the channel error.
4. Test `NONE` + manual ACK (lab only) to observe invalid state.
5. Build an async `CompletableFuture` listener on a bounded executor owned by the framework.
6. Test future failure + DLQ routing without mixing manual ACKs.
7. Verify container `concurrency` allocates isolated channels.

**Pass:** Exactly one clear ACK owner per mode.

### 16.6. Lab F — Reconnect Between DB Commit and ACK

1. Publish 100 unique event IDs with publisher confirms.
2. Have the consumer commit DB, then pause before ACK using a test latch.
3. Drop the **test client's** connection (never a shared/prod broker).
4. Wait for client/framework reconnect and channel recreation.
5. Release the stale completion and prove it never ACKs the wrong channel/epoch.
6. Watch redelivery hit the inbox unique constraint cleanly.
7. Reconcile event IDs, DB commits, Ready/Unacked, and DLQ.
8. Contrast Java Client auto-recovery vs. Spring container recovery.

**Pass:** Zero duplicate side effects despite uncertain ACK delivery.

### 16.7. Lab G — Publisher/Consumer Channels and Concurrency Benchmarks

1. Run 4 publishers using **exclusively leased channels**.
2. Compare against an unsafe shared publisher `Channel` (lab only) to observe frame interleaving and instability.
3. Keep publisher confirm sequence maps separate from consumer delivery tag maps.
4. Run 4 consumers, each owning its channel with single-message manual ACKs.
5. Measure throughput, channel closures, redeliveries, and DB commit rates.
6. Increase prefetch cleanly without letting Unacked bloat unboundedly.
7. Record CPU/RAM/threads/channels to choose sane settings without per-message channels.

**Pass:** Clear channel ownership without trading safety for speed.

## 17. Four Real-World Troubleshooting Case Studies

### 17.1. Case A — Errors Spike Right After Enabling Parallel Processing

**Symptoms:**

```text
Monday:
  consumer concurrency=4, synchronous DB handling per callback.
  channel errors: ~0
  business throughput: 1,200 unique events/s

Tuesday:
  switched to CompletableFuture.runAsync(...), calling basicAck(tag, true).
  channel errors: 15/min
  message redeliveries: surging
  DB duplicate-key exceptions: climbing
```

**Investigation:**

- Traces log tag and completion order: tags `91, 92, 93, 94` arrive sequentially.
- Tag 94 finishes first and calls `basicAck(94, true)`.
- Broker marks still-running tags 91–93 ACKed.
- Worker 91 later calls `basicAck(91, false)` → `unknown delivery tag 91`.
- Channel closes, requeuing other unACKed deliveries.

**Fix:** switch to `multiple=false` per completion, add channel/epoch guards and a bounded worker pool, and lower `prefetch` if DB saturates. Add a regression test forcing `94 → 91` completion via latches.

**What to avoid:** adding RabbitMQ nodes or restarting queue leaders when the bug lives in app ACK logic.

### 17.2. Case B — Spring Listener Switched to `AUTO` Yet Still Calls `basicAck`

**Symptoms:** After refactoring a factory from `MANUAL` to `AUTO`, broker logs emit `unknown delivery tag 12`; the listener method still injects `Channel` and calls manual ACK at the end.

**Investigation:**

1. Which factory does `@RabbitListener` bind to? Does `ackMode` override it?
2. Is the effective factory in `AcknowledgeMode.AUTO`?
3. Does listener code call `channel.basicAck`?
4. Do advice, error handlers, or retry interceptors settle independently?
5. Does any `catch` swallow exceptions and return normally, forcing `AUTO` to ACK failures?

**Fix:**

- If staying on `AUTO`: remove manual ACK/NACK calls and return/throw per error handling.
- If custom post-commit settlement is required: switch factory/annotation to `MANUAL` with single ACK.
- For `CompletableFuture`: let the framework settle on completion without handler ACKs.
- Test success, permanent error, transient error, cancellation, and reconnect.

**Data impact:** Channel closures trigger redeliveries, requiring DB idempotency against duplicates.

### 17.3. Case C — Colliding Tag Numbers Cause Silent Data Loss Without 406

**Symptoms:** Zero `406` broker logs, yet periodic business events vanish from DB commits as queue depth drops.

**Investigation:**

- Worker A receives `E-A` with tag `17` on Channel A;
- Worker B receives `E-B` with tag `17` on Channel B;
- A global ACK dispatcher indexes `tag=17` without storing channel identity;
- When A finishes, the dispatcher calls `basicAck(17, false)` on B;
- `E-B` gets ACKed before committing DB, while `E-A` lingers unACKed on A.

**Fix:**

1. Key settlements by **channel session + delivery tag**, never tag alone;
2. Always ACK on the original receiving channel—never borrow randomly from a pool;
3. Use `eventId` DB idempotency and source outbox/journals to catch uncommitted `E-B`;
4. Isolate channels per consumer or run per-channel serialized ACK coordinators;
5. Add regression tests colliding numeric tags across two channels.

**Lesson:** `unknown delivery tag` flags protocol errors loudly, whereas **zero 406 logs never guarantees right-channel ACKs**.

### 17.4. Case D — Reconnect Between DB Commit and ACK

**Symptoms:** Consumer commits `E-100` to DB right before a network reset. Upon restart, `E-100` redelivers with a new tag. Developers propose caching old tags in Redis to ACK retroactively.

**Analysis:**

- Delivery tags are strictly channel-local, never durable business IDs.
- When channels die, the broker requeues unACKed deliveries.
- Old tags cannot settle newly assigned deliveries.
- Java Client recovery already remaps/suppresses stale tags without replacing transaction/replay safety.
- Storing tags in Redis only extends invalid state lifetimes.

**Fix:** enforce a consumer inbox keyed by `eventId`, commit idempotently, and ACK the **new delivery tag** on redelivery instead of caching dead tags.

### 17.5. Case E — Same 406 Code, Completely Different Root Cause

**Symptoms:** A deploy switches `orders.work` from classic to quorum in Java `queueDeclare` without migrating. Logs read:

```text
PRECONDITION_FAILED - inequivalent arg 'x-queue-type' for queue 'orders.work'
```

This is **not an unknown delivery tag**. Queue type is immutable; the broker closed the channel on redeclare conflict. So:

- Read full `reply-text`;
- Compare live queue type/arguments with IaC and Spring `RabbitAdmin`;
- Never touch `AcknowledgeMode` or ACK retry logic;
- Plan a proper queue-type migration protecting pending messages.

**Lesson:** `406 PRECONDITION_FAILED` covers a whole family of protocol violations—always inspect the exact `reply-text`.

## 18. Modifying Production Code by Risk Level

### 18.1. Safest Changes for Simple Consumers

When consumers handle business work and manual ACK directly:

1. Enforce `autoAck=false` (Java Client) or Spring `MANUAL`.
2. Keep each delivery tied to its subscription/container channel.
3. Call `basicAck(tag, false)` post-commit.
4. Keep one `basicReject`/`basicNack` per policy on error paths and `return` immediately.
5. Never ACK/NACK in `finally`.
6. Register shutdown/error listeners logging causal reasons.
7. Never persist delivery tags across connection epochs.
8. Maintain idempotent DB inboxes and publisher outboxes.

### 18.2. When Manual ACK Isn't Needed in Spring

Prefer `AcknowledgeMode.AUTO` with synchronous listeners or supported async return types so the container settles cleanly:

- Remove all raw `channel.basicAck`/`basicNack` calls from listeners.
- Configure retries, backoff, recoverers, `defaultRequeueRejected`, and DLXs cleanly.
- Never swallow business errors.
- Never use `@Async void` or fire-and-forget returning before DB commit.
- Verify exception/transaction behavior on your exact Spring AMQP version.

### 18.3. When True Async Worker Pools Are Required

Safe architecture:

```mermaid
flowchart TB
    C["Consumer callback - receive delivery"] --> W["Bounded worker executor - DB work"]
    C --> META["Immutable delivery context: channel session, tag, eventId"]
    W --> RESULT["Completion outcome"]
    META --> COORD["Per-channel/session ACK coordinator"]
    RESULT --> COORD
    COORD -->|"COMMITTED"| ACK["basicAck(tag,false)"]
    COORD -->|"PERMANENT_FAIL"| NACK["basicNack(tag,false,false)"]
    COORD -->|"STALE_EPOCH"| DISCARD["Ignore stale tag; await redelivery"]
```

Safety checklist:

- Clear single owner and session identity per channel;
- Worker completions never borrow arbitrary channels;
- ACK coordinator never emits `multiple=true` blindly by completion order;
- Channel shutdown/recovery bumps generation and ignores stale completions;
- DB commits/inbox act as source of truth for idempotency;
- Publisher confirm/return state stays isolated from consumer ACKs;
- Worker queues enforce backpressure so millions of futures never pile up;
- Concurrency and fault-injection tests pass against a live test broker.

### 18.4. Why "Just Add Synchronization" Fails as a General Fix

```java
// Suppose every worker executes:
synchronized (channel) {
    channel.basicAck(tag, true);
}
```

Synchronization stops concurrent socket frame writes, yet if tag 44 finishes before tag 41, `basicAck(44, true)` still settles unfinished tag 41. **`synchronized` does not fix batch-ACK semantics.**

Locks can serialize `basicPublish` on shared channels, though dedicated or exclusively leased channels provide cleaner isolation. Keep publisher confirm state machines and consumer ACK callbacks fully separate.

### 18.5. Responsible Rollback Steps

- If an async-ACK deploy sparks 406s, roll back to synchronous/manual single ACK or standard Spring `AUTO`;
- Never purge queues or flush backlogs just to clean up error logs;
- Preserve publisher confirms, outboxes, and consumer deduplication;
- Lower consumer concurrency or prefetch temporarily to stabilize DB/queues;
- Monitor Unacked and redeliveries post-rollback;
- Reconcile committed vs. pending `eventId`s instead of stopping once error logs drop to zero;
- Close the incident only after end-to-end business SLOs recover.

## 19. Monitoring and Alerting Before Business Loss Occurs

### 19.1. Comparing Distinct Measurement Types

| Metrics | What It Measures | Proper Interpretation |
| --- | --- | --- |
| Queue `messages_ready` | Undelivered messages | Ready=0 does not mean work is finished |
| Queue `messages_unacknowledged` | Dispatched deliveries awaiting ACK | Elevated counts signal slow DB, high prefetch, or missing ACKs |
| Broker redelivery rate | Repeated deliveries | Spikes after channel closes, retries, or failovers |
| Channel open/close rate | Lifecycle churn | Spikes after 406 point to client bugs |
| Consumer registrations | Active subscribers | Drops indicate channel closures/cancellations |
| Listener invocation count | Attempt counts | Does not equal unique business events |
| Business commit success rate | Unique events applied/s | True useful throughput |
| Idempotency skipped count | Suppressed duplicate redeliveries | Climbs when ACKs drop or retries fire |
| Publisher confirms/returns/`UNKNOWN` | Outbound publish outcomes | Unrelated to consumer delivery settlement |
| DLQ depth / age | Parked failed events needing triage | May contain poison pills |
| ACK latency p95 | Time from delivery to ACK | Surfaces DB bottlenecks and timeouts |
| Channel protocol errors | 406 and broker protocol faults | Group by `reply-text` to find root cause |

### 19.2. Prometheus and Spring Micrometer

Broker exporters and Spring Actuator/Micrometer cover complementary halves:

- RabbitMQ Prometheus endpoints (`15692/metrics` and `/metrics/detailed`) expose Ready/Unacked, consumers, redeliveries, and node alarms.
- Spring listener timers measure invocation duration and attempt counts without automatically proving DB commits.
- Custom business counters separate `committed`, `duplicate_skipped`, `rejected`, and `retry_scheduled`.
- Keep metric labels low-cardinality (`listenerId`, queue group, outcome)—**never** expose raw `deliveryTag` or `eventId` as labels.
- Keep channel identities and privacy-safe `eventId`s inside controlled logs/traces for individual debugging.

### 19.3. Coordinated Alert Rules

Conceptual examples:

```text
ALERT unknown-delivery-tag-rate:
  Rising channel protocol errors with reply-text "unknown delivery tag".
  Action: inspect app version, listener ACK mode, and ACK code paths.

ALERT redelivery-and-db-duplicates:
  High redelivery rate paired with climbing duplicate inbox skips.
  Action: inspect channel closures, ACK timeouts, and network recovery.

ALERT unacked-stalled:
  High Unacked, near-zero business commit rate, high DB p95.
  Action: check DB/handlers, prefetch, and ACK ownership.

ALERT producer-confirm-unknown:
  Publisher connections/channels flapping while outbox age grows.
  Action: handle reconnects/backpressure; never assume messages lost.
```

Never auto-restart RabbitMQ nodes upon seeing `unknown delivery tag`. Client-triggered 406 bugs aren't fixed by broker restarts and will only amplify redeliveries.

## 20. Production Investigation and Remediation Checklist

### 20.1. Diagnosis

- [ ] Read **full `reply-code` + `reply-text`** rather than guessing from generic 406.
- [ ] Recorded exact RabbitMQ, Java Client/Spring AMQP versions, and queue type.
- [ ] Identified connection name, channel, consumer tag, delivery tag, and listener ID.
- [ ] Distinguished channel closure from TCP connection closure.
- [ ] Verified active `basicConsume(autoAck)` or Spring `AcknowledgeMode`.
- [ ] Checked for double ACK/NACK/Reject paths across `try/catch/finally` and interceptors.
- [ ] Checked for `basicAck(multiple=true)` inside concurrent worker pools.
- [ ] Checked for cross-channel ACKs, static `Channel` singletons, or shared ACK pools.
- [ ] Checked recovery epochs, channel recreates, and stale completions.
- [ ] Separated publisher confirm sequence tracking from consumer delivery tags.
- [ ] Checked broker logs for consumer ACK timeouts or queue declaration mismatches.
- [ ] Correlated Ready/Unacked, redeliveries, DLQs, and consumer registrations.
- [ ] Reconciled unique business commits/outbox/inbox against delivery attempts.

### 20.2. Code Fixes

- [ ] Every delivery settles **exactly once** on the **exact receiving channel**.
- [ ] Java consumers call manual ACK strictly when `autoAck=false`.
- [ ] Spring `AUTO` listeners emit zero raw manual ACKs.
- [ ] Spring `MANUAL` listeners maintain single ownership with zero double settlements.
- [ ] Async Spring listeners return supported future/reactive types—never fire-and-forget.
- [ ] Worker pools call `multiple=false` or use a verified contiguous completion coordinator.
- [ ] Stale delivery tags are never ACKed after channel shutdown/recovery.
- [ ] Publisher channels use exclusive ownership/leases with zero concurrent `basicPublish` sharing.
- [ ] Consumer channels are never borrowed randomly from pools to ACK deliveries.
- [ ] Prefetch and executor queues enforce bounds and backpressure.
- [ ] Bounded retry/backoff and DLQs handle poison messages safely.
- [ ] DB commits occur before ACKs alongside consumer inboxes and publisher outboxes.
- [ ] Channel shutdown/error handlers log causal reasons and drive clean recovery.

### 20.3. Post-Fix Verification

- [ ] Wrong-channel ACK integration test reliably triggers 406.
- [ ] Double-ACK integration test reliably triggers 406.
- [ ] Same-numeric-tag cross-channel collision test catches mis-ACKs without misapplying business work.
- [ ] Out-of-order completion test passes with `multiple=false` and strict post-commit ordering.
- [ ] Spring `AUTO`/`MANUAL`/`NONE` tests match effective factory/annotation config.
- [ ] Mid-commit/ACK TCP disconnect test verifies idempotent redelivery cleanly.
- [ ] Channel protocol errors stay flat at zero under representative load.
- [ ] Ready/Unacked/redeliveries stabilize and DLQs have active owners.
- [ ] Publisher confirms/returns and outbox ages normalize.
- [ ] Unique business events/SLO pass with zero unexplained gaps.
- [ ] Runbooks and CI regression tests guard future Spring/Java Client upgrades.

## 21. Self-Check Questions with Answers

1. **Is a delivery tag a `messageId`?** — No; it is a channel-local sequence number for one delivery.
2. **Can two channels share identical numeric delivery tags?** — Yes.
3. **Which channel must transmit the ACK?** — The exact channel that received the delivery.
4. **Does wrong-channel ACK always raise 406?** — No; if that numeric tag happens to match another delivery on the wrong channel, it can ACK the wrong message silently.
5. **What does double ACK trigger?** — `PRECONDITION_FAILED - unknown delivery tag`, closing that channel.
6. **Does a channel 406 close the whole TCP connection?** — Not necessarily; sibling channels can keep running.
7. **What happens to unACKed deliveries when a channel closes?** — The broker requeues them for redelivery as appropriate.
8. **Why can a DB-committed message still redeliver?** — Its ACK failed to reach the broker or the channel closed beforehand.
9. **What does `basicAck(tag, false)` do?** — ACKs that single tag on the current channel.
10. **What does `basicAck(tag, true)` do?** — ACKs all outstanding deliveries up to and including `tag` on the same channel.
11. **Why is `multiple=true` dangerous with worker pools?** — Out-of-order completions can prematurely ACK unfinished lower tags.
12. **Does `synchronized(channel)` fix wrong `multiple=true` usage?** — No; it only serializes socket calls without fixing batch semantics.
13. **What does `basicNack(tag, false, false)` mean?** — NACK one delivery without requeuing, dead-lettering if a valid DLX exists.
14. **May you NACK then ACK the same tag?** — No.
15. **Should Java `basicConsume(autoAck=true)` send `basicAck`?** — No.
16. **Is Spring `AcknowledgeMode.AUTO` equivalent to broker `autoAck=true`?** — No; Spring's container issues manual ACKs when the listener returns cleanly.
17. **Who ACKs under Spring `MANUAL`?** — Listener code (or framework async return support per contract).
18. **Does Spring `NONE` use manual ACKs?** — No; broker auto-acks immediately.
19. **What happens if a Spring `AUTO` listener manually calls `basicAck`?** — Double settlement.
20. **What risk does `@Async void` pose under `AUTO`?** — The method returns early, causing the container to ACK before business commits.
21. **Should an async `CompletableFuture` Spring listener also call `basicAck` manually?** — No, if the framework owns async completion settlement.
22. **Should a Java `Channel` be an application-wide singleton?** — No; avoid sharing channels concurrently across threads.
23. **Can a `Connection` be shared across channels and threads?** — Yes; that is the standard pattern.
24. **What hazard arises from concurrent publishing on a shared `Channel`?** — Interleaved frames, connection protocol errors, and scrambled confirm state.
25. **Is opening one `Channel` per message optimal?** — No; keep channels reasonably long-lived or pooled.
26. **Does Java Client automatic recovery keep raw delivery tags identical across reconnects?** — Broker resets tags; the client remaps and suppresses stale tags internally.
27. **Does a stale ACK post-recovery always throw 406?** — No; Java Client suppresses detected stale tags, though apps must still stay idempotent.
28. **Does Java Client connection recovery reopen a channel closed by a protocol error?** — No.
29. **Why must old tags never be used after reconnect?** — Tags belong to the dead channel session; new deliveries receive fresh tags.
30. **Does `redelivered=true` prove the DB already committed earlier?** — No; it only hints the broker previously delivered the message.
31. **Does `messages_ready=0` prove zero work remains?** — No; deliveries may sit in `Unacked`.
32. **What is `messages_unconfirmed` in `list_channels`?** — Outbound publishes still awaiting broker confirms.
33. **In RabbitMQ 4.3+, which queue type applies the delivery acknowledgement timeout?** — Quorum queues per current documentation.
34. **What happens on AMQP 0-9-1 quorum consumer timeout?** — Cancels the consumer if supported by client notifications; otherwise closes the channel.
35. **What does `406 inequivalent arg` indicate?** — Queue declaration mismatch, not unknown delivery tag.
36. **Why log channel session/epoch IDs?** — Channel numbers and delivery tags reuse across reconnects.
37. **Should `deliveryTag` be a Prometheus label?** — No, due to high cardinality; keep it inside access-controlled structured logs.
38. **After fixing 406, what must you verify besides zero exceptions?** — Event IDs/DB commits, ACKs, retries, DLQs, confirms, and business SLOs.
39. **Do publisher confirms and consumer ACKs share sequence numbers?** — No; they are completely separate confirmation streams.
40. **How do you protect business data when channels close unexpectedly?** — Single-ACK on the exact receiving channel, DB commits before ACKs, idempotency, bounded retries, and full observability.

## 22. Conclusion

`unknown delivery tag` is not a random RabbitMQ cluster glitch. It signals that the broker found no matching **unsettled delivery on the channel that transmitted the ACK/NACK**. Typical causes are:

- Double ACK/NACK;
- ACKing on the wrong channel;
- Issuing manual ACKs under broker `autoAck` or Spring container `AUTO`;
- Calling `multiple=true` when async workers complete out of order;
- Holding raw delivery tags or channel references across reconnects;
- Sharing a `Channel` haphazardly across threads, especially concurrent publishing.

**Safest model:** clear single ownership per channel, settling each delivery **once** via `basicAck(tag, false)` post-commit on the original channel; relying on Spring container ACKs under `AUTO`; separating publisher confirm state from consumer ACK state; and backing redeliveries with DB idempotency and bounded retries/DLQs.

Finally, **seeing zero 406 errors does not prove correctness**: wrong-channel ACKs matching colliding tag numbers silently settle the wrong messages. Always verify using event IDs and committed DB outcomes rather than trusting channel error counts alone.

## Official References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): per-channel delivery tags, unknown tags, double ACKs, multiple ACKs, and requeue/redelivery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `Channel` thread safety, concurrent publishing, callback executors, single ACKs, and recovery/stale tags.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycles, protocol exceptions, shutdown behavior.
- [RabbitMQ — AMQP 0-9-1 Compatibility and Conformance](https://www.rabbitmq.com/docs/specification): channel-local delivery-tag semantics.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): acknowledgement timeouts, consumer cancellation, and 4.3+ quorum queue changes.
- [RabbitMQ — RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): quorum consumer timeout changes and cancellation semantics.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_channels`, `list_consumers`, `list_queues`, `list_connections`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, dead-lettering, and acknowledgement timeouts.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): NACK/reject, TTL, dead-letter routing.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnections, retries, duplicates, and idempotency.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode` `AUTO`/`MANUAL`/`NONE`, prefetch/ACK semantics.
- [Spring AMQP — @RabbitListener Annotation-Driven Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): listener factories, `ackMode`, `Channel`, and `deliveryTag` injection.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): `CompletableFuture`, `MANUAL` mode, async ACK/NACK/error handling.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): listener containers, consumers, and error handling.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): requeue/reject/error-handler behavior.
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): listener configuration and RabbitMQ client integration.
