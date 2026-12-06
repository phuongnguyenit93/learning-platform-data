# Handling `connection.blocked` and Avoiding Unbounded Data Accumulation

In asynchronous systems, RabbitMQ often decouples the pace of publishers and consumers. When publish rates exceed storage or processing capacity, messages accumulate in queues; the broker consumes more RAM, disk, and I/O resources. If safety thresholds are breached, RabbitMQ can raise a **resource alarm** and **block publishing connections** to protect itself. Applications may then receive **`connection.blocked`** events, experience unusually slow sends, or stop receiving publisher confirms.

A dangerous mistake is continuing to accept every request into an unbounded `LinkedBlockingQueue`, or spawning more threads, connections, and retries to "push through" the jam. That merely **relocates the bottleneck** from RabbitMQ into application RAM or the database, risking OOM crashes, database overload, prolonged shutdowns, and duplicated messages on retry.

This lesson belongs to the **Flow Control** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. It focuses on what `connection.blocked` means, how to react in **Java RabbitMQ client and Spring AMQP**, and how to architect **end-to-end backpressure from producer to broker**. Related concepts include exchanges, queues, bindings/routing, publisher confirms, consumer acknowledgements, retries/DLX, quorum queues, load limits, security, and RabbitMQ cluster operations.

> **Principle:** `connection.blocked` is a **signal to halt/throttle adding more data** and investigate broker resources—**not** an instruction to open unlimited new connections. When unable to publish, the system must choose explicitly: **reject requests**, **pause work intake**, or **persist job intent into a bounded durable store with a recovery policy**. Never ACK/report success for data sitting only in an unbounded RAM buffer.

## 1. Cause Model: Publishers Outpace System Capacity

```mermaid
flowchart LR
    API["HTTP API / event source"] --> IN["Publisher admission<br/>rate limit + bounded buffer"]
    IN --> P["Java/Spring publisher<br/>publisher confirms"]
    P --> X["Exchange / routing"]
    X --> Q["Durable or quorum queue<br/>ready + unacked"]
    Q --> C["Consumer workers<br/>prefetch + ACK"]
    C --> DB["DB / downstream service"]
    Q -. "Backlog and resource growth" .-> AL["RabbitMQ<br/>memory / disk alarm"]
    AL -. "connection.blocked" .-> P
```

Fundamentally:

- **Ingress rate** is how many messages/second publishers want to emit.
- **Service rate** is the broker's capacity to route/store and consumers' capacity to complete work under real conditions.
- If ingress persistently exceeds service rate, backlog grows regardless of whether queues are durable or publishers retry.
- When the broker/cluster faces resource pressure, publishing can be throttled at multiple layers before an official alarm even fires.

Simple example: an upstream generates **1,500 messages/second**, while downstream steadily handles **600 messages/second**. Without caps or added capacity, backlog grows at ~**900 messages/second**. After 30 seconds, ~**27,000 messages** have accumulated. Assuming an average 8 KiB payload, bodies alone take ~**211 MiB**, **before** metadata, indexes, replication, RAM, retries, or application overhead.

Key insight: **messages do not shed their storage footprint simply because publishers spawn more threads**. Load control must be designed from **work origination** all the way to **work completion acknowledgement**.

## 2. Distinguishing `connection.blocked` from Other Throttling Forms

Not every slow `basicPublish` or long queue emits a `connection.blocked` notification. RabbitMQ and TCP emit different signals:

| Mechanism | Typical Cause | What the App Observes | Appropriate Action |
| --- | --- | --- | --- |
| **Resource alarm / `connection.blocked`** | Memory over watermark, free disk below limit | Broker sends blocked on capability-enabled publishing connections; publishing may stall | Stop new sends, apply backpressure, investigate alarm, await unblocked |
| **Internal flow control** | Broker internals can't keep up, throttling stream | Connection may enter `flow` state; throughput drops or fluctuates | Monitor publish rate, disk/queue/CPU; throttle rate/in-flight |
| **TCP backpressure** | Peer/kernel not reading socket fast enough or network congestion | Slow `basicPublish`/socket writes, buffer fills/timeouts | Bound buffers/threads, apply timeouts, don't spam retries |
| **Slow publisher confirms** | Slow broker storage/replication, unavailable quorum, high I/O | Outstanding confirms rise; ACKs arrive late | Finite in-flight window, timeouts and `UNKNOWN` |
| **Consumer prefetch** | Limit on unacked deliveries | `messages_unacknowledged` and delivery rate throttled | Tune prefetch/concurrency to handler speed |
| **Queue length/overflow policy** | Queue hits message/byte limit | Reject/drop/dead-letter per policy | Alert, handle overload per data contract |
| **Network/connection failure** | Broker down, network drop, heartbeat miss | Shutdown/recovery exceptions, timeouts | Backoff recovery, don't confuse with `connection.unblocked` |

**`basic.qos`/prefetch** throttles unacked deliveries on the **consumer side**; it **does not** cap how many messages publishers send or leave pending confirm. Conversely, `connection.blocked` acts on **publishing connections**, without automatically slowing work generation in HTTP APIs, database outboxes, or cron jobs.

### Two Frequently Confused States

**`blocked`**: tied to resource alarms; RabbitMQ halts publishing on affected connections. This requires publisher-layer reaction.

**`flow`**: state from internal flow control as the broker throttles ingestion speed; it can fluctuate rapidly. Do not register only `BlockedListener` and assume every throughput drop triggers `handleBlocked`.

If an application watches only `connection.blocked` logs, it can **miss** growing queues, lagging publisher confirms, or overloaded consumers **long before** the broker triggers a resource alarm.

## 3. Resource Alarms: Memory and Disk

RabbitMQ enforces resource-protection thresholds. When a node hits its memory limit or runs low on free disk, the broker can trigger an **alarm** and prevent publishers from adding load. In a **cluster**, resource alarms propagate across nodes to block relevant publishing connections; never assume pointing connections at another node bypasses an alarm.

### 3.1. Memory Alarm

When memory consumption crosses the watermark, RabbitMQ blocks publishing connections. Not every byte of RAM is **unconsumed message bodies**: metadata, indexes, Erlang processes, connections/channels, queues, and other internals also use memory.

Appropriate response:

1. Stop or throttle new publishing sources instead of opening more connections.
2. Measure queue backlog, unacked counts, publish/ack rates, and memory breakdown via ops tools.
3. Inspect slow consumers caused by DBs, external APIs, excessive prefetch, poison messages, or retry loops.
4. Check queue/message sizes, stream/quorum queue behavior, burst patterns, and infrastructure limits.
5. Fix the load cause, then verify the alarm clears and **restore throughput gradually**.

Never just raise the memory watermark to dodge alarms: raising thresholds when a host genuinely lacks RAM increases severe OOM risk.

### 3.2. Disk Alarm

If free disk falls below the configured threshold, the broker blocks publishing. Disk pressure need not come solely from huge **ready** queues: queue payloads, quorum logs, streams, database/index files, temp files, and retention policies all contribute.

Appropriate response:

- Inspect free disk, filesystems, volumes/PVCs, node health, and data-heavy queues/streams.
- Drain backlog via **properly functioning consumers**, approved retention, TTL, and cleanup policies.
- Expand disk/capacity if legitimate backlog and growth forecasts require it.
- **Never delete/purge production queues** or delete broker storage files directly to "free disk" without an approved data-preservation/recovery plan.

### 3.3. Why Does the Broker Block Publishers Yet Still Need Consumers?

The broker needs existing data **consumed and ACKed** to free resources. Thus, in many cases, **consume-only connections** keep receiving and ACKing while publishing is blocked. This leads to a vital architectural rule: **separate publishing connections from consuming connections** in services doing both, preventing deadlocks across coupled workflows.

Exact blocking/flow/delivery behavior depends on queue type, node state, and version; do **not** assume resource alarms guarantee consumers always run smoothly through severe disk/network faults.

## 4. `connection.blocked` / `connection.unblocked`: Protocol Semantics

RabbitMQ supports the AMQP 0-9-1 **connection blocked notifications** extension. When clients negotiate the capability, the broker can send:

```text
connection.blocked(reason)
    # Publishing connection is blocked by a broker resource alarm.

connection.unblocked
    # Blocking alarms cleared for this connection.
```

`reason` is a descriptive broker string for logging/diagnostics; **never** parse its exact wording to drive risky actions. In Java client, use `BlockedListener`; in Spring AMQP, listen to blocked/unblocked events emitted by the `ConnectionFactory` per version/framework support.

### Illustrative Timeline

```mermaid
sequenceDiagram
    participant API as API / scheduler
    participant PUB as Publisher
    participant MQ as RabbitMQ
    participant Q as Queue
    API->>PUB: New work evt-42
    PUB->>MQ: basic.publish(evt-42)
    MQ->>Q: Route/store message
    MQ-->>PUB: Publisher confirm ACK evt-42
    Note over MQ: Memory or disk alarm triggers
    MQ-->>PUB: connection.blocked(reason)
    PUB-->>API: Start backpressure / pause admission
    Note over PUB: Do not grow unbounded RAM queues
    Note over Q: Consumers keep processing if available
    Q-->>MQ: Consumer ACKs free resources
    Note over MQ: Alarm clears
    MQ-->>PUB: connection.unblocked
    PUB->>PUB: Reopen strictly throttled
```

**Limits to remember:**

- A `blocked` callback **does not mean earlier messages failed**; check publisher confirms/returns per publish.
- While blocked, an already-sent publish **lacking a confirm** has uncertain status; do not retry blindly and duplicate messages.
- `unblocked` does **not** mean the broker and consumers are completely healthy again; ramp up gradually while watching confirm latency, backlog, and alarms.
- If the connection **closes** while blocked, `unblocked` may never arrive; handle shutdown/recovery and resync state on reconnect.
- If a client lacks capability negotiation, or slowdowns stem from flow/TCP rather than alarms, callbacks may never fire. You still need **timeouts, metrics, and proactive backpressure** beyond blocked listeners.

## 5. Designing the Reaction State Machine: `RUNNING → PAUSED → RECOVERING`

A publisher can manage states like this:

```mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> PAUSED: connection.blocked / resource alarm
    RUNNING --> DEGRADED: confirm latency or backlog over threshold
    DEGRADED --> PAUSED: Prolonged overload or budget exhausted
    PAUSED --> RECOVERING: connection.unblocked and broker ready
    RECOVERING --> RUNNING: Confirm/queue metrics steady
    RECOVERING --> PAUSED: Alarm returns / latency spikes
    RUNNING --> STOPPING: SIGTERM / deploy
    PAUSED --> STOPPING: SIGTERM / deploy
    DEGRADED --> STOPPING: SIGTERM / deploy
    RECOVERING --> STOPPING: SIGTERM / deploy
    STOPPING --> STOPPED: Preserve work and close connections
```

### What Does Each State Do?

| State | New Admission | Outbox Publishing | Transition Trigger |
| --- | --- | --- | --- |
| `RUNNING` | Accept within quota | Send up to in-flight limit | Broker healthy, capacity available |
| `DEGRADED` | Restrict rate/priority | Reduce batch size and concurrency | Queue age, confirm latency climbing |
| `PAUSED` | Reject or persist durably within remaining quota | Stop claiming new batches; retain pending/unknown | `connection.blocked`, alarms, or app thresholds |
| `RECOVERING` | Open small cap | Retry with backoff and ramp-up | Unblocked + checks pass |
| `STOPPING` | Reject unpersisted work | Settle/reconcile active work within deadline | Application lifecycle |

**Never treat `unblocked` as a `drainAll()` command flushing millions of messages instantly.** After recovery, outbox backlogs can be huge; if every replica dumps simultaneously, alarms will immediately re-trigger. Use **rate limits, concurrency caps, jitter, and ramp-up**.

## 6. Backpressure Must Propagate Back to Work Origination

If handling `connection.blocked` only pauses `basicPublish()` while the HTTP API keeps shoving unlimited events into RAM, the publisher **does not have true backpressure**. Congestion still grows over time, just shifting from broker to heap or database.

### 6.1. Bounded Data Path

```mermaid
flowchart LR
    API["HTTP / scheduled producer"] --> AD{"Admission gate<br/>quota + deadline"}
    AD -->|Capacity available| O["Outbox DB<br/>bounded retention/quotas"]
    AD -->|Out of capacity| REJ["429 / 503 / defer"]
    O --> R["Outbox relay<br/>claim bounded batches"]
    R --> W{"Blocked? Permit available?"}
    W -->|Yes| P["Publisher<br/>in-flight limit"]
    W -->|No| PAUSE["Stop claiming batches<br/>backoff + alert"]
    P --> MQ["RabbitMQ"]
    MQ -. "blocked/unblocked" .-> W
```

Every stage needs **explicit bounds**:

| Layer | Limits to Enforce | Consequence if Missing |
| --- | --- | --- |
| HTTP/API admission | Request rate, concurrent requests, request body size | Request backlog, exhausted thread pools, API timeouts |
| Local publish buffer | Max item count/bytes, enqueue wait time | OOM when broker is blocked |
| Outbox/database | Table/byte quotas, max record age, write throughput, retention | Disk/DB saturation during long backlogs |
| Relay | Batch size, worker count, leased records, retry rate | Many records leased without ever completing |
| Publisher confirm window | Pending message count/bytes | Unbounded outstanding map and client memory |
| RabbitMQ queue | TTL, max-length/bytes, consumer capacity, policies | Resource alarms, SLA-breaching backlog |
| Consumer/downstream | Prefetch, worker concurrency, DB/API rate limits | Unacked backlog, DB overload, hot retries |

If the ingress source cannot slow down, **accumulated data has to live somewhere**: broker, RAM, DB, object storage, or rejected/dropped per policy. No RabbitMQ setting lets net positive backlog grow forever inside finite storage.

### 6.2. Three Valid Options When Out of Capacity

**Option A — Reject immediately:** return HTTP `429 Too Many Requests` when clients exceed quotas or `503 Service Unavailable` when infrastructure is temporarily unavailable; optionally include `Retry-After` per contract. Only report rejection when the application **has not committed durable storage** for that work.

**Option B — Accept into bounded durable storage:** persist the request in a **transactional outbox/job store** within the business transaction, then return `202 Accepted` per contract. The outbox still requires quotas, expiry/retention, and admission cutoff when full. Never treat a database as an "infinite queue" merely because it is more durable than RAM.

**Option C — Pause upstream polling:** if work comes from another queue, stream, scheduler, or batch file, **pause polling**, lower prefetch, stop claiming new batches, or reduce concurrency; never ACK inputs before securing output effects/intent.

These three options can combine by business priority: critical payments use a quota-bounded outbox; non-critical metrics use controlled sampling/dropping; batch imports pause intake and resume later.

### 6.3. When to Return 429, 503, or 202?

| Case | Suggested Response | Condition |
| --- | --- | --- |
| Client exceeds own quota | `429 Too Many Requests` | Request not accepted; client can retry |
| Broker in alarm and durable capacity full | `503 Service Unavailable` | No promise made to retain work; retry per policy |
| DB/outbox committed request durably | `202 Accepted` | Lookup ID and clear asynchronous processing contract |
| Sync caller expects instant finish, downstream lags | Do not return `200 Completed` just for publishing | Use async status, proper timeouts/correlation |
| Events droppable by design | Controlled drop/sampling | Explicitly approved, with `dropped` metrics |

**Avoid the trap:** `202 Accepted` does not mean "RabbitMQ stored it and consumers finished." It is an **API commitment that the request was accepted per contract**, usually after persisting to durable storage. If the app merely calls `queue.offer()` into heap and returns 202, killing the pod loses work.

## 7. Designing Internal Queues: Bound by **Count and Bytes**

Bounding a queue purely by message count is unsafe when body sizes vary widely. 10,000 messages of 1 KiB behave nothing like 10,000 messages of 1 MiB.

### 7.1. Choosing Bounded Structures

In Java:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

record OutgoingEvent(String eventId, byte[] body) {}

BlockingQueue<OutgoingEvent> buffer =
        new ArrayBlockingQueue<>(500);

// Never wait forever when the broker cannot ingest more data.
boolean acceptedIntoRam = buffer.offer(event);
if (!acceptedIntoRam) {
    // Do not return accepted for unpersisted requests.
    throw new IllegalStateException("Local outbound buffer is full");
}
```

`event` represents application-supplied data. This snippet proves only **bounded count**—not durability, nor a complete production API. For large payloads, enforce **max body size** and total memory caps; consider the **claim-check pattern** (store body in object storage, message carries reference) where suitable.

### 7.2. Race Conditions Between Block and Enqueue

```text
T0  API checks gate=RUNNING
T1  RabbitMQ sends connection.blocked
T2  Callback sets gate=PAUSED
T3  API still enqueues based on T0 decision
```

This is a classic race. A standalone `if (!blocked)` is not **transactional admission**:

- Once accepted into buffers, ensure events have **durable backing** or tracked processing.
- Admission logic needs **hard bounds**, even when a block just arrived.
- For strict "zero new intake after pause," use a coordinator/lock or transactional admission state; even then, **a window where the broker blocks after send initiation** still exists.
- Under no circumstances should post-admission failures cause the app to **silently drop data the API promised to accept**.

### 7.3. Bounded Buffers Do Not Replace Rate Control

A 500-message buffer fills in milliseconds under heavy spikes. Once full, enforce an **explicit policy**: block briefly up to a tight deadline, return 429/503, route to a quota-bounded durable store, or throttle upstream. Never spawn 500,000 `CompletableFuture`s to "wait for later," since futures also consume memory and can pile up indefinitely.

## 8. Java Client: Receiving Broker Blocked/Unblocked Notifications

RabbitMQ Java client exposes `BlockedListener` per **connection**. This tells the application when the broker blocks publishing. **Callbacks must only update state/metrics and signal**—never stall callback threads with sleeps, long DB queries, or retry loops.

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.util.concurrent.atomic.AtomicBoolean;

public final class BrokerBlockGate {
    private final AtomicBoolean brokerBlocked = new AtomicBoolean(false);
    private final AtomicBoolean stopping = new AtomicBoolean(false);

    public void attach(Connection connection) {
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason) {
                brokerBlocked.set(true);
                // Do not log payloads/credentials; only reason and connection name.
                System.err.println("RabbitMQ publisher connection blocked: "
                        + reason);
                // Metric: blocked=1, blocked_since_timestamp, alert.
            }

            @Override
            public void handleUnblocked() {
                brokerBlocked.set(false);
                System.out.println("RabbitMQ publisher connection unblocked");
                // Signal relay for controlled ramp-up, not a flood drain.
            }
        });
    }

    public boolean mayStartPublishAttempt() {
        return !stopping.get() && !brokerBlocked.get();
    }

    public void stop() {
        stopping.set(true);
    }
}
```

**Key points:**

1. The listener attaches to the **publisher connection** and tracks broker-reported resource alarms.
2. `AtomicBoolean` ensures visibility across relay threads without unsafe plain-field reads.
3. `mayStartPublishAttempt()` is **only one gate**: the app still needs **in-flight limits**, timeouts, and capacity checks.
4. `handleUnblocked()` means the block cause cleared on that connection—**not a guarantee** every queue/disk/consumer is healthy or ready for unlimited publishing.
5. If a connection closes while blocked, any **new connection must re-attach/re-integrate the gate** per lifecycle; never wait for `unblocked` on a dead connection.

### Connection Lifecycle Note

If using **automatic connection recovery**, verify how your Java client version preserves listeners and blocked/unblocked states across recovery. Even with restored callbacks, **local `brokerBlocked=false` after reconnect does not prove cluster resources recovered**; start sending cautiously with small limits and verify confirms/alarms. Never treat `isOpen()` or `BlockedListener` as a complete health check.

## 9. Java: Publisher Relay Sends Only When Permits and Capacity Remain

This is a **single-threaded publish-once pattern** reading records from a **durable outbox** (not a RAM-only queue). The ordering matters:

1. Relay claims a committed outbox record with a lease/timeout.
2. Attempts publishing only when the admission gate allows.
3. Sets `messageId=eventId`, `deliveryMode=2`, with confirm mode active on the channel.
4. Upon confirm ACK **and valid routing outcome**, marks broker-confirmed in the outbox.
5. Upon NACK/timeout/connection error, **never deletes the event**; marks retryable/unknown for recovery.
6. Caps in-flight records; never claims millions of records while blocked.

### Java Code Skeleton

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeoutException;

public final class SingleThreadedOutboxSender {
    public enum Outcome {
        PAUSED, BROKER_CONFIRMED, UNROUTABLE, NEEDS_RECONCILIATION
    }

    private final Channel publishChannel;
    private final BrokerBlockGate gate;
    private final Set<String> returnedIds = ConcurrentHashMap.newKeySet();

    public SingleThreadedOutboxSender(
            Channel channel, BrokerBlockGate gate) throws IOException {
        this.publishChannel = channel;
        this.gate = gate;
        publishChannel.confirmSelect();
        publishChannel.addReturnListener(
                (code, reason, exchange, key, properties, body) -> {
                    returnedIds.add(properties.getMessageId());
                });
    }

    // Only ONE thread calls this on the channel; one outstanding
    // publish at a time to keep correlation/timeouts simple.
    public Outcome sendOne(String eventId, byte[] jsonPayload)
            throws InterruptedException {
        if (!gate.mayStartPublishAttempt()) {
            return Outcome.PAUSED;
        }

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .deliveryMode(2)
                .contentType("application/json")
                .build();
        try {
            publishChannel.basicPublish(
                    "orders.events", "order.paid", true,
                    properties, jsonPayload);

            publishChannel.waitForConfirmsOrDie(5_000);
            if (returnedIds.remove(eventId)) {
                return Outcome.UNROUTABLE;
            }
            return Outcome.BROKER_CONFIRMED;
        } catch (IOException | TimeoutException failure) {
            // Never assume these attempts did not reach the broker.
            return Outcome.NEEDS_RECONCILIATION;
        }
    }
}
```

**Intentional design limits:** this skeleton illustrates **one publishing channel owned by one thread with at most one outstanding message**. `returnedIds` correlates via `eventId` within demo scope; production must guarantee **unique `eventId`s**, handle late callbacks after timeout, reset/retire ambiguous channels, and never reuse a channel after an uncertain outcome. Timeouts need not arrive with broker NACKs; the example maps them to `NEEDS_RECONCILIATION` to **avoid false-success claims**.

`sendOne` **does not write to the DB itself**. Callers must manage outbox transactions/leases and persist status per `Outcome`; if `BROKER_CONFIRMED` fails to save to DB, retries can duplicate deliveries, so consumers must be **idempotent**. On `PAUSED`, the relay should **release/preserve leases** per policy **without accumulating RAM records**. Never spin `while(true)` retries without sleep/backoff.

### Why Are Timeouts Still Needed When `BlockedListener` Exists?

A send begun **before** the block notification arrives can still hang. Network partitions, node restarts, unavailable quorums, or flow/TCP backpressure can also occur **without firing blocked callbacks**. Waiting for confirms with bounded deadlines and keeping durable records for retry is an independent safeguard.

## 10. High Throughput: Bounding Pending Publisher Confirms

Section 9's sequential sender is easy to understand but throughput-limited. Real systems typically use **asynchronous publisher confirms** with multiple messages in-flight. This **must enforce a finite window**, otherwise broker blocking causes outstanding maps/futures to grow forever.

### 10.1. In-Flight Window Model

```text
Outbox relay (durable records)
     |
     v
Semaphore(200 permits)  -> No permits: stop claiming/sending
     |
     v
publish(seqNo,eventId)  -> pending[seqNo] = eventId
     |
     +--- Broker basic.ack/nack(seqNo, multiple)
     |      |
     |      +--> Write outcome to durable outbox
     |      +--> Release exact permit for corresponding event
     |
     +--- Timeout / channel close
            |
            +--> Mark UNKNOWN, reconcile session/generation
            +--> Do not mass-republish inside callbacks
```

For example, capping **200 unconfirmed messages** does not mean the broker holds only 200 messages; it limits client-side **in-flight sends awaiting outcomes**. When payloads are large, enforce **total outstanding bytes** alongside message counts.

### 10.2. Be Careful with `multiple`

RabbitMQ can confirm multiple publishes with one ACK/NACK setting `multiple=true`. If the sequence map is:

```text
pending:
  seq=101 -> evt-a
  seq=102 -> evt-b
  seq=103 -> evt-c
  seq=104 -> evt-d

basic.ack(deliveryTag=103, multiple=true)
```

The application must settle **all outstanding sequences <= 103** on that publishing channel, not just `103`. Release **exactly one permit per item**; never double-release permits on late callbacks, channel reconnects, or duplicate handling.

### 10.3. Limits Are More Than One `inFlightCount` Variable

Production implementations must guard:

- **Atomic admission:** prevent concurrent publishing threads from breaching permit limits before incrementing counters.
- **Channel ownership:** never share one `Channel` carelessly across threads; if using multiple channels, keep separate sequence maps and generations per channel.
- **Durable outcomes:** require valid confirm/return results and handle DB write errors before deleting outbox events.
- **Late confirms:** callbacks arriving post-timeout must never double-release permits or overwrite newer retry attempts on a fresh channel generation.
- **Connection loss:** classify old-channel outstanding attempts as `UNKNOWN`/reconcile; never carry stale sequence numbers onto new channels.
- **Non-blocking callbacks:** never run slow DB I/O directly inside AMQP callbacks; offload DB updates through a **bounded** result executor/queue with recovery if persistence fails.

**Publisher confirm ACK does not prove consumer success**; even with huge queue backlogs, the broker can confirm valid publishes while downstream APIs lag. Throttling by **confirm latency** helps, yet is insufficient alone: monitor **message age, backlog, and business completion lag** as well.

## 11. Spring AMQP: Observing Blocked/Unblocked and Throttling `RabbitTemplate`

In Spring AMQP, publishers typically use `RabbitTemplate` backed by `CachingConnectionFactory`. You can subscribe to **connection blocked/unblocked application events** published by capable connections.

### 11.1. Receiving Spring Events Example

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class RabbitPublishAlarmState {
    private final AtomicBoolean blocked = new AtomicBoolean(false);

    @EventListener
    public void onBlocked(ConnectionBlockedEvent event) {
        blocked.set(true);
        // Update metric and signal outbox relay to pause.
        System.err.println("RabbitMQ publishing connection BLOCKED");
    }

    @EventListener
    public void onUnblocked(ConnectionUnblockedEvent event) {
        blocked.set(false);
        // Ramp up after verifying connectivity/metrics; no unbounded drain.
        System.out.println("RabbitMQ publishing connection UNBLOCKED");
    }

    public boolean brokerBlocked() {
        return blocked.get();
    }
}
```

Exact classes/events and emission behavior depend on **Spring AMQP version, ConnectionFactory implementation, and connection config**; check your project dependencies. This shows `@EventListener` usage and **does not** promise every flow-control, network, or connection issue emits the exact same event.

If an application uses **multiple ConnectionFactories**, one global `AtomicBoolean` cannot identify **which publisher connection** is blocked. Attach **connection/factory identity**, track per-path state, and ensure an `unblocked` on connection A doesn't mask an active `blocked` on connection B.

### 11.2. Configuring Confirms and Returns

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This snippet configures **publisher confirms/returns** only—**it does not turn on API or outbox-relay backpressure**. Verify properties against your Spring Boot/Spring AMQP version, especially with custom ConnectionFactories and multiple connections.

### 11.3. `RabbitTemplate` Sending with Correlation

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;
    private final RabbitPublishAlarmState alarmState;
    private final OutboxRepository outbox; // Custom business interface.

    public OrdersPublisher(
            RabbitTemplate template,
            RabbitPublishAlarmState alarmState,
            OutboxRepository outbox) {
        this.template = template;
        this.alarmState = alarmState;
        this.outbox = outbox;
    }

    public void trySendFromOutbox(String eventId, Object event) {
        // Record must already be durably persisted before reaching here.
        if (alarmState.brokerBlocked()) {
            outbox.defer(eventId, "rabbitmq-blocked");
            return;
        }

        CorrelationData cd = new CorrelationData(eventId);
        try {
            template.convertAndSend(
                    "orders.events",
                    "order.paid",
                    event,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    cd);
        } catch (RuntimeException ex) {
            outbox.markUnknown(eventId, ex);
            return;
        }

        cd.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                outbox.markUnknown(eventId, error);
            } else if (!confirm.isAck()) {
                outbox.markRetryable(eventId, "publisher-nack");
            } else if (cd.getReturned() != null) {
                outbox.markRoutingFailed(eventId);
            } else {
                outbox.markBrokerConfirmed(eventId);
            }
        });
    }
}
```

**Limits to address before production:**

1. `OutboxRepository` and `defer/mark...` are **unimplemented contracts**; this is **not** a runnable standalone class. DB updates must be durable, retried, error-handled, and never block callback threads long.
2. Send only when **permits/in-flight budget remain** and the outbox record holds a valid lease. This example lacks semaphores, leases, and a durable result executor.
3. `RabbitTemplate.convertAndSend` returning normally **does not prove broker confirmation**; only `CorrelationData`/confirm callbacks report that.
4. `ConnectionBlockedEvent` can arrive **after the gate check**. If the broker blocks mid-send, keep the outbox record retryable/unknown by deadline.
5. Confirm/return callbacks may arrive late or not before shutdown; never discard outbox records while futures remain unsettled.
6. If multiple retries of `eventId` overlap, track attempts/generations so stale callbacks never overwrite newer results. Use `eventId` for business identity and `attemptId` for correlation if needed.
7. `event` needs a valid converter/schema; never log sensitive raw payloads.

### 11.4. Listener Containers and Consumer ACKs Are Not Publisher Confirms

`@RabbitListener` on the consumer has its own **ACK mode and prefetch**. Spring's `AcknowledgeMode.AUTO` normally ACKs after listener success; it **differs** from AMQP `autoAck=true`. If consumers fall behind, adding publisher threads will not speed up business completion.

When an application both consumes messages and publishes new events:

```text
RabbitMQ input queue → Spring @RabbitListener → DB transaction
                                         |
                                         +→ outbox → RabbitTemplate → output exchange
```

If the publishing connection gets blocked, **sharing the same physical connection for consuming and publishing** can interfere with consumer ACKs/responses, risking circular stalls. Consider **separate publisher and consumer connections** per `CachingConnectionFactory`/framework capabilities; test on your deployed version.

Specifically, never ACK an input message **merely because output was enqueued in RAM**. If generating output is part of the business action, commit **DB changes + output outbox intent** before ACKing input, then let the relay publish output once the broker unblocks.

## 12. Separating Publishing Connections from Consuming Connections

This is a critical deadlock-mitigation pattern:

```mermaid
flowchart TB
    APP["Service consuming & publishing"] --> CC["Dedicated consumer connection"]
    APP --> PC["Dedicated publisher connection"]
    CC <-->|"deliver / consumer ACK"| IQ["Input queue"]
    PC -->|"publish + publisher confirms"| EX["Output exchange"]
    EX --> OQ["Output queue"]
    RM["Resource alarm"] -. "connection.blocked" .-> PC
```

**Dangerous scenario with a shared connection:**

1. Consumer receives `job-A` from input queue.
2. Handler must publish `result-A` before ACKing `job-A`.
3. RabbitMQ raises a resource alarm and blocks that connection because it is also publishing.
4. Publisher cannot get a confirm; handler stalls waiting.
5. Consumer hasn't ACKed `job-A`, leaving it unacked and preventing expected resource release.

Splitting connections **does not fix** every business deadlock, yet it gives consumer ACKs an independent operational path from blocked publishers. An even stronger pattern for critical outputs is a **durable outbox**: handler commits business result + outbox, ACKs input, and the relay publishes output once the alarm clears.

**Never open a new connection every time `connection.blocked` fires.** New connections can also be blocked by cluster-wide alarms, while multiplying sockets, Erlang processes, memory, and broker load. Separate **by role by design**, not by connection-churning to evade resource safeguards.

## 13. Transactional Outbox: Durable Work Source, **Not an Unbounded Dump**

When events originate in a **database transaction**, reducing message-loss risk means saving **business changes + outbox events** inside the same transaction. A separate relay forwards records from the outbox to RabbitMQ. If the broker blocks, the relay pauses while committed records stay safe in the DB for later delivery.

```mermaid
sequenceDiagram
    participant API as HTTP API
    participant DB as Orders DB + outbox
    participant RELAY as Outbox relay
    participant MQ as RabbitMQ
    API->>DB: Transaction: save order + event evt-42
    DB-->>API: Commit OK
    API-->>API: Return ACCEPTED per contract
    RELAY->>DB: Claim small batch with lease
    MQ-->>RELAY: connection.blocked
    RELAY->>RELAY: Pause sending/claiming new batches
    Note over DB: evt-42 remains pending send
    MQ-->>RELAY: connection.unblocked
    RELAY->>RELAY: Ramp up, acquire permits
    RELAY->>MQ: basic.publish(evt-42)
    MQ-->>RELAY: publisher confirm ACK
    RELAY->>DB: Mark broker-confirmed
```

### 13.1. Recommended Outbox States

| State | Meaning | When Broker Blocked |
| --- | --- | --- |
| `PENDING` | Committed publish intent | Retain; stop claiming when gate closed |
| `LEASED`/`IN_FLIGHT` | Relay claimed and preparing/sending | Finite lease; wait within budget |
| `BROKER_CONFIRMED` | Confirm ACK + valid routing outcome | Done retrying publish; awaits separate business processing |
| `RETRYABLE` | Needs retry per policy | Backoff; no hot retries while blocked |
| `UNKNOWN` | Timeout/connection loss; uncertain broker receipt | Reconcile or retry with same `eventId` and idempotent consumer |
| `ROUTING_FAILED` | Return/no route per contract | Alert topology; don't spam retries |
| `FAILED_FINAL` | Validation/business contract error needing intervention | Stop infinite auto-retries |

These states are **application design**, not built-in RabbitMQ states. With multiple relay replicas, use atomic claim/leases and deadlines to prevent simultaneous duplicate processing. A crashed relay can strand records in `LEASED`; lease expiry/recovery must let healthy instances reclaim them.

### 13.2. Outboxes Must Also Be Bounded

An unbounded outbox can fill the database during multi-hour broker blocks. Enforce:

- **Total capacity thresholds** on tables/partitions by row count and bytes.
- **Per-tenant, workload, or priority quotas** so one noisy client doesn't stall everyone else.
- **Max pending outbox age per SLA** with early alerts—*never auto-deleting* critical business records silently at SLA expiration.
- **Backpressure at transaction/admission time** when durable capacity runs out.
- **Planned retention for confirmed records**, keeping enough history for reconciliation/replay per policy.
- **Small, finite claim batches** with lease timeouts, job visibility, and retry backoff.
- **Security/PII layering** to avoid storing sensitive bodies longer than necessary; consider object storage references instead of huge embedded payloads.

### 13.3. A Setup That Looks Safe Yet Isn't

```text
HTTP 200 OK
   |
   +-- added event to ConcurrentLinkedQueue in heap
   |
   +-- RabbitMQ connection.blocked
   |
   +-- Pod killed by SIGKILL / OOM
   |
   +-- Every event in heap vanishes
```

Never equate **"queued in Java"** with **"durably persisted."** If an API promises intake of critical work, it must write to a DB/durable job store before returning success; if quotas are full and persistence cannot happen, reject transparently.

### 13.4. RabbitMQ Blocked Mid-Batch During Relay Processing

Do not mark an entire batch `FAILED` simply because a blocked event fired. Some messages may already have been received and confirmed, others not sent yet, and others still unresolved. Separate:

1. **Not yet called publish:** remains pending/leased, safe to retry.
2. **Published and received confirm ACK:** mark confirmed by ID.
3. **Published and received confirm NACK/return:** handle by error type; do not mark confirmed.
4. **Published, confirm missing due to blocked/disconnect:** mark `UNKNOWN` on timeout; retry idempotently rather than assuming broker never got it.

If a message is published **twice** during recovery, a queue can receive **two copies from two publish attempts**. Consumers must deduplicate by `eventId`/business key; publisher confirms **do not** provide end-to-end exactly-once.

## 14. Calculating Capacity and Allowed Accumulation Time

To avoid silently filling up, calculate **backlog growth rate** and **storage budgets**.

### 14.1. Backlog Growth Formula

Over an interval with relatively steady rates:

\[
\Delta Q \approx (\lambda_{\mathrm{in}}-\lambda_{\mathrm{out}})\times T
\]

Where:

- \(\lambda_{\mathrm{in}}\): work intake rate, messages/second.
- \(\lambda_{\mathrm{out}}\): rate work is validly processed/cleared from backlog, messages/second.
- \(T\): duration in seconds.
- If \(\lambda_{\mathrm{in}}\le\lambda_{\mathrm{out}}\), backlog does not grow under model assumptions; if the broker **is blocked**, publish rate to the broker drops near 0 and backlog shifts into the outbox/upstream.

Example:

```text
Source rate:              1,500 events/s
Relay throughput:           600 events/s
Backlog growth rate:        900 events/s
Over 30 seconds:         27,000 events
Average payload:           8 KiB/event
Bodies alone:             ~211 MiB
```

This is **not total storage to provision** because indexes, properties, retention, replication, overhead, retries, DB pages, WAL, compression, and payload variance add more. Measure **p95/p99 payload sizes**, bursts, and recovery throughput when sizing limits.

### 14.2. Recovery Speed After Broker Unblocks

Suppose ingress drops to **500 events/s**, while the relay safely pushes **1,000 events/s** and consumers/downstream handle it. **Net drain rate** is only ~**500 events/s**; draining 27,000 events to 0 takes at least ~**54 seconds** ideally, excluding retries or other bottlenecks.

If ingress stays **1,500 events/s** while true capacity is **1,000 events/s**, backlog **will never drain** just because `connection.unblocked` arrived. You must **reduce admission, increase end-to-end capacity, adjust retention/quotas intentionally**, or redesign the workflow.

### 14.3. Design Thresholds to Define

| Parameter | Question to Answer |
| --- | --- |
| `maxInFlightMessages` | How long can broker confirms stall before maps/futures fill? |
| `maxInFlightBytes` | If a 10 MiB message arrives, is a count limit still safe? |
| `maxOutboxBytes` | If the broker blocks for 15 minutes, how much DB disk remains? |
| `maxOutboxAge` | After how long does a queued request violate SLA? |
| `maxHttpRequestWait` | Should the API wait for broker unblock, or return 429/503/202? |
| `maxPublishConfirmWait` | When do attempts transition to `UNKNOWN`? |
| `maxDrainRateAfterUnblocked` | Does recovery avoid triggering a second alarm? |
| `maxRetriesAndBackoff` | Are retries protecting the broker during ongoing faults? |

Never pick these values by blind guesswork. **Load-test in a production-like environment**, measure the **slowest downstream**, and keep headroom for rolling deploys, node failovers, or maintenance.

### 14.4. Business-Driven Prioritization

Not every message shares the same policy:

- **Payments/orders:** prioritize durable outbox storage with quotas and alerts; never drop silently.
- **Non-critical notifications:** sampling/coalescing under high load may be acceptable if contracts permit.
- **Telemetry:** aggregate, cap size, or sample per policy, always tracking `dropped_count`.
- **Batch imports:** pause job fetching and resume later instead of dumping millions of tasks into a blocked broker.

Data preservation vs. dropping is a **business policy decision**—never leave it to `ArrayBlockingQueue.offer()` or RabbitMQ queue overflow by accident.

## 15. RabbitMQ Queue Limits, Retries, and Dead-Lettering Do **Not** Replace Admission Control

RabbitMQ enforces queue length/byte limits, overflow behavior, TTL, and dead-letter exchanges. They establish **broker-level resource boundaries** yet **do not reduce work the API already promised to accept**.

### 15.1. Queue `max-length` / Overflow

| Policy | What to Understand | Business Effect to Verify |
| --- | --- | --- |
| `max-length`, `max-length-bytes` | Caps message count or bytes per queue semantics | Queue can hold fewer messages than historically published |
| `drop-head` | Evicts oldest messages per policy on overflow | Risks losing critical work without alternative storage |
| `reject-publish` | Rejects publishes past limit per queue semantics | Publishers must handle confirms/NACKs and controlled retries |
| TTL | Messages expire before consumer pickup | Messages may vanish despite publisher ACK |
| DLX/DLQ | Routes messages on supported dead-letter triggers | Does not automatically guarantee every message lands in DLQ |

**Never raise queue max-length to "fix" `connection.blocked`** when the broker lacks disk/memory; that worsens resource usage. Expanding capacity requires measuring storage, drain speed, queue type, replication, and permitted data retention.

### 15.2. Retries Can Make Things Worse

This loop causes a **retry storm**:

```text
connection.blocked
   -> publisher timeout
   -> retry same message immediately
   -> open new connection/channel
   -> timeout again
   -> spawn 10 threads to retry
   -> pending requests and RAM grow forever
```

Proper reaction:

1. **Stop claiming new data** from outbox/source queues when the broker isn't ready.
2. Keep records durable and **retry with backoff and jitter**.
3. Cap concurrent attempts so replicas don't retry simultaneously.
4. Track `UNKNOWN`: messages may have reached the broker pre-timeout; idempotent consumers handle duplicates.
5. For prolonged faults, **escalate/alert** rather than infinitely scaling threads and connections.

### 15.3. DLQs Must Be Monitored and Operated

A durable DLQ holds failed messages, yet if nobody drains it, **the DLQ also grows backlog and consumes disk**. Set business-appropriate retention/limits, alert on **oldest message age** and count, and maintain a triage/redrive runbook.

Redriving a failed event from DLQ back to the original exchange can make **queues that already succeeded receive the event again**. Enforce idempotency or per-consumer-group retry routes; never treat queue-level DLQs as duplicate eliminators.

## 16. Monitoring and Alerting Before the Broker Blocks

**Do not wait for `connection.blocked` to discover overload.** That signal fires after the broker crosses a protective threshold. Track **backlog growth rate, confirm latency, resource consumption, and business outcomes** to throttle earlier.

### 16.1. Minimum Metric Suite

| Layer | Signal | Interpretation / What to Watch |
| --- | --- | --- |
| Connection | `publisher_connection_blocked` per connection | Connection currently blocked by broker |
| Connection | Continuous blocked duration, block/unblock counts | Prolonged alarms or frequent flapping |
| Broker node | Memory used/watermark, disk free/limit, active alarms | Broker nearing or breaching protective bounds |
| Broker node | Connections, channels, Erlang processes, CPU, I/O | Churn or resource scarcity |
| Exchange/queue | Publish rate, deliver rate, ACK rate | Does ingress exceed processing throughput? |
| Queue | `messages_ready`, `messages_unacknowledged`, oldest message age | Backlog and job latency |
| Quorum queue | Leader/members availability, quorum health, confirm latency | Replication and publish acceptance capacity |
| Publisher | In-flight confirms count/bytes, oldest unconfirmed age | Outstanding window stalling |
| Publisher | Confirm ACK/NACK rates, return count, timeout count | Publish outcome classification |
| API/relay | Admission rejected/deferred, in-memory buffer count/bytes | Is backpressure truly stopping upstream? |
| Outbox | Pending count/bytes, oldest pending age, leased/unknown records | Is work piling up in DB? |
| Retry | Retry attempts, next retry delay, retry storms | Spinning hot during broker errors? |
| Consumer | Actual consumer count, prefetch/unacked, handler latency/error rate | Downstream bottlenecks? |
| Business | End-to-end latency, SLA breaches, pending business tasks | Broker healthy, yet is business work finishing? |

Gather metrics from **RabbitMQ Management/Prometheus exporter, app instrumentation, and database/outbox** for your stack. Exact names vary by plugin/version; this table defines **concepts to measure**, not guarantees of exact native RabbitMQ metric names.

### 16.2. Application Metric and Log Example

```text
INFO publish-accepted eventId=evt-42 source=http outboxStatus=PENDING
WARN rabbitmq-blocked connection=orders-publisher-3
     reason="resource alarm" outboxPending=12400 inFlight=180
INFO publisher-gate-changed state=PAUSED maxInFlight=200
WARN admission-rejected source=http reason=outbox-quota-full
     statusCode=503 rejectedCount=320
INFO rabbitmq-unblocked connection=orders-publisher-3
INFO publisher-gate-changed state=RECOVERING rateLimit=100msgPerSec
INFO publish-confirm eventId=evt-42 outcome=ACK latencyMs=112
INFO publisher-gate-changed state=RUNNING rateLimit=500msgPerSec
```

Values and log lines are **illustrative**; log **IDs/correlations and aggregate metrics**, never raw payment payloads, tokens, passwords, or PII. In multi-tenant systems, avoid unbounded-cardinality Prometheus labels like `eventId` or `userId`.

### 16.3. Alert on Progress, Not Just Counts

Principles:

- Alert on **free disk / memory usage** before alarms trigger, based on burn rate and headroom.
- Alert if `blocked` lasts beyond thresholds or flaps abnormally.
- Alert when `oldest_outbox_age` or `oldest_queue_message_age` breaches SLOs; 5,000 messages may be fine at high throughput yet critical if oldest age is huge.
- Alert when ingress **persistently** outpaces processing and capacity will soon exhaust.
- Alert when consumer count = 0 on active queues, or ACK rate drops as ready age climbs.
- Alert on **business-completion lag**, because broker confirm ACK does not mean tasks finished.

Never automate pod restarts or queue purges on alert fires. Useful automation **throttles admission, pauses relays, escalates alerts, and links runbooks**, keeping destructive data actions human-controlled.

## 17. Runbook for `connection.blocked` in Production

When blocked fires, aim to **stabilize first**, preserve accepted data, diagnose the alarm, and recover within bounds.

### Step 1 — Identify Source and Scope

Gather:

- Block timestamp, broker node, app/pod/instance, client-provided connection name.
- Which publishing connections blocked? How many ConnectionFactories/vhosts/workloads affected?
- Pending publisher confirms count, any NACKs/returns/timeouts?
- RAM buffers, outbox pending bytes, oldest pending age, API 429/503 rates.
- RabbitMQ memory/disk alarms across **all relevant nodes** and queues with rising backlogs.
- Consumer counts, ACK throughput, DB/downstream latency, retries/DLQs.

**Never diagnose solely from the blocked callback's `reason` string.** Gather node metrics to distinguish memory alarms, disk alarms, queue/consumer bottlenecks, and cluster-wide effects.

### Step 2 — Relieve Pressure at the Source

1. Transition publishing gates to `PAUSED` or `DEGRADED` per policy.
2. Stop claiming new outbox batches; prevent outstanding maps from growing.
3. For incoming APIs, **throttle admission** or persist to outbox while quota remains; once full, return **transparent 429/503**.
4. Pause low-priority schedulers/batches or lower their rates.
5. Keep accepted events in durable storage; **never delete pending items just because confirms lag**.
6. Never flood connections/channels/threads or trigger hot retries.

### Step 3 — Inspect the Broker with Read-Only Commands

Example version-dependent commands for authorized operators:

```bash
# Node/cluster status and alarms.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms

# Check connections with blocked/flow state and vhost.
rabbitmqctl list_connections name state user vhost

# Queue backlog and consumers in vhost /orders.
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged

# Check channels and consumers as supported by version.
rabbitmqctl list_channels connection number consumer_count
```

Trailing `\` line continuations are POSIX shell style; in PowerShell, place each command on a single line. CLI field names vary by RabbitMQ version and permissions; check `rabbitmqctl help` on the running broker. These commands are **read-only** and do not modify queues/messages.

### Step 4 — Inspect Management UI and HTTP API

In RabbitMQ Management UI:

1. Check **Overview/Nodes** for memory/disk alarms and per-node resources.
2. Check **Connections** for states (`blocked`/`flow`/`running` per version).
3. Check **Queues and Streams** to locate queues with high oldest-message age/backlog/unacked.
4. Inspect **Consumers/Channels** and actual processing rates, not just queue depth.
5. Correlate application **publish/confirm/return** logs with broker metrics.

Example read-only HTTP Management API endpoints:

```http
GET /api/nodes
GET /api/connections
GET /api/queues/%2Forders
GET /api/queues/%2Forders/billing.jobs
```

`%2Forders` is URL-encoded vhost `/orders`. The HTTP API requires authorized accounts, TLS, and security controls; keep credentials out of shell history. **Never run purge/delete APIs in diagnostic runbooks**.

### Step 5 — Fix Root Cause by Category

| Evidence | Likely Cause | Controlled Remediation |
| --- | --- | --- |
| Memory alarm, huge queue backlog | Slow consumers, bursts, big messages, bad retention | Shed ingress, safely scale consumers, trim payloads |
| Disk alarm, low free disk | Quorum/stream logs, backlog, undersized disk | Check/expand storage or run approved retention cleanup |
| Consumer count = 0 | Consumers offline, missing queue, auth/channel error | Restore listeners/topology per owner; avoid accidental auto-delete |
| High `messages_unacknowledged` | Slow handlers, excessive prefetch, failing DB/API | Check DB/API, timeouts, ACK placement, prefetch |
| Slow publisher confirms without alarms | Disk I/O, queue throughput, quorum latency, flow control | Lower in-flight/rate, check I/O/leader/quorum |
| Multiple replicas hot-retrying | Missing backoff/jitter/circuit breakers | Close admission, stop retry storm, cap attempts |
| Connection blocked and consumer ACKs stuck | Shared publish/consume connection, dependency deadlock | Separate connections by role, use outbox, drain valid inputs |
| Cluster-wide alarm | One node under resource pressure affects whole cluster | Investigate **every node**; don't switch connections to dodge |

Never "fix disk full" by deleting RabbitMQ storage files directly: it can corrupt queue/quorum state. Never raise watermarks recklessly past actual memory/volumes. When expanding resources, check queue type, replication factor, headroom, and maintenance plans.

### Step 6 — Recover and Ramp Up After `connection.unblocked`

1. Verify alarms genuinely cleared on all relevant nodes and connections are healthy.
2. Check **confirm latency, in-flight count, queue ready/unacked, and consumer ACK rate**.
3. Reopen relays at a **low initial rate**, bounded by semaphores/byte budgets.
4. Step up rates incrementally while broker/consumers/downstream stay stable; apply hysteresis/cooldown if blocking recurs.
5. Verify outbox age/backlog **actually shrinks**, not just publisher throughput rising.
6. Keep API quotas enforced so new backlog doesn't grow faster than drain speed.
7. Reconcile `UNKNOWN` records; idempotent consumers handle replays safely without assuming messages weren't sent.

**Never treat `unblocked` as a lone signal to unleash unbounded publishers.** If disk just freed up while consumers are still slow, a recovery burst will push the broker right back into alarm.

### Step 7 — Post-Incident Review

Document **root cause** (memory/disk, message size, missing consumers, retries, bug, lost quorum...), blocked duration, rejected API calls, pending/unknown event counts, drain duration, business impact, and prevention steps. Close an incident only once **job latency and business processing** return within SLA—not merely when the connection icon turns green.

## 18. Kubernetes, Rolling Deploys, and Shutdown While Publishers Are Blocked

In Kubernetes, a Pod can receive `SIGTERM` right while RabbitMQ is blocked. If shutdown waits indefinitely for all publisher confirms, the Pod can exceed `terminationGracePeriodSeconds` and get force-killed. Conversely, closing connections instantly leaves unconfirmed publishes ambiguous.

### 18.1. Time-Bounded Shutdown Sequence

```mermaid
flowchart TD
    A["SIGTERM / rolling deploy"] --> B["Set STOPPING, readiness=false"]
    B --> C["Stop HTTP/job intake and stop claiming new outbox"]
    C --> D["Let in-flight handlers commit DB/outbox"]
    D --> E["Await in-flight confirms within remaining deadline"]
    E --> F{"All settled?"}
    F -->|Yes| G["Save ACK/NACK/returns"]
    F -->|No, deadline expired| H["Keep UNKNOWN/PENDING records in outbox"]
    G --> I["Close publisher channel/connection"]
    H --> I
    I --> J["Close consumer connection/resources per lifecycle"]
```

**Do not equate** "connection closed cleanly" with "every message durably saved by broker." What matters is having **confirm outcomes** or **durable work preservation** for recovery. During prolonged `connection.blocked`, a clean shutdown may simply mean **halting intake, keeping all pending work in the outbox, and exiting** before the deadline.

### 18.2. Grace Period Is a Shared Budget

Example:

```yaml
# PodSpec excerpt inside a Deployment, not a full manifest.
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: example/orders-api:stable
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

`45` seconds is an **illustrative budget** covering traffic draining, request drain, relay shutdown, confirm waits, resource close, and safety margin. If the broker stays blocked throughout, confirms cannot finish in time; **outbox and idempotency** become your primary recovery guarantee.

When using a `preStop` hook, hook time **consumes the same grace period**. Avoid long `preStop` sleeps leaving Java only a few seconds to shut down. In apps that both consume and publish, stop taking new deliveries, let active handlers **commit output intent to outbox**, ACK valid inputs, and then stop publisher relays—never close publishers before running handlers preserve outputs.

### 18.3. Readiness and Liveness Must Mean Different Things

| Signal | When RabbitMQ Is Blocked | Purpose |
| --- | --- | --- |
| Liveness | Should not automatically fail if process and supervisor are healthy | Avoid restart storms while broker lacks resources |
| Readiness | Can fail/shed work intake when out of capacity | Prevent accepting more unprocessable load |
| Business readiness | Based on outbox lag, queue age, and SLAs | Avoid claiming full health just because TCP is open |

**Restarting Pods does not cure broker resource alarms**; mass restarts create connection churn, simultaneous recoveries, and harder incident diagnosis.

## 19. Scenario Matrix: What to Keep, What to Stop, and How to Recover

| Scenario | New Send Handling | In-Flight Publishes | Recovery Condition |
| --- | --- | --- | --- |
| `connection.blocked` from disk alarm | Pause relay; API 503 or quota-bounded outbox | Wait confirms up to deadline; mark `UNKNOWN` if needed | Disk alarm clears, ramp up |
| `connection.blocked` from memory alarm | Throttle upstream; don't open extra connections | Classify each confirm/return | Safe memory, steady consumer throughput |
| Connection in `flow` without blocked | Throttle based on latency/backlog | Confirms may lag; enforce limits | Steady throughput and latency |
| TCP/network congestion without callbacks | Finite in-flight window/timeouts | May become `UNKNOWN` | Connectivity restored, idempotent retries |
| Publisher NACK | No hot retries | Event lacked confirm ACK | Backoff, inspect queue/alarms |
| Publisher confirm timeout | Stop growing pending | **Uncertain if broker received it** | Reconcile/replay with same `eventId` |
| Broker unblocked with huge outbox | Reopen relay at low rate; no flood drain | Continue bounded batches with permits | Outbox age drops, consumers stable |
| Consumers offline, broker not yet in alarm | Throttle proactively by backlog/SLA | Confirms may still ACK | Consumers return, backlog drains |
| Queue hits max-length/overflow | Don't treat ACK as business completion | May reject/drop per policy | Fix capacity/policy, replay if contract needs |
| One cluster node alarms, publishers on another | Don't open connections to evade | Subject to cluster-wide alarm | Fix originating node |
| Quorum queue lacks quorum | Pause/rate limit, don't destroy queue | Confirms may lag/time out | Quorum/leader returns |
| Pod `SIGTERM` while broker blocked | Stop admission, stop batch claims | Persist `UNKNOWN`/`PENDING` durably | New replica resumes by lease/retry |
| API keeps accepting into unbounded RAM | **Stop immediately and fix admission** | RAM buffers lost on crash | Bounded queues + durable outbox/429/503 |
| Consumer reads input and must publish output | Stop new input; commit DB + output outbox | Output waits for broker | Separate connections + relay |

**General rule:** nobody can recover an event stored solely in OOM-killed RAM with no backup. Reliable architectures establish the **durable commitment point** before APIs report success.

## 20. Hands-On Verification Exercises for Backpressure

**Safety scope:** perform all exercises on **development/test RabbitMQ or an isolated quota-bounded broker container**, test vhost, and synthetic data. Never deliberately fill disks, exhaust RAM, or kill quorums on production brokers/clusters. Without a safe lab broker for alarms, **mock blocked/unblocked on a coordinator** to test admission/backpressure logic, then validate on an authorized integration environment.

### Exercise 1 — Observing `BlockedListener`

1. Use Java client to open a named **publishing connection** and register `BlockedListener` before sending traffic.
2. Enable publisher confirms and monitor in-flight/confirm latency.
3. On an isolated lab broker, trigger a resource alarm using an approved test method **without exhausting shared resources**.
4. Observe `handleBlocked(reason)` and gate transition to `PAUSED`.
5. Attempt sending a new event: the relay must **not emit new batches** or grow RAM jobs unboundedly.
6. Clear the lab alarm and observe `handleUnblocked()`.
7. Verify the relay resumes at a **small rate limit** rather than dumping the backlog.

**PASS:** blocked listener recorded, new intake throttled/paused, in-flight count/bytes stay within bounds, relay ramps up after unblocked.

### Exercise 2 — Bounded Queue When Downstream Stalls

1. Create an `ArrayBlockingQueue` of capacity 50 and a publisher worker simulating broker block via a test gate.
2. Send 200 test requests through admission.
3. Count **accepted/rejected**; never use an unbounded `LinkedBlockingQueue`.
4. Confirm heap stops growing with new requests once 50 items are reached.
5. Add body size and total byte limits to cover large payloads.
6. Define when to return 429/503 vs. 202.

**PASS:** item count and total bytes stay within budget; excess requests are explicitly rejected or persisted durably. Never report "accepted" solely from heap `offer()`.

### Exercise 3 — Outbox Preserves Work While RabbitMQ Is Blocked

1. Create a test database with an outbox table holding `evt-1` through `evt-100`.
2. Configure the relay to claim batch size 10 with lease timeouts.
3. When the blocked gate activates, the relay stops claiming batches; records stay validly `PENDING`/`LEASED`.
4. Simulate a relay crash while blocked.
5. Start another relay after lease expiry; unblock the broker and continue publishing.
6. Reconcile publisher-confirmed IDs against DB records and business effects.

**PASS:** zero committed events lost; retries preserve `eventId`; idempotent consumer handles any pre-crash duplicate publishes.

### Exercise 4 — Lost Publisher Confirm Differs from Broker NACK

1. Publish a persistent message to a test durable queue with a fixed `eventId`.
2. Simulate connection close or timeout before the client sees confirm.
3. Record outbox state `UNKNOWN`, never conclusively `FAILED`.
4. After reconnecting, retry with backoff and inspect IDs at the consumer.
5. Reconcile publish attempts and prove duplicate business effects are prevented by idempotency.

**PASS:** no hot retry loops and no deleted records on uncertain confirms; final state verified independently at the consumer.

### Exercise 5 — Slow Flow Control/TCP Without Blocked Callbacks

1. In test, throttle downstream controllably and emit a bounded batch.
2. Observe confirm latency, in-flight size, queue age, and `flow` state if reported by the broker.
3. Do not require `connection.blocked`; even **without** callbacks, the controller must shed load when metrics cross thresholds.
4. Temporarily disable metric-based throttling in simulation to compare memory/in-flight growth.
5. Re-enable metric-based gating and verify stability.

**PASS:** proactive backpressure works **even without** `BlockedListener` events.

### Exercise 6 — Shared Connection and Deadlock Risk

1. Build a lab service consuming `input.jobs` and publishing `output.events`.
2. Have the handler require creating output before ACKing input.
3. Test a shared connection under simulated publisher block; measure handler confirm waits and Unacked counts.
4. Switch to **separate publisher and consumer connections**.
5. Refactor to `DB change + output outbox` then ACK input; relay sends output after unblock.
6. Compare shutdown, ACK, and backlog behavior.

**PASS:** handlers never block indefinitely on output sends during broker blocks; output intent is preserved in the outbox.

### Exercise 7 — Spring AMQP `ConnectionBlockedEvent`

1. Write a Spring Boot test with `RabbitTemplate`, correlated confirms, and `RabbitPublishAlarmState`.
2. Verify `@EventListener` receives blocked/unblocked when supported on a lab broker, or drive gate logic via controlled test events.
3. While blocked, `OrdersPublisher.trySendFromOutbox` sends no new batches.
4. Test multiple `ConnectionFactory` beans; evaluate whether a single global boolean accurately reflects the active publishing connection.
5. Once unblocked, allow outbox relay to run only under quotas/rate limits.

**PASS:** blocked events match scope and lifecycle, no unbounded publishers spawned, correlation futures tracked with timeouts.

### Exercise 8 — Queue Overflow and Retry Policy

1. Create a test queue with valid max-length/overflow policies and pause consumers.
2. Publish messages with event IDs and publisher confirms.
3. Observe policy behavior: reject/drop/dead-letter per queue type and config.
4. Check actual DLQ/bindings/retention.
5. Never retry all rejected messages simultaneously; add backoff and throttle admission as queue age rises.
6. Compare against simply raising queue capacity without raising consumer throughput.

**PASS:** app respects overflow semantics, never claims "broker ACK = business completed," and avoids unbounded client accumulation.

### Exercise 9 — Outbox Quota and HTTP Semantics

1. In a test DB, cap outbox capacity at a small reproducible threshold.
2. While broker is blocked and outbox has room, API commits and returns `202 Accepted` with a lookup ID.
3. Once outbox hits quota, API returns `429` or `503` per cause and policy.
4. Verify rejected requests **never** appear as `ACCEPTED`.
5. Simulate Pod restart and verify committed requests still retry.

**PASS:** no "fake success" when RAM or DB is full; every accepted event has durable recovery backing.

### Exercise 10 — Ramp-Up After Alarm Clears

1. Seed 5,000 test outbox records with distinct event IDs.
2. Simulate prolonged blocking to build backlog, then trigger unblock.
3. Use a rate limiter stepping 50 → 100 → 200 messages/second while confirm latency and consumer lag meet SLOs.
4. If latency crosses thresholds, reduce rate or fall back to `DEGRADED/PAUSED`.
5. Measure oldest pending age dropping and business completion counts.
6. Test multiple relay replicas with jitter/capacity sharing so they don't surge simultaneously.

**PASS:** backlog drains within system capacity, no repeated blocked–unblocked oscillation from recovery bursts, permits never exceed limits.

### Post-Test Verification Table

| Criterion | How to Verify |
| --- | --- |
| Blocked observed accurately | Java callbacks/Spring events, node alarm metrics |
| No unbounded RAM intake | Queue count/bytes and heap stabilize at limit |
| No false accepted responses | HTTP responses match DB/outbox commits |
| No claiming/sending while paused | Outbox lease/publish attempt metrics |
| Bounded in-flight confirms | Map size, permits, oldest unconfirmed |
| Timeouts classified properly | `UNKNOWN`/reconciliation instead of "definitely failed" |
| No retry storms | Backoff/jitter and attempt rates |
| Zero lost business output | Outbox replay + idempotent consumers |
| Ramp-up after unblocked | Publish rate steps up gradually; queue age/lag drops |
| Shutdown within budget | Measured deadline; pending records remain durable |

## 21. Security, Permissions, and Operational Boundaries Under Broker Overload

Resource alarms are **broker safety controls**, not bugs for apps to circumvent. Raising watermarks, deleting queues, or spawning many publishing connections can disrupt **other services sharing the cluster**.

### 21.1. Least Privilege

- Publishers need appropriate **write** access to target exchanges, connection, and vhost permissions; never grant broad **configure/delete** permissions just to publish.
- Consumers need appropriate **read** permissions on queues; if not the topology owner, never auto-create/delete queues during recovery loops.
- Topology management services and privileged ops accounts must stay separate with audited changes.
- Protect APIs/debug dashboards with TLS and authN/authZ, never exposing full connection names, payloads, token-bearing headers, or private data.
- On shared RabbitMQ clusters, enforce **per-tenant/workload quotas/priorities** at the application layer and resource policies so one workload cannot continually push all peer publishers into `blocked`.

### 21.2. Never Fix Disk Alarms with Reckless Data Deletion

When disk fills, deleting DLQs, purging ready messages, or deleting queue files directly can look tempting. However:

1. DLQs may contain unresolved business work.
2. Quorum queues maintain replication/log metadata requiring broker-managed consistency.
3. Deleting filesystem files can corrupt broker state beyond recovery.
4. Previously publisher-confirmed data may still be needed for incident resolution.

If cleanup/retention is unavoidable, go through the **topology/data owner** with impacted counts, retention windows, backups/replays, and recovery plans. Never let a `connection.blocked` event auto-trigger purges or deletes.

### 21.3. Minimize Sensitive Data During Long Backlogs

During prolonged RabbitMQ blocks, outboxes retain data longer than normal. Avoid embedding access tokens or sensitive payment details directly in message bodies when **references/tokenization** work instead. Define retention, encryption at rest, read permissions, privacy rules, and expiry cleanup per contract.

The claim-check pattern (large payloads in object storage, reference in message) relieves **message size** pressure, yet adds requirements around **reference lifetimes, security, access control, consistency, retries, and cleanup**. It does not replace admission control or quotas.

## 22. Common Mistakes Handling `connection.blocked`

| Mistake | Why Is It Dangerous? | Alternative |
| --- | --- | --- |
| On `blocked`, connect to another node | Cluster alarms apply broadly; extra connections add overhead | Fix underlying alarm and shed load |
| Call `while(blocked) Thread.sleep(...)` inside callback | Blocks callback thread, stalling other events | Keep callbacks strictly to state/metric updates |
| Stop publishing yet keep queuing into unbounded RAM | Shifts backlog from broker to heap, causing OOM | Admission quotas, bounded queues, durable outbox |
| Leave confirm-awaiting `CompletableFuture`s unbounded | Futures/maps grow indefinitely when broker slows | In-flight permits and byte budgets |
| Retry all timeouts immediately | Confirm may be lost while broker accepted message | `UNKNOWN`, backoff, idempotent retries |
| Treat `unblocked` as infinite capacity | Consumers, disk, or quorum may still be bottlenecks | Ramp up based on confirm lag + queue age |
| Monitor only blocked events | Misses flow/TCP and pre-alarm bottlenecks | Track latency, backlog, DB, broker metrics |
| Raise watermarks just to clear `blocked` | Increases OOM or disk-full danger | Measure memory/disk, fix load and true capacity |
| Share connection for consume+publish and wait for output confirm before input ACK | Deadlock risk when publishing blocks | Separate connections and transactional outbox |
| Treat publisher ACK as business completed | Consumers may be offline or erroring | Separate business completion event/status |
| Enable `autoAck=true` so queues drain faster | Broker loses redelivery if handler crashes | ACK after processing or durable handoff |
| Purge/delete queues on disk alarm | Loses unprocessed messages and disrupts peers | Owner approval, retention/backup/replay |
| Infinite outbox retention because "DB is huge" | Database can run out of disk/WAL, breaking everything | Quotas, alerts, upstream backpressure |
| Omit TTL on relay leases | Records stay `IN_FLIGHT` forever after crash | Lease expiry + recovery |
| Use `eventId` as a metric label | Cardinality explosion, blows up monitoring memory | Log correlation and aggregate metrics |
| Restart every pod when readiness fails | Restart storm worsens broker connection churn | Alerting, rate control, fix broker first |
| Wait forever for confirms on `SIGTERM` | Force-killed, losing in-RAM in-flight state | Bounded drain + durable `UNKNOWN`/outbox |
| Omit body size limits | A few huge messages blow the budget | Body size caps, byte budgets, claim-check |
| Use message `max-length` as admission policy | Accepted API work gets silently dropped in queue | Enforce admission bounds and clear data policies |
| Confuse broker blocks with auth failures | Endless retries on wrong vhost/permissions | Classify resource/network/protocol/config errors |

## 23. Review Questions

1. **What is `connection.blocked`?** Which broker resource issues typically trigger it? Does it prove earlier publishes failed?
2. **Does `connection.unblocked` mean "publish infinitely"?** Why ramp up instead of draining the whole outbox at once?
3. Distinguish **resource alarms**, **internal flow control**, **TCP backpressure**, and **consumer prefetch** by direction of effect.
4. A service pauses `basicPublish` when blocked yet accepts 50,000 requests/second into an unbounded `LinkedBlockingQueue`. Why is this **not backpressure**?
5. With 1,500 events/s ingress, 600 events/s processing, and 30 seconds overload, how much backlog grows? Why are body bytes alone insufficient for memory/disk sizing?
6. An outbox has capacity for 1,000 records, while RabbitMQ blocks for an hour. Should the API keep returning `202 Accepted` once the outbox fills?
7. With confirms on, connection blocks while an earlier `basicPublish` lacks ACK/NACK. Can you mark that event definitively failed?
8. Why does separating physical publishing and consuming connections reduce deadlocks when handlers both consume and publish?
9. A consumer commits DB changes yet loses the input ACK before broker receipt. Why is idempotency needed, and how does it relate to resource alarms?
10. Should Java `BlockedListener.handleBlocked` sleep, open new connections, or query the DB inside the callback?
11. In Spring AMQP, is `ConnectionBlockedEvent` enough to detect all slow publishing? What other metrics are needed?
12. Why bound both **count and bytes** of confirm-pending messages? Is `Semaphore(200)` enough for huge payloads?
13. When one cluster node hits a disk alarm while publishers connect to a peer node, can DNS/connection rotation dodge the alarm?
14. A durable queue has TTL and max-length; publisher gets confirm ACK. Why might the message still never be processed?
15. How does outbox state `UNKNOWN` differ from `PENDING`? Which ID must stay stable on replay?
16. If `connection.unblocked` arrives after a network flap, can that callback settle outstanding publisher confirms?
17. When a Pod gets `SIGTERM` while blocked, how does it exit within its grace period without losing durably accepted work?
18. A DLQ receives failing messages continuously with no consumer. Can it become a source of disk alarms? What metrics/retention are needed?
19. Why is `messages_ready=0` insufficient to prove broker/consumers recovered after unblocking?
20. When closing an incident, what **business** criteria must pass beyond "connection running" and "alarms clear"?

**Suggested answers:** (1) memory/disk resource alarm, draws no conclusion on prior publishes; (2) no, ramp up within capacity; (3) block publishers, internal/TCP throttling, and consumer outstanding; (4) heap still grows infinitely; (5) 27,000 events, plus overhead/replication; (6) no, reject/defer per policy; (7) no, `UNKNOWN` outcome; (8) avoids ACKing on blocked connection and uses outbox; (9) redeliveries can duplicate effects; (10) no, keep callbacks brief; (11) no, need confirms/queue age/resource metrics; (12) still need max bytes/payload caps; (13) unreliable; (14) retention/overflow/early ACK; (15) sent yet receipt unknown, keep `eventId`; (16) no, confirms still require settlement; (17) bounded drain and outbox; (18) yes, track DLQ backlog/oldest age; (19) unacked/TTL/DLQ/broken ACKs may exist; (20) backlog/oldest age and business completion SLOs restored.

## 24. Production Readiness Checklist

| Question | Acceptance Criterion |
| --- | --- |
| Distinguish resource alarms, flow, TCP, and slow confirms? | Separate metrics and reactions exist |
| Java client/Spring observes blocked/unblocked? | Listeners/events attached to exact publishing connections |
| Blocked callback brief with no heavy I/O? | Only updates state/metrics/signals |
| Admission stops work intake when capacity full? | Returns 429/503 or quota-bounded durable outbox |
| RAM buffers bounded by **count and bytes**? | No unbounded queues or future lists |
| Outbox has quotas, max age, and alerts? | Cannot exhaust DB resources |
| `202 Accepted` backed by durable commit? | Not merely RAM enqueue |
| Relay uses leases, batch sizes, and retry backoff? | Recovers cleanly after crashes |
| Publisher confirms have in-flight caps and timeouts? | Both message count and bytes bounded |
| Distinguishes ACK, NACK, RETURN, UNKNOWN? | Never treats timeouts as guaranteed unsent |
| Consumers idempotent by event ID? | Tolerates retries and duplicates |
| Publish/consume connections separated in same service? | Separated or proven deadlock-free |
| Node memory/disk/alarm metrics tracked? | Early alerts configured |
| Queue age, ready/unacked, consumer ACK rates tracked? | Sheds load before alarms hit |
| Quorum queue leader/members health monitored? | Rate-limited within quorum capacity |
| Queue overflow/TTL/DLQ business-approved? | No surprise dropping of critical messages |
| Unblocked uses rate ramp-up/hysteresis? | Avoids restart floods |
| `SIGTERM` uses bounded drain and durable pending state? | Tested under load and blocked state |
| Never auto-purges/deletes to clear resource alarms? | Clear runbooks and scoped permissions |
| Tested blocked, callback-less flow, confirm timeouts? | Verified in isolated test environment |
| **Business completion** SLO tracked beyond publish rate? | End-to-end backlog visibility exists |

## 25. Summary

**`connection.blocked` signals RabbitMQ is protecting its resources by halting a publishing connection**, typically due to memory/disk alarms. It differs from internal flow control, TCP backpressure, publisher confirm timeouts, and consumer prefetch. Registering Java's `BlockedListener` or subscribing to Spring AMQP blocked/unblocked events helps applications react quickly, yet **never replaces proactive load limiting**.

To prevent unbounded data accumulation, combine **admission gates, count/byte-bounded buffers, quota-bounded durable outboxes, in-flight confirm caps, timeouts, backoff/jitter, separate publisher/consumer connections, metrics, and age-based backlog alerts**. When blocked, throttle/close intake and safeguard accepted work; when unblocked, **ramp up within actual processing capacity** rather than dumping backlogs en masse. Keep `eventId` stable and consumers idempotent to handle ambiguous publish outcomes cleanly.

The ultimate goal is not "hiding `connection.blocked` logs," but **protecting the broker, application, and database from overload**, never accepting promises beyond durable capacity, and recovering business work without uncontrolled duplicates or loss.

### References

- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms and effects on publishing connections.
- [RabbitMQ – Flow Control](https://www.rabbitmq.com/docs/flow-control): internal backpressure, connection `flow`, and throttling layers.
- [RabbitMQ – Connection Blocked Notifications](https://www.rabbitmq.com/docs/connection-blocked): `connection.blocked` / `connection.unblocked`.
- [RabbitMQ – Connections](https://www.rabbitmq.com/docs/connections): connection lifecycle, blocked states, and connection management.
- [RabbitMQ – Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): two-stage ACK/NACK and limits of publisher confirms.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, quorum availability, and publish confirms.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue capacity, ready/unacked, and queue lifecycles.
- [RabbitMQ – Time-to-Live](https://www.rabbitmq.com/docs/ttl): expiration and retention.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and failure handling.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): monitoring and observing brokers/queues.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java channels/connections, listeners, and confirms.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing template and correlated confirms/returns.
- [Spring AMQP – Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection factories and publish/consume resources.
- [Kubernetes – Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination grace periods and Pod lifecycles.
