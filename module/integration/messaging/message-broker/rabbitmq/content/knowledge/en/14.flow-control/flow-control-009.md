# Throttling Publish Rate by Outstanding Confirm Count

In RabbitMQ, a publisher can invoke `basic.publish` far faster than the broker can route, persist to disk, or replicate to quorum queue members. Sending unboundedly causes **published-but-unconfirmed** messages to pile up, consuming application memory, stretching wait times, and forcing producers to reconcile massive numbers of **indeterminate** outcomes upon failure.

A highly practical backpressure technique is enforcing an **outstanding publisher-confirm window** (or *in-flight window*): the publisher may hold at most `W` sends awaiting outcomes across a managed group of channels. Each send takes one permit; when the broker returns `basic.ack` or `basic.nack`, the corresponding permit is freed. When permits run out, the publisher **stops reading from its event source or waits**, rather than piling infinitely into RAM.

This lesson belongs to the **Flow Control** chapter in `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging with exchanges, queues, bindings, routing, and Java/Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. It focuses on using **pending confirm counts** to throttle send rates without confusing application-enforced bounds with RabbitMQ's own flow control or resource alarms.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately define **outstanding publishes**, ACK/NACK, `multiple=true`, and per-channel sequence number scope.
2. Explain how a **finite window** generates producer backpressure and why it is not consumer `basic.qos/prefetch`.
3. Estimate window size from throughput, confirm latency, and memory budget, using Little's Law as an approximation rather than a hard guarantee.
4. Implement a Java Client publisher using **`Semaphore`**, `ConcurrentSkipListMap`, asynchronous confirm callbacks, and an `UNKNOWN` outcome policy.
5. Implement the same concept with Spring AMQP `RabbitTemplate` and `CorrelationData`, tracking pending requests and returns.
6. Separate **broker internal flow state**, **`connection.blocked` from disk/memory alarms**, and **full application window**.
7. Design timeouts, retry/outbox handling, large-message protection, fairness across publisher groups, and controlled window tuning.
8. Build metrics, runbooks, and tests verifying **bounds are never exceeded**, permits are never double-released, and committed events are never lost.

## 2. Definition: What Are "Outstanding Confirms"?

Once a publisher enables confirm mode on an AMQP 0-9-1 channel via `confirm.select`, subsequent publishes receive monotonically increasing sequence numbers **on that channel**. Clients retrieve the next sequence number via `channel.getNextPublishSeqNo()` before calling `basicPublish(...)`.

The broker emits **publisher `basic.ack`** or **publisher `basic.nack`** to settle those publishes. This is a **broker → publisher** signal, distinct from consumer `basic.ack` (**consumer → broker**) sent after processing a delivery.

Let `P_c(t)` be the set of sequence numbers for publish attempts sent on channel `c` for which the application has not yet observed ACK/NACK at time `t`:

\[
I_c(t) = |P_c(t)|
\]

If a publisher manages multiple channels:

\[
I_{\mathrm{total}}(t) = \sum_{c\in C} I_c(t)
\]

A producer-wide **hard window** enforces:

\[
0 \le I_{\mathrm{total}}(t) \le W
\]

**The window must bound work before publishing**, not after memory already holds a million events. Ideally events reside in a **transactional outbox/durable job store**, and publisher workers only claim/pull more while budget remains.

### Diagram of an Open vs. Exhausted Window

```mermaid
flowchart LR
    DB[("Outbox / durable source")] --> GATE{"Confirm permit left?"}
    GATE -->|"Yes"| RESERVE["Acquire 1 permit + store pending seq"]
    RESERVE --> SEND["basic.publish"]
    SEND --> BROKER["RabbitMQ"]
    BROKER -->|"basic.ack / basic.nack"| SETTLE["Resolve pending; release permit"]
    SETTLE --> GATE
    GATE -->|"No"| WAIT["Pause sending / backpressure"]
    WAIT -->|"Permit returned"| GATE
    BROKER -.->|"connection blocked / flow"| PAUSE["Broker throttles rate"]
```

There are **two independent controls** here: the app's gate enforces the outstanding cap, while the broker applies its own throttling when internal components lag. They complement rather than replace each other.

### Pending Set Example

```text
W = 5
Channel A sent seq 101, 102, 103, 104, 105.

Pending = {101,102,103,104,105}
I = 5 -> Deny further permits; cannot send seq 106.

Broker: basic.ack(tag=103, multiple=true)
  => seq 101, 102, 103 are ACKed
  => pending = {104,105}
  => release exactly 3 permits; I = 2

Producer can send seq 106,107,108 before the window fills again.
```

Window `W=5` caps **unsettled publishes**, not **5 messages/second**. If the broker confirms rapidly, the same permit is reused many times per second; if confirms slow down, throughput drops automatically.

## 3. Distinguishing Three Mechanisms Often Called Flow Control

| Mechanism | Controlling Actor | Trigger Condition | Observable Signal | What the App Should Do |
| --- | --- | --- | --- | --- |
| **Confirm in-flight window** | Publisher code we write | Unconfirmed publishes reach `W` | `pending.size()`, remaining permits | Stop pulling/sending events; keep in outbox |
| **RabbitMQ internal flow control** | Broker | Publishing faster than queues/storage/replication absorb | Connection/channel state `flow` | Throttle producer, check queue ingress and resources |
| **Resource alarm / `connection.blocked`** | Broker | Memory over watermark or free disk below watermark | `connection.blocked` / `unblocked`; state `blocked` | Pause publishing, diagnose alarm, no hot retries |
| **Consumer prefetch** | Broker + consumer | Unacked deliveries hit `basic.qos` limit | `messages_unacknowledged`, consumer credit | Cap work handed to consumers |
| **Rate limiter / token bucket** | App or gateway | Publishes/second exceed budget | Token/rate counters | Smooth bursts and protect downstream quotas |

**Do not confuse `connection state=flow` with a `connection.blocked` notification.** Internal flow control alternates throttling and resuming publishing connections, looking to clients like a slow network. `connection.blocked` is a dedicated notification for broker memory/disk exhaustion; `connection.unblocked` fires once alarms clear. See [RabbitMQ Flow Control](https://www.rabbitmq.com/docs/flow-control) and [Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked).

**Also never call `channel.basicQos(10)` to limit publisher confirms.** Prefetch governs **unacked consumer deliveries**, not pending publisher confirms. For a publisher window, enforce it yourself in application code or use equivalent framework controls. See [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

### Broker Flow Control Is Not a NACK

When throttled by flow control or resource alarms, publishes **slow down or block** rather than automatically triggering immediate NACKs. Conversely, a full application window **does not automatically mean RabbitMQ is short on resources**: it can stem from high network RTT, overly tight timeouts, or bugs in publisher ACK/NACK callbacks.

## 4. Why Not Send Unboundedly and Wait for Confirms Later?

Suppose a publisher generates 8,000 events/second while the broker confirms an average of 2,000 events/second under load. Without a pending bound, unsettled events climb rapidly:

\[
\Delta I \approx (\lambda_{\mathrm{send}}-\lambda_{\mathrm{confirm}})\times T
\]

Over 60 seconds in this example, outstanding attempts grow by roughly:

\[
(8.000-2.000)\times 60 = 360.000\ \text{attempts}
\]

If each pending entry holds a **4 KiB body** plus metadata, payloads alone occupy ~**1.4 GiB**, before object overhead, maps, logs, or client byte buffers. This risks OOM crashes before the broker ever signals an error.

With window `W=500`, the publisher **stops calling `basicPublish`** at 500 outstanding, easing producer pressure on the broker. Remaining events stay **durably persisted** at the source, or upstream callers receive backpressure per policy. Never place an unbounded RAM queue in front of the window; that merely relocates the OOM.

### Count-Based Control Has One Blind Spot: Message Size

`W=500` does not guarantee small memory usage if each payload is 5 MiB. Add explicit limits:

```text
maxOutstandingMessages = 500
maxOutstandingBytes    = 64 MiB
maxSingleMessageBytes  = 1 MiB
maxQueuedInMemory      = 1000 events (or 0 if reading straight from outbox)
```

These values are **design illustrations**, not RabbitMQ defaults. When enforcing both count and byte limits, each publish must reserve **both quotas before sending** and release both when the attempt settles/retires properly.

## 5. Estimating the Window with Little's Law

In steady state, if a publisher settles `\lambda` publishes/second on average and each stays outstanding for `L` seconds on average, average outstanding count is roughly:

\[
\bar I \approx \lambda \times L
\]

Suppose a publisher targets **2,000 publishes/second** with average confirm latency ~**0.12 seconds**:

\[
\bar I \approx 2.000 \times 0.12 = 240
\]

A window of `W=256` sits near the bare minimum to sustain that throughput in steady state. However, with p99 latency spikes of 0.6 seconds, even brief jitter fills the window and stalls the producer. Test `W=384`, `512`, or other values and **measure empirically**, rather than treating the formula as a throughput guarantee.

| Target Throughput | Avg. Confirm Latency | Approx. Avg. Outstanding | Experimental Window Range |
| --- | --- | --- | --- |
| 200 msg/s | 50 ms | 10 | 16–32 |
| 1,000 msg/s | 100 ms | 100 | 128–256 |
| 2,000 msg/s | 120 ms | 240 | 256–512 |
| 5,000 msg/s | 250 ms | 1,250 | 1,500–2,000 |

Windows in the last column are **benchmark starting ranges**, not fixed recommendations. Outcomes depend on queue type (classic/quorum), durability, message size, topology (one publish routing to multiple queues), cluster RTT, disk, replication, and batch size.

### Formula Caveats

- Little's Law describes **steady-state averages**, not p99 bursts or peak message spikes.
- Confirm latency shifts sharply with disk batching, quorum leader failover, or resource alarms.
- Broker ACKs/NACKs can be coalesced; one `multiple=true` callback settles **many publishes**, so **never substitute callbacks/sec for publishes/sec**.
- Unroutable returned messages can still receive a confirm ACK; settle the attempt yet **classify routing errors separately**.
- Waiting for quota also consumes end-to-end event time; SLOs can breach even with zero broker errors.

## 6. Design a Fixed Window Before Considering Adaptive Algorithms

A publisher architecture can look like this:

```mermaid
flowchart TD
    API["Order API / producer transaction"] --> O[("Durable outbox")]
    O --> POLL["Outbox worker: select READY events"]
    POLL --> CAP{"Global permits and byte budget left?"}
    CAP -->|"No"| DEFER["Stop claiming more / reschedule"]
    CAP -->|"Yes"| STORE["Save attemptId + seq => pending"]
    STORE --> SEND["basic.publish on publisher channel"]
    SEND --> RMQ["RabbitMQ / exchange -> queue"]
    RMQ -->|"confirm ACK/NACK"| CALLBACK["Confirm callback"]
    CALLBACK --> SETTLE["Resolve exact pending + release permits"]
    SETTLE --> RESULT["Worker writes attempt outcome to outbox"]
    RESULT --> POLL
    SEND -->|"Channel dead / missing confirm"| UNKNOWN["Stop lane, UNKNOWN, reconnect & retry"]
    UNKNOWN --> O
```

**Correct order:** reserve quota first → record attempt/sequence mapping → publish → await confirm/return or handle disconnect → release quota **exactly once** when the attempt settles within the current channel session.

### Choosing Where to Block Publishing

| Blocking Point | Advantage | Risk |
| --- | --- | --- |
| Right before reading outbox | Zero RAM buildup; backpressure reaches DB/durable source | Poller must respect capacity |
| After reading outbox, before publish | Simple with `Semaphore` | Holds claimed events, risking lease expiry; bound read batch size |
| Inside HTTP request thread | Direct backpressure to clients | Holds request threads/timeouts, pressuring API |
| Inside publish callback | **Unsuitable for waiting on permits** | Blocks callback, stalls confirms, risks deadlock |

For critical business flows, **commit to the outbox first**, then have a background worker fetch events only when permits exist. APIs avoid blocking on a disk-alarmed broker.

### Never Auto-"Release Permit on Callback Timeout"

This is a subtle trap. If no confirm arrives after 5 seconds, that **does not prove the broker never received the message**. Releasing the permit and publishing again on the **same open channel** lets true unresolved messages **exceed the hard window**, and a late confirm can trigger **double permit release**.

Safer hard-window policy:

1. **Timeout waiting for permit:** stop pulling/sending; keep outbox event retryable; no publish occurred so nothing new is outstanding.
2. **Timeout waiting for publisher confirm:** mark attempt **suspected `UNKNOWN`**, halt the publishing lane, and investigate; never immediately reuse quota on a stalled lane.
3. To reset, **close or replace the channel/connection cleanly**, settle unresolved pending attempts as `UNKNOWN`, release **exactly once**, and initialize a fresh lane/window.
4. **Late confirms** from an old lane, if observed, must correlate by attempt ID/channel identity; never overwrite a newer attempt's state.
5. Retry with a **stable event ID** and idempotent consumers because an `UNKNOWN` publish **may have reached the queue**.

Windows protect memory and burst pressure—they **do not replace outboxes, publisher confirms, or deduplication**.

## 7. ACK/NACK and `multiple` Govern Permit Release

In RabbitMQ confirm mode, every publish has a sequence number on the **publisher channel**. On callback:

- `basic.ack(tag, multiple=false)`: only sequence `tag` is ACKed.
- `basic.ack(tag, multiple=true)`: all **pending sequences ≤ tag** on that channel are ACKed.
- `basic.nack`: identical `deliveryTag/multiple` scope semantics, signaling a negative outcome (not a consumer NACK).
- `basic.return` with `mandatory=true` signals unroutable; **does not** release a confirm permit if policy waits for broker ACK/NACK per publish.

| Callback | Pending Before | Pending After | Permits Released |
| --- | --- | --- | ---: |
| ACK(tag=4, multiple=false) | {1,2,3,4,5,6} | {1,2,3,5,6} | 1 |
| ACK(tag=3, multiple=true) | {1,2,3,5,6} | {5,6} | 3 |
| NACK(tag=6, multiple=true) | {5,6} | {} | 2 |

Total 6 permits released for **6 entries actually removed from pending**. Never release `6` permits on the final callback, and never double-release seq 4 since it was ACKed individually.

### Pseudocode for Exactly-Once Settlement

```text
onConfirm(tag, multiple, outcome):
    if multiple:
        entries = snapshot(pending entries with seq <= tag)
    else:
        entries = [pending[tag]] if still present

    for each entry:
        if atomicRemove(pending, entry.seq, entry.value) succeeds:
            remove attempt correlation
            record ACK/NACK (or ACK + RETURNED)
            release exactly one permit
        else:
            // Entry already settled; never release permit again.
```

With multiple channels, key pending maps by **(channel identity, sequence)**; sequence 12 on channel A is not sequence 12 on channel B. With a **global window**, all channels share one global permit pool while each keeps its own sequence map.

## 8. Java Client: Example Publisher with a 128-Confirm Window

This example targets a **lab vhost** and one publisher thread on one channel, focusing on **acquiring permits pre-publish, releasing on ACK/NACK, handling `multiple=true`, and never treating timeout as NACK**. It publishes via the default exchange to a declared demo queue with `mandatory=true` enabled to catch missing target queues.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ConfirmCallback;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class WindowedConfirmPublisher {

    static final class Pending {
        final String eventId;       // Stable across retries.
        final String attemptId;     // Distinct per publish attempt.
        final long startedNanos = System.nanoTime();
        final AtomicBoolean returned = new AtomicBoolean(false);

        Pending(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    static void finishOne(
            long sequence, Pending attempt, boolean ack,
            ConcurrentNavigableMap<Long, Pending> pending,
            ConcurrentMap<String, Pending> byAttempt,
            Semaphore slots) {

        // Compare-and-remove: only the first settling thread releases permit.
        if (!pending.remove(sequence, attempt)) {
            return;
        }
        byAttempt.remove(attempt.attemptId, attempt);
        slots.release();

        String result = !ack ? "NACKED"
                : attempt.returned.get() ? "UNROUTABLE"
                : "BROKER_CONFIRMED";
        long latencyMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - attempt.startedNanos);

        // Prints synthetic lab result only.
        // Production: emit fast signal; separate worker updates outbox/metrics.
        System.out.printf("%s event=%s attempt=%s seq=%d latency=%dms%n",
                result, attempt.eventId, attempt.attemptId,
                sequence, latencyMs);
    }

    static void settle(
            long tag, boolean multiple, boolean ack,
            ConcurrentNavigableMap<Long, Pending> pending,
            ConcurrentMap<String, Pending> byAttempt,
            Semaphore slots) {

        if (multiple) {
            // Snapshot pending entries <= delivery tag.
            for (Map.Entry<Long, Pending> e :
                    new ArrayList<>(pending.headMap(tag, true).entrySet())) {
                finishOne(e.getKey(), e.getValue(),
                        ack, pending, byAttempt, slots);
            }
        } else {
            Pending value = pending.get(tag);
            if (value != null) {
                finishOne(tag, value, ack, pending, byAttempt, slots);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        final int window = 128;
        Semaphore slots = new Semaphore(window);
        ConcurrentNavigableMap<Long, Pending> pending =
                new ConcurrentSkipListMap<>();
        ConcurrentMap<String, Pending> byAttempt =
                new ConcurrentHashMap<>();

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Production: proper auth/vhost/TLS and connection recovery.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("confirm.window.lab", true, false, false, null);
            channel.confirmSelect();

            ConfirmCallback onAck = (tag, multiple) ->
                    settle(tag, multiple, true, pending, byAttempt, slots);
            ConfirmCallback onNack = (tag, multiple) ->
                    settle(tag, multiple, false, pending, byAttempt, slots);
            channel.addConfirmListener(onAck, onNack);

            channel.addReturnListener((code, reason, exchange, key,
                                       properties, body) -> {
                String attemptId = properties.getCorrelationId();
                if (attemptId != null) {
                    Pending item = byAttempt.get(attemptId);
                    if (item != null) {
                        item.returned.set(true);
                    }
                }
                // Return alone does not release confirm permit.
            });

            for (int i = 1; i <= 500; i++) {
                // If window stays full too long: stop pulling events from source.
                if (!slots.tryAcquire(5, TimeUnit.SECONDS)) {
                    System.err.println("WINDOW_FULL: stop publishing");
                    break;
                }

                String eventId = "evt-window-" + i;
                String attemptId = eventId + ":attempt:1";
                Pending item = new Pending(eventId, attemptId);

                // Single thread uses this channel to publish.
                long seq = channel.getNextPublishSeqNo();
                pending.put(seq, item); // Before basicPublish to avoid race.
                byAttempt.put(attemptId, item);

                AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .correlationId(attemptId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();
                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                try {
                    channel.basicPublish(
                            "", "confirm.window.lab", true, props, body);
                } catch (Exception publishError) {
                    // Unproven whether broker received the publish.
                    // Never release quota and keep going on a broken channel.
                    System.err.println("PUBLISH_UNCERTAIN: stop this lane");
                    break;
                }
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(20);
            while (!pending.isEmpty() && System.nanoTime() < deadline) {
                Thread.sleep(25);
            }
            if (!pending.isEmpty()) {
                System.err.printf("UNKNOWN outstanding=%d%n", pending.size());
                // Do not continue publishing on this lane.
            }
        }

        // Lab channel/connection is now closed; unconfirmed pending items
        // are UNKNOWN, not guaranteed failed.
        for (Map.Entry<Long, Pending> e : new ArrayList<>(pending.entrySet())) {
            if (pending.remove(e.getKey(), e.getValue())) {
                byAttempt.remove(e.getValue().attemptId, e.getValue());
                slots.release();
                System.err.println("UNKNOWN event=" + e.getValue().eventId);
            }
        }
    }
}
```

### Explaining Why the Example Never Double-Releases Quota

For each `Pending` object, only one `pending.remove(sequence, sameObject)` succeeds. **Only that branch calls `slots.release()`.** If an ACK callback arrives after a NACK/cleanup already settled the entry, `remove` returns false and no extra permit is freed. For `multiple=true`, the loop iterates all pending entries with `seq ≤ tag` rather than removing only `tag`.

Important additional points:

- `mandatory=true` and the return listener detect unroutable messages. Return can arrive **before publisher confirm ACK**; the callback never releases a permit solely on seeing a return.
- `messageId=eventId` stays constant across retries; `correlationId=attemptId` identifies the exact attempt on broker return.
- Java Client callbacks may run outside the publishing thread; maps use concurrent implementations. **Never republish directly inside a confirm callback** as it can deadlock or block I/O dispatch. See [RabbitMQ Java Tutorial 7](https://www.rabbitmq.com/tutorials/tutorial-seven-java).
- Only one thread calls `getNextPublishSeqNo` and `basicPublish` on the channel; unsynchronized concurrent publishing on one `Channel` is dangerous. See [Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide).
- `Thread.sleep` in the wait loop is purely for the lab, **not a production scheduler**.
- On send exception or confirm timeout, the lane stops; only after closing the channel are leftover pending entries settled as `UNKNOWN`. Releasing permits after closing the lane is **session state cleanup**, not proof messages missed the broker.

**Intentional limitations:** this demo omits outbox transactions, auto-reconnect, leases, backoff, byte budgets, production metric instrumentation, and granular exception classification. Real systems **keep `UNKNOWN` events in the outbox for retry**, while ACK/NACK/return callbacks forward outcomes quickly to a DB writer rather than doing heavy DB transactions inline.

## 9. Why Not Call `waitForConfirms` Per Message?

Three common strategies exist:

| Strategy | Sending Pattern | Speed / Overhead | Pending Control |
| --- | --- | --- | --- |
| **Sync per message** | `basicPublish` then `waitForConfirmsOrDie` | Simple, yet high wait/round-trip cost | Effectively window 1 |
| **Sync per batch** | Send `N` messages, wait for whole batch | Better, yet stalls at batch boundaries | Batch-sized window; retain events for retry |
| **Async confirms + bounded window** | Send while permit exists, handle ACK/NACK callbacks | Achieves high throughput when designed well | Exact pending bound; requires concurrency care |

RabbitMQ recommends batched or asynchronous publisher confirms for throughput rather than waiting synchronously after every single publish. See [Publishers](https://www.rabbitmq.com/docs/publishers) and [Java Tutorial 7](https://www.rabbitmq.com/tutorials/tutorial-seven-java).

One advantage of a **sliding window** over batching:

```text
Batch N=5:
  Send 1,2,3,4,5
  Wait for all confirms, even if 1,2,3 ACK quickly.
  Only after all 5 confirm can the next batch start.

Sliding window W=5:
  Send 1,2,3,4,5
  ACK 1,2,3 => immediately frees 3 slots.
  Send 6,7,8 while 4,5 are still pending.
```

A sliding window maximizes link utilization, yet requires exact **sequence number + callback + concurrency** management—especially when confirms arrive out of publish order.

## 10. Spring AMQP: Limiting Outstanding with `CorrelationData`

In Spring AMQP, `RabbitTemplate` wraps publisher sequence numbers behind `CorrelationData` and correlated confirms. Applications can use a **producer-wide Semaphore** to limit sent publishes awaiting confirm futures:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This is a Spring Boot config skeleton. Add TLS/vhost/credentials, secret management, and evaluate connection factories. `publisher-confirm-type=correlated` and `CorrelationData.getFuture()` deliver per-send outcomes; `publisher-returns=true` with `mandatory=true` detects unroutable messages. See [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html).

### Bounded Futures Logic Pattern

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class BoundedSpringPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final Semaphore permits = new Semaphore(256);
    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public BoundedSpringPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean trySend(String eventId, String attemptId, Message message)
            throws InterruptedException {

        if (!accepting.get() || !permits.tryAcquire(1, TimeUnit.SECONDS)) {
            // Do not call RabbitTemplate.send: event stays in outbox.
            return false;
        }

        CorrelationData cd = new CorrelationData(attemptId);
        AtomicBoolean settled = new AtomicBoolean(false);

        cd.getFuture().whenComplete((confirm, failure) -> {
            if (!settled.compareAndSet(false, true)) {
                return; // Never release a second time.
            }
            permits.release();
            if (failure != null) {
                System.err.println("UNKNOWN attempt=" + attemptId);
            } else if (cd.getReturned() != null) {
                System.err.println("UNROUTABLE attempt=" + attemptId);
            } else if (confirm != null && confirm.isAck()) {
                System.out.println("BROKER_CONFIRMED event=" + eventId);
            } else {
                System.err.println("NACKED attempt=" + attemptId);
            }
            // Production: forward outcome to outbox updater flow.
            // Never make blocking DB calls directly in callback.
        });

        try {
            rabbitTemplate.send(
                    "orders.events", "orders.created", message, cd);
            return true;
        } catch (AmqpException error) {
            // Outcome may be uncertain. Halt lane until recovered.
            accepting.set(false);
            if (settled.compareAndSet(false, true)) {
                permits.release();
                System.err.println("UNKNOWN attempt=" + attemptId);
            }
            return false;
        }
    }
}
```

**Reading the example's limits accurately:**

1. `eventId` must be set consistently in `messageId` when constructing `Message` externally; `attemptId` changes per send attempt.
2. `getFuture().whenComplete(...)` only fires when Spring receives/produces a confirm outcome. **Futures can hang long if no result arrives**, so production needs a watchdog.
3. `AtomicBoolean settled` prevents the callback and exception branches from **double-releasing the same permit**.
4. In the send-exception branch, `accepting=false` **stops further sends on a broken lane**. Production management must reset/recover the publisher connection/channel, reconcile outstanding items, and reopen the gate only after recovery; this example omits that recovery loop.
5. If timing out on a separate thread, **never call `permits.release()` while the future stays pending on an active channel**. Doing so breaks the real outstanding limit.
6. `CorrelationData.getReturned()` works only when returns/mandatory/correlation are enabled, and a returned message can still receive a publisher ACK. Test behavior against your library/framework version. See [CorrelationData API](https://docs.spring.io/spring-amqp/docs/3.2.0-M2/api/org/springframework/amqp/rabbit/connection/CorrelationData.html).
7. `System.out` is for lab use only. Direct DB updates inside callbacks block callback executors; production persists state via outbox workers/leases. If a callback result isn't saved before a crash, outbox retries still require **idempotency**.

### Do Not Confuse Channel Pool Size with Confirm Limits

Spring `CachingConnectionFactory` manages connection/channel reuse; capping cached channels **does not** cap total unconfirmed published messages. To bound publishers, enforce a dedicated quota or equivalent submission gate. For apps that both publish and consume, Spring also highlights using a separate publisher connection under resource blocking to shield consumers. See [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html).

## 11. Fixed Window or Adaptive Adjustment?

A **fixed window** is the clearest, most deterministic starting point. `W=256` guarantees at any instant the producer holds at most 256 unsettled publishes. Once workloads stabilize, you can evaluate confirm latency and window saturation to step up or down.

An adaptive controller can use **AIMD — additive increase, multiplicative decrease**:

```text
W_min = 32
W_max = 2048
W_initial = 256
evaluation_period = 30 seconds

Each evaluation interval:
    if connection.blocked active,
       or broker memory/disk alarm active,
       or confirm p95 spikes sharply / abnormal timeouts:
        W = max(W_min, floor(W * 0.7))
    else if latency is steady,
       retry rate is low,
       window is frequently full,
       and downstream has headroom:
        W = min(W_max, W + 32)
    else:
        keep W unchanged
```

These factors and thresholds are **algorithmic illustrations**, not built-in RabbitMQ settings or copy-paste production values. Benchmark by queue type, workload, broker throughput, and business response times.

### Why Decrease Fast and Increase Slowly?

- **Slow increase** stops hundreds of publishers from slamming the broker right after an alarm clears.
- **Fast decrease** gives the broker breathing room when confirm latency climbs, especially on disk/replication-bound queues.
- **Hysteresis** prevents oscillating window sizes when latency hovers near thresholds.
- **Absolute ceilings** on count and byte budgets prevent a miscalculation from triggering OOM.
- **Wait one observation window** after a change to inspect effects before raising further.

If 600 items are pending when the controller drops the target from 600 to 300, **do not reclaim 300 permits from already-sent messages**. Simply stop issuing new permits until pending falls below 300. Use an **in-flight counter + dynamic cap** or carefully managed semaphore rather than assuming max permits can shrink arbitrarily without races.

### Never Optimize Solely for Average Latency

A quorum queue can show low p50 confirm latency yet huge p99 during leader failovers. Looking only at averages could cause a controller to widen the window right as the broker strains. Combine **p95/p99, timeouts, pending age, blocked duration, queue backlog, and downstream success rates** rather than one single metric.

## 12. Count-Based Windows and Time-Based Rate Limiters Work Together

Confirm windows cap **unsettled in-flight work**. They do not cap message rate if the broker ACKs super fast:

```text
W = 100
Average confirm latency = 10 ms
=> Theoretically, those 100 slots cycle rapidly,
   allowing rates far higher than 100 msg/s.
```

If downstream permits at most 2,000 events/second, or tenants have quotas, add a **token bucket**:

\[
\text{allowSend}
=\text{hasConfirmPermit}
\land \text{hasByteBudget}
\land \text{hasRateToken}
\]

| Limiter | Unit | Protects |
| --- | --- | --- |
| Confirm window | Outstanding attempts | Broker/network latency, pending state, memory |
| Byte budget | Outstanding bytes | Large payloads, RAM/buffers |
| Token bucket | Messages or bytes per second | Rate quotas, bursts, downstream capacity |
| Outbox claim limit | Events pulled from DB by worker | DB contention, leased/in-flight rows |
| Consumer prefetch | Unacked deliveries | Consumer memory/concurrency |

Do not hold events in RAM waiting long for a token bucket when the outbox already stores them durably. When quota is exhausted, stop claiming new events or set `next_attempt_at` appropriately.

## 13. Fairness Across Event Classes and Multiple Publishers

Suppose a producer emits:

- `orders.created`: business-critical, small messages.
- `audit.raw`: high volume, low priority.
- `reports.generated`: large payloads, slower confirms.

With one global window and pure FIFO outbox polling, an audit burst can consume every permit, starving critical orders. Conversely, giving each class a separate window without a global cap risks excessive cluster-wide pending load.

Reference layout:

```text
global_max_outstanding = 500
global_max_bytes       = 128 MiB

per_class:
  critical_orders: max 250, reserved minimum capacity 100
  audit:           max 150
  reporting:       max 100

Scheduling:
  Weighted round-robin or deficit round-robin
  Avoid idling reserved capacity when critical is empty
```

This is **application scheduling**, not a built-in feature of `confirm.select`. Across multiple publisher instances, if each sets `W=500` across 10 instances, fleet outstanding **can reach 5,000**. Budget across the fleet:

\[
W_{\mathrm{fleet}}\approx
\sum_{\mathrm{instances}}W_{\mathrm{instance}}
\]

For a fleet-wide hard cap, use a distributed rate limiter/coordinator or partition quotas per replica on scale events, rather than trusting pod-local `Semaphore`s.

### Should You Open Multiple Channels or Connections?

Multiple publisher channels can increase parallelism or isolate streams. However:

- Each channel maintains **its own publish sequence numbers** and pending map.
- They must share **global message/byte permits** if capping at producer level.
- Never open a new channel per message; channel creation costs resources.
- Never let multiple publishing threads write concurrently to the **same Channel** without proper synchronization.
- In Spring, understand channel caching/pooling and correlated confirms before tweaking connection counts.

Adding channels cannot fix a full disk, a quorum queue lacking majority, or broken bindings. Measure bottlenecks at the source.

## 14. When the Broker Reports `connection.blocked` or Internal `flow`

RabbitMQ slows overly fast publishing connections and blocks them during memory/disk alarms. In clusters, resource alarms can affect publishing across multiple nodes per RabbitMQ rules. Modern clients receive `connection.blocked` and `connection.unblocked` notifications. See [Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms).

### Java Client: Monitoring Blocked/Unblocked

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean brokerBlocked = new AtomicBoolean(false);

connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) throws IOException {
        brokerBlocked.set(true);
        // Emit metrics/alerts; do not log secrets.
        System.err.println("Publisher connection blocked: " + reason);
    }

    @Override
    public void handleUnblocked() throws IOException {
        brokerBlocked.set(false);
        System.out.println("Publisher connection unblocked");
    }
});

// Before acquiring permit and publishing:
if (brokerBlocked.get()) {
    // Stop claiming from outbox; avoid pushing more while broker lacks resources.
}
```

This is an **integration snippet** assuming an existing `Connection connection`, not a standalone program. Blocked callbacks are **supplemental**; absence of a callback does not guarantee a healthy broker. Even when `brokerBlocked=false`, still bound outstanding sends and handle stalled/failing `basicPublish` calls.

### When to Keep the Publisher Connection Separate?

In services that both publish and consume:

- If the broker blocks a publishing connection, other traffic on **that same connection** can stall.
- Consumers must keep ACKing to drain backlogs while publishers pause.
- Consider **separate publisher and consumer connections**, and isolate publisher channels from critical management channels.

Spring AMQP documents using a separate publisher connection factory to prevent deadlocks when producers and consumers share a connection during blocks. Splitting connections **does not** fix alarms, yet isolates traffic classes. See [Spring Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html).

### Why Not Wait Forever on a Blocked Connection?

If the broker runs out of disk, raising confirm timeout from 5 seconds to 2 hours just holds requests/threads longer without creating disk space. Proper policy:

1. Detect resource alarm / blocked event.
2. Pause publisher lanes and stop claiming outbox events.
3. Free resources / diagnose backlog, consumer lag, or disk.
4. Once unblocked, reopen gently with a low window and ramp up cautiously.
5. Continue tracking ACK/NACK/return/UNKNOWN; never blindly reset pending items to success.

Never fill disks or trigger memory alarms on production brokers to test this policy.

## 15. Confirm Timeouts, NACKs, Returns, and `UNKNOWN` State

The window does not change the **meaning** of publisher outcomes:

| Signal | Publish Attempt State | Release Permit? | Source Event Handling |
| --- | --- | --- | --- |
| Confirm ACK, no return | `BROKER_CONFIRMED` | Yes, once | Mark outbox broker-confirmed |
| Confirm ACK + `basic.return` | `UNROUTABLE` | Yes, once confirm settled attempt | Fix topology; never assume event entered a queue |
| Confirm NACK | `NACKED` | Yes, once | Retry with backoff per root cause |
| Timed out **waiting for permit** pre-publish | `NOT_SENT` / `DEFERRED` | No permit acquired | Event remains `READY` in outbox |
| Timed out **waiting for confirm** on open channel | `SUSPECTED_UNKNOWN` | **Do not release to continue lane** | Halt lane, reconcile/reset cleanly |
| Channel/connection closed before confirm | `UNKNOWN` | Release on close when retiring old lane | Retry with same event ID on new lane |
| Client crashes before recording attempt durably | Unknown whether sent | RAM window vanishes with process | Outbox retains event for retry |

**Crucial detail:** `basic.return` is not a publisher NACK and does not free quota if policy waits for confirm ACK/NACK settlement. RabbitMQ can return an unroutable message and still send a confirm ACK. Also, if routed to a **different** queue than intended, `mandatory` will not return; verify bindings/topology contracts separately.

### Publish Attempt State Machine

```mermaid
flowchart TD
    READY["Outbox READY"] --> LIMIT{"Confirm permit available?"}
    LIMIT -->|"No"| DEFER["DEFERRED: unsent"]
    DEFER --> READY
    LIMIT -->|"Yes"| INFLIGHT["IN_FLIGHT: permit reserved"]
    INFLIGHT --> ACK["Confirm ACK"]
    INFLIGHT --> NACK["Confirm NACK"]
    INFLIGHT --> RET["basic.return"]
    RET --> ACK
    INFLIGHT --> LOST["Channel failed / confirm timeout"]
    LOST --> UNKNOWN["UNKNOWN: retire lane + retry policy"]
    ACK --> CHECK{"Had basic.return?"}
    CHECK -->|"No"| CONFIRM["BROKER_CONFIRMED"]
    CHECK -->|"Yes"| ROUTE["UNROUTABLE"]
    NACK --> RETRY["RETRY_WAIT"]
    UNKNOWN --> RETRY
    ROUTE --> FIX["Topology fix / action required"]
    RETRY --> READY
```

This diagram shows **application design behavior**, not AMQP-native states. When late callbacks arrive or attempts replay, correlate using **attempt ID / publisher lane epoch**. Never let a stale channel's sequence number update a newer attempt on a freshly opened channel.

## 16. Transactional Outbox Safely Pushes Backpressure Upstream

If upstream generates work faster than publishers can send, unsendable events belong in **durable storage** rather than unbounded RAM queues.

```text
Order API:
  BEGIN DB transaction
    save(order)
    save(outbox_event(eventId, payload, status=READY))
  COMMIT

Publisher worker:
  pick events fitting confirm permits and byte budget
  claim lease / generate new attempt ID
  publish to exchange + routingKey
  await ACK/NACK/RETURN/UNKNOWN via callbacks
  update attempt/state in outbox

When permits exhausted:
  stop claiming READY events
  never delete or discard source events

When process crashes:
  lease expires; recovery worker reconciles unconfirmed attempts
  safely retry with the same eventId
```

Notes:

- **Keep leased `IN_FLIGHT` rows aligned with the window.** Claiming 10,000 events with only 128 permits means 9,872 may expire their leases sitting in RAM before ever sending.
- **Retry storms** can erupt when the window reopens; apply exponential backoff/jitter and overall rate caps.
- **Never mark an event sent simply because a permit released**: permits also release on confirm NACK or lane retirement with `UNKNOWN`.
- **Outbox DB write throughput** has limits too, so track `oldest event age` and pending rows. Never let retention purge events awaiting replay.
- **Idempotent consumers** are mandatory because `UNKNOWN` retries can emit duplicates.

### Relation to Consumer Acknowledgement

Producers only know the broker confirmed the publish. Consumers may fail to ACK, redeliver, or dead-letter messages. Confirm windows cannot replace consumer `basic.qos`, manual ACK, dead-letter policies, or business transaction controls. To verify Billing finished, track **business completion separately**.

## 17. Measuring Throttling Effectiveness with Metrics

**Watching confirms/second alone cannot evaluate backpressure.** Measure pending counts, permit wait times, source event age, and business SLA impact.

| Metric / SLI | Definition | Investigate When Elevated |
| --- | --- | --- |
| `publisher_confirm_outstanding` | Unsettled publishes within window scope | Slow broker, stalled callbacks, window sizing |
| `publisher_confirm_window_utilization` | Outstanding / W, from 0 to 1 | Consistently full window may cap throughput |
| `publisher_confirm_latency_seconds` p50/p95/p99 | Publish attempt → broker confirm time | Disk batching, queue replication, network, failover |
| `publisher_confirm_window_wait_seconds` | Wait time acquiring permit pre-publish | Source ingress exceeds broker capacity |
| `publisher_confirm_nack_total` | Attempts receiving broker NACK | Broker internal errors, overflow reject-publish |
| `publisher_return_unroutable_total` | Mandatory returns | Routing key/binding/vhost issues |
| `publisher_unknown_attempts_total` | Attempts lacking confirm before lane close | Connection drops, timeouts, recovery |
| `publisher_blocked_seconds_total` | Time connection spent blocked | Disk/memory alarms |
| `publisher_pending_bytes` | Total pending body/metadata bytes | Large payloads, OOM risk |
| `outbox_oldest_event_age_seconds` | Age of oldest READY/UNKNOWN/RETRY_WAIT event | Business SLO violations |
| `outbox_ready_events` | Committed source events awaiting claim/send | Insufficient publisher capacity |
| `consumer_processing_latency_seconds` | Consumer delivery processing time | Downstream DB/API bottleneck |

These metric names are **illustrative app conventions**, not all out-of-the-box RabbitMQ metrics. RabbitMQ exports `flow`/`blocked` connection states, publish/confirm rates, queue depths, and alarms via Management/Prometheus. See [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring).

### Avoiding Measurement Mistakes Under `multiple=true`

Given callback:

```text
basic.ack(tag=900, multiple=true)
pending before callback = {896, 897, 900, 901, 902}
pending after callback  = {901, 902}
```

Metrics must increment by **3 newly confirmed publishes**, not **1 callback**, and certainly not **900 publishes**. Count **successfully removed entries** inside the confirm resolver.

### Safe-Cardinality Prometheus Labels

```text
Good:
  publisher_confirm_outstanding{service="orders",event_type="created"}
  publisher_confirm_latency_seconds{queue_class="quorum"}

Bad:
  publisher_confirm_outstanding{event_id="evt-7be918..."}
  publisher_confirm_latency_seconds{attempt_id="evt-7be918...:7"}
```

Every event ID / attempt ID has unbounded cardinality and can leak sensitive data. Use **access-controlled tracing/logs/DB reconciliation** for per-event lookups, keeping Prometheus labels bounded.

### Three Situations That Can Look Alike

| Symptom | Pending Outstanding | Broker Blocked / Flow | Queue Backlog | Priority Diagnosis |
| --- | --- | --- | --- | --- |
| Window too small, healthy broker | Often pinned at W | No | Low or mild rise | Increase W cautiously and measure p95/p99 |
| Broker disk/memory alarm | Climbs to W and stalls | `blocked` or alarms | May rise | Fix broker resources; do not raise W |
| Slow consumer, queue growing | Publisher still gets confirms | Maybe `flow` if storage strains | Rising | Inspect consumer prefetch/ACK/DB |

**Publisher confirms reflect only broker publish handling**, so queues can keep growing when consumers lag even while publisher ACK latency looks fast.

## 18. Runbook When the Window Fills or Confirms Stall

1. **Verify true outstanding:** does the pending map settle `multiple=true` properly? Are ACKed/NACKed entries leaking without removal?
2. **Check channel count and window scope:** is the limit per channel, per instance, or fleet-wide?
3. **Inspect callback execution:** are there blocking I/O, DB queries, synchronous logging, or inline republishes inside callbacks?
4. **Check network:** connection resets, TLS/heartbeats, channel shutdowns, and whether unconfirmed publishes entered `UNKNOWN`.
5. **Check broker:** connection states `flow`/`blocked`, memory/disk alarms, queue ingress, disk usage, quorum majority/leader.
6. **Check topology and routing:** `basic.return`, `mandatory`, exchanges/bindings/vhosts valid? Misrouting can fabricate fake "success" metrics.
7. **Check source/outbox:** are events persisted durably; is oldest pending age climbing; are leased rows piling up waiting for slots?
8. **Tune window by metrics:** if the broker is healthy, test modest W increases; if alarmed, **throttle/fix bottlenecks** instead of raising W.
9. **Handle timeouts without breaking invariants:** stop the lane, close/reset the channel per policy, mark pending `UNKNOWN`; never release hundreds of permits on a channel still actively publishing.
10. **Recover and reconcile:** retry with same event ID, idempotent consumers, verify source events confirmed by broker and business effects complete.

### RabbitMQ Observation Commands

```bash
# Node/cluster and resource alarms:
rabbitmq-diagnostics status
rabbitmqctl cluster_status

# Publishing connections in flow/blocked vs. normal:
rabbitmqctl list_connections name state channels

# Queue and consumer status (e.g., default vhost):
rabbitmqctl list_queues -p / name type messages_ready messages_unacknowledged consumers

# Inspect exchanges and bindings when returns occur:
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key
```

Available columns and commands vary by RabbitMQ release and privileges. Use Management UI, HTTP API, or `rabbitmq_prometheus` for broker metrics, and application instrumentation to inspect **publisher windows and outboxes**.

## 19. Failure Matrix: Quotas Must Stay Safe Even When Callbacks Never Arrive

| Situation | Risk | Correct Action |
| --- | --- | --- |
| `W=128`, 129th publish has no permit | Exceeds cap if sent anyway | Wait or defer event; don't grow pending |
| ACK(tag=100, multiple=true) | Under- or over-releasing permits | Settle all pending seq ≤ 100 |
| NACK(tag=100, multiple=true) | Frees only tag=100, stranding earlier entries | Settle whole pending prefix, mark NACK for retry |
| Unroutable return before confirm | Releases permit early, then ACK releases again | Flag returned; settle only on confirm/lane close |
| Publisher channel closes with 80 pending | Sequence collision on reconnect, lost state | Retire lane, mark `UNKNOWN`, reset mapping/window |
| Late ACK callback arrives post-timeout | Releases same permit twice | Atomic compare-and-remove, attempt ID/lane epoch |
| Worker reads 10,000 outbox rows when W=128 | Leases expire, RAM spikes, DB contention | Bound DB claim batch and prefetch to quota |
| Broker blocked by disk alarm | Hot timeout/retry worsens overload | Pause publisher, fix disk, backoff |
| Spring `RabbitTemplate` sends across multiple channels | Confuses channel cap with publish cap | Producer-shared semaphore + correlated confirms |
| Producer emits huge payloads | Even small W OOMs | Byte budget + max message size |
| Many pods each with W=500 | Total fleet blows past intended budget | Divide quota by scale or use distributed coordinator |
| Fast broker confirms, slow consumers | Producer keeps growing queue indefinitely | Track backlog, apply rate limits / consumer capacity controls |
| Publisher confirm ACK yet mandatory return | Assumes event reached target queue | Classify unroutable and fix bindings |
| Crash post-confirm, pre-outbox update | Event may be republished | Stable event ID + consumer idempotency |

`Window permits` cannot act as a distributed transaction system. It only **caps pending publish attempts**. Data integrity requires outboxes and outcome reconciliation.

## 20. Controlled Practice Labs

### Lab A — Testing a Fixed Window

1. On a lab vhost, create `confirm.window.lab` and run `WindowedConfirmPublisher`.
2. Run independently with `W=1`, `W=16`, and `W=128`.
3. Measure publishes/s, confirm latency, max pending, and permit wait time.
4. Verify at all times `pending.size() ≤ W`.
5. Repeat with larger payloads and compare memory, not just throughput.

### Lab B — Unit Testing `multiple`

Substitute real callbacks with synthetic sequences:

```text
Window=6; pending initially {1,2,3,4,5,6}
ACK(4, false)  -> release 1
ACK(3, true)   -> release 3
NACK(6, true)  -> release 2
Expected: pending={} ; permits available=6

Then trigger ACK(6,true) again:
Expected: release 0; permits available remains 6
```

When using `Semaphore`, tests must prove **no concurrent race ever releases permits above `W`**. Use concurrent unit/property-based tests simulating interleaved single and multiple ACK/NACK callbacks and shutdown failures.

### Lab C — Broker Flow Control with Slow Consumers

1. Use a durable queue in an isolated setup; run a slow consumer with manual ACK and small prefetch.
2. Ramp publish rate carefully within safe bounds without exhausting disk.
3. Observe queue backlog, broker connection `flow` if triggered, and publisher confirm latency.
4. Compare a windowed app vs. an unbounded app on identical payloads/workloads.
5. Explain why a confirm window does not stop queues from growing when consumers lag.

### Lab D — Disconnecting While Pending Exist

1. Publish synthetic events with W=128.
2. Simulate connection drop mid-test while items remain pending.
3. Retire the old lane and mark unconfirmed attempts `UNKNOWN`.
4. Reconnect with a new channel and retry via outbox keeping **same event ID, new attempt ID**.
5. Have the consumer persist unique event IDs in DB and verify one business effect per event.

### Lab E — Spring AMQP Correlated Confirms

1. Enable `publisher-confirm-type=correlated`, `publisher-returns=true`, `mandatory=true`.
2. Build a publisher with `Semaphore(16)` and `CorrelationData` carrying distinct attempt IDs.
3. Send to one valid routing key and one unbound routing key.
4. Distinguish `BROKER_CONFIRMED`, `UNROUTABLE`, and missing confirms.
5. Slow the broker in the lab; verify the publisher pauses at 16 pending, **never releasing permits solely because a waiting thread timed out**.

### Lab F — Measuring Little's Law

In one benchmark run, measure:

```text
confirmed_rate_per_second = 1,500
average_confirm_latency   = 0.080 s
expected_average_pending  = 1,500 * 0.080 = 120
```

Compare against observed `avg(publisher_confirm_outstanding)`. Explain discrepancies from bursts, multi-queue routing, disk batching, networking, measurement windows, and incomplete publishes.

### Lab G — Payload Size and Byte Budgets

Hold `W=64`, sending 64 1 KiB messages and then 64 1 MiB messages in an isolated lab. Measure memory/buffers and confirm latency. Propose adding `maxOutstandingBytes` and show why count-only windows **do not** bound pending bytes.

### Lab H — Multiple Publisher Instances

Run three publisher instances with W=100 each. Measure fleet-wide max outstanding against a target cap of 150. Redesign per-instance caps or distributed budgets and verify scaling to four instances stays within the total cap.

## 21. Self-Check Questions

1. From what moment to what moment are "outstanding publisher confirms" counted?
2. Why isn't `basicPublish` returning normally sufficient to release a permit?
3. How does publisher confirm ACK differ from consumer ACK?
4. Does `W=100` mean a publisher can emit at most 100 messages per second?
5. When the broker sends ACK(tag=10, multiple=true), how many permits must be released?
6. Does ACK(tag=10, multiple=false) release sequences 1–9?
7. If a sequence was already ACKed earlier, can a later multiple NACK at a higher tag alter that sequence's state?
8. Why must mandatory returns never be treated automatically as confirm ACKs?
9. What does Little's Law estimate from average throughput and latency? Does it guarantee p99?
10. Why is a byte budget needed alongside a message-count window?
11. Does `channel.basicQos(10)` cap pending publisher confirms?
12. How does `state=flow` differ from `connection.blocked` caused by memory/disk alarms?
13. On a confirm timeout while the channel stays open, why can releasing the permit and sending more break the hard window?
14. When a channel dies, why must pending entries become `UNKNOWN` rather than automatically `NACKED`?
15. Why should publisher confirm callbacks never execute blocking DB transactions or republish on the same channel?
16. Which attempt does Spring `CorrelationData` correlate ACKs/NACKs back to?
17. Five publisher pods each use W=200. Is the fleet-wide limit 200?
18. If the broker is fast yet consumers are slow, will a confirm window clear the backlog?
19. What role does an outbox play when the window is full yet Order API must still commit orders?
20. Why do retries after `UNKNOWN` require stable event IDs and idempotent consumers?

## 22. Official References

- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): `flow` state and how the broker throttles publishing connections.
- [RabbitMQ — Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked): `connection.blocked`/`unblocked` during resource alarms.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource thresholds, producer blocking, and cluster-wide impact.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): `confirm.select`, ACK/NACK, `multiple`, returns, durability, and latency.
- [RabbitMQ — Java Tutorial 7: Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): async callbacks, `ConcurrentSkipListMap`, and avoiding publishing inside callbacks.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): stream confirms, batch confirms, routing, recovery, and pitfalls.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel concurrency, blocked publishers, connection recovery.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, returns, `CorrelationData`.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): channel caching and separate publishing connections.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): Prometheus/Management and broker observability.

## 23. Key Takeaway

**Throttling publish rate by outstanding confirms is a proactive publisher-side backpressure mechanism.** Each publish attempt acquires a permit before `basic.publish`; the permit is released **once** upon receiving and settling a valid confirm result, or after retiring the lane/channel and marking uncertain attempts `UNKNOWN`. The `multiple=true` flag requires resolving **every pending sequence less than or equal to the delivery tag on that channel**, not just one callback or one message.

A window `W` caps unsettled publishes and slows producers automatically when the broker lags, yet **does not** replace RabbitMQ internal flow control, resource-alarm `connection.blocked`, consumer prefetch, byte budgets, or rate limits. Size `W` using measured confirm latency and throughput, load-test on classic/quorum queues, bound payload sizes, and never block inside callbacks. For critical work, persist events in a **transactional outbox**, retry with backoff and stable event IDs, and use **idempotent consumers** so the system recovers cleanly from lost confirms, closed channels, or broker failovers—without trading data integrity for send speed.
