# Messages Stuck in Delivering State Due to Prefetch, Unclosed Transactions, or Slow Consumers

> **Chapter:** Troubleshooting  
> **Scope:** Investigating messages dispatched by the broker but not yet acknowledged in ActiveMQ Classic and Artemis. This guide focuses on distinguishing **prefetch/client buffers**, **uncommitted JMS transactions**, and **slow processing handlers**; and choosing ways to reduce buffers, close transactions, or restore consumer capacity without causing duplicates or losing messages.

## 1. Understand the "Delivering" State Accurately

A queue may hold thousands of messages while only a subset waits for broker dispatch. Once the broker sends a message to a consumer, it leaves the pending state and becomes **in-flight/delivering** until the broker receives the corresponding ACK/commit.

```mermaid
stateDiagram-v2
    [*] --> Pending: Producer sends
    Pending --> Delivering: Broker dispatches to consumer
    Delivering --> Acknowledged: ACK / transaction commit
    Acknowledged --> [*]
    Delivering --> Pending: rollback / recover / connection loss
    Delivering --> Pending: consumer closes before ACK
```

Under normal conditions, consumers receive, process, and ACK quickly enough that the delivering count fluctuates around a steady level. Incidents occur when:

- The broker has pre-dispatched many messages into the client's **prefetch/window buffer**.
- The consumer received messages, yet **the transaction remains open** without commit or ACK.
- The handler is waiting on DB/APIs, holding locks, hitting GC pauses, or doing slow CPU work.
- One consumer holds more messages than it can finish; other consumers sit idle while the broker holds messages in the slow consumer's buffer.

**Delivering does not mean handler code is actively executing.** A message may sit inside the client buffer before the listener even starts processing it. Or the listener may have finished processing the body while the transaction remains uncommitted. You must combine broker metrics with session/transaction state and application processing durations.

### 1.1. Three causes with distinct signals

| Cause | Broker-side signs | Application-side signs | First check |
| --- | --- | --- | --- |
| Prefetch/window too large | Pending drops fast, delivering rises; other consumers receive little | Large client buffer; handlers may not have processed all messages | Read prefetch/window settings, test lowering on a lab queue |
| Uncommitted transaction | Delivering stays high long; ACK/dequeue does not rise accordingly | Transacted session holds messages; missing commit or callback never exits | Find transaction owner, receive timestamps, and commit/rollback |
| Slow consumer | Sustained high delivering, low ACK rate | High handler latency, threads waiting on DB/API/locks, or CPU/GC saturation | Time each step, take thread dumps, check downstream pools |
| Consumer dead/disconnected | Delivering may drop once broker detects disconnect; messages may redeliver | Socket errors, heartbeat timeouts, process restarts | Check reconnects, redelivery, and duplicates by event ID |

Do not conclude from a single snapshot. Capture at least several timestamped samples, e.g., every 5–10 seconds over a long enough window to reveal trends. For bursty workloads, also compare queue age and ingress/ACK rates.

## 2. Read Classic and Artemis Counters Correctly

### 2.1. ActiveMQ Classic

Classic's Destination MBean exposes commonly used attributes:

| Attribute | Meaning |
| --- | --- |
| `QueueSize` | Messages remaining in the queue/store not yet acknowledged by consumers |
| `InFlightCount` | Messages dispatched to consumer sessions but not yet ACKed |
| `DispatchCount` | Total messages dispatched |
| `DequeueCount` | Total messages dequeued/ACKed |
| `ConsumerCount` | Number of consumers subscribed to the destination |
| `EnqueueCount` | Total messages enqueued during the broker statistics interval |

`InFlightCount` is a key signal for the delivering state. If `QueueSize` drops while `InFlightCount` rises, the broker is shifting backlog into consumer sessions. That may be normal prefetch; if in-flight does not drop after expected processing time, inspect ACKs/transactions/handlers.

You can observe via the JMX destination MBean, e.g., an ObjectName of the form:

```text
org.apache.activemq:
  type=Broker,
  brokerName=broker-a,
  destinationType=Queue,
  destinationName=orders.work
```

In JConsole/JMX clients, read `QueueSize`, `InFlightCount`, `ConsumerCount`, `DispatchCount`, and `DequeueCount`. The ObjectName must match the real broker name and queue name; if names contain special characters, escape/quote per JMX rules.

**Do not add `QueueSize` and `InFlightCount` together and call it "total backlog" without understanding semantics/version.** MBean counters have distinct meanings and lifecycles; use trends and reconcile message IDs instead of assuming all counters form one atomic snapshot.

### 2.2. ActiveMQ Artemis

Artemis `QueueControl` exposes attributes:

| Attribute | Meaning |
| --- | --- |
| `MessageCount` | Number of messages currently in the queue |
| `DeliveringCount` | Number of messages the queue is currently delivering to consumers |
| `ConsumerCount` | Number of consumers consuming the queue |
| `MessagesAdded` | Total messages added to the queue since queue creation |
| `MessagesAcknowledged` | Total messages acknowledged since queue creation |
| `FirstMessageAge` | Age of the first message in the queue, in milliseconds |
| `DeliveringSize` | Persistent size of messages currently delivering |

`DeliveringCount` can include messages already sent by the broker into the client-side buffer before the listener starts processing them. Therefore, a high count alone is not enough to conclude handler code is hung.

Example read from Console or JMX/management API:

```text
Queue: orders.work
MessageCount:       120
DeliveringCount:    480
ConsumerCount:        4
MessagesAdded:   150000
MessagesAcknowledged: 149400
```

This is an illustrative snapshot. If 4 consumers each have a sufficiently large window, 480 delivering may reflect pre-buffered messages. If messages stay in delivering much longer than p99 handler latency, investigate transactions and consumer threads.

### 2.3. Cumulative counters vs. current-state counters

- `MessageCount`, `QueueSize`, `InFlightCount`, and `DeliveringCount` reflect current or near-current state.
- `MessagesAdded`, `MessagesAcknowledged`, `DispatchCount`, and `DequeueCount` are cumulative counters across the statistics/queue/broker lifecycle.
- Compute rates using deltas between two samples with the same queue identity and lifecycle: `ackRate = (acknowledged₂ - acknowledged₁) / Δt`.
- If the broker restarts, the queue is recreated, or statistics reset, start a new measurement series; never compute deltas across a reset point.
- Expiry, moves, purges, DLQs, scheduled messages, and multi-queue routing can make relationships between counters more complex than simple subtraction.

**Read both counts and age/rates.** `DeliveringCount = 0` while `MessageCount` rises steadily means consumers are not receiving or dispatch stopped. High `DeliveringCount`, zero ACK rate, and idle consumer threads represent a different scenario.

## 3. Prefetch/Window: Messages Left the Broker but Have Not Been Processed

### 3.1. ActiveMQ Classic: prefetch counted in messages

Classic OpenWire pushes a batch of messages ahead into the consumer session to avoid a broker round-trip per receive. For queue consumers, the common default prefetch is **1000 messages**; topic and durable subscription types have different defaults.

Example:

```text
tcp://broker:61616?jms.prefetchPolicy.queuePrefetch=10
```

Or configure via Classic `ActiveMQConnectionFactory`:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://broker:61616");

factory.getPrefetchPolicy().setQueuePrefetch(10);
```

Set prefetch according to the **exact client protocol/provider**. `jms.prefetchPolicy.queuePrefetch` is an ActiveMQ Classic client option; it does not apply to the Artemis CORE client.

Large prefetch helps when consumers are very fast and messages are small: the broker coordinates less often and consumers stay busy. However, with slow handlers or uneven consumers, a slow consumer can hoard many messages in its buffer. Fast consumers cannot receive them even while idle.

Classic tops up the buffer after receiving ACKs for a portion of the prefetch. Consequently, when ACKs do not arrive (e.g., an uncommitted transaction), the broker may stop sending more messages to that consumer while already-dispatched messages remain in-flight.

**Controlled testing:**

- Slow queue handlers: test prefetch `1`, then `5` or `10`.
- Fast handlers, small messages: compare `50`, `100`, `500`, or baseline values.
- Measure `InFlightCount`, queue age, throughput, and p95/p99; do not look at queue size alone.
- With Classic prefetch `0`, the client pulls/polls one message at a time instead of push buffering; latency/round-trips may increase.

### 3.2. Artemis CORE: `consumerWindowSize` counted in bytes

Artemis CORE uses **window-based consumer flow control**. Clients buffer messages up to the window's total byte size, not by message count. The common default is **1 MiB per consumer**, unless overridden by client URI or address settings.

Client URI example:

```text
tcp://broker:61616?consumerWindowSize=65536
```

`65536` equals 64 KiB. Values:

| Value | Behavior |
| --- | --- |
| `-1` | Unbounded buffer; risks exhausting heap if consumer cannot keep up |
| `0` | No client-side message buffering; broker dispatches only on demand/credits |
| `>0` | Window bounded in bytes |

With many consumers, a rough client buffer budget can be estimated as:

```text
approxClientBuffer = consumerCount × consumerWindowSize
```

For example, 20 consumers with a 1 MiB window can hold roughly 20 MiB of buffered data, excluding object overhead, protocol structures, message body expansion, and other queues. This is an **estimate**, not a hard heap cap.

For slow consumers, setting window `0` keeps messages on the broker waiting for faster consumers instead of trapped in a slow consumer's buffer. The trade-off is more round-trips/credit flow and potentially lower throughput. If most consumers run at moderate speed, benchmark 64 KiB, 256 KiB, and 1 MiB.

Artemis can set a default consumer window per address:

```xml
<address-settings>
    <address-setting match="orders.#">
        <default-consumer-window-size>65536</default-consumer-window-size>
    </address-setting>
</address-settings>
```

This sets the default for CORE consumers on matching addresses; clients can still override it. `orders.#` must match the **address**, which is not necessarily identical to the queue name. Verify your version and effective configuration before applying.

### 3.3. Prefetch is not a transaction timeout

Prefetch/window controls how much the broker can **dispatch ahead**. Transactions control **when received messages are acknowledged**. The two interact but do not substitute for one another:

- Large window + short transactions: high potential throughput, large buffer.
- Large window + long transactions: many messages can remain in-flight waiting for commit.
- Small window + long transactions: fewer pre-buffered messages, yet received messages still go unACKed.
- Small window + slow handler: fairness may improve, yet consumer capacity does not increase on its own.

If a transaction never commits, lowering prefetch only reduces how many messages are held; it **does not fix the transaction bug**.

## 4. Unclosed Transaction: Message Received, but ACK Still Sits in the Session

### 4.1. Transacted session

In a JMS transacted session, `receive()` does not acknowledge the message to the broker. Messages are acknowledged only when the session calls `commit()`; `rollback()` makes messages received within the transaction eligible for redelivery.

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

MessageConsumer consumer = session.createConsumer(queue);

connection.start();

Message message = consumer.receive(1_000L);
if (message != null) {
    process(message);

    // Only after processing succeeds:
    session.commit();
}
```

If code receives multiple messages without calling `commit()`/`rollback()`, they remain in delivering state. One transacted session can batch multiple receives in the same transaction; in-flight counts rise until the transaction finishes or the broker/client forces session cleanup.

**Avoid keeping transactions open during long external operations** whenever possible. Slow HTTP calls, waiting on user input, or huge batches inside one transaction keep messages delivering longer and hold broker resources.

### 4.2. Do not use `recover()` instead of `rollback()`

| Session mode | Operation to end unacknowledged delivery |
| --- | --- |
| Transacted (`SESSION_TRANSACTED`) | `commit()` or `rollback()` |
| Non-transacted `CLIENT_ACKNOWLEDGE` | `message.acknowledge()`; `session.recover()` to redeliver unACKed messages |
| Non-transacted `AUTO_ACKNOWLEDGE` | Provider ACKs per synchronous receive/listener callback rules |
| `DUPS_OK_ACKNOWLEDGE` | Provider may ACK lazily; must tolerate duplicates |

`Session.recover()` is for non-transacted sessions. Calling it on a transacted session violates the model; use `rollback()` to terminate a transaction.

`CLIENT_ACKNOWLEDGE` is cumulative: calling `acknowledge()` on one message acknowledges all messages received by that session since the previous ACK. If batching ACKs, understand batch boundaries clearly and never share a session across threads.

### 4.3. Failure window around commit

The broker may commit while the client loses the connection before receiving the response. The application sees a timeout/exception, yet the real outcome is **unknown**. Retrying with a new event ID can trigger duplicate side effects.

- Use a stable event ID across retries.
- Have consumers record the idempotency key alongside the business result.
- On commit timeout, reconcile by event ID or transaction manager state before resending with a new ID.
- Do not automatically call rollback after a broken connection and assume the broker definitely did not commit.

### 4.4. XA/JTA and hung transactions

If the session is enlisted in XA/JTA, the transaction manager governs prepare/commit/rollback. A transaction in `prepared` state may be persisted as an in-doubt transaction requiring XA recovery after restart.

That is not prefetch. When a queue shows delivering messages yet workers have no active callbacks, check transaction manager logs, active transaction age, XIDs, and resource recovery. Do not use `Session.recover()` to handle XA in-doubt transactions.

## 5. Slow Consumer: Messages Are Processing, but ACKs Arrive Late

### 5.1. Common sources of slowness

| Slowness source | Symptom | Evidence |
| --- | --- | --- |
| DB pool exhausted | Threads wait for connections, latency spikes under bursts | Pool active/pending, wait times, DB sessions |
| Slow SQL/locks | Handler stalls at queries or locks | Slow query logs, DB lock graph |
| Downstream HTTP/API | Threads wait on sockets/responses | Client latency, timeouts, connection pool |
| CPU-bound transform | Threads runnable, high CPU | CPU profile, hot methods |
| JVM GC pauses | Multiple consumers pause together briefly | GC logs, pause times, heap occupancy |
| App lock contention | Threads BLOCKED or WAITING | Thread dumps, lock owners |
| Large payloads/slow deserialization | CPU/allocations scale with payload size | Payload size histogram, allocation profile |
| Synchronous logging | Handler waits on appender/disk/network | Logging queue, I/O latency |

**Time each stage**, not only total listener duration:

```java
long started = System.nanoTime();

validate(message);
long validated = System.nanoTime();

Order order = parse(message);
long parsed = System.nanoTime();

repository.save(order);
long persisted = System.nanoTime();

publishFollowUp(order);
long published = System.nanoTime();

log.info(
    "eventId={} validateMs={} parseMs={} dbMs={} publishMs={} totalMs={}",
    eventId,
    millis(validated - started),
    millis(parsed - validated),
    millis(persisted - parsed),
    millis(published - persisted),
    millis(published - started));
```

This illustrates instrumentation; production should record histogram/timer metrics by event type and avoid logging payloads. Use monotonic clock `System.nanoTime()` for durations rather than wall-clock `currentTimeMillis()`.

### 5.2. Slow consumer vs. hung consumer

- **Slow:** handler makes progress, ACK rate is low but nonzero, latency shows a long tail.
- **Hung:** threads make no progress, identical stack/lock/wait persists across dumps; ACK rate drops to 0.
- **Prefetch holding messages:** consumer shows high in-flight while fewer handlers are running; the rest sit in the client buffer.
- **Open transaction:** handler may have finished part of its work while the session has not committed; the broker still treats messages as unacknowledged.

Capture thread dumps at multiple points several seconds apart. One WAITING thread in a single dump might just be awaiting work; multiple dumps with identical unchanging stacks provide stronger evidence.

### 5.3. Do not add consumers beyond downstream capacity

If each message holds one DB connection during the handler and the DB pool has only 12 connections, configuring 50 consumers can leave 38 threads waiting on the DB. That increases delivering counts and heap/thread pressure without raising throughput.

Size concurrency from actual capacity:

```text
consumer capacity <= min(
  CPU capacity,
  DB connection capacity,
  downstream API quota,
  broker queue max-consumers,
  application thread budget
)
```

This is a capacity budget model, not a rigid arithmetic formula. For I/O-bound handlers, thread counts may exceed CPU cores, provided pool waits and latency are measured.

## 6. Spring JMS: Transaction Boundaries and Async Handoff Bugs

Spring `DefaultMessageListenerContainer` can use a transacted JMS session per listener invoker. When the callback returns normally, the container commits; when an exception escapes, the container rolls back per configuration.

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
class JmsListenerConfiguration {

    @Bean
    DefaultJmsListenerContainerFactory transactedListenerFactory(
            ConnectionFactory connectionFactory) {
        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setSessionTransacted(true);
        factory.setConcurrency("2-6");

        return factory;
    }
}
```

Listener:

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
class OrderConsumer {

    @JmsListener(
        destination = "orders.work",
        containerFactory = "transactedListenerFactory")
    public void onMessage(OrderEvent event) {
        long started = System.nanoTime();

        validate(event);
        orderService.process(event);

        long elapsedMs =
                (System.nanoTime() - started) / 1_000_000L;

        metrics.recordHandlerDuration(elapsedMs);
        // Method returns normally -> listener transaction can commit.
        // Exception escaping -> container rolls back the JMS session.
    }
}
```

### 6.1. Async handoff causing premature ACK

Dangerous pattern:

```java
@JmsListener(destination = "orders.work")
public void onMessage(OrderEvent event) {
    executor.submit(() -> orderService.process(event));
    // Listener returns immediately; container may ACK/commit.
}
```

If the background task fails after the listener returns, the broker may already have acknowledged the message. No transaction remains to redeliver that work.

Fixes:

- Await task completion inside the callback (with timeout) so exceptions stay within the listener transaction.
- Use another queue/workflow as a durable handoff; ACK the original message only after the handoff commits.
- Use outbox/inbox and idempotency when atomicity between database and broker is needed.

Do not call `executor.submit()` and return immediately as a shortcut to increase throughput without a durable handoff design.

## 7. Ordered Diagnostic Procedure

### Step 1 — Identify the right queue and scope

Record broker/node, queue/address, routing type, consumer identities, client protocol, and start time. Check whether multiple subscription queues or network bridges split metrics.

### Step 2 — Take multiple snapshots

Collect:

- Classic: `QueueSize`, `InFlightCount`, `ConsumerCount`, `DispatchCount`, `DequeueCount`.
- Artemis: `MessageCount`, `DeliveringCount`, `ConsumerCount`, `MessagesAdded`, `MessagesAcknowledged`, `FirstMessageAge`.
- Application: active listener threads, handler latency p50/p95/p99, ACK/commit rate, DB/API pool waits, exception counts.
- JVM: heap, GC pauses, CPU, thread states, and connection pools.

Compute counter deltas and record timestamps. Never rely on a single screenshot.

### Step 3 — Compare buffer against concurrency

Estimate total expected buffer:

- Classic: `consumerCount × queuePrefetch` messages (estimate; actual counts are affected by ACK/top-ups, selectors, and dispatch).
- Artemis CORE: `consumerCount × consumerWindowSize` bytes (estimate; excludes object/protocol overhead).

If delivering matches total prefetch/window while handler threads are not correspondingly busy, investigate buffering first. Lower window/prefetch on a canary consumer and observe message distribution.

### Step 4 — Determine whether transactions are closing

- Check whether code calls `commit()`/`rollback()` on every branch.
- With Spring listeners, confirm callbacks actually return/throw and whether a transaction manager is waiting.
- Measure time from receive to commit; hunt for abnormal transaction age.
- If rolling back repeatedly, check redelivery count and DLQ policy to avoid poison loops.
- If XA/JTA, check transaction manager logs and in-doubt XIDs.

### Step 5 — Measure handler and downstream

Capture thread dumps, DB pool stats, slow query/API logs, and GC pauses. If handlers progress normally yet slowly, lower concurrency/prefetch to avoid holding too many messages client-side while fixing the root bottleneck.

### Step 6 — Change one small variable, re-measure

Change one variable at a time: prefetch/window, concurrency, batch size, or downstream pool. Keep workload/payload constant and compare throughput, p95/p99, queue age, delivering/in-flight, and error rates.

### Step 7 — Recover and reconcile

If you must restart a consumer/connection to release hung transactions, record in-flight event IDs and prepare duplicate-safe processing. After reconnect, confirm messages redeliver or ACK properly rather than just seeing delivering count drop.

## 8. Reducing Prefetch/Window by Broker Type

### 8.1. Classic OpenWire

URI for small queue prefetch:

```text
tcp://classic-broker:61616?jms.prefetchPolicy.queuePrefetch=10
```

Or configure the factory:

```java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://classic-broker:61616");
factory.getPrefetchPolicy().setQueuePrefetch(10);
```

Do not set queue prefetch = 1 across the entire workload just because one consumer is slow. For small messages and fast consumers, very low values can significantly degrade throughput. Use dedicated factories/profiles for slow consumer groups or fairness-sensitive destinations.

### 8.2. Artemis CORE

URI with a 64 KiB window:

```text
tcp://artemis-broker:61616?consumerWindowSize=65536
```

URI without client buffering:

```text
tcp://artemis-broker:61616?consumerWindowSize=0
```

If only queues with slow consumers need a smaller window, use the `default-consumer-window-size` address setting for those addresses. Check client overrides and protocol: this is an Artemis CORE consumer parameter, not a universal setting for AMQP/OpenWire in all cases.

### 8.3. Do not use prefetch to mask a transaction leak

If `DeliveringCount` remains high and does not drop after shrinking the window, inspect session transactions. If messages ACK upon commit yet handler latency stays high, fix downstream. Buffer tuning only adjusts **where messages wait**, not business code speed.

## 9. Lab Tests to Reproduce the Three Causes

**Environment:** lab broker, dedicated queue `diag.delivering`, producer sending messages with property `eventId`; a test consumer; metrics access. Use a finite batch (e.g., 100 messages) and clean up the queue afterward. Never run against production queues.

### Lab A — Prefetch holding messages in consumer

1. Classic: set queue prefetch = 100, start one consumer that processes slowly 1 message at a time.
2. Send 100 messages; observe `QueueSize` and `InFlightCount`.
3. Start a second consumer; check whether the new consumer receives fewer messages than expected because the first prefetched them.
4. Close consumers cleanly; unACKed messages redeliver.
5. Repeat with prefetch = 1 or 10 and compare fairness/throughput.

Artemis CORE:

1. Run with `consumerWindowSize=1048576`.
2. Send messages large enough or numerous enough for the window to hold multiple messages.
3. Start a slow consumer and observe `DeliveringCount`.
4. Repeat with `consumerWindowSize=0` and compare distribution to a second consumer.
5. Record both throughput and p99; window 0 can be fairer yet slower.

**PASS:** identify dispatched-but-unprocessed messages and explain the difference between message-count prefetch and byte-based windows.

### Lab B — Uncommitted transaction

1. Create a transacted session and receive one message.
2. Intentionally sleep 10 seconds **before commit** without executing external side effects.
3. While waiting, read `InFlightCount`/`DeliveringCount`; the message remains delivering.
4. Call `commit()`, confirming delivering drops and ACK count rises.
5. Repeat, calling `rollback()`; confirm redelivery and `JMSRedelivered=true`.

**PASS:** demonstrate a message can finish body processing yet remain in-flight until the transaction ends.

### Lab C — Slow consumer due to downstream

1. Have the consumer simulate work with `Thread.sleep(500)` or call a test endpoint with 500 ms latency.
2. Run 1 consumer and measure ACK/s and p95 handler latency.
3. Scale to 2 and 4 consumers while keeping the downstream quota fixed.
4. Intentionally constrain the DB/API pool below the consumer count; observe pool waits and delivering count.
5. Reduce concurrency to what downstream supports, verifying more stable latency/throughput.

**PASS:** distinguish slow handlers from prefetch and demonstrate that adding consumers does not fix a downstream bottleneck.

### Lab D — Spring listener returning too early

1. Use a transacted listener and send a message with an event ID.
2. Try the anti-pattern of submitting an async task and returning; make the task fail after the listener returns.
3. Verify the message may be ACKed despite task failure.
4. Fix by processing synchronously in the callback or committing a durable handoff.
5. Repeat; exceptions must roll back the listener transaction as configured.

**PASS:** never ACK before work completes or a durable handoff commits.

## 10. Diagnosis by Symptom

| Symptom | Possibility | Next check |
| --- | --- | --- |
| Queue pending drops quickly, delivering rises near prefetch | Client buffer pre-received | Lower prefetch/window on canary, compare consumer distribution |
| Delivering high, handler threads waiting on DB | Consumer slowed by downstream | DB pool waits, query latency, transaction duration |
| Delivering high, listener method never returns | Handler hung or external call has infinite timeout | Thread dumps, timeouts, circuit breakers |
| Delivering high, listener returned yet ACKs do not rise | Uncommitted transaction or transaction manager waiting | Session transactions, JTA logs, listener container |
| Queue pending high, delivering low, consumer count = 0 | Consumers disconnected or queue not dispatching | Connection/auth, listener startup, queue pause/disable |
| Consumer count high yet ACK/s low | Prefetch, slow handlers, consumers not actually processing | Per-consumer dispatch, thread states, pool waits |
| After restart delivering drops while queue rises | In-flight messages redelivered | Duplicate handling, event IDs, redelivery policy |
| ACK/s rises yet business DB stays flat | ACK happened before business commit or mismatched metric scope | Transaction boundaries, DB commit metrics |
| One consumer holds many messages while others sit idle | Unfair prefetch/window or message group affinity | Reduce buffers, check message groups/selectors |
| `JMSRedelivered=true` rises after rollback | Transaction rollback or consumer disconnect | Exception/rollback cause, idempotency, retry budget |

## 11. Actions That Make Incidents Worse

- **Increasing prefetch to "drain the queue faster":** only shifts more messages into client buffers without speeding up handlers.
- **Scaling consumers unboundedly:** can exhaust DB pools, spike thread contention, and raise delivering counts.
- **Killing consumers immediately:** unACKed messages redeliver; prior side effects may have happened, causing duplicates.
- **Committing before work finishes:** drops messages from the broker even if the business operation fails.
- **ACKing after submitting an async task:** listener return can commit before the task finishes.
- **Holding transactions open over slow HTTP/DB calls:** keeps messages in-flight, locks held, and resources tied up.
- **Calling `recover()` on a transacted session:** wrong API; use `rollback()`.
- **Setting Artemis `consumerWindowSize = -1` for every consumer:** unbounded client buffer risks heap exhaustion.
- **Looking only at queue size:** misses already-dispatched in-flight messages.
- **Looking only at delivering count:** does not distinguish buffer, transaction, or handler.
- **Ignoring event IDs/idempotency:** reconnects/rollbacks can redeliver after side effects already occurred.

## 12. Checklist to Recover a Queue with High Delivering Count

- [ ] Confirm exact broker, queue/address, protocol, and consumer group.
- [ ] Capture multiple timestamped snapshots rather than concluding from one read.
- [ ] Read pending count, delivering/in-flight, consumer count, and ACK/dequeue rate.
- [ ] Check Classic prefetch or Artemis CORE consumer window in the right units.
- [ ] Estimate how many messages client buffers across all consumers can hold.
- [ ] Inspect transacted sessions, commit/rollback, and transaction age.
- [ ] Check whether listener callbacks return/throw; never ACK before async work finishes.
- [ ] Capture thread dumps and measure DB/API/locks/CPU/GC to isolate slow handlers.
- [ ] Adjust one variable on a canary consumer; compare throughput, fairness, p95/p99, and queue age.
- [ ] Avoid mass kills/restarts without preparing for redelivery and duplicates.
- [ ] Use stable event IDs and idempotency to reconcile side effects.
- [ ] After recovery, confirm delivering drops, ACKs rise, and business outcomes complete.

## References

1. [ActiveMQ Classic — Performance Tuning](https://activemq.apache.org/components/classic/documentation/performance-tuning): default prefetch, dispatch, and performance/buffering trade-offs.
2. [ActiveMQ Classic — What Is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): prefetch buffers, ACK top-ups, and slow consumers.
3. [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): QueueSize, InFlightCount, DispatchCount, and DequeueCount.
4. [ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): consumerWindowSize, client buffering, and slow-consumer behavior.
5. [ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): default-consumer-window-size.
6. [ActiveMQ Artemis 2.57 — QueueControl Javadoc](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/management/QueueControl.html): MessageCount, DeliveringCount, ConsumerCount, and queue counters.
7. [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): acknowledgment modes, local transactions, commit, rollback, and recover.
8. [Spring Framework — JMS Receiving](https://docs.spring.io/spring-framework/reference/integration/jms/receiving.html): listener container concurrency and transaction handling.
