# Asynchronous Publisher Confirms and In-Flight Publish Limits

When a system using **Spring AMQP** continuously sends thousands of events to RabbitMQ, how it awaits **publisher confirms** heavily shapes throughput, memory usage, and resilience when the broker slows down. A publisher that calls `RabbitTemplate.convertAndSend(...)` and blocks its thread waiting for the broker to confirm **each individual message** struggles to utilize the pipeline. Conversely, a publisher that fires without limit and checks confirms later can accumulate huge numbers of **outstanding/in-flight publishes**.

The solution combines **asynchronous publisher confirms**, **correlating each outcome to its individual send attempt**, and **bounding unconfirmed publishes** with an *in-flight window* and backpressure. When the broker returns an ACK/NACK or return, the application classifies the result quickly, frees the slot, and admits new publishes. For uncertain outcomes, the system needs controlled retries and stable event IDs to tolerate duplicates.

This lesson belongs to the **Performance** chapter of the **SPRING_AMQP** module. We use `RabbitTemplate`, `CorrelationData`, `CompletableFuture`, exchanges/queues/bindings, publisher confirms/returns, metrics, and an outbox to balance **throughput, latency, reliability, and outstanding publish volume**. The primary examples target Java 17+, Spring Boot 3.x, and Spring AMQP 3.x; check exact APIs when applying to other versions.

## 1. The Problem: Sending One Message and Waiting Immediately for Its ACK

Suppose a system needs to send 3,000 order events per second to a durable queue. To verify the broker handled the publish, a producer might use correlated confirms:

```java
CorrelationData correlation =
        new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        "orders.events", "orders.created", eventJson, correlation);

CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);
```

This code works for **awaiting a single send**, but placed in a loop with `get(...)` right after each `convertAndSend`, sends get **serialized by the confirm wait time**:

```text
Waiting for confirm per message:

send M1 ---[wait ACK 100 ms]---> send M2 ---[wait ACK 100 ms]---> send M3
         M2 not sent until M1 gets ACK

Bounded asynchronous confirms:

send M1 ---\
send M2 ----+----> in-flight publishes (e.g., max 128)
send M3 ---/          |        |        |
                    ACK M2   ACK M1   ACK M3
                      |        |        |
                  free slot, admit next publish
```

If each wait averages 100 ms, a single thread **sending and waiting sequentially** tops out at roughly 10 confirmations/second in this simple model. That is **not** RabbitMQ's limit: confirm latencies across publishes can overlap, the broker batches internally, and the application can use multiple channels. Asynchronous sending lets more work progress while awaiting outcomes.

Note, however, that `RabbitTemplate.convertAndSend` is asynchronous only in the sense that it **does not wait for publisher confirm**, not a guarantee that every call is strictly non-blocking: channel acquisition, network I/O, resource contention, connection loss, or publisher-side backpressure can still slow down or throw on the call.

## 2. What Does a Publisher Confirm Actually Confirm?

In AMQP 0-9-1, a channel in confirm mode receives outcomes from the broker:

- **`basic.ack` (publisher ACK):** the broker confirms one or more publishes per the current queue/durability semantics.
- **`basic.nack` (publisher NACK):** the broker could not handle one or more publishes; broker-generated NACKs are relatively rare exceptional cases.
- **`basic.return`:** a message sent to an existing exchange **was not routed** to any queue when `mandatory=true`, absent fallback routing mechanisms.
- **Channel/connection failure:** publish outcomes may be lost or left uncertain.

### 2.1. ACK Does Not Mean the Consumer Processed the Message

```text
          publisher                       RabbitMQ                      consumer
              |                              |                              |
              | --- basic.publish ---------->|                              |
              |                              |  route/persist               |
              |<--- publisher basic.ack -----|                              |
              |                              | --- basic.deliver ---------->|
              |                              |                           DB work
              |                              |<--- consumer basic.ack ------|
```

Publisher ACK happens on **broker → publisher**, whereas consumer ACK happens on **consumer → broker**. They are independent. A publisher must never mark "downstream database updated" merely because it received an ACK.

For persistent messages routed to a durable queue, RabbitMQ confirms once that queue's persistence semantics are met; quorum queues enforce quorum replication accordingly. Confirm latency therefore depends on queue type, disk path, replication, node state, and batching. Never compare throughput of a transient queue against a durable quorum queue and blame publisher settings alone.

### 2.2. Mandatory Returns Can Accompany a Publisher ACK

With an existing exchange but an unbound routing key, `mandatory=true` makes the broker send `basic.return`, typically `312 NO_ROUTE`. The broker **can still follow with a publisher ACK**, because it processed the publish and determined there was no matching destination.

In Spring AMQP, with **correlated confirms + returns** enabled, `CorrelationData.getReturn()` is populated **before** the confirm future completes with ACK. This lets the callback check both together:

```java
correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        // Desired outcome could not be determined.
    } else if (!confirm.isAck()) {
        // Broker/framework reported a negative confirm.
    } else if (correlation.getReturn() != null) {
        // ACKed, but message was unroutable.
    } else {
        // Broker ACK, no mandatory return.
    }
});
```

**Do not call ACK + no-return "exactly-once":** it guarantees neither that the downstream consumer finished business work nor that the message will never be delivered more than once.

### 2.3. Channel Confirms Do Not Imply Business Completion Order

RabbitMQ can confirm multiple publishes at once via the AMQP 0-9-1 `multiple` flag. Confirmations arrive asynchronously and callbacks should not be assumed to execute strictly in send order. Spring AMQP handles sequence/`multiple` tracking to complete correlated confirmations; applications should tie `CorrelationData` to each **publish attempt** rather than inferring from list position.

**Missing channel or bad exchange:** Publishing to an undeclared exchange can trigger `404 NOT_FOUND` and close the channel, after which Spring reports a synchronous error or negative confirm with a reason. Do not confuse that with a `NO_ROUTE` return.

## 3. What Does "In-Flight / Outstanding Publishes" Mean?

The term **in-flight/outstanding** can refer to several scopes:

| Scope | Definition | Who Manages It? |
|---|---|---|
| Application pending publish | Application initiated/sent an attempt without classifying ACK/NACK/return/error yet | Outbox relay / publisher service |
| AMQP channel unconfirmed publish | Publish sent in confirm mode awaiting broker confirm | RabbitMQ Java client / Spring Rabbit |
| Network/write buffer | Bytes waiting to traverse the socket or OS | Client, kernel, network |
| Broker queue `messages_ready` | Messages sitting in a queue awaiting delivery | RabbitMQ broker |
| Broker `messages_unacknowledged` | Messages delivered to consumers awaiting consumer ACK | RabbitMQ consumer side |
| Outbox pending | Publish intent saved in DB not yet finalized by system rules | Database/outbox relay |

**Application pending is not strictly identical to broker unconfirmed**: a send call may not have finished, a channel may have closed, or a timeout may fire after the broker already accepted the message. Define clearly which boundary your metric measures.

Notably, **consumer prefetch** bounds unacknowledged deliveries from broker to **consumers**, not **producer** outstanding publishes. Adjusting `prefetchCount` does not directly control pending publisher confirms.

### 3.1. Why Pending Count Cannot Grow Unbounded

Each pending publish may cause the application to retain:

- `CorrelationData` and `CompletableFuture`.
- Callbacks and tracing/metadata.
- Copies of payload needed for retry.
- Timestamps for measuring confirm latency.
- References to outbox rows or event IDs.
- Channel, connection, or buffer resources depending on design.

When the broker slows down or disconnects, high publish rates with stalled confirmations accumulate pending objects, pressuring heap/GC and downstream queues. In the worst case, an `OutOfMemoryError` crashes the JVM and loses in-memory tracking of pending publishes.

**Limiting in-flight publishes** is a **publisher-side backpressure** mechanism. Once the threshold is hit, the system stops firing blindly: it waits, signals overload, pauses outbox polling, or defers accepting more work per policy.

## 4. Sizing the Window from Throughput and Confirm Latency

Under relatively steady load, intuition from **Little’s Law** applies:

\[
L \approx \lambda W
\]

Where:

- \(L\): average number of publishes awaiting confirmation.
- \(\lambda\): steady publish/confirm throughput (messages/second).
- \(W\): average duration from send to confirm (seconds).

For example, targeting **3,000 messages/second** with **mean confirm latency of 120 ms**:

\[
L \approx 3000 \times 0.120 = 360
\]

A window of only 64 slots will likely stall the publisher under that confirm latency; a window of 512 leaves headroom for variance. **512 is an experimental value**, not a universal RabbitMQ recommendation.

Additional examples:

| Target Throughput | Mean Confirm Latency | Estimated Mean Outstanding |
|---|---:|---:|
| 200 msg/s | 20 ms | 4 |
| 2,000 msg/s | 50 ms | 100 |
| 3,000 msg/s | 120 ms | 360 |
| 5,000 msg/s | 250 ms | 1,250 |

**Formula caveats:**

- Use **mean latency**, never multiply p95/p99 by throughput and call it average \(L\).
- Holds only near steady state; during a broker outage, pending climbs while confirm throughput drops to 0.
- Does not directly account for CPU, payload size, channel counts, queue type, broker memory alarms, or disk throughput.
- Too small a window starves pipelining; too large increases unconfirmed work and recovery pressure after reconnects.
- After every adjustment, measure **actual throughput, confirm p95/p99 latency, peak pending, errors/returns, and heap**.

A practical approach is to start with a bounded window like 64/128/256 depending on workload, benchmark with production-like topology and durability, and raise gradually until throughput plateaus or latency/resources begin degrading.

## 5. Enabling Correlated Confirms and Mandatory Returns in Spring AMQP

### 5.1. Spring Boot Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Each setting plays a distinct role:

1. `publisher-confirm-type: correlated` enables correlated publisher confirms on the Boot-configured `CachingConnectionFactory`.
2. `publisher-returns: true` allows Spring to receive returned messages.
3. `template.mandatory: true` instructs the broker to return publishes that have no matching route.

In this example, the application declares an exchange and binding explicitly:

```java
@Configuration
public class OrdersTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events");
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.work").build();
    }

    @Bean
    Binding ordersCreatedBinding(
            DirectExchange ordersExchange,
            Queue ordersCreatedQueue) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange).with("orders.created");
    }
}
```

Import types from `org.springframework.amqp.core.*`, `org.springframework.context.annotation.Bean`, and `org.springframework.context.annotation.Configuration`. A `RabbitAdmin` or equivalent broker provisioning is required so the exchange, queue, and binding exist prior to publishing.

**For matching persistence:** Messages should set `deliveryMode=PERSISTENT` with durable queues and the intended queue type. Publisher confirms on transient messages sent to a non-durable queue do not prove the same durability as persistent messages to a quorum queue.

### 5.2. Manual Configuration Without Boot Autoconfiguration

```java
CachingConnectionFactory factory =
        new CachingConnectionFactory("localhost", 5672);

factory.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
factory.setPublisherReturns(true);

RabbitTemplate rabbit = new RabbitTemplate(factory);
rabbit.setMandatory(true);
```

`CachingConnectionFactory` is in `org.springframework.amqp.rabbit.connection` and `RabbitTemplate` is in `org.springframework.amqp.rabbit.core`.

When there are **multiple ConnectionFactories**, verify the active template actually uses the factory with confirms/returns enabled; configuring a different bean has no effect on the current template.

**Warning:** Publisher confirm mode cannot be used simultaneously with AMQP transaction mode on the **same channel**. Do not enable `channelTransacted=true` on a publisher confirm channel as a way to add reliability; they are separate mechanisms.

## 6. Minimal Asynchronous Publisher Example

Spring AMQP provides `CorrelationData.getFuture()` returning `CompletableFuture<CorrelationData.Confirm>`. Rather than calling `get()` right after every send, register `whenComplete` and continue other work.

A useful business result should **separate ACK + no return, NACK, return, and unknown outcome**:

```java
public enum PublishState {
    ACK_NO_RETURN, // Broker ACK, no returned message
    UNROUTABLE,    // Confirm ACK, but mandatory return received
    NACK,          // Negative confirm
    UNKNOWN        // Outcome could not be determined reliably
}

public record PublishResult(PublishState state, String detail) {
}
```

`RabbitTemplate` sends UTF-8 JSON and yields an asynchronous outcome:

```java
@Service
public class AsyncConfirmPublisher {
    private final RabbitTemplate rabbit;

    public AsyncConfirmPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public CompletionStage<PublishResult> publish(
            String eventId, String json) {

        CorrelationData cd = new CorrelationData(
                UUID.randomUUID().toString()); // publish attempt ID
        CompletableFuture<PublishResult> result =
                new CompletableFuture<>();

        // Register before publishing so fast confirms are not missed.
        cd.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                result.complete(new PublishResult(
                        PublishState.UNKNOWN, "confirm undetermined"));
            } else if (!confirm.isAck()) {
                result.complete(new PublishResult(
                        PublishState.NACK, confirm.getReason()));
            } else if (cd.getReturn() != null) {
                var returned = cd.getReturn();
                result.complete(new PublishResult(
                        PublishState.UNROUTABLE,
                        returned.getReplyCode() + " " +
                        returned.getReplyText()));
            } else {
                result.complete(new PublishResult(
                        PublishState.ACK_NO_RETURN, null));
            }
        });

        try {
            rabbit.convertAndSend(
                    "orders.events", "orders.created", json,
                    message -> {
                        MessageProperties p =
                                message.getMessageProperties();
                        p.setMessageId(eventId);
                        p.setContentType(
                                MessageProperties.CONTENT_TYPE_JSON);
                        p.setDeliveryMode(
                                MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    cd);
        } catch (AmqpException sendError) {
            // A synchronous error does not prove the broker never received it.
            result.complete(new PublishResult(
                    PublishState.UNKNOWN,
                    sendError.getClass().getSimpleName()));
        }

        return result;
    }
}
```

Typical imports: `java.util.UUID`, `java.util.concurrent.CompletableFuture`, `java.util.concurrent.CompletionStage`, `org.springframework.stereotype.Service`, `org.springframework.amqp.AmqpException`, `org.springframework.amqp.core.MessageProperties`, `org.springframework.amqp.core.MessageDeliveryMode`, `org.springframework.amqp.rabbit.connection.CorrelationData`, and `org.springframework.amqp.rabbit.core.RabbitTemplate`.

The `result` future completes when the callback finishes; the caller **does not need to block**. For example:

```java
publisher.publish(event.eventId(), event.json())
        .thenAccept(outcome -> {
            // Only record metrics/logs or enqueue the outcome.
            // Avoid slow DB writes on the callback thread.
            System.out.println("publisher outcome=" + outcome.state());
        });
```

**What async achieves:** We do not stall waiting for a publisher ACK after each send. However, registering a callback does not make sending "zero-cost", and there is **no limit on pending calls** if `publish(...)` is invoked rapidly in bulk. Hence this is only the foundation; the next section adds a bounded window.

**Reliability:** If the process crashes before receiving confirms, in-RAM `CompletableFuture`s/callbacks vanish. Whenever events must not be forgotten, persist publish intent in a **transactional outbox** or durable store before publishing.

## 7. Bounding Outstanding Publishes with a Semaphore

### 7.1. Bounded Window Design

Idea: each publish must acquire a **permit** before sending. When a **final outcome** arrives or the client send fails, the permit is released. If no permit is available, the caller **does not send**, returning a backpressure signal to the upstream caller or outbox poller.

```text
                            boundedPublisher (window = 128)
                                       |
   outbox/publisher ----------> acquire permit? ---- no ----> BACKPRESSURE
                                       |
                                      yes
                                       |
                                       v
                                  RabbitTemplate
                                       |
                           publish attempt + CorrelationData
                                       |
                          broker confirm / return / exception
                                       |
                                       v
                            classify result + release permit
                                       |
                         next outbox event may be published
```

**Important:** A `Semaphore` caps **active send slots tracked by the application**; it does not replace broker confirms, publisher returns, or durable payload persistence. If a channel/connection stalls without completing outcomes, permits can stay held indefinitely: you need watchdogs/circuit breakers and deliberate recovery rather than endlessly opening new publishers.

### 7.2. BoundedConfirmPublisher Code

The example below keeps a **128 publish-attempt** window, separating business `eventId` from per-attempt `attemptId` for correlated confirms:

```java
@Service
public class BoundedConfirmPublisher {

    public enum State {
        ACK_NO_RETURN, UNROUTABLE, NACK, UNKNOWN, BACKPRESSURED
    }

    public record Result(State state, String reason) {}

    private final RabbitTemplate rabbit;
    private final Semaphore slots = new Semaphore(128);
    private final ConcurrentMap<String, Long> pending =
            new ConcurrentHashMap<>();

    public BoundedConfirmPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public CompletionStage<Result> publish(String eventId, byte[] json) {
        if (!slots.tryAcquire()) {
            // Do not block the thread; upstream will defer polling / retry later.
            return CompletableFuture.completedFuture(
                    new Result(State.BACKPRESSURED, "window full"));
        }

        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);
        CompletableFuture<Result> result = new CompletableFuture<>();
        AtomicBoolean released = new AtomicBoolean(false);
        pending.put(attemptId, System.nanoTime());

        // Idempotent cleanup: callback and catch can race.
        Runnable releaseOnce = () -> {
            if (released.compareAndSet(false, true)) {
                pending.remove(attemptId);
                slots.release();
            }
        };

        correlation.getFuture().whenComplete((confirm, error) -> {
            try {
                if (error != null || confirm == null) {
                    result.complete(new Result(
                            State.UNKNOWN, "confirm unavailable"));
                } else if (!confirm.isAck()) {
                    result.complete(new Result(
                            State.NACK, confirm.getReason()));
                } else if (correlation.getReturn() != null) {
                    result.complete(new Result(
                            State.UNROUTABLE,
                            correlation.getReturn().getReplyText()));
                } else {
                    result.complete(new Result(
                            State.ACK_NO_RETURN, null));
                }
            } finally {
                releaseOnce.run();
            }
        });

        try {
            MessageProperties p = new MessageProperties();
            p.setMessageId(eventId);
            p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
            p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

            rabbit.send(
                    "orders.events",
                    "orders.created",
                    new Message(json, p),
                    correlation);
        } catch (RuntimeException sendError) {
            // Network/channel errors may yield an unknown outcome.
            result.complete(new Result(
                    State.UNKNOWN, sendError.getClass().getSimpleName()));
            releaseOnce.run();
        }

        return result;
    }

    public int pendingCount() {
        return pending.size();
    }

    public long oldestPendingAgeMillis() {
        long now = System.nanoTime();
        return pending.values().stream()
                .mapToLong(start ->
                        TimeUnit.NANOSECONDS.toMillis(now - start))
                .max()
                .orElse(0L);
    }
}
```

Key imports:

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
```

**Important notes when using this code:**

1. **Separate `eventId` and `attemptId`.** `eventId` stays stable across retries for consumer deduplication; `attemptId` is fresh per publish so callbacks from different attempts are never confused.
2. **Callback registered before send.** Even an ultra-fast confirm is handled safely.
3. **`releaseOnce` uses `AtomicBoolean`.** Synchronous send failures and asynchronous callbacks can race closely; releasing twice would inflate permits past the window and break bounding.
4. **`tryAcquire` is non-blocking.** Callers receive `BACKPRESSURED` and must **defer work**, never spin in a hot retry loop.
5. **Do not store payloads inside `pending`.** Payloads needed for retries belong in an outbox/durable store, not an unbounded JVM map. `pending` holds only `attemptId` and timestamps for monitoring.
6. **Sync exceptions are conservatively classified as UNKNOWN.** Some configuration errors are permanent, while transport errors mean the broker may have received the message; the orchestration layer should inspect exception types and apply dedicated policies rather than blindly retrying forever.
7. **Missing confirms forever** will hold permits forever. Production code needs watchdogs, timeout policies, shutdown coordination, or connection recovery around this skeleton.
8. **This window is per bean/JVM**, not cluster-wide. With 10 replicas each holding 128 permits, system-wide pending publishes can be much higher.

`pendingCount()` tracks **application-side pending attempts**. It does not match broker-side unconfirmed messages strictly if outcomes are lost in transit.

### 7.3. Integrating with an Outbox Poller

An outbox relay can fetch `NEW/RETRY` rows from the database and call `BoundedConfirmPublisher.publish(...)`. Depending on the outcome:

| Outcome | Action on Outbox |
|---|---|
| `ACK_NO_RETURN` | If routing rules are valid, mark `SENT`; record confirmation timestamp |
| `UNROUTABLE` | Do not mark `SENT`; fix routing/topology, quarantine, or conditionally retry |
| `NACK` | Schedule retry with backoff per error class; preserve event ID |
| `UNKNOWN` | Treat publish as **uncertain**, not "unsent"; retry idempotently on recovery |
| `BACKPRESSURED` | Leave row for the next poll cycle; do not treat as a broker error for that message |

**Avoid slow DB updates directly inside the confirm callback.** Callbacks should record metrics and push results onto a bounded work queue or executor for another worker to update the outbox. If that worker uses a non-durable executor, maintain lease/recovery reconciliation for `IN_FLIGHT` rows so outcomes aren't lost on crash.

If the outbox claims rows using `FOR UPDATE SKIP LOCKED`, attach an ownership token/lease so a stale publish callback cannot overwrite a row later claimed by another worker after lease expiration.

## 8. Timeouts: No Confirm Does Not Mean the Broker Never Received It

### 8.1. A Classic Failure Window

```text
Publisher                  RabbitMQ
    |                         |
    |-- publish event E ----->|
    |                         | message persisted successfully
    |                         |
    |<-- ACK (network loss) --X
    |
    | confirm wait times out
    | outcome = UNKNOWN
    |
    |-- retry same event E -->|  may enqueue a second copy
    |                         |
    +--- consumer must be idempotent (eventId E)
```

Applications **must not** treat a timeout as a broker NACK or claim the message never entered the queue. Therefore:

- **Business event ID stays identical** across every retry.
- **Each publish uses a fresh attempt/correlation ID** for tracking.
- **Outbox rows remain non-`SENT`** until an appropriate confirmation outcome arrives.
- **Consumers record `eventId` markers** in the same DB transaction so redeliveries/retries never double-apply side effects.
- Distinguish broker/network timeouts from missing exchanges, bad routing keys, or invalid credentials to avoid infinite retries.

### 8.2. Why You Should Not Auto-Release Permits on Every Timeout

A dangerous pattern:

```java
// Pseudocode — do not copy blindly:
future.orTimeout(5, TimeUnit.SECONDS)
      .whenComplete((confirm, error) -> slots.release());
```

`CompletableFuture.orTimeout(...)` can complete the future on timeout while the broker **is still processing** the publish and has not sent its confirm yet. If the application frees the slot upon timeout and keeps sending rapidly, true in-flight publishes across client and broker can **exceed the configured window**. Moreover, timing out the future itself may prevent observing late outcomes as intended.

A safer policy:

1. **Track attempt age and alert** when exceeding confirm timeout/SLO.
2. **Pause new publishes (circuit breaker)** if outstanding attempts grow too stale or connections become unreliable; do not open unlimited retries.
3. **Trigger recovery at connection/channel level** so outstanding attempts are classified/cancelled per client/framework semantics; test closing/resetting the publisher connection before resuming sends.
4. Keep outbox status as **UNKNOWN/RETRYABLE**—never delete the business event.
5. Once infrastructure stabilizes, retry with the stable event ID and idempotent consumer.
6. Release resources safely only once the attempt has a terminal outcome or its owning infrastructure has crossed a clean failure boundary.

**The balance:** Don't let permits leak forever, yet don't mint fresh permits every time a timer fires while the socket/broker remains hung. The code in section 7 is an **in-flight limiter skeleton** requiring full watchdogs, circuit breakers, and lifecycle handling in production.

### 8.3. Do Not Retry Directly on the Callback Thread

`CompletableFuture.whenComplete` can run on whatever thread completes the future; Spring AMQP callbacks typically run on the connection factory's executor or the completing thread. Callbacks can sit on a latency-sensitive path for confirm processing.

Avoid doing inside callbacks:

- Long blocking database writes.
- HTTP API calls or acquiring business locks.
- Synchronously waiting for another publisher confirm.
- `Thread.sleep` followed by retrying inside the same callback.
- Endless publishing while the broker is down.

Instead, callbacks should **only classify outcomes, record metrics, and signal completion**. Retries belong to a bounded relay/scheduler driven by durable state. Using `thenApplyAsync/whenCompleteAsync` with a **dedicated bounded executor** can offload heavier post-processing from the confirm callback, but avoid creating a new unbounded task queue that merely masks the outstanding-publish problem.

## 9. Alternative Publishing Patterns and Trade-offs

RabbitMQ distinguishes three common approaches:

| Approach | Mechanism | Pros | Cons |
|---|---|---|---|
| **Publish and wait per message** | Call `get` or `waitForConfirms` after each send | Simple to reason about and debug | Low throughput when confirm latency is significant |
| **Publish in batches then wait** | Send N messages, await batch confirms, repeat | Better throughput; fairly simple code | Batch stalls until barrier clears; batch retries easily duplicate |
| **Publish and handle confirms asynchronously** | Attach correlation/future/callback per attempt | Good pipelining, minimizes idle time | Needs bounded window, error classification, timeout/recovery, metrics |

**Never use publisher confirms to alter DB transaction boundaries.** Waiting for each confirm does not combine a DB update and publish into one atomic transaction. For dual-write safety and business reliability, transactional outbox remains the right choice.

### 9.1. Sending a Batch and Waiting at a Barrier

Illustrative batch of 100 messages: send with 100 `CorrelationData` objects and wait via `CompletableFuture.allOf(...)` in a test/tool or batch worker flow:

```java
List<CorrelationData> attempts = new ArrayList<>();

for (int i = 0; i < 100; i++) {
    CorrelationData cd =
            new CorrelationData(UUID.randomUUID().toString());
    attempts.add(cd);
    rabbitTemplate.convertAndSend(
            "orders.events", "orders.created",
            "{\"batchIndex\":" + i + "}",
            cd);
}

CompletableFuture<?>[] futures = attempts.stream()
        .map(CorrelationData::getFuture)
        .toArray(CompletableFuture[]::new);

CompletableFuture.allOf(futures)
        .get(15, TimeUnit.SECONDS);

for (CorrelationData cd : attempts) {
    var confirm = cd.getFuture().join();
    if (!confirm.isAck() || cd.getReturn() != null) {
        // Separately classify messages without a clean outcome.
    }
}
```

`allOf` returning normally only tells you all futures completed **without exceptions**; you must still inspect every `confirm.isAck()` and `getReturn()`. If it times out, **some publishes may already have succeeded**: never mark the whole batch "unsent" or blindly retry all items without idempotency.

Batching here creates a clear barrier, while a bounded asynchronous window generally fits continuous-flow relays better.

### 9.2. RabbitTemplate and the Channel Cache

`CachingConnectionFactory` manages channels and caches them to curb channel creation overhead. Per Spring AMQP, channels with outstanding correlated confirms are handled carefully: since Spring AMQP 2.1, a channel is not returned to the cache for normal reuse while confirms remain unresolved; with `RabbitTemplate`, **there is typically only one outstanding confirm per physical channel at a time** under the logical-close mechanism.

Consequently, raising the window from 128 to 4,096 does not mean **one channel** pipelines 4,096 concurrent confirms as in raw native Java client examples. Spring may open more channels/resources; you must monitor channel churn, connection/channel caches, and broker load.

**Do not confuse `channelCacheSize` with an absolute hard cap on channel count:** `CachingConnectionFactory` manages caching, while actual caps/bottlenecks depend on mode and configuration. To bound publishing, use a bounded window/worker pool, monitor channel counts, and size from benchmark measurements.

Certain other connection factories do not support **correlated publisher confirms**, such as `PooledChannelConnectionFactory` in the configurations described by Spring AMQP documentation. Never switch factory types for "faster pooling" only to silently lose correlated confirms; verify factory capabilities and your exact version.

## 10. Measuring Confirm Latency and Pending Counts with Micrometer

To tune effectively, measure at least **two dimensions**: outstanding publishes and send-to-confirm duration.

### 10.1. Recommended Metrics

| Application Metric | Type | Meaning |
|---|---|---|
| `app.rabbit.publisher.inflight` | Gauge | Publish attempts currently holding slots |
| `app.rabbit.publisher.oldest_inflight.age` | Gauge | Age of oldest undecided attempt |
| `app.rabbit.publisher.confirm.duration` | Timer/histogram | From publish call until confirm/return handled |
| `app.rabbit.publisher.outcome.total` | Counter | Counts of ACK_NO_RETURN, NACK, UNROUTABLE, UNKNOWN, BACKPRESSURED |
| `app.rabbit.publisher.backpressure.total` | Counter | Times window was full and upstream deferred |
| `app.rabbit.publisher.send.error.total` | Counter | Synchronous errors calling `RabbitTemplate` |
| `app.rabbit.publisher.confirm.timeout.total` | Counter | Attempts exceeding confirm age threshold |
| `app.rabbit.publisher.retry.total` | Counter | Retry attempts from outbox |
| `app.rabbit.outbox.pending` | Gauge | Unfinished event intents |
| `app.rabbit.outbox.oldest.age` | Gauge | Age of oldest event awaiting relay |
| `app.rabbit.publisher.throughput` | Counter/rate | Separate publish attempts/s and confirmed publishes/s |

Never put `eventId`, `attemptId`, or payloads into metric tags due to high cardinality. Use bounded labels like `service`, `destination`, `result`, `queue_type`; specific IDs belong in **structured logs/traces**.

### 10.2. Recording Gauges and Timers

Using the `BoundedConfirmPublisher` component:

```java
@Configuration
public class PublisherMetricsConfig {
    @Bean
    MeterBinder publisherMeterBinder(
            BoundedConfirmPublisher publisher) {

        return registry -> {
            Gauge.builder("app.rabbit.publisher.inflight",
                            publisher,
                            BoundedConfirmPublisher::pendingCount)
                    .register(registry);

            Gauge.builder("app.rabbit.publisher.oldest_inflight.age",
                            publisher,
                            p -> p.oldestPendingAgeMillis() / 1000.0)
                    .baseUnit("seconds")
                    .register(registry);
        };
    }
}
```

Imports: `io.micrometer.core.instrument.Gauge`, `io.micrometer.core.instrument.binder.MeterBinder`, `org.springframework.context.annotation.Configuration`, and `org.springframework.context.annotation.Bean`.

Measure duration with a monotonic clock to avoid wall-clock drift:

```java
long startNanos = System.nanoTime();

correlation.getFuture().whenComplete((confirm, error) -> {
    long elapsed = System.nanoTime() - startNanos;
    confirmTimer.record(elapsed, TimeUnit.NANOSECONDS);
    // Count ACK/NACK/return; then release permit.
});
```

Configure `Timer.builder(...).publishPercentileHistogram()` during initialization (never create a new meter per message). When a callback completes abnormally or connection recovery fails, emit metrics distinguishing **UNKNOWN**/timeouts rather than silently dropping samples.

**Note:** Built-in `RabbitTemplate`/Micrometer Observation timers may measure only the send method scope, **not necessarily correlated publisher confirm wait time**. To analyze confirm RTT, measure separately from publish attempt start to confirm future completion. Use `System.nanoTime()` within a **single JVM**; never compare nanos across processes.

### 10.3. Pairing RabbitMQ Broker Metrics with Application Metrics

A useful dashboard should show:

- Publish attempts/s, confirmed/s, and ACK/NACK/return ratios.
- Pending window usage: `inflight / configuredWindow` and oldest pending age.
- Publisher confirm RTT p50/p95/p99 and timeout count.
- Broker connections/channels, flow control / connection blocked, and disk/memory alarms.
- Queue ready, messages unacknowledged, redelivery, and consumer ACK rates.
- Outbox pending count/oldest age and `RETRY` row counts.
- JVM heap, GC pauses, thread pools, and CPU.
- End-to-end event age from domain commit to consumer DB commit.

If the broker is under a **memory/disk alarm**, simply raising the outstanding limit makes things worse. Rising confirm RTT alongside rising pending counts is a signal to **slow down sending**, not widen the window blindly.

## 11. Benchmarking: Finding the Throughput–Latency Sweet Spot

### 11.1. Designing a Fair Comparison

A meaningful benchmark must fix:

1. **Topology**: classic durable queue vs. quorum queue, replica count, bindings/fan-out.
2. **Delivery mode**: persistent vs. transient.
3. **Message size**: 1 KiB, 10 KiB, 100 KiB... produce very different results.
4. **Publisher instances/threads and channels**.
5. **Network**: same LAN, cross-zone, TLS, bandwidth.
6. **Consumers**: actively reading/ACKing vs. accumulating ready messages?
7. **Workload**: constant rate vs. bursts, warm-up duration, sample counts.
8. **Metrics**: confirmed throughput, confirm mean/p95/p99, unknown outcomes, peak pending, and heap.

Never compare "100,000 messages/second" on a local transient test broker against a persistent production quorum queue over WAN as an expected target.

### 11.2. Multi-Window Experiment Plan

| Trial | In-Flight Limit | What to Record |
|---|---:|---|
| A | 1 | Baseline akin to send-and-wait |
| B | 16 | Change in throughput and confirm RTT |
| C | 64 | Pipelining benefits emerge |
| D | 128 | Pending/heap/channel utilization |
| E | 256 | Further throughput gain or saturation? |
| F | 512 | Confirm p99, broker alarms, and backpressure |

These values are **test steps**, not default recommendations. To size the production window, also weigh **outage tolerance**: if the broker stalls, how quickly does the window fill, can upstream halt cleanly, and can the outbox buffer long enough?

**Signal to stop widening the window:** throughput stops rising materially while confirm tail latency, channel counts, heap, broker alarms, or retries climb. At that point, optimize the real bottleneck (disk, quorum replication, network, payload, concurrency, or DB) instead of adding more pending publishes.

### 11.3. Reading Results Properly

Hypothetical example with fixed topology and payload:

| Window | Confirmed Throughput | p95 Confirm | Peak Pending | Notes |
|---|---:|---:|---:|---|
| 1 | 45 msg/s | 25 ms | 1 | Waiting per confirm |
| 32 | 950 msg/s | 40 ms | 32 | Pipelining lifts throughput |
| 128 | 2,900 msg/s | 65 ms | 127 | Approaching target |
| 512 | 3,050 msg/s | 210 ms | 480 | Much more pending for little throughput |
| 2,048 | 3,030 msg/s | 780 ms | 1,800 | Saturated, bad tail latency |

This is **illustrative data**, not an empirical benchmark. In this scenario, window 128 looks like a far more sensible starting point than 512 or 2,048, though still subject to real SLO/load verification.

**Never add confirm p95 to handler p95 and call it end-to-end p95.** Percentiles do not add linearly; measure end-to-end on the same event ID if that is your business SLO.

## 12. Optimizing Without Losing Reliability

### 12.1. Outbox and Pending Publishes

A resilient architecture:

```text
DB business transaction
          |
          v
  transactional outbox (NEW)
          |
          v
  relay claims up to N rows
          |
          v
  bounded async publisher
          |
          +--> ACK + no return --> mark SENT
          |
          +--> NACK / UNKNOWN --> schedule RETRY with backoff
          |
          +--> UNROUTABLE -----> quarantine / fix topology
          |
          +--> WINDOW FULL ---> stop claiming, try later

Consumer receives (possibly duplicate) -> dedup(eventId) + DB commit
```

Separate **N publish attempts** from **N claimed DB rows**. Do not claim tens of thousands of rows and let leases expire while the window only holds 128. Align batch size, lease duration, max parallel workers, and publisher slots.

### 12.2. Backpressure Must Propagate Upstream

When the window fills:

- The outbox poller stops claiming more rows or slows down.
- Source APIs can still accept writes via DB transaction + outbox, provided storage quotas and backlog alerts are in place.
- Without an outbox, the producer needs a durable queue or must push load back per its contract.
- Never block a listener callback thread with `Semaphore.acquire()` if publishing to RabbitMQ happens on a flow that needs ACKs freed on another connection.
- Avoid spinning `tryAcquire()` with zero delay; use a scheduler/backoff or signal on slot release.

**Never use an unbounded in-RAM queue** between application workers and `RabbitTemplate` to "solve" backpressure: it merely moves the choke point and risks losing messages on crash.

### 12.3. Consumer Idempotency Remains Mandatory

Once a publisher ACK arrives, the outbox can mark `SENT`, yet consumers can still receive duplicates from:

- Broker redelivery when a consumer ACK is lost.
- Relay retries after a successful publish whose outbox `SENT` update failed.
- Publisher timeouts when the broker actually persisted the message.
- Operator replays from a DLQ or event store.

Use a fixed `eventId` and a unique key, such as `(consumer_name, event_id)` in the consumer DB, committed in the same transaction as business side effects. Correlated attempt IDs are for publish tracking only, **never a replacement for event IDs**.

## 13. Typical Performance and Operational Pitfalls

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Low throughput; idle CPU | Each publish awaits confirm synchronously | Profile producer loop, inspect confirm RTT |
| Pending climbs; ACK rate drops | Broker/disk/network/queue slow or blocked | Confirm RTT, broker alarms, connection state |
| Heap/GC grows with pending | Unbounded future/payload/callback map | Heap histogram, pending count, retained payloads |
| Window often full while broker is idle | Window too small or inefficient channel usage | Mean confirm RTT, channel count, wider-window benchmark |
| Wider window yields no throughput gain | Broker/network/durable storage saturated | Broker resource metrics, confirm p95/p99 |
| Many ACKs yet consumers miss messages | Mandatory returns ignored, bad routing | `CorrelationData.getReturn()`, bindings, DLQ |
| NACK/UNKNOWN retried relentlessly | Missing backoff, reconnect storms | Retry rate, attempt IDs, broker logs |
| Pending stays high after outage | No watchdog or stalled callbacks/futures | Oldest pending age, connection/channel shutdown |
| Slot released twice on callback | Race between sync exception and async callback | Semaphore permits > window, unit test the race |
| Slow result callbacks | Blocking DB/HTTP calls inside callbacks | Executor thread dumps, confirm backlog |
| Retries mint a new `eventId` each time | Missing stable business identity | Duplicate side effects, outbox records |
| Single replica looks fine, cluster overloaded | Window only caps per-process in-flight | Sum pending across replicas, global quota |

## 14. Testing Async Confirms and Bounded Windows

Combine **unit tests driving simulated outcomes** with **integration tests against real RabbitMQ**. Mocks verify state machines and backpressure cleanly, while only a real broker reproduces exact `basic.return`/confirm ordering and channel shutdowns.

### 14.1. Unit Testing the Window and Cleanup

Design a publisher transport adapter supplying test-controlled `CompletableFuture`s and verify:

1. Sending 128 incomplete attempts → `pendingCount()=128`.
2. Sending the 129th attempt → returns `BACKPRESSURED` without calling `RabbitTemplate`.
3. Completing one confirm ACK → pending drops to 127, permit released.
4. Sending a new attempt → accepted.
5. Forcing both **send throw** and **confirm callback** together → `releaseOnce` releases the permit only once.
6. ACK result with a returned message → `UNROUTABLE`, not `ACK_NO_RETURN`.
7. Negative confirm → `NACK` (with potentially null reason).
8. Each attempt's confirm completes that exact attempt's outcome even when callbacks arrive out of order.

`BoundedConfirmPublisher` in section 7 calls `RabbitTemplate` directly; to fully mock confirm completion in unit tests, extract a `PublishTransport` abstraction and stub futures/returns. Avoid `Thread.sleep` or relying on broker timing to force callback order.

### 14.2. Integration Tests on Real RabbitMQ

Using Spring Boot Test + Testcontainers, declare an isolated direct exchange, durable queue, and binding. Enable:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Then:

- Publish 100 valid JSON events **without awaiting confirms inside the loop**.
- Collect all 100 `CompletionStage`/`CompletableFuture` instances and await completion **with a finite timeout**.
- Assert each publish resolves to `ACK_NO_RETURN`; verify the test queue received the exact `eventId`s.
- Publish with an unbound routing key: confirm ACK may accompany `NO_ROUTE` return → `UNROUTABLE`.
- Publish to a nonexistent exchange: observe channel error/negative confirm; **do not** expect `basic.return(NO_ROUTE)`.
- Test durable queues with persistent messages—and if production uses quorum queues, test that queue type.
- Ensure no stray consumers read the queue and no shared exchange collides across parallel tests.

Example **bounded wait step in an integration test**:

```java
List<CompletableFuture<BoundedConfirmPublisher.Result>> results =
        new ArrayList<>();

for (int i = 0; i < 100; i++) {
    CompletionStage<BoundedConfirmPublisher.Result> sent =
            publisher.publish("event-" + i,
                    ("{\"eventId\":\"event-" + i + "\"}")
                            .getBytes(StandardCharsets.UTF_8));
    results.add(sent.toCompletableFuture());
}

CompletableFuture.allOf(
        results.toArray(CompletableFuture[]::new))
        .get(20, TimeUnit.SECONDS);

assertThat(results).allSatisfy(future ->
        assertThat(future.join().state())
                .isEqualTo(
                        BoundedConfirmPublisher.State.ACK_NO_RETURN));
```

Imports for the test snippet: `java.util.ArrayList`, `java.util.List`, `java.util.concurrent.CompletableFuture`, `java.util.concurrent.CompletionStage`, `java.nio.charset.StandardCharsets`, `java.util.concurrent.TimeUnit`, and AssertJ's `assertThat`.

**Test limitation:** With a window of 128, sending 100 messages does not overflow the window; overload conditions must be tested separately with a controlled transport or by holding confirms in a fault-injection environment. If the broker confirms very fast, a test cannot assume `pendingCount()` ever hits 100 simultaneously.

### 14.3. Fault Injection for Outages and Unknown Outcomes

In an isolated test environment:

1. Publish continuously to a durable queue and monitor pending/throughput/confirm RTT.
2. Cut the publisher connection or pause the broker in a controlled way.
3. Verify the window **does not grow unbounded**, oldest pending age alerts fire, and the relay stops sending new messages.
4. Restore connectivity per design; confirm event intents remain in the outbox.
5. Retry with the **same `eventId` and a new `attemptId`**; verify consumers never apply side effects twice.
6. Confirm timeout/connection failures report **UNKNOWN** rather than assuming the broker never received the message.
7. Reconcile outbox `SENT`/`RETRY` state and queue contents after recovery.

A single fault test cannot prove "duplicates will never happen." The goal is verifying idempotency and recoverability rules under uncertain outcomes.

## 15. Guided Hands-On Exercises

### Exercise 1 — Synchronous Confirm Baseline

Send 500 persistent messages waiting for confirm via `get(...)` after each send. Measure total time, confirm p50/p95, CPU, channel count, and confirmed throughput. Explain why the sequential wait loop is bounded by confirm RTT.

### Exercise 2 — Asynchronous Correlated Confirms

Switch to `getFuture().whenComplete(...)`, sending all 500 messages before awaiting completion. Attach a unique `attemptId` per publish and aggregate ACK/NACK/returns. Compare throughput against Exercise 1 under **identical queue type, message size, network, and durability**.

### Exercise 3 — Bounded Windows 32/128/512

Use `BoundedConfirmPublisher` with an outbox poller that defers on `BACKPRESSURED`. Measure throughput, peak pending, oldest pending, heap, and confirm p95. Choose a threshold that avoids saturating the broker.

### Exercise 4 — Confirm ACK Without Routing

Publish to an existing exchange with an unbound routing key and `mandatory=true`. Expect `ACK + return NO_ROUTE`; the outbox must not mark `SENT`. Verify that counting publisher ACKs alone gives misleading results.

### Exercise 5 — Nonexistent Exchange

Publish to an undeclared exchange name. Observe the `404 NOT_FOUND` channel exception and negative confirm/sync exception depending on timing; do not mistake it for a mandatory return. Fix the topology and resend with a new attempt ID and the same event ID.

### Exercise 6 — Congested Broker

Use fault injection or lab constraints to inflate confirm RTT. Observe the window filling and outbox throttling. Verify upstream creates neither an unbounded in-memory queue nor a tight retry loop.

### Exercise 7 — Timeout and Duplicate-Producing Retry

Simulate a message persisted by the broker whose confirm is lost. Have the outbox retry with the same `eventId`; consumer deduplicates via unique key. Compare publish attempts vs. logical events vs. business side effects.

### Exercise 8 — Slow Callbacks

Intentionally place a blocking operation in a callback **in the lab only**; observe executor/callback delays and pending age. Move blocking work to a separate bounded executor/relay; confirm callbacks return quickly without creating an unbounded executor queue.

### Exercise 9 — Multiple Replicas

Deploy multiple publisher instances, each with window 128. Measure total pending and verify every outbox row has an ownership token/lease so two relays cannot both mark `SENT` from a stale attempt callback.

### Exercise 10 — Benchmarking by Queue Type and Durability

Run the same scenario on a classic durable queue and a quorum queue (where supported), with persistent delivery and fixed message size. Compare confirm latency distributions, confirmed throughput, and resource usage. Never use transient queue numbers as baselines for durability-critical workloads.

**Completion criteria:** never await individual confirms on high-throughput publish paths; outstanding attempts are bounded; ACK, NACK, return, and unknown outcomes are classified; timeouts are not misread as definite failures; retries preserve `eventId` via outbox/idempotency; metrics reveal when the window or broker saturates.

## 16. Common Mistakes

| Misconception | What Is Actually True |
|---|---|
| "`convertAndSend` returning means broker ACK." | The method can return before publisher confirm; use futures/callbacks. |
| "Async sending means unlimited sending is fine." | Pending futures, payloads, and channels must be bounded/backpressured. |
| "Confirm ACK proves the consumer committed to the DB." | Publisher confirms and consumer ACKs/DB commits are independent. |
| "Confirm ACK guarantees a queue received it." | Mandatory returns can accompany an ACK. |
| "Publisher NACK happens when routing key is wrong." | Unroutable mandatory messages usually return + ACK; NACK is a different signal. |
| "Timeout means the message was lost." | Outcome is uncertain; the broker may already have persisted it. |
| "On timeout, just release the permit and keep firing." | The window breaks if the broker/channel is still processing pending work. |
| "One `CorrelationData` can be reused across attempts." | Track each individual publish attempt separately. |
| "Confirm callbacks can do blocking DB work freely." | It slows confirm handling and causes pending accumulation. |
| "Raising `channelCacheSize` replaces a bounded window." | The cache is not a hard cap on pending publishes. |
| "Consumer prefetch limits publisher outstanding." | Prefetch governs unacknowledged deliveries on the consumer side. |
| "Bigger window always yields higher throughput." | Past saturation, latency/heap/retries climb with zero throughput gain. |
| "With confirms enabled, no outbox is needed." | Confirms cannot recover event intents if the process crashes before receiving/saving outcomes. |
| "Generate a fresh `eventId` on each retry to keep it clean." | Destroys logical event deduplication. |

## 17. Self-Check Questions

1. At which boundary do publisher confirms differ from `@RabbitListener` ACKs?
2. Why does calling `getFuture().get(...)` right after every send usually yield low throughput?
3. When can confirm ACK and `CorrelationData.getReturn() != null` both be true simultaneously?
4. Should `CorrelationData` use the fixed event ID or a per-attempt ID in an app with retries?
5. To sustain 3,000 msg/s at 120 ms mean confirm latency, roughly how many outstanding publishes are expected?
6. Why can't you multiply confirm p95 RTT by throughput and call it average outstanding?
7. What resource does a publisher `Semaphore` protect? Does it bound consumer prefetch?
8. When a synchronous send throws at the same time a confirm callback runs, how do you avoid releasing the permit twice?
9. If a confirm future stays incomplete for a long time, what risk arises from simply calling `orTimeout` and releasing the permit?
10. Why shouldn't confirm callbacks directly perform blocking DB calls or network retries?
11. When the outbox receives `BACKPRESSURED`, what should happen to the row?
12. Why does the consumer still need idempotency even when the publisher uses correlated confirms?
13. How does Spring Rabbit manage channels that still have outstanding correlated confirms?
14. Which metrics signal that widening the window has passed the point of diminishing returns?

**Suggested answers:** (1) broker→publisher vs. consumer→broker; (2) serializes RTT waits; (3) mandatory unroutable; (4) distinct attempt ID while preserving business event ID; (5) around 360; (6) Little’s Law uses the mean in a steady system; (7) undecided publish attempts, not prefetch; (8) `AtomicBoolean.compareAndSet`; (9) real unconfirmed publishes can exceed the window and late outcomes are lost; (10) avoid stalling the callback executor; (11) defer polling/retry with backoff, never mark `SENT`; (12) timeouts/redeliveries can create duplicates; (13) does not return the channel for normal reuse while confirms are unresolved; (14) flat throughput while p95/p99 latency, pending, memory, and retries rise.

## 18. Summary

**Asynchronous publisher confirms** let a Spring AMQP application keep sending and doing useful work while waiting for RabbitMQ confirmations, avoiding the throughput bottleneck of per-message synchronous ACK waits. However, **leaving outstanding publishes unbounded** converts latency into heap, callback, channel, and recovery pressure whenever the broker slows down.

A sound design combines `CorrelationData.getFuture().whenComplete(...)`, a **finite in-flight window** via `Semaphore` or equivalent coordination, backpressure propagated to the outbox poller, controlled timeout/unknown-outcome handling, and tracking of confirm latency and pending age. Distinguish **ACK**, **NACK**, **mandatory return**, and connection failures; across retries, keep the event ID stable and rely on idempotent consumers.

There is no fixed magic window size: derive it from **target throughput, mean confirm latency, queue type, durability, channel counts, and empirical measurements**. Define "successfully sent" clearly, corroborate with broker metrics, and test with fault injection before production rollout.

### References

- [Spring AMQP — RabbitTemplate: Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, `CompletableFuture`, `getReturn()`, and callbacks.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher confirm channels, separate publisher connection.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, durability, confirm ordering, and batching.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): streaming confirms, batching, synchronous waits, and publish errors.
- [RabbitMQ — Java Tutorial: Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): comparing synchronous, batched, and asynchronous confirms.
- [Spring AMQP — Reliability and Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html): send methods and outcome management.
