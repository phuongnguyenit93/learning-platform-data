# Memory and Disk Alarms and Their Impact on Publishers in RabbitMQ

## 1. Context and Objectives

Order Service sends thousands of `order.created` events per second via RabbitMQ. When Inventory/Billing slows down, messages pile up in queues. One RabbitMQ node hits its RAM threshold; another nearly runs out of disk space. Publishers notice `basicPublish(...)` slowing down, publisher confirms arriving late, and connections even reporting `blocked`.

RabbitMQ is applying **backpressure**—slowing or pausing publication intake to prevent OOM or disk exhaustion. This is self-protection, not an exchange/routing key bug or a consumer ACK error.

This lesson belongs to the **Flow Control** chapter of the RabbitMQ module, integrating exchanges, queues, bindings, routing, Java Client or Spring AMQP, publisher confirms, consumer acknowledgements, retries/DLX, quorum queues, load limits, security, and cluster operations.

After this lesson, you will:

1. Distinguish **memory alarms**, **disk alarms**, transient `flow`, and `blocked`.
2. Understand why one resource-starved node can block publishers across **the entire cluster**.
3. Know that the broker **stops reading from publishing connections** rather than auto-sending NACKs for every pending message.
4. Intentionally configure `vm_memory_high_watermark` and `disk_free_limit` thresholds.
5. Monitor `connection.blocked`/`connection.unblocked` using Java Client and Spring AMQP events.
6. Bound in-flight publisher attempts, handle timeouts/`UNKNOWN`, keep messages in a durable outbox, and prevent duplicates.
7. Inspect RabbitMQ CLI/Management UI/metrics and practice triggering a memory alarm **safely on a lab broker**.
8. Diagnose real incidents without worsening resource exhaustion.

> **Core point:** Alarms are **broker emergency brakes**, not capacity-expansion tools. Publishers remain responsible for confirming publishes, persisting unsent events, and throttling emission rates.

## 2. Where Do Alarms Sit in the Message Path?

~~~mermaid
flowchart LR
    APP["Publisher application"] -->|"AMQP publish"| PC["Publishing connection"]
    PC --> X["Exchange"]
    X --> Q["Classic / quorum queue"]
    Q --> CC["Consumer-only connection"]
    CC --> DB["Downstream DB / API"]
    CC -.->|"ACK delivery"| Q
    Q -.->|"publisher confirm"| APP
    RES["Broker memory/disk monitors"] -->|"Alarm: pause read"| PC
~~~

Three distinct control types exist:

| Type | Question | Mechanism |
| --- | --- | --- |
| **Resource protection** | Have broker RAM/disk hit safety limits? | Memory/disk alarms |
| **Rate adaptation** | Are publishers outpacing queues/replicas? | Transient flow control |
| **Reliability** | Which messages did the broker take responsibility for? | Publisher confirms, mandatory returns, outbox |

A queue can exist and route validly while the broker refuses to read further publications due to an alarm. Conversely, with zero alarms, publishers can still experience `flow` if a target queue is too slow.

## 3. What Is a Memory Alarm?

RabbitMQ monitors node memory and triggers an alarm when its memory footprint exceeds `vm_memory_high_watermark`.

Per current RabbitMQ 4.x documentation:

- Default threshold is roughly **60% of RAM detected by RabbitMQ as available** (`0.6`).
- Can be set as **relative** or **absolute**.
- While the alarm is active, the broker blocks publishing connections.
- Once memory pressure drops sufficiently to clear the alarm, publishers can be unblocked.
- The watermark is **not a hard cap**: memory usage can still rise above it, so leave headroom for Erlang/OS and containers.

### 3.1. Calculation Example

If RabbitMQ detects `8 GiB` of RAM and uses `0.6`:

\[
8 \times 0.6 = 4.8\ \text{GiB}
\]

This is the alarm threshold for the **RabbitMQ node's** footprint, not remaining space inside an individual queue. Disk writes, replication, Erlang processes, and OS overhead can still consume additional RAM.

### 3.2. Sources of Memory Growth

- Queue backlogs, message bodies, and metadata.
- Unacknowledged messages and high consumer prefetch.
- Very large numbers of connections, channels, queues, and consumers.
- Quorum queues and replication metadata.
- Publishers sending large bodies at high rates.
- Slow consumers or congested downstream databases.
- Excessive retries/DLQs or uncleaned dynamic queues.

Even when the broker pages messages to disk, the runtime still requires RAM to operate. No storage configuration makes memory alarms impossible.

### 3.3. Docker and Kubernetes

Inside containers, how the broker detects memory limits from cgroups varies by runtime/OS/version. RabbitMQ documentation recommends **absolute watermarks** in containerized environments for predictability.

For example, a container capped at `2 GiB` needs a watermark comfortably below that limit to leave room for overhead; **never copy a generic ratio** without measuring peaks, page cache, and actual OOM behavior.

## 4. How Does a Disk Alarm Differ from a Memory Alarm?

A disk alarm triggers when **free space** on the partition holding the broker's data directory drops below `disk_free_limit`.

| Aspect | Memory Alarm | Disk Alarm |
| --- | --- | --- |
| Threshold comparison | **Used** memory exceeds high watermark | **Free** disk drops below low watermark |
| Setting | `vm_memory_high_watermark` | `disk_free_limit` |
| Purpose | Reduce broker OOM-kill risk | Reduce disk-full and write-failure risk |
| Broker reaction | Blocks publisher connections | Blocks publisher connections |
| How to clear | Reduce memory pressure or scale capacity | Free/expand disk space, drain backlog |
| Cluster scope | Cluster-wide | Cluster-wide |

Per RabbitMQ docs, the **default disk free limit is 50 MB**. This is usually far too low for message-heavy production: the broker can write rapidly between disk checks and still hit disk-full before the alarm protects it.

### 4.1. Sizing Headroom for Write Traffic

Suppose backlog can grow at `200 MiB/s` during a burst, and the system needs at least `30 seconds` to receive alerts and shed load:

\[
200\ \text{MiB/s} \times 30\ \text{s} = 6000\ \text{MiB}
\]

`6000 MiB` illustrates only burst growth, **before** WAL, compaction, replication, logs, OS overhead, or recovery costs. Choose `disk_free_limit` from real metrics, never blindly from the default.

### 4.2. The Disk Monitor Cannot Prevent Every Disk-Full Failure

RabbitMQ checks disk periodically, polling faster near the limit. Yet messages may still be buffered or other processes may write to the data volume. Alarms **reduce the probability** of disk-full, without offering an absolute guarantee.

Monitor the **volume hosting RabbitMQ data**, not just the container host's root partition. In Kubernetes, that is usually the PersistentVolume mounted at the data directory.

### 4.3. Transient Messages Can Also Consume Disk

Never assume transient messages never touch disk. RabbitMQ can page data under memory pressure; thus the broker still needs disk headroom even when publishers emit transient messages.

## 5. Why Does an Alarm on One Node Block the Whole Cluster?

~~~mermaid
flowchart TD
    N1["Node A: RAM OK"] --- N2["Node B: disk alarm"]
    N2 --- N3["Node C: RAM OK"]
    N2 --> ALL["Cluster-wide resource alarm"]
    ALL --> P1["Publishers on Node A blocked"]
    ALL --> P2["Publishers on Node B blocked"]
    ALL --> P3["Publishers on Node C blocked"]
    P1 --> C["Consumer-only connections can still drain"]
    P2 --> C
    P3 --> C
~~~

A RabbitMQ node may participate in routing or quorum queue replication across the cluster. Blocking only publishers connected directly to the disk-starved node would let publishers fail over to another node and keep piling pressure onto shared cluster resources.

Therefore **memory/disk alarms propagate cluster-wide**. Once any node breaches its threshold, publishing connections on peer nodes are also affected.

Consequences:

1. Never "switch publishers to another node" to dodge an alarm.
2. Inspect resource state on **all nodes**, not merely the node of the failing connection.
3. If both memory and disk alarms are active, **all** must clear before publishers unblock.
4. A three-node cluster does not triple the capacity of a single classic queue; queue type, replication, and storage dictate resource usage.
5. Consumer-only connections remain allowed to work to drain backlog and free resources.

## 6. `flow`, `blocking`, and `blocked` Are Not the Same

RabbitMQ Management UI, HTTP API, and `rabbitmqctl list_connections` can show:

| State | Meaning | Requires an Active Alarm? |
| --- | --- | --- |
| `running` | Connection operating normally | No |
| `flow` | Broker **temporarily** throttling because publisher outpaces downstream | **No** |
| `blocking` | Alarm exists; connection hasn't attempted a publish yet so isn't actively blocked | **Yes** |
| `blocked` | Connection published and is currently stopped by a resource alarm | **Yes** |
| `closing`/`closed` | Connection lifecycle terminating | Does not by itself prove an alarm |

### 6.1. Transient Flow Control

When queues/disk/replication lag, RabbitMQ automatically applies **transient flow control**. Connections can flicker into `flow` repeatedly; clients experience what feels like "low network bandwidth" even when the network isn't congested.

Flow control **does not automatically emit `connection.blocked`** just because state is `flow`. Distinguish:

- `flow`: rate throttling from downstream pipeline pressure.
- `blocked`: reads paused on publishing connections due to a memory/disk alarm.

### 6.2. Easily Misinterpreted Symptoms

| Symptom | Do Not Immediately Conclude |
| --- | --- |
| Publish latency climbs | "RabbitMQ disk alarm" — could be `flow`, network, or quorum latency |
| `flow` appears in UI | "Memory crossed watermark" — not necessarily |
| `blocked` appears | "Exchange missing" — resource alarms differ from protocol errors |
| `basicPublish` returns | "Broker accepted the message" — must await confirm |
| Publisher confirm missing | "Broker definitely rejected" — outcome may be `UNKNOWN` |

## 7. What Does the Broker Actually Do to a Publishing Connection?

During a resource alarm, RabbitMQ **stops reading data from the publishing connection**. This is TCP backpressure, not an AMQP command telling the client to auto-drop messages.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant C as Consumer-only connection
    P->>B: basic.publish before alarm
    B-->>P: publisher confirm ACK
    Note over B: Memory/disk alarm triggers
    B-->>P: connection.blocked(reason)
    Note over B,P: Broker pauses reading publish bytes
    B-->>C: basic.deliver
    C->>B: basic.ack
    Note over B: Backlog/resource pressure drops
    B-->>P: connection.unblocked
    P->>B: Resume bounded publishing
~~~

A TCP client can write some bytes into socket buffers before experiencing the block. Therefore `basicPublish(...)` may **succeed without throwing** even though the broker has not processed that publication yet.

Once buffers fill or deadlines expire, the publisher can block on writes, hit I/O errors, or time out. For critical events, only **publisher confirms** tell you which messages the broker actually handled.

### 7.1. Heartbeats During Alarm State

RabbitMQ resource alarm docs note the broker may **suspend heartbeat monitoring** on blocked connections to avoid closing them due to read-pausing itself. However, that **does not** guarantee the network/application stays healthy.

Never remove HTTP request, `RabbitTemplate`, or outbox dispatcher timeouts because of this.

## 8. `connection.blocked` / `connection.unblocked`

RabbitMQ's AMQP 0-9-1 extension sends notifications when a publishing connection hits a resource alarm:

- `connection.blocked(reason)`: notifies that the connection is now blocked.
- `connection.unblocked`: notifies that the connection is unblocked once all relevant resource alarms clear.

Java Client and Spring AMQP expose callbacks/events for this feature. If a publisher is already blocked by RAM and a disk alarm also fires afterward, the broker normally **does not send a second blocked notification**. `unblocked` arrives only when zero alarms remain blocking the connection.

### 8.1. Appropriate Reactions

- Mark the publisher connection blocked and increment metrics.
- Slow or halt new publish intake from upstream.
- Retain new events in a **durable outbox** if already accepted.
- Cap pending attempts rather than hoarding unbounded message bodies in heap.
- Alert if `blocked` persists or flaps repeatedly.
- Upon `unblocked`, ramp up gradually instead of dumping the whole backlog at once.
- Continue enforcing publisher confirms; `unblocked` is **not an ACK** for prior messages.

**Never** spawn infinite connections to bypass alarms, retry directly inside callbacks, or blindly tweak watermarks without understanding the pressure.

## 9. Separating Publisher and Consumer Connections to Avoid Self-Deadlock

RabbitMQ designs resource alarms to block producers while letting **consumer-only connections** continue receiving and ACKing. If producer and consumer share **the same connection**, pausing reads on that connection can stall consumer ACKs too.

Example design hazard:

~~~text
Shared AMQP connection:
  Channel 1: publisher -> broker blocks on disk alarm
  Channel 2: consumer -> wants to send basic.ack
  Broker pauses reading this connection
  => ACKs can stall, preventing backlog from draining
~~~

Separate them whenever architecture permits:

~~~text
Connection A: publisher, confirms, mandatory returns, blocked listener
Connection B: consumer, basic.deliver, ACK/NACK
~~~

One JVM or Spring app can still hold **two connections**. You do not need two services or two RabbitMQ clusters.

### 9.1. Separating Connections Does Not Make Consumers "Immortal"

Consumer-only connections keep working **as long as the broker stays healthy enough to serve them**; if the node is OOM-killed, critically disk-full, queues become unavailable, or quorum is lost, consumers still fail. Separating connections prevents backpressure coupling/deadlocks—it does not replace cluster HA.

## 10. Publisher Confirms Under Resource Alarms

Distinguish three moments:

~~~text
A. App invokes channel.basicPublish(...)
B. Client writes bytes to socket/buffer
C. Broker processes publication and sends publisher confirm
~~~

During an alarm, A and B can occur **before** the broker completes C.

| Signal | What You Actually Know | Handling |
| --- | --- | --- |
| `basicPublish` returns normally | Client executed the call; broker receipt unconfirmed | Keep attempt pending |
| Confirm ACK | Broker accepted publish per queue semantics | Verify routing outcome and mark sent |
| Confirm NACK | Broker declined responsibility | Retry per policy |
| No confirm before deadline | **UNKNOWN** | Keep in outbox, reconcile or idempotent retry |
| Socket write timeout/IOException | Not guaranteed broker never received it | `UNKNOWN` unless failure proven pre-send |
| `connection.blocked` | Broker enforcing resource pressure | Halt admission / rate limit |
| `connection.unblocked` | Connection can resume traffic | Resume throttled, still wait for confirms |
| Consumer ACK | Consumer delivery settled | Does not auto-complete publisher attempt |

### 10.1. Timeout Does Not Mean NACK

When publisher confirms lag, the broker may already have processed the message while the ACK sits in transit or the connection isn't being read. Immediately republishing with a **new** event ID risks duplicate business execution.

Use `UNKNOWN`, a stable event ID, a durable outbox, and consumer idempotency. **Publisher confirms confirm the broker, not the consumer's business transaction.**

### 10.2. Mandatory Return Remains a Separate Mechanism

A message can receive a publisher confirm ACK yet be `basic.return`ed as unroutable. During `blocked` periods, do not assume ACK/NACK covers exchange/binding errors. When a target queue is required, monitor mandatory returns or alternate exchanges.

## 11. Publisher-Side Backpressure: Brake Before the Broker Has To

If an application emits `12,000 msg/s` while the broker confirms `5,000 msg/s` for `30 seconds`, unconfirmed attempts can grow by:

\[
(12\,000 - 5\,000) \times 30 = 210\,000
\]

If the pending map retains large payloads, the publisher can OOM before the broker recovers.

Combine:

- `AtomicBoolean blocked` driven by `connection.blocked` events.
- Bounded queue or `Semaphore` capping in-flight publish attempts.
- **Pending bytes** cap for large payloads.
- Token bucket/rate limiter preventing bursts after unblock.
- Confirm-latency-based adaptive throttling.
- HTTP/API 429/503 when unable to ingest durably; or persist to a durable outbox and respond appropriately.
- Circuit breakers with reset/backoff to avoid retry storms.

~~~mermaid
flowchart LR
    API["API / Outbox"] --> G{"Blocked or in-flight full?"}
    G -->|"Yes"| STORE["Keep in durable outbox / temporary rejection"]
    G -->|"No"| PUB["Publisher worker"]
    PUB -->|"publish"| BR["RabbitMQ"]
    BR -->|"ACK/NACK"| CB["Confirm callbacks"]
    CB -->|"release credit + outcome"| G
~~~

### 11.1. Never Release a Slot Twice

If a `multiple=true` ACK callback confirms ten entries, release **ten corresponding slots**. A timeout scanner must never double-release those same slots concurrently. Use `ConcurrentSkipListMap`, atomic removal, and a durable attempt state machine.

### 11.2. An In-RAM Pending Map Is Not the Source of Truth

If the JVM crashes, pending maps and futures vanish. A durable outbox retains business events for retry once connectivity returns. Consumers need unique inbox keys because the initial publication may have been accepted by RabbitMQ even if the callback was lost.

## 12. Configuring Memory/Disk Thresholds

### 12.1. `rabbitmq.conf` Relative Memory Threshold

~~~ini
# Per RabbitMQ 4.x documentation default.
vm_memory_high_watermark.relative = 0.6
~~~

### 12.2. Absolute Memory Threshold for Containers

~~~ini
# Example: use only after calculating resource/cgroup limits.
vm_memory_high_watermark.absolute = 1024MiB
~~~

RabbitMQ recommends absolute watermarks in Docker/Kubernetes because cgroup limit detection can vary across environments. `1024MiB` is **illustrative**, not a universal default or recommendation.

### 12.3. Absolute Disk Limit

~~~ini
# Example: broker data partition needs at least 4 GB free.
disk_free_limit.absolute = 4GB
~~~

Disk alarms compare **free disk** against `4GB`, not "used over 4GB." Per RabbitMQ docs, the default disk threshold is **50 MB**, typically too low for write-heavy production.

### 12.4. Runtime Adjustments — Not a Substitute for Persistent Config

~~~bash
rabbitmqctl set_vm_memory_high_watermark 0.6
rabbitmqctl set_vm_memory_high_watermark absolute 1G
rabbitmqctl set_disk_free_limit 4G
~~~

These commands modify the node's runtime thresholds **without writing `rabbitmq.conf`**, so changes disappear on restart. When using IaC/Operators, manage configuration in the platform's source of truth.

For disk limits, RabbitMQ also supports relative thresholds **against total RAM**, not a percentage of disk size. If both absolute and relative are set, absolute takes precedence; choose one intentionally.

### 12.5. Choosing Thresholds by Failure Budget

Do not push the memory watermark right up to the cgroup limit to "silence alarms"—the OS may kill the process. Do not drop the disk limit near 0 to "keep publishing"—the broker can fill the disk before the next check.

Compute margins from peak enqueue byte rates, disk I/O/compaction, time-to-recover, quorum replication, message sizes, connection counts, and safety factors aligned with RPO/RTO.

## 13. Java Client: Listening to `BlockedListener` on the Publisher Connection

RabbitMQ Java Client provides `com.rabbitmq.client.BlockedListener`. Register it on the publisher's **Connection**:

~~~java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

// Illustrative snippet: connection already created earlier.
AtomicBoolean publisherBlocked = new AtomicBoolean(false);

connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) throws IOException {
        publisherBlocked.set(true);
        System.err.println("RabbitMQ BLOCKED: " + reason);
    }

    @Override
    public void handleUnblocked() throws IOException {
        publisherBlocked.set(false);
        System.out.println("RabbitMQ UNBLOCKED");
    }
});
~~~

### 13.1. Reacting in the Publisher Loop

~~~java
if (publisherBlocked.get()) {
    // Do not send more events right now.
    // Keep event in outbox or return "temporarily unable to send".
    return;
}

// Still require publisher confirms for the upcoming send.
publishWithConfirmTracking(event);
~~~

This is **illustrative Java pseudocode**, not a standalone class: `event` and `publishWithConfirmTracking(...)` belong to the application.

Checking the flag before publishing **is not an atomic guarantee**. The broker can trigger an alarm right after the app observes `blocked=false`. Thus the program always needs timeouts, confirms, and durable event sources.

### 13.2. Callbacks Should Do Very Little Work

`handleBlocked(reason)` / `handleUnblocked()` should update state and metrics, never:

- Call `basicPublish` trying to bypass the alarm.
- Open unbounded new connections.
- Block on a publisher confirm future stalled by the broker block.
- Execute long DB/network operations.
- Clear the pending map as if the broker NACKed every message.

Note `reason` is a diagnostic broker string; never rely on parsing it as the sole machine-readable contract for load control.

## 14. Java Client: Lab for Connection Splitting, Confirms, and Publisher Throttling

The example below works on Java 11+ with `com.rabbitmq:amqp-client` and a lab RabbitMQ at `localhost:5672`. It:

1. Creates separate **publisher connection** and **consumer connection**.
2. Declares a dedicated durable lab queue.
3. Consumes and manually ACKs.
4. Uses `confirmSelect` + `addConfirmListener` on the publisher, capping the pending map at 16 entries.
5. Uses `BlockedListener` to pause publishing when the broker raises an alarm.
6. Runs for ~60 seconds for observation without intentionally generating memory/disk pressure.

### 14.1. Complete Program

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ResourceAlarmPublisherLab {
    private static final String QUEUE = "lab.flow.orders";
    private static final int MAX_PENDING = 16;

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        AtomicBoolean blocked = new AtomicBoolean(false);
        ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();

        try (Connection publisherConn =
                 factory.newConnection("lab-alarm-publisher");
             Connection consumerConn =
                 factory.newConnection("lab-alarm-consumer");
             Channel pub = publisherConn.createChannel();
             Channel con = consumerConn.createChannel()) {

            // Use lab queue only; never touch production.
            pub.queueDeclare(QUEUE, true, false, false, null);

            con.basicQos(4);
            con.basicConsume(
                QUEUE, false,
                (consumerTag, delivery) -> {
                    // Lab only ACKs without simulating side effects.
                    con.basicAck(
                        delivery.getEnvelope().getDeliveryTag(),
                        false);
                },
                tag -> System.err.println(
                    "Unexpected consumer cancellation: " + tag)
            );

            publisherConn.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason)
                        throws IOException {
                    blocked.set(true);
                    System.err.println(
                        "PUBLISHER BLOCKED: " + reason);
                }

                @Override
                public void handleUnblocked() throws IOException {
                    blocked.set(false);
                    System.out.println("PUBLISHER UNBLOCKED");
                }
            });

            pub.confirmSelect();
            pub.addConfirmListener(
                (seq, multiple) ->
                    settle(pending, seq, multiple, "ACK"),
                (seq, multiple) ->
                    settle(pending, seq, multiple, "NACK")
            );

            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(60);
            int eventNo = 0;

            while (System.nanoTime() < deadline) {
                if (blocked.get()
                        || pending.size() >= MAX_PENDING) {
                    Thread.sleep(200);
                    continue;
                }

                String eventId = "flow-event-" + (++eventNo);
                long seq = pub.getNextPublishSeqNo();
                pending.put(seq, eventId); // Before publish.

                try {
                    pub.basicPublish(
                        "", QUEUE, true, props,
                        eventId.getBytes(StandardCharsets.UTF_8)
                    );
                } catch (IOException uncertainSend) {
                    System.err.println(
                        "UNKNOWN attempt seq=" + seq
                        + " eventId=" + eventId);
                    // Lab stops the loop. Production: outbox.
                    break;
                }

                // Low rate; do not stress the broker.
                Thread.sleep(300);
            }

            System.out.println(
                "Pending confirmations=" + pending.size());
        }
    }

    private static void settle(
            ConcurrentNavigableMap<Long, String> pending,
            long seq, boolean multiple, String outcome) {

        if (multiple) {
            for (Map.Entry<Long, String> entry
                    : new ArrayList<>(
                        pending.headMap(seq, true).entrySet())) {
                if (pending.remove(
                        entry.getKey(), entry.getValue())) {
                    System.out.println(
                        outcome + " seq=" + entry.getKey()
                        + " event=" + entry.getValue());
                }
            }
        } else {
            String eventId = pending.remove(seq);
            if (eventId != null) {
                System.out.println(
                    outcome + " seq=" + seq
                    + " event=" + eventId);
            }
        }
    }
}
~~~

### 14.2. Expected Output

During normal operation:

~~~text
ACK seq=1 event=flow-event-1
ACK seq=2 event=flow-event-2
ACK seq=3 event=flow-event-3
...
~~~

If the broker raises an alarm while connected:

~~~text
PUBLISHER BLOCKED: low on memory
# New publications are paused at the application gate.
PUBLISHER UNBLOCKED
ACK seq=... event=...
~~~

The exact reason string depends on broker/version. `blocked` and `unblocked` will not appear unless the lab triggers an alarm while the program is running.

### 14.3. Program Limitations

- `pending` is an **in-RAM** map; crashing loses event metadata. Production needs a durable outbox and `UNKNOWN`/retry handling.
- `MAX_PENDING` prevents unbounded map growth for **one publisher thread**, not a thread-safe semaphore across multiple publisher threads.
- `pub.basicPublish` can still hit TCP backpressure in the race window between the flag check and a broker alarm.
- Callbacks only print logs; no retries or slow blocking I/O.
- The program does not generate disk/memory pressure itself and needs no broker admin permissions.
- Consumer code only ACKs for lab simplicity. Production must commit business transactions/idempotency **before ACKing**.
- No timeout scanner or full channel-recovery handling; pending items after connection loss must be treated as `UNKNOWN`.
- The durable queue persists after exit; clean up the lab intentionally without purging queues holding important messages.

## 15. Spring AMQP: `ConnectionBlockedEvent` and `ConnectionUnblockedEvent`

Spring AMQP emits application events from `CachingConnectionFactory`. These let a Spring service monitor broker pressure without manually managing raw Java Client channels.

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicBoolean;

@Component
public class BrokerPressureMonitor {
    private final AtomicBoolean blocked = new AtomicBoolean();

    @EventListener
    public void onBlocked(ConnectionBlockedEvent event) {
        blocked.set(true);
        System.err.println(
            "RabbitMQ publisher blocked: " + event.getReason());
        // Record metric and pause outbox dispatcher.
    }

    @EventListener
    public void onUnblocked(ConnectionUnblockedEvent event) {
        blocked.set(false);
        System.out.println("RabbitMQ publisher unblocked");
        // Resume gradually. Do not flush all backlog at once.
    }

    public boolean isBlocked() {
        return blocked.get();
    }
}
~~~

### 15.1. Watch Out for Multiple Connections in Spring

Using a single `AtomicBoolean` **only illustrates** one observed publishing connection. If a Spring app uses multiple factories/connections, an `unblocked` event on connection A does not prove connection B is unblocked.

Production may need to track by `event.getConnection()` or maintain a per-publishing-connection state map, combined with cluster-wide broker alarm metrics so no connection is missed.

### 15.2. Why Can One `CachingConnectionFactory` Cause a Deadlock?

Spring AMQP docs warn: if publishers and consumers share a `CachingConnectionFactory`/connection that becomes blocked, consumers may fail to send enough ACKs to relieve queue pressure.

Where appropriate, configure separate connections for publishers and listener containers. Spring `RabbitTemplate` supports using a separate **publisher connection** in supported versions; verify your `CachingConnectionFactory` settings and avoid sharing one connection for both roles.

An exception to consider is a **transactional publisher** running on a consumer thread that needs to reuse the transaction's channel; never split connections mechanically if doing so breaks transaction semantics.

## 16. Spring Boot: Publisher Confirms, Returns, and Admission Control

Spring Boot configuration example:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: lab-password-change
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

These credentials are **strictly for lab use**; production needs secrets, TLS, and vhost permissions.

| Setting | Purpose |
| --- | --- |
| `publisher-confirm-type: correlated` | Track publisher confirms per attempt |
| `publisher-returns: true` | Receive unroutable mandatory returns |
| `template.mandatory: true` | Request return when unroutable under applicable conditions |
| `acknowledge-mode: auto` | Spring listener ACKs based on processing outcome (unlike AMQP autoAck=true) |
| `prefetch: 5` | Limit unacked deliveries per consumer |

### 16.1. Publisher Using the Pressure Monitor

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class OutboxPublisher {
    private final RabbitTemplate rabbit;
    private final BrokerPressureMonitor pressure;

    public OutboxPublisher(
            RabbitTemplate rabbit,
            BrokerPressureMonitor pressure) {
        this.rabbit = rabbit;
        this.pressure = pressure;
    }

    public void tryDispatch(String eventId, String json) {
        // Event must already be persisted in the DB outbox
        // before entering this method.
        if (pressure.isBlocked()) {
            // Leave outbox row intact for later retry.
            return;
        }

        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation =
            new CorrelationData(attemptId);

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.println("UNKNOWN " + eventId);
            } else if (!confirm.isAck()) {
                System.err.println("NACK " + eventId);
            } else if (correlation.getReturn() != null) {
                System.err.println("RETURNED+ACK " + eventId);
            } else {
                System.out.println("ACK " + eventId);
            }
            // Production: pass outcome to outbox coordinator
            // with durable state transition and idempotency.
        });

        // Use stable eventId in payload/headers.
        // This is only a Spring wiring skeleton.
        rabbit.convertAndSend(
            "orders.events", "order.created",
            json, correlation);
    }
}
~~~

### 16.2. Limitations of the Spring Example

- `tryDispatch` only **sends or skips temporarily**; it does not mark the outbox row `SENT`.
- Future ACK/NACK runs asynchronously; `convertAndSend` returning **is not broker confirmation**.
- If the connection blocks **after** the flag check, sending can still block/time out; the outbox preserves recovery.
- The snippet has no bounded executor or byte budget. Production needs in-flight limits and backoff retries.
- `CorrelationData.getReturn()` reports a returned message if present; null does not prove subscribers processed it.
- With multiple connections, the pressure monitor must track the specific publisher connection rather than blindly using one global boolean.
- If publishing throws before the future completes, record `UNKNOWN` when unsure whether the broker received it.
- Avoid running long DB transactions directly inside future callbacks so framework dispatch threads don't stall.

## 17. Why Doesn't `basic.cancel` Fix a Resource Alarm?

When the broker alerts on RAM/disk, some try cancelling consumers or deleting queues to "relieve load" quickly. Distinguish carefully:

- `basic.cancel(consumerTag)` **stops the consumer subscription**, potentially increasing backlog if publishers keep sending.
- `basic.ack(deliveryTag)` confirms a processed delivery, allowing the broker to free data per lifecycle.
- `basic.nack(..., requeue=true)` returns the message to the queue, potentially worsening pressure instead of helping.
- `basic.nack(..., requeue=false)` dead-letters if DLX exists, or drops the message if not.
- Purging/deleting queues **destroys data**, never a normal operational remedy for alarms.

When the broker is resource-constrained, keep healthy consumers running, check downstream capacity, halt publisher intake, and drain backlog safely.

### 17.1. Prefetch and Unacked

Excessive consumer prefetch leaves messages sitting unacked on connections, raising RAM/latency. Yet raising prefetch won't speed up slow consumers; if databases/APIs are the bottleneck, it just stacks waiting tasks.

Measure consumer ACK throughput, worker concurrency, handler p95/p99, queue Ready/Unacked, and memory before tuning.

## 18. Quorum Queues: Disk Replication and Memory Pressure

Quorum queues improve safety via replication, yet carry costs:

- Message logs/replica storage across multiple nodes.
- Network traffic between leader and followers.
- Disk I/O on every replica.
- Metadata/heap overhead.
- Recovery/catch-up when a node rejoins.

A single quorum replica running low on disk can trigger a cluster-wide disk alarm, blocking publishers even if connected to a healthy node.

### 18.1. Do Not Fix It by Blindly Dropping Replication

Cutting replica counts or changing queue types merely to shrink disk usage can violate business fault-tolerance rules. Instead:

1. Evaluate queue backlog and message age.
2. Optimize consumers/downstream and retention durations.
3. Expand volumes/disk IOPS intentionally.
4. Shrink message sizes or adopt claim-check for big payloads.
5. Monitor quorum leader/replica health and disk alerts.
6. Configure sensible DLQs/TTL/retention without dropping unprocessed work.

### 18.2. Publisher Confirms Can Lag Even Without Alarms

For quorum queues, confirm latency reflects reaching quorum acceptance. When disk or network lags, ACKs stretch out before memory/disk alarms fire. Set application thresholds to throttle proactively, yet **never treat timeouts as guaranteed NACKs**.

## 19. Retries, DLX, and Duplicates Under Resource Pressure

A publisher can be blocked, time out, and retry from its outbox—while the first publication had actually succeeded at the broker. Consumers may receive **two logical copies** of the same event.

### 19.1. Need a Stable Event ID

~~~text
eventId=evt-1001         # logical event ID, unchanged across retries
attemptId=try-001        # initial publish attempt, UNKNOWN
attemptId=try-002        # republished after unblocked
~~~

Consumers deduplicate by `eventId`, never by attempt ID, delivery tag, or the `redelivered` flag.

### 19.2. Transactional Inbox

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same database transaction, the consumer inserts the unique inbox key alongside business updates, commits, and then ACKs RabbitMQ. If another attempt with the same `eventId` arrives later, duplicate side effects are skipped.

### 19.3. Retries Must Not Further Congest the Broker

- Retry with exponential backoff and jitter.
- Cap concurrent attempts/in-flight sends.
- Never hot-requeue `basicNack(..., true)` infinitely for poison messages.
- Use DLX/DLQ with calculated retention.
- Remember DLQs also consume **disk** and can prolong disk alarms.
- Never republish directly from confirm/blocked callbacks on the blocked connection.

## 20. Transactional Outbox: Durable Buffer Outside the Broker

When the broker hits a resource alarm, publishers need somewhere to hold events without piling infinitely into RAM. A transactional outbox is a strong choice:

~~~text
HTTP request:
    BEGIN DB TRANSACTION
      UPDATE orders ...
      INSERT outbox(evt-1001, NEW, payload...)
    COMMIT

Dispatcher:
    read due NEW/RETRYABLE outbox rows
    if broker blocked or in-flight full: wait bounded
    publish persistent to durable topology
    track confirm and mandatory return
    ACK + valid routing -> mark SENT
    NACK/UNKNOWN -> retry/backoff/reconcile
~~~

### 20.1. Broker Blocked Does Not Mean Cancelling Events

Once you promised an API caller "your order was accepted," dropping events from an in-memory queue because RabbitMQ blocked violates business durability. An outbox decouples **DB transaction commit** from **broker publish acceptance**.

Still, an outbox is not an infinite buffer: it also needs capacity/retention limits and alerts on row count, oldest age, retry attempts, and database disk space.

### 20.2. Two Uncertainty Windows

| Window | Possible Consequence | Protection |
| --- | --- | --- |
| Broker accepted publish, confirm lost | Publisher retry creates duplicate logical event | Stable event ID + inbox |
| Consumer committed business work, consumer ACK lost | Broker redelivers delivery | Idempotency + manual ACK |

Publisher-side backpressure policies **do not replace** these delivery guarantees.

## 21. Monitoring: Measure Both Broker and Application

| Group | Metric / Signal | Meaning |
| --- | --- | --- |
| Broker node | Memory used / memory limit | Approaching memory watermark? |
| Broker node | Disk free / disk free limit | How much headroom remains? |
| Cluster | Per-node alarm flags | Is one node blocking the whole cluster? |
| Connections | `running`, `flow`, `blocking`, `blocked` | Throttling state |
| Queues | `messages_ready`, `messages_unacknowledged` | Backlog and unacked deliveries |
| Queues | Message ingress/egress/ACK rates | How much faster are publishers than consumers? |
| Queues | Oldest message age, TTL/DLQ | Retention, SLOs, failed messages |
| Publisher app | `publisher_blocked_seconds` | Duration unable to publish |
| Publisher app | Confirm ACK/NACK/UNKNOWN counts | Publish outcome ratios |
| Publisher app | Confirm latency histogram | p95/p99 broker acceptance |
| Publisher app | Pending count/bytes | Heap/backpressure |
| Outbox | Oldest unpublished age / row count | Events sitting too long? |
| Consumer | ACK rate / processing latency | Backlog drain capacity |
| OS/storage | Disk IOPS/latency, PVC free/usage | Underlying RabbitMQ storage bottlenecks |

Some metric names here are **application suggestions**, not all native RabbitMQ metrics. Use Prometheus/Grafana or an equivalent monitoring stack for time-series tracking; Management UI fits interactive lab inspection.

### 21.1. Multi-Tier Alerting Design

- **Warning** when memory/disk nears thresholds before the broker blocks.
- **Critical** when a memory/disk alarm actually fires or publishers remain blocked.
- Alert when confirm latency p99 spikes, even prior to alarms.
- Alert when outbox oldest age approaches SLO breaches.
- Alert when Ready and Unacked rise steadily while consumer ACKs drop.
- Alert on rapid free-disk drop (low time-to-full), not just current percentage.

Include **hold-down/hysteresis** in alerting to avoid alert flapping when usage hovers near a watermark.

## 22. CLI and Management UI: Diagnosing the True Cause

### 22.1. Diagnostic Commands

With Docker Compose service named `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
docker compose exec rabbitmq rabbitmq-diagnostics memory_breakdown
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged
~~~

Explanation:

| Command | Inspects |
| --- | --- |
| `rabbitmq-diagnostics status` | Node status, resource info, thresholds |
| `rabbitmq-diagnostics alarms` | Node/cluster resource alarms |
| `rabbitmq-diagnostics memory_breakdown` | Memory footprint breakdown by category |
| `rabbitmqctl list_connections name state channels` | Connections in `blocked`/`blocking`/`flow` |
| `rabbitmqctl list_queues ...` | Ready and Unacked backlogs |
| `rabbitmq-diagnostics check_local_alarms` | Health check for local alarms |
| `rabbitmq-diagnostics check_alarms` | Health check for cluster alarms |

Columns/commands can vary by RabbitMQ version; check `rabbitmqctl ... --help` or `rabbitmq-diagnostics help`.

### 22.2. Management UI

With RabbitMQ Management Plugin at `http://localhost:15672`:

1. Open **Overview** or individual nodes to inspect RAM/disk and alarms.
2. Check **Connections** for connection names and `blocked`/`blocking`/`flow` states.
3. Check **Queues and Streams** for Ready, Unacked, ingress/egress rates, and queue types.
4. Compare which node has a disk alarm vs. which node publishers connect to.
5. Check **Channels** to see which apps publish/consume on shared connections.
6. Check DLQs/retry queues and queues holding large messages.
7. Correlate alarm timestamps with application confirm latency and outbox backlog.

Never click **Purge Queue** or **Delete Queue** to "fix an alarm" without an explicit data-loss decision. Those actions are completely different from throttling publishers or adding disk capacity.

### 22.3. Inspecting Actual Disk Causes

Beyond RabbitMQ metrics:

- Check the filesystem/PVC backing the data directory.
- Inspect disk growth rate and available bytes.
- Check I/O wait, disk latency, and write errors.
- Check logs, backups, or other apps sharing the mount.
- Check DLQ growth from poison messages or retry storms.
- Cross-check queue persistence, quorum retention, and policies.

If a disk alarm on Node B blocks publishers on Node A, **do not inspect only Node A's filesystem** and conclude the broker is reporting a false alarm.

## 23. Runbook When Production Publishers Are Blocked

This diagnostic procedure prioritizes **data safety**.

### Step 1 — Assess Blast Radius

- How many nodes are in alarm? Memory, disk, or both?
- Which publishers are blocked, and for how long? How are publish SLAs impacted?
- How high are pending confirms and outbox oldest age climbing?
- Can consumers on separate connections still ACK?
- Are there OOMs, disk-full errors, unavailable quorums, or network failures?

### Step 2 — Shed Load Immediately at the Source

- Pause outbox dispatchers or lower token-bucket rates.
- Stop spawning new retry attempts from `UNKNOWN`.
- Cap in-flight counts/bytes; avoid caching huge payloads.
- If APIs lack a durable outbox, return temporary errors per contract instead of silently dropping messages.
- Never open swarms of new connections; cluster-wide alarms block them too.

### Step 3 — Free or Expand Resources

**For memory alarms:**

- Inspect memory breakdown to separate queue backlog, connections, and metadata.
- Ensure consumers can ACK and drain backlog; check slow downstream dependencies.
- Check for runaway queue/channel/connection counts.
- Tune payloads/prefetch/concurrency based on measurements.
- Increase node RAM or scale capacity after validating resource budgets.

**For disk alarms:**

- Inspect the actual volume/partition hosting the data directory.
- Evaluate expanding storage capacity/IOPS/PVC.
- Verify TTL/retention/DLX policies work as intended.
- Delete data only under approved retention/replay procedures.
- Never merely lower `disk_free_limit` to mask runaway data growth.

### Step 4 — Controlled Publisher Recovery

- Wait for all relevant resource alarms to clear.
- Observe `connection.unblocked` or broker metrics.
- Resume publishers **gradually**, preserving max in-flight caps.
- Watch confirm ACK/NACK/UNKNOWN and returned messages.
- Retry outbox rows with stable event IDs and backoff/jitter.
- Reconcile publisher metrics with consumer inbox records, not just Ready counts.

### Step 5 — Prevent Recurrence

- Recalculate capacity/retention for burst rates, payload sizes, and quorum replicas.
- Add alerts **ahead** of broker watermarks.
- Track time-to-full, confirm p99, and oldest outbox age.
- Rehearse resource alarms in a lab.
- Separate publisher/consumer connections where appropriate.
- Write a postmortem linking AMQP, broker, and downstream timelines.

## 24. Lab A: Triggering a Memory Alarm Without Exhausting RAM

**Use only a standalone disposable RabbitMQ lab node or cluster with zero real business messages.**

### 24.1. Setup

1. Start local Docker/Compose RabbitMQ.
2. Enable Management Plugin if viewing UI.
3. Export `RABBITMQ_USER` and `RABBITMQ_PASSWORD` for the lab user.
4. Run `ResourceAlarmPublisherLab` from Section 14.
5. Wait for several publisher `ACK` lines before triggering the alarm.
6. Note the **current watermark** from `rabbitmq-diagnostics status` or node config.

### 24.2. Controlled Trigger

In **another terminal**, strictly on the lab broker:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status

# Intentionally trigger memory alarm (blocks all publishers):
docker compose exec rabbitmq rabbitmqctl set_vm_memory_high_watermark 0

docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Per RabbitMQ documentation, setting the memory watermark to `0` triggers the alarm almost immediately and **blocks all publishing connections**. This demonstrates backpressure **without flooding payloads to cause a broker OOM**.

### 24.3. Immediate Recovery

If the original setting was default `0.6`:

~~~bash
docker compose exec rabbitmq rabbitmqctl set_vm_memory_high_watermark 0.6
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
~~~

If the prior watermark was **absolute** or another fraction, **restore that exact original value**. Prepare the rollback command before triggering; never leave a node blocked and walk away.

### 24.4. Observations

| Point in Time | Alarm State | Publisher Connection State | Java Blocked Flag | Pending Confirms | Consumer ACK |
| --- | --- | --- | --- | ---: | ---: |
| Before watermark change | … | … | … | … | … |
| When watermark=0 | … | … | … | … | … |
| After restoration | … | … | … | … | … |

Expectation: publisher blocks, consumer-only keeps receiving/ACKing, and once cleared the publisher resumes. Exact pending counts or timings are not guaranteed due to callback and resource timing.

**Never run `watermark=0` on a shared cluster.** It halts publishing cluster-wide and is not a tuning method.

## 25. Lab B: Safe Disk Alarm via Temporary Threshold

**You never need or want to fill a real disk to reproduce a disk alarm.** Instead, on a disposable lab broker:

1. Check the active `disk_free_limit` and actual free disk on the data directory.
2. Pick a **temporary `disk_free_limit`** higher than measured free space so the broker triggers the alarm without consuming real disk.
3. Write down the **exact rollback command to the original threshold** before changing anything.
4. Run `rabbitmqctl set_disk_free_limit <chosen-limit>` on the lab node.
5. Observe `rabbitmq-diagnostics alarms`, connection states, and app `BlockedListener`.
6. Restore the original threshold immediately after verification.
7. Confirm `alarms` cleared and publishing connections unblocked.

Command structure example (**substitute measured free-space values; never run blindly**):

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status

# Lab only: choose a value larger than current free disk.
# <LAB_LIMIT> is a placeholder; do not copy verbatim into shell.
# docker compose exec rabbitmq rabbitmqctl set_disk_free_limit <LAB_LIMIT>

docker compose exec rabbitmq rabbitmq-diagnostics -q alarms

# Restore ORIGINAL recorded threshold, not blindly 50 MB.
# docker compose exec rabbitmq rabbitmqctl set_disk_free_limit <ORIGINAL_LIMIT>
~~~

This is a **procedural guide**, not copy-paste commands since thresholds depend on your environment. The goal is verifying alarm behavior without damaging storage.

### 25.1. What You Should Observe

- Disk alarm triggers once free space falls below the new threshold.
- Publishing connections shift to `blocked`/`blocking` per actual state.
- Consumer-only connections remain able to process messages.
- Clearing the alarm does not auto-confirm pending publishes.
- `connection.unblocked` fires only after all resource alarms clear.

Never test "real disk full," which can corrupt broker metadata, quorum logs, and prolong recovery.

## 26. Lab C: Distinguishing Transient `flow` from Resource Alarms

In a private lab, drive a publisher faster than consumers/queues using a bounded workload and watch:

1. Connection enters `flow` when the broker self-throttles.
2. `rabbitmq-diagnostics alarms` **can remain empty** while connections show `flow`.
3. Publisher confirm latency can climb even before hitting RAM/disk alarms.
4. After lowering publish rate or raising consumer throughput, `flow` disappears.

Do not flood the broker to OOM. Set **caps on message count, duration, and bytes** upfront, plus a clean stop command.

| Phenomenon | `flow` | Resource `blocked` |
| --- | --- | --- |
| Requires broker alarm? | No | Yes |
| Emits `connection.blocked` event? | Not by default | Yes, for compatible publishers |
| Mechanism | Continuous rate throttling | Pauses reading publishing connection |
| Remediation | Tune throughput/backpressure | Resolve resource limit + backpressure |
| Producer needs confirms? | Yes | Yes |
| Can lengthen confirm latency? | Yes | Yes |

## 27. Lab D: Publisher Timeouts, `UNKNOWN`, and Duplicate Handling

1. Use a dedicated lab durable queue, persistent messages, and publisher confirms.
2. Create a logical event with `eventId=evt-alarm-1`, stored in a test outbox.
3. While the node is blocked, attempt a time-bounded publish; if no confirm arrives, mark **`UNKNOWN`**.
4. Clear the alarm and send a fresh attempt **with the same `eventId`**.
5. Have the consumer use unique inbox key `(consumer_name, event_id)` to avoid repeating business effects.
6. Inspect publisher confirm logs, consumer deliveries, and inbox conflict counts.
7. Never treat `redelivered=false` as proof an event wasn't processed: a fresh publication carries `redelivered=false`.
8. Note the gap between "broker confirmed attempt" and "business event completed."

Timing differences may prevent a single manual run from reproducing timeout deterministically. For deterministic tests, mock publisher confirms/connection events in the outbox state machine rather than trying to sever sockets at an exact millisecond.

### 27.1. Result Recording Sheet

| Scenario | Blocked Event | Confirm | Outbox Outcome | Consumer Duplicate? | Action |
| --- | --- | --- | --- | --- | --- |
| Normal | No | ACK | `SENT` after routing check | No | Continue |
| Memory alarm | Yes | Pending/UNKNOWN | Wait/reconcile | Possible | Rate limit |
| Disk alarm | Yes | Pending/UNKNOWN | Wait/reconcile | Possible | Restore capacity |
| Flow control | Optional | Slow ACK | `PENDING` | Not necessarily | Tune throughput |
| Lost confirm | Yes/No | `UNKNOWN` | Retry keeping `eventId` | Possible | Inbox idempotency |

## 28. Symptom-Based Troubleshooting

| Symptom | Likely Cause | Diagnosis |
| --- | --- | --- |
| All cluster publishers slow down together | Memory/disk alarm on one node | `rabbitmq-diagnostics alarms` across cluster |
| Publisher on Node A blocked despite spare RAM/disk on A | Node B caused cluster-wide alarm | Inspect all nodes |
| Connection state `flow`, zero alarms | Transient flow control | Queue/replica/disk I/O rates |
| Single `connection.blocked` despite two alarms | Protocol notifies on initial block only | Check memory and disk separately |
| Cleared memory alarm, yet still unblocked | Disk alarm still active | Check `alarms`, free disk |
| `basicPublish` returns, confirms never arrive | TCP buffers/backpressure/connection issue | Pending map, channel health, timeouts |
| Consumer ACKs stall when publisher blocked | Shared publish/consume connection | Separate connections |
| App JVM OOMs while broker blocked | Unbounded pending map/outbound queue | Pending bytes/count, heap |
| Publisher retry storm after unblocked | Dumping backlog too fast | Token bucket/backoff/ramp-up |
| Recurring disk alarms | DLQ/backlog/retention, undersized PVC | Disk growth, Ready/DLQ queues |
| Memory alarm despite few queued messages | Too many connections/queues, metadata, runtime overhead | `memory_breakdown` |
| Broker OOM-killed despite watermark | Watermark isn't a hard cap; cgroup limit too low | OS/cgroup limit, memory headroom |
| Consumer duplicates after outage | Lost confirms or lost consumer ACKs | Outbox/inbox/`eventId` |
| Spring events miss some connections | Monitor uses one global boolean | Track per-connection |

### 28.1. Anti-Patterns to Avoid

- Raising memory watermark right to the memory limit just to "keep publishing."
- Lowering `disk_free_limit` near 0 in production.
- Failing publishers over to another node to dodge cluster-wide alarms.
- Purging/deleting queues or DLQs without approved data-loss sign-off.
- Flushing the entire outbox simultaneously the moment `unblocked` arrives.
- Retrying timeouts with a **new** event ID and no idempotency.
- Holding huge payloads in pending maps and unbounded JVM queues.
- Disabling publisher confirms to cut latency during alarms.
- Sharing one connection for producers and consumers while ignoring blocked-ACK risks.
- Treating RabbitMQ Management UI showing "no alarms" as proof all business messages finished.

## 29. Self-Check Questions

1. Does a memory alarm trigger when memory usage is above or below the high watermark?
2. Does a disk alarm compare **used** or **free** disk space against the limit?
3. Roughly what fraction of detected RAM does RabbitMQ 4.x use as its default memory threshold?
4. Why can the default 50 MB disk limit be insufficient for production?
5. Is the watermark a hard cap preventing RabbitMQ from exceeding that RAM limit?
6. Why can low disk on one node block publishers connected to another node?
7. How does state `flow` differ from `blocked`?
8. What does `blocking` mean?
9. What does the broker do to TCP reads on a publishing connection during an alarm?
10. Can consumer-only connections keep operating during a resource alarm?
11. Why should producer and consumer connections be separated?
12. Are `connection.blocked` and `connection.unblocked` sent as a separate pair for each individual resource alarm?
13. If a memory alarm clears while a disk alarm persists, when does the publisher unblock?
14. Does `basicPublish` returning without exceptions prove the broker received the message?
15. If a pending confirm times out during an alarm, is the accurate state `NACK` or `UNKNOWN`?
16. Why do retries after `UNKNOWN` need a stable event ID and consumer inbox?
17. Should a publisher pending map bound count, bytes, or both?
18. In Spring AMQP, which `ApplicationEvent`s capture broker blocked/unblocked states?
19. Why can a single `AtomicBoolean` fail when an app manages multiple publishing connections?
20. How do RabbitMQ quorum replicas consume disk/memory and influence alarms?
21. Why can `basic.cancel` on consumers worsen backlog?
22. How do you trigger a memory alarm in a lab without causing an OOM?
23. Should you fill a real disk to test a disk alarm? Why or why not?
24. Which filesystem must free disk be checked on?
25. When a publisher unblocks, should it flush the entire outbox immediately or ramp up gradually?
26. If Management UI shows zero alarms yet outbox rows remain `UNKNOWN`, what must you do?
27. How do you distinguish genuine low disk, slow I/O, and transient flow control?
28. Which metrics alert **before** the broker triggers a resource alarm?

## 30. Pre-Production Checklist

- [ ] Identified RabbitMQ version and read its memory/disk alarm documentation.
- [ ] Selected relative/absolute memory watermark suited to containers/cgroups.
- [ ] Sized free disk headroom for peak bytes/s, PVC/IOPS, and incident response time.
- [ ] Not relying on the 50 MB default under heavy workloads.
- [ ] Monitoring memory usage/limits and free disk/limits on **every node**.
- [ ] Alerting on cluster-wide alarms, blocked connection duration, and `flow`.
- [ ] Measuring publisher confirm ACK/NACK/UNKNOWN rates and p95/p99 latency.
- [ ] Bounded publisher in-flight message count **and bytes**.
- [ ] Backoff, jitter, and gradual resume after `unblocked`.
- [ ] Publishers never mark `SENT` solely because `basicPublish` returned or connection unblocked.
- [ ] Durable outbox protects business-committed events.
- [ ] Consumers use manual ACK / proper Spring AUTO semantics and inbox/idempotency.
- [ ] Producer/consumer connections separated where architecture permits.
- [ ] Spring monitors block/unblock per connection/factory without missing connections.
- [ ] Never retry directly inside `BlockedListener` or confirm callbacks.
- [ ] Monitoring Ready, Unacked, DLQ depth, and consumer ACK throughput.
- [ ] Bounded retry loops, TTL/retention, message sizes, and DLQ disk budgets.
- [ ] Quorum replica health, quorum availability, and disk usage verified.
- [ ] No blind watermark hikes or disk-limit drops during alarms.
- [ ] Emergency runbook, least-privilege admin roles, and audited setting changes.
- [ ] Tested memory alarm via `watermark=0` **on an isolated lab broker**.
- [ ] If testing disk alarms, used temporary threshold shifts rather than filling real disks.
- [ ] Verified rollback procedure restoring original thresholds after labs.
- [ ] Callbacks/metrics never log payloads containing PII, tokens, or secrets.
- [ ] Defined alert SLOs for outbox age and `UNKNOWN` publication rates.

## 31. Summary

**RAM and disk alarms are essential RabbitMQ self-protection mechanisms**, especially when producers outrun consumers, queues, or replicas.

1. **Memory alarm:** memory usage exceeds `vm_memory_high_watermark`; RabbitMQ 4.x defaults to ~60% of detected RAM.
2. **Disk alarm:** free disk drops below `disk_free_limit`; docs default is ~50 MB, usually needing much higher settings in production.
3. **Cluster-wide:** an alarm on one node can block publishers across all nodes.
4. **Blocked vs. flow:** `blocked`/`blocking` belong to resource alarms; `flow` is typically transient rate throttling without necessarily an alarm.
5. **Publisher connections:** the broker pauses reading, causing TCP backpressure and slow/timed-out publishes; `connection.blocked`/`unblocked` notify apps.
6. **Consumer connections:** keep separate so consumers continue receiving/ACKing, helping the broker free resources.
7. **Reliability:** timed-out pending confirms enter **`UNKNOWN`** state; persist events in an outbox, retry with backoff, and enforce consumer idempotency.
8. **Operations:** monitor ahead of thresholds, plan capacity, track quorum/disk health, and practice safe labs; never mask alarms by removing safety boundaries.

A well-operated RabbitMQ system doesn't merely handle steady traffic—it **throttles gracefully when resources run short**, loses zero committed business events, and recovers without retry storms or duplicate side effects.

### Official References

- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Memory Alarm Threshold](https://www.rabbitmq.com/docs/memory)
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Monitoring and Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — rabbitmqctl CLI Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics CLI Reference](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — RabbitTemplate and Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
