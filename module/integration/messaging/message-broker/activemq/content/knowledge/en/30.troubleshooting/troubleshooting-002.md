# Producer Hanging Due to Flow Control, Full Storage, or Lost Confirmation

> **Chapter:** Troubleshooting  
> **Scope:** Investigating a blocked or timed-out JMS producer when sending to **Apache ActiveMQ Classic** and **ActiveMQ Artemis**. This guide focuses on distinguishing broker flow control, memory/store/paging/disk saturation, transport stalls, and cases where the broker accepted the message but the client lost confirmation. Configurations and code are for lab use; in production, preserve evidence, verify broker/client versions, and follow your system runbook.

## 1. Identify the Exact Type of "Producer Hang"

A slow `MessageProducer.send()` call does not prove the broker is dead. The producer may be experiencing broker **backpressure** because a queue/address is full; the broker may be waiting for consumers to free resources; the persistent store may be slow; or the broker may have accepted the message while the response was lost in transit.

Before restarting the broker, classify the symptom by observation:

| Symptom | First hypothesis to check |
|---|---|
| Multiple producers block on `send()`, queue backlog grows | Flow control, address full, consumers not keeping up |
| Only one destination blocks, others still send | Destination/address memory policy or single congested queue |
| Store/paging usage grows, disk free drops rapidly | Persistent backlog, paging, DLQ, durable subscription, or disk saturation |
| High memory usage, rising send latency, long GC pauses | Heap pressure, cursor/buffer pressure, consumer lag |
| `send()` returns but `Session.commit()` hangs | Transaction commit, broker persistence/replication, or confirmation path |
| Client times out/loses connection right at send/commit | **Unknown outcome**: broker may have accepted the message while client missed the response |
| Only one JVM has `BLOCKED/WAITING` threads, other producers normal | Client-side lock/thread pool/serialization or downstream code |
| Broker healthy, yet producer reconnects continuously | DNS/TLS/firewall, heartbeat, failover URI, or broker acceptor |

Distinguish three milestones:

1. **Producer call starts:** application invokes `send`.
2. **Broker receives/commits message:** depends on protocol, delivery mode, transaction, and confirmation settings.
3. **Application receives confirmation:** the call returns successfully or `Session.commit()` returns successfully.

If the connection drops between milestones 2 and 3, the application cannot conclude the message definitely does not exist. Retrying without idempotency can create duplicates.

## 2. First 5 Minutes Diagnostic Flow

```mermaid
flowchart TD
    A["Producer send/commit slow"] --> B{"All producers affected?"}
    B -->|Single app/thread| C["Thread dump + client pool + DNS/TLS"]
    B -->|Multiple producers| D{"Broker usage / disk near threshold?"}
    D -->|Yes| E["Classic Usage Manager or Artemis address policy"]
    E --> F{"Does disk/store/paging actually have capacity?"}
    F -->|No| G["Throttle ingress, address consumers and storage"]
    F -->|Yes| H["Check consumer lag, prefetch, ACK rate"]
    D -->|No| I["Broker logs, transport, CPU/GC, replication"]
    C --> J["Identify blocked call and outcome"]
    G --> K["Controlled recovery + reconcile eventId"]
    H --> K
    I --> K
```

**Collect before making changes:** UTC timestamp, broker node, destination/address, producer identity, `eventId`, waiting call (`send` or `commit`), delivery mode, transaction mode, client/broker versions, exception/root cause, queue metrics, and filesystem metrics. Do not purge queues, delete journals, or disable flow control just to "unblock" traffic.

### 2.1 Distinguish true blocking from application timeouts

- **Block:** thread remains inside the provider call with no exception; wait duration grows. May be caused by flow control or transport/persistence wait.
- **Timeout:** application/provider terminates the call with an exception or wrapper timeout. A timeout only means the caller did not get a result in time; it does not confirm the broker rolled back.
- **Connection failure:** socket/heartbeat/TLS error; an in-flight call may have an unknown outcome.
- **Slow success:** call eventually returns successfully; measure latency distribution instead of calling it a deadlock.

An application-level `Future.get(timeout)` only bounds how long the caller waits. It **does not guarantee** cancelling the blocked JMS call; abandoning the Future and spawning more producer tasks allows old threads to keep occupying the pool and sending. Use bounded executors, cap outstanding sends, apply admission control, and handle in-flight calls according to provider semantics.

## 3. ActiveMQ Classic: Flow Control and Usage Manager

### 3.1 Why can `send()` wait?

Classic manages broker resources via `SystemUsage`, consisting of:

- `memoryUsage`: logical memory budget for messages/cursors and related structures.
- `storeUsage`: usage limit for the persistent store (e.g., KahaDB).
- `tempUsage`: temporary store, typically associated with non-persistent data/cursors when temporary spilling is needed.

Destination policies define `memoryLimit` and `producerFlowControl`. When a destination or broker usage hits its limit, producer flow control can make producers wait until resources are freed. Only consumer ACK/dequeue, cursor cleanup, and store cleanup reduce usage; adding more producers during that time only grows the backlog.

Illustrative Classic broker configuration:

```xml
<!-- Merge into existing <broker> / destinationPolicy. -->
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="512 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="80 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="20 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>

<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.>"
                         producerFlowControl="true"
                         memoryLimit="64 mb"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

Numbers are illustrative only. Do not add duplicate `systemUsage` or `destinationPolicy` elements alongside existing ones. A destination `memoryLimit` does not replace broker store/disk limits; `storeUsage limit` is also not a filesystem quota.

### 3.2 Read JMX metrics accurately

On Classic, `BrokerView` typically exposes:

| Metric | Meaning | Do not confuse with |
|---|---|---|
| `MemoryPercentUsage` | % of broker memory usage manager | JVM heap % or host RAM % |
| `StorePercentUsage` | % of store usage manager | Filesystem disk free % |
| `TempPercentUsage` | % of temporary usage manager | Number of JMS TemporaryQueues |
| `CurrentConnectionsCount` | Current client connections | Number of producer threads |

`QueueView` typically has `QueueSize`, `InFlightCount`, `EnqueueCount`, `DequeueCount`, and `ConsumerCount`. Compute rates from counter deltas over time; do not read `EnqueueCount` as msg/s.

Inspect together:

1. Broker usage manager (memory/store/temp).
2. Queue pending and in-flight counts for the destination the producer sends to.
3. Consumer count, enqueue/dequeue rate, and oldest message age.
4. KahaDB directory size, filesystem free bytes/inodes, disk write latency.
5. Producer send latency and producer JVM thread dumps.

For example: `StorePercentUsage=99%` while disk has plenty of free bytes may mean `storeUsage limit` is set too low for the volume. Conversely, `StorePercentUsage=55%` while disk free is near 0 can be caused by logs, backups, page/temp paths, or other files on the same volume.

### 3.3 Per-destination producer flow control

`producerFlowControl="true"` is a useful backpressure mechanism when the broker lacks capacity. Do not disable it just to make `send()` return faster. When flow control is disabled on a destination, the broker may accept more messages than it can hold/dispatch; consequences can include heap pressure, OOM, or full disk depending on message type and persistence.

If only one queue blocks:

- Check whether the wildcard policy matches that exact queue.
- Compare `memoryLimit` with message size, backlog, and consumer count.
- Check if consumers are stopped, have slow handlers, long transactions, or high prefetch.
- Check whether DLQs, durable topic subscriptions, or other destinations on the broker share the store.

### 3.4 Persistent send, async send, and producer window

Classic clients have synchronous/asynchronous send modes. Confirmation behavior depends on delivery mode, transactions, and client configuration. With a transacted session, `send()` enqueues into the transaction; **`Session.commit()` finalizes the JMS transaction**. With async send, the application may regain control before broker confirmation according to that mode's semantics.

`producerWindowSize` limits unacknowledged data sent by a producer in cases where the client/protocol supports a producer flow control window. It does not increase broker capacity; an overly large window leaves more data outstanding and increases memory/in-flight pressure. Before adjusting:

- Identify whether the client uses OpenWire or another protocol.
- Check `producerWindowSize`, async-send settings, and unconfirmed message counts.
- Measure send latency/ack latency; do not enlarge the window just to mask a slow broker.
- If clear confirmation is required, choose the appropriate send/transaction mode and test failure windows when connections drop.

Do not apply Classic URL parameters to Artemis; the two clients have separate flow control and confirmation configurations.

## 4. ActiveMQ Artemis: Address Full Policy and Paging

### 4.1 Distinguish BLOCK, PAGE, FAIL, and DROP

Artemis can set memory thresholds per address using `max-size-bytes` and define full-address behavior using `address-full-policy`:

| Policy | When threshold reached | Producer observes | Consequences to check |
|---|---|---|---|
| `BLOCK` | Broker blocks producer until capacity frees | `send()` may wait long | Backpressure, producer thread pool, and timeouts |
| `PAGE` | Messages move to paging store | Sends may continue as pages write | Disk/page growth, I/O latency, and disk full |
| `FAIL` | Broker rejects sends | Clearer exception/failure | Retry/backoff and exception handling |
| `DROP` | Broker discards messages per policy | May lack expected retry behavior | Message loss; use only if business accepts it |

Example address policy:

```xml
<address-settings>
    <address-setting match="orders.#">
        <max-size-bytes>67108864</max-size-bytes>
        <page-size-bytes>10485760</page-size-bytes>
        <address-full-policy>BLOCK</address-full-policy>
    </address-setting>
</address-settings>
```

Merge into the existing Artemis `broker.xml`, verifying pattern matching and address/queue mapping. `max-size-bytes` is an address memory policy threshold, **not a filesystem quota**. With `PAGE`, page files still consume disk; when the volume fills up, the broker can hit write errors and producers cannot continue safely.

### 4.2 Global memory and address memory

`global-max-size` controls broker-wide memory budget; `max-size-bytes` applies to matching addresses. A single address can hit its own limit before broker-wide memory reaches threshold. Conversely, many addresses growing together can trigger global memory pressure even when no individual address reaches its max.

Lab configuration example:

```xml
<core>
    <global-max-size>536870912</global-max-size>
    <address-settings>
        <address-setting match="orders.#">
            <max-size-bytes>67108864</max-size-bytes>
            <page-size-bytes>10485760</page-size-bytes>
            <address-full-policy>BLOCK</address-full-policy>
        </address-setting>
    </address-settings>
</core>
```

Do not raise `global-max-size` when the JVM/container lacks headroom. Do not switch `BLOCK` to `PAGE` if the paging volume lacks capacity. Do not switch `BLOCK` to `DROP` to avoid blocking on business queues.

### 4.3 Inspect paging and journal

Artemis separates storage components:

- `journal`: persistent records, transactions, and ACK metadata.
- `paging`: messages from addresses moved to page files.
- `large-messages`: large payloads stored separately per configuration.
- `bindings`: address/queue metadata.

If `PAGE` is active, monitor page count/bytes and depage progress alongside filesystem free space. If producers keep sending faster than consumers drain, the page store continues growing. If the journal and page volumes share one filesystem, one workload can exhaust capacity for the other.

Never manually delete journal/page/large-message files to free space. Identify mounts, expand volumes per runbook, or throttle ingress and drain backlog via proper lifecycle.

## 5. Lost Confirmation: The Broker May Have Already Accepted the Message

### 5.1 Two different outcome types

**Failure before the broker receives the message:** e.g., DNS/TLS/connect failure before the request is sent. Safe to retry after resolving the cause.

**Failure after broker acceptance but before client confirmation:** the broker may have persisted the message or committed the transaction, yet the socket reset before the client read the response. The client sees a timeout/exception, while the actual outcome is **unknown**.

With a transacted JMS session:

- `send()` succeeding does not mean the transaction has committed.
- `Session.commit()` returning normally is the JMS client-side confirmation per provider semantics.
- If `commit()` throws due to a dropped connection, you cannot conclude the broker did not commit.

With non-transacted sends, confirmation semantics also depend on delivery mode, provider/client settings, and protocol. Record the exact mode in use during investigation.

### 5.2 Do not retry with a new event ID

If a send outcome is unknown, retrying with a new event ID can create two messages representing the same business action. Use a business-generated event ID and keep it identical across all retries:

```text
eventId = payment-2026-00042

Attempt 1:
  send(eventId)
  broker may accept
  client loses confirmation -> UNKNOWN

Attempt 2:
  send(the same eventId)
  consumer inbox unique(eventId) prevents duplicate business effect
```

The broker does not automatically deduplicate every JMS message simply because two payloads carry the same `eventId` property. Idempotency must be enforced at the consumer (inbox/unique key) or via a configured and well-understood deduplication mechanism. With a producer outbox, the relay retries with the same event ID; the consumer still needs an inbox to protect business effects.

### 5.3 Retry with backoff and limits

Retries should have:

- Exponential backoff and jitter so multiple producers do not reconnect simultaneously.
- A bounded retry count/total retry budget; afterwards transition to an operator-pending or outbox-pending state.
- Preserved event ID and payload identity across retries.
- Circuit breaker/admission control to avoid stacking outstanding calls while the broker is blocked.
- Event state reconciliation after unknown outcomes, especially for payment/order side effects.

Do not spin with `Thread.sleep()` retries on main request threads; do not spawn a new thread for every timeout. Do not abandon a blocked JMS call and assume it was cancelled.

## 6. Collect Client-Side and Broker-Side Evidence

### 6.1 Producer thread dumps

When a producer is alive but `send()` does not return, take at least two thread dumps 10–20 seconds apart to see whether threads are progressing. With attach permissions on the JVM:

```bash
jcmd <PID> Thread.print
```

Or:

```bash
jstack -l <PID>
```

Look for:

- Threads inside JMS provider/transport call stacks, and whether they repeat across dumps.
- Multiple threads waiting on the same monitor/lock or waiting for a transport response.
- Whether the producer thread pool has exhausted workers; whether request threads are waiting on Futures while JMS workers remain blocked.
- Whether the JVM detects a deadlock, or threads are simply waiting on normal flow control.

Class/method names vary by provider version and protocol. With Classic OpenWire, stacks may pass through `ActiveMQMessageProducer`, `ActiveMQConnection`, transport/request-response, or usage wait; with Artemis clients you may see core client/session/channel and producer credits. **Do not conclude root cause from a single method name**; correlate with broker metrics and logs at the same timestamp.

### 6.2 Broker-side evidence

| Source | What to gather | Question answered |
|---|---|---|
| Broker logs | Usage limits, store/paging errors, transport disconnects, journal I/O, HA state | Is the broker blocking due to resources or internal errors? |
| Classic JMX | Memory/Store/Temp usage, QueueSize, InFlight, ConsumerCount | Which destination causes pressure? |
| Artemis management | Address size, queue message/delivering, page count/bytes, consumer count | Which address is full/paging? |
| OS/container | Disk free/inodes, I/O latency, RSS/cgroup, OOM events | Does the broker still have physical capacity? |
| Network | TCP resets, retransmits, RTT, TLS handshake, firewall idle timeouts | Could confirmations be lost in transit? |
| Application traces | eventId, send start/end, commit start/end, exception | Is the call hanging at send or commit? |

Synchronize clocks across producer, broker, database, and proxy. Log `eventId` with timestamps for correlation. Do not enable full wire/body logging in production if payloads contain secrets or PII.

### 6.3 Root cause differentiation matrix

| Broker usage | Disk/I/O | Queue/consumer | Client symptom | Priority diagnosis |
|---|---|---|---|---|
| Classic memory high | Normal | Pending grows, ACK low | Multiple sends block | Consumer lag / memory flow control |
| Classic store high | Disk free OK, store limit hit | Persistent backlog grows | Persistent sends block | `storeUsage`/KahaDB capacity policy |
| Classic temp high | Temp volume near full | Non-persistent backlog/cursor | Send block or resource error | `tempUsage` and cursor policy |
| Artemis address at max | Disk OK | Address backlog grows | With BLOCK: sends wait | `address-full-policy=BLOCK` |
| Artemis paging grows | Disk near full or I/O latency high | Pending/page bytes grow | Slow sends/write errors | PAGE shifted pressure to storage |
| Usage low | Disk normal | Consumers healthy | Only one producer fails | Client thread pool, DNS/TLS, connection, or lock |
| Usage low | High network resets/RTT | Broker still processing | Commit timeouts | Unknown confirmation |
| Usage low | Slow journal I/O | ACK/commit rate drops | Send/commit latency rises | Storage latency/transaction persistence |

## 7. Producer Code: Explicit Transactions and Admission Control

### 7.1 Sending an event with a stable ID

Example using **ActiveMQ Classic 5.x, Java 17, and `javax.jms`**. The transacted producer sends a persistent message, attaches `eventId`, and commits. When `send()` or `commit()` throws, the code records an unknown outcome; the caller must not generate a new event ID to retry.

```java
package lab;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class SafeProducer {
    private SafeProducer() { }

    public static void sendOnce(
            String brokerUrl,
            String username,
            String password,
            String eventId,
            String payload) throws JMSException {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is required");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        Connection connection = username == null || username.isBlank()
                ? factory.createConnection()
                : factory.createConnection(username, password);

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.incoming");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    TextMessage message = session.createTextMessage(payload);
                    message.setStringProperty("eventId", eventId);

                    try {
                        producer.send(message);
                        session.commit();
                        System.out.println(
                                "SEND_COMMITTED eventId=" + eventId);
                    } catch (JMSException uncertain) {
                        System.err.println(
                                "SEND_OUTCOME_UNKNOWN eventId=" + eventId
                                + " exception="
                                + uncertain.getClass().getSimpleName());
                        // Do not generate a new ID or assume the broker did not receive it.
                        throw uncertain;
                    }
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

This demonstrates the send/commit boundary, not a full retry loop. In a real application, `eventId` must be generated and persisted before calling the broker (typically from an outbox/business transaction). When the outcome is unknown, persist a reconciliation-needed state or retry with the same event ID per policy; the consumer must deduplicate using an inbox/unique constraint.

### 7.2 Limiting concurrent waiting calls

Flow control is backpressure from the broker; the application also needs admission control so a blocking broker does not turn into thousands of hung threads. Example limiting concurrent sends with a semaphore:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import javax.jms.JMSException;

public final class ProducerAdmission {
    private final Semaphore permits = new Semaphore(32);

    public void publish(ThrowingSend sendOperation)
            throws InterruptedException, JMSException {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException(
                    "Producer admission limit reached");
        }
        try {
            sendOperation.run();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface ThrowingSend {
        void run() throws JMSException;
    }
}
```

A semaphore only limits how many callers enter `send`; it **does not set a timeout on JMS send** and does not cancel a blocked call. Combine a bounded worker pool, request deadlines, a circuit breaker, and outbox pending state. When permits run out, return backpressure upstream instead of spawning more threads.

### 7.3 Client settings to verify before changing

| Setting/behavior | What to verify | Risk of blind tuning |
|---|---|---|
| Classic synchronous/async send | Persistent/non-persistent, transacted or not | Changes when confirmation is received |
| Classic `producerWindowSize` | OpenWire flow control and outstanding bytes | Large window holds many unconfirmed messages |
| Classic failover transport | URI list, reconnect delay, timeout, transport health | Retries/reconnects mask unknown outcomes or cause bursts |
| Artemis address policy | BLOCK/PAGE/FAIL/DROP, address match | Changes semantics when address is full |
| Artemis client confirmation/credits | Protocol and client version | Increases outstanding messages or memory |
| JMS transaction batch | Messages per transaction and commit latency | Large batches increase in-flight time and unknown outcome scope |

Do not increase batch/window sizes merely because sends are slow. Measure p95/p99 send/commit latency, outstanding bytes, heap/RSS, and broker ACK/commit rates before and after changes.

## 8. Runbook for Handling a Blocked Producer

### 8.1 Step 1 — Isolate the call and blast radius

1. Identify broker node, product/version, protocol, destination/address, and producer identity.
2. Determine whether the hanging call is **send()**, **Session.commit()**, connection start, or reconnect.
3. Determine scope: one producer, one service, one destination, or the whole broker.
4. Capture producer thread dumps and broker metrics/logs before restarting anything.
5. Record the event ID and classify the call outcome: success, definite failure, or unknown.

Do not delete queues or restart immediately before knowing which step the producer is blocked at. If multiple producers block on the same address, check broker policy and consumer progress first; if only one process fails, investigate client/network first.

### 8.2 Step 2 — If caused by flow control

- **Classic:** inspect MemoryPercentUsage, StorePercentUsage, TempPercentUsage, destination QueueSize, InFlightCount, and ConsumerCount.
- **Artemis:** inspect global/address memory, address size, queue delivering/message counts, and address-full-policy.
- Check consumer lag, downstream DB/API latency, prefetch, transaction duration, and ACK rate.
- Throttle producer ingress/bursts or pause non-essential sources according to business priority.
- Recover consumers/downstream; scale consumers incrementally without exceeding DB capacity.
- Wait for broker usage to drop and verify send latency recovers.

Do not disable flow control or switch to DROP to hide backlog.

### 8.3 Step 3 — If store or disk is full

1. Check the exact filesystem mount holding KahaDB, Artemis journal, paging, large messages, temp, logs, and backups.
2. Compare the broker store limit against disk free bytes; the two values can diverge.
3. Check for read-only filesystems, inode exhaustion, permissions, and I/O latency/errors.
4. Throttle ingress; restore consumers or expand the volume per infrastructure procedure.
5. Handle DLQ/retention/durable subscriptions with the data owner.
6. Wait for broker cleanup/depage/journal lifecycle; do not delete broker-managed store files.

If the volume is already full or journal writes are failing, avoid repeated restarts. A restart may trigger recovery and require temporary space; preserve the store and involve the storage/broker owner.

### 8.4 Step 4 — If lost confirmation is suspected

- Never resend with a new event ID.
- Record event ID, payload hash, send/commit timestamp, exception, and broker node.
- Check outbox state and inbox/business records if available.
- Query broker queue/destination counters, message browser, or audit logs via controlled procedures; do not browse sensitive payloads indiscriminately.
- If you cannot determine whether the message was accepted, retry **with the same event ID** and rely on consumer idempotency.
- Reconcile final DB/business state before closing the incident.

### 8.5 Step 5 — Restart only under controlled conditions

Restart the broker only after identifying the cause, confirming HA/ownership plans, and verifying storage can recover. Before restarting:

- Record queue/store/page metrics and broker logs.
- Verify active/standby nodes and shared-store lock/quorum if HA.
- Identify in-doubt transactions and in-flight messages.
- Throttle or stop ingress according to plan.
- Verify disk headroom, filesystem permissions, and backups.

After restart, verify broker role, journal recovery, producer send/commit, consumer ACK, redelivery/DLQ, and reconcile event IDs. An open broker port does not mean producers are sending successfully.

## 9. Fault Tests to Reproduce and Distinguish the Three Causes

Run the following tests in an isolated lab broker, using non-production destinations and monitored volume limits. Each test should record timestamps, `eventId`, queue metrics, broker logs, send/commit latency, and disk free space.

### 9.1 Classic: intentionally trigger flow control

1. Use a dedicated lab queue with a small `memoryLimit` and `producerFlowControl=true`.
2. Do not start consumers; send a batch of persistent messages or payloads large enough to hit destination/broker usage limits.
3. Run the producer in a separate thread and record start/end times for each send.
4. Observe MemoryPercentUsage, StorePercentUsage, QueueSize, InFlightCount, and broker logs.
5. Start a consumer to drain; observe usage dropping and producer sends resuming.

**Expected:** the producer experiences backpressure while the broker hits the threshold; once the consumer frees capacity, sends resume. If disk/store usage hits its threshold before memory, record that exact resource rather than assuming all flow control is heap-driven.

### 9.2 Artemis: compare BLOCK and PAGE

1. Use address `lab.flow.#` with a low `max-size-bytes`.
2. Run the producer without a consumer; choose BLOCK and record send latency and broker address metrics.
3. In another clean lab run, switch policy to PAGE, run the same load, and observe page count/bytes and disk growth.
4. Start the consumer, drain the backlog, and measure depage duration.
5. Do not run DROP on valuable messages; if testing DROP semantics, use dummy events only and keep evidence of discarded messages.

**Expected:** BLOCK applies backpressure to the producer; PAGE shifts pressure to storage and lets the producer continue until another limit is reached. If the page volume fills up, record a storage failure rather than treating PAGE as infinite capacity.

### 9.3 Lost confirmation: verify unknown outcome

This test is harder because it requires breaking the return path at a controlled moment. Use proxy/network fault injection in the lab:

1. Producer sends a persistent message in a transacted session with a unique event ID.
2. Record send-start, commit-start, and broker-side enqueue/transaction evidence.
3. Cut the client↔broker connection in the window after the broker may have received the request but before the client receives confirmation.
4. Record the client exception/timeout and preserve the event ID.
5. Reconnect, reconcile the broker destination and consumer inbox/business state.
6. Retry with the same event ID per policy; confirm duplicate delivery causes no duplicate business effect.

Do not claim the test produced an unknown outcome merely because the client timed out. You need evidence of broker acceptance or an indeterminate transaction state. If the proxy cuts before the request reaches the broker, that is failure-before-acceptance; if it cuts after the commit response reaches the client, that is success.

### 9.4 Test matrix and pass criteria

| Code | Fault | Client observes | Broker/storage observes | PASS criteria |
|---|---|---|---|---|
| P1 | Classic memory usage hits limit | send() waits | High memory usage, queue pending grows | Drain allows sends to resume |
| P2 | Classic store usage hits limit | Persistent send blocks/fails per config | Store usage near limit | Ingress throttled; journal untouched |
| P3 | Classic temp usage hits limit | Non-persistent send faces backpressure | Temp usage grows | Temp path identified and drained |
| P4 | Artemis address policy BLOCK | send() waits | Address size hits threshold | Consumer drain releases block |
| P5 | Artemis PAGE and disk growth | Sends may continue | Paging bytes grow, disk free drops | Alerts fire before volume exhausts |
| P6 | Disk read-only/full | Send/commit slow or throws | I/O error/write failure | Incident handled, store preserved |
| P7 | DNS/TLS/socket failure before broker accept | Connection/send exception | No matching enqueue | Retry with backoff after link stabilizes |
| P8 | Response lost after broker accept | Client timeout/unknown | Enqueue/commit may exist | Retry same event ID, no duplicate effect |
| P9 | Producer window/outstanding too large | Client memory/thread pressure | Many unconfirmed requests | Bounded concurrency and proper window |
| P10 | Slow downstream consumer | Producer blocked | Pending/in-flight grows, ACK rate drops | Downstream recovered and positive net drain |

## 10. Quick Diagnosis Table by Symptom

| Symptom | Next check | First action |
|---|---|---|
| send() blocks, Classic MemoryPercentUsage high | Destination memory limit, cursor, prefetch, consumer | Throttle ingress; recover consumers |
| send() blocks, Classic StorePercentUsage high | KahaDB path, store limit, persistent backlog | Check disk and drain; do not delete segments |
| send() blocks, Classic TempPercentUsage high | Non-persistent cursor/temp path | Check temp volume and consumers |
| Artemis BLOCK, address size at threshold | Address pattern, consumer/ACK rate | Keep BLOCK, throttle ingress, scale capacity carefully |
| Artemis PAGE, page bytes growing steadily | Disk free, page I/O, depage rate | Throttle ingress or expand paging volume |
| Disk free low while broker usage low | Logs, backups, snapshots, wrong mount | Find exact directory consuming the volume |
| send() returns but commit times out | Transaction state, broker log, connection reset | Mark unknown, keep eventId |
| Timeout then retry creates two messages | New event ID or missing consumer inbox | Deduplicate at business boundary |
| Single producer thread hangs | Thread dump, locks, client connection/pool | Isolate process/client |
| All producers hang together | Broker usage, storage, consumer lag, HA | Treat as broker/storage incident |

## 11. Actions That Make Incidents Worse

- **Disabling flow control** when the broker lacks memory/store: turns backpressure into OOM or disk full.
- **Changing Artemis BLOCK to DROP** on business queues: producers unblock, but messages can be lost.
- **Changing BLOCK to PAGE** without disk headroom: merely shifts the bottleneck to the filesystem.
- **Increasing producer window or thread count** when the broker is saturated: adds outstanding work and complicates recovery.
- **Retrying simultaneously without jitter:** triggers reconnect storms and fresh bursts right as the broker recovers.
- **Generating a new event ID after a timeout:** can duplicate business side effects.
- **Purging queues/DLQs or deleting journal/page files:** destroys data and evidence.
- **Restarting both nodes of an HA pair together:** causes full outage and complex recovery.

## 12. Incident Closure Checklist

- [ ] Broker product/version, protocol, node, and destination/address clearly identified.
- [ ] Exact blocked call identified: send, commit, connect, or reconnect.
- [ ] Thread dumps, broker logs, JMX/management metrics, and OS/filesystem metrics collected.
- [ ] Classic memory/store/temp distinguished from Artemis address policy/paging.
- [ ] Consumer ACK rate, pending, in-flight/delivering, and oldest message age determined.
- [ ] Disk free/inodes and exact mounts for store/page/temp/journal verified.
- [ ] Flow control was not disabled or switched to DROP to bypass backpressure.
- [ ] Unknown confirmations isolated separately and never retried with a new event ID.
- [ ] Consumer inbox/idempotency protects business effects on redelivery.
- [ ] Producer send/commit restored, consumers draining, and backlog stabilized.
- [ ] DLQ, duplicates, expired messages, and in-doubt transactions reconciled.
- [ ] Root cause, preventive actions, owner, and updated alert thresholds documented.

**Conclusion:** A hanging producer is usually a sign of backpressure or waiting for confirmation, not proof that the broker is dead. On **Classic**, check SystemUsage memory/store/temp, destination `producerFlowControl`, KahaDB, and consumer progress. On **Artemis**, check address BLOCK/PAGE/FAIL/DROP, global/address memory, and the paging filesystem. If the connection drops during send/commit, treat the result as an **unknown outcome** until reconciled; keep the event ID stable and use a consumer inbox to prevent duplicate business effects. Recover by addressing the root cause—throttling ingress, restoring consumer capacity, or resolving storage—while preserving the journal and broker data throughout the incident.
