# Connections Blocked by Resource Alarms and How to Respond

When operating RabbitMQ, a Java application may keep its TCP connection alive while publishing suddenly slows down, send calls stall, or publisher confirms fail to arrive on time. In RabbitMQ Management, the connection may transition to a **blocked** state and the node displays **memory** or **disk** alarms. This is normally the broker's self-protection mechanism when resources run low, not simply a network transport failure.

For asynchronous messaging systems, you need to understand the **root causes**, **impact on publishers/consumers**, **application response**, and **safe recovery procedures**. This lesson belongs to the *Connections and Channels* chapter, applying knowledge of exchanges, queues, bindings, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and cluster operations to analyze a real operational incident.

> **Scope:** Primarily describes RabbitMQ with AMQP 0-9-1, the RabbitMQ Java client, and Spring AMQP. UI labels, default threshold numbers, and option names may vary across versions and deployment configs. Configuration values are illustrative, not blanket production recommendations.

## 1. Why Does RabbitMQ Proactively Block Connections?

A broker must manage memory and disk to store messages, queue state, and internal metadata. If publishers consistently send faster than consumers process, queues can grow huge. Once resources reach warning thresholds, the broker must throttle incoming data to avoid exhausting RAM/disk and crashing the system's ability to serve traffic.

RabbitMQ uses **resource alarms** for this. The two most common types are:

1. **Memory alarm:** memory usage monitored by RabbitMQ reaches or exceeds the *memory high watermark*.
2. **Disk alarm:** free disk space on the node drops below the *disk free limit*.

While a resource alarm is active, RabbitMQ can **block connections that perform publishing**, temporarily halting acceptance of new published data from those connections. The goal is to give consumers a chance to keep processing, free resources, and help the broker recover.

Point to remember: **blocked is a protective mechanism; it does not automatically mean the broker crashed or messages were lost**.

### A Typical Scenario

- An API receives 6,000 requests/second and publishes jobs to the `invoice.generate` queue.
- Workers can only sustain 3,500 jobs/second. Backlog grows continuously.
- Data and metadata accumulate; one node hits its RAM watermark or runs low on disk.
- RabbitMQ triggers a resource alarm and blocks affected publishing paths.
- Publishers receive a blocked signal if the client supports it, or experience slow/stalled publishes and rising pending confirms.
- Consumers can still drain messages on a separate connection; once resources return to a safe zone, the broker clears the alarm and lets publishers resume.

If the average arrival rate exceeds processing capacity over a prolonged period, **opening more connections or increasing retries will not fix the root cause**.

## 2. States and Mechanisms to Distinguish

Not every slow-publish symptom is a resource alarm. RabbitMQ has different throttling modes and connection error types.

| Symptom | Primary Signal | Meaning and Approach |
| --- | --- | --- |
| **Resource alarm: blocked** | Broker reports memory/disk alarm; publishing connections may be blocked; `connection.blocked`/`connection.unblocked` if supported | Diagnose memory/disk, throttle publishing, and restore resources |
| **Flow control: flow** | Connection may show `flow` state even without a resource alarm | Broker is throttling because a downstream component cannot keep up; inspect rates, queues, disk, consumers |
| **Network timeout/connection closed** | Socket lost, heartbeat timeout, `ShutdownSignalException`, or reconnect logs | Check network path, TLS, DNS, node availability, and reconnect mechanics |
| **Channel exception** | One channel closes due to protocol/topology/permissions error | Read error code; fix exchange/queue declaration, permissions, delivery tags, or AMQP calls |
| **Slow publisher confirms** | Confirm futures stay pending or time out | May stem from alarms, disk, replication, network, or broker load; inspect multiple signals |
| **Large queue backlog** | `messages_ready` rises, message age increases | Sign that load exceeds capacity; insufficient by itself to prove a connection is blocked |

**Flow control** can occur without hitting a memory/disk alarm. Conversely, a resource alarm is a node/cluster-wide protection threshold that normally persists until the alarm condition clears.

"Blocked" also does not mean every AMQP call fails immediately. When the broker temporarily stops reading from a publishing connection, data can buffer in client or OS buffers, making the app see slowness or hangs. Therefore, rely on **connection blocked events** and **broker metrics** for diagnosis rather than guessing from a single `basicPublish()` call.

## 3. Memory Alarms

RabbitMQ tracks node memory usage according to the measurement model for its version and environment (bare metal, VM, container). Upon exceeding the *VM memory high watermark*, the broker triggers an alarm.

Common causes:

- Queues accumulate a huge number of messages or very large messages.
- Many unacked messages (`messages_unacknowledged`) due to slow consumers, excessive prefetch, or stalled downstream systems.
- Too many queues, channels, connections, or consumers consuming memory together.
- RAM limit settings mismatched to container limits, or node sizing insufficient for workload.
- Traffic spikes combined with too many in-flight publishes.

Do not assume every queued message sits entirely in RAM: RabbitMQ can use disk and varied storage backends. Still, backlogs, metadata, connections, and in-flight work exert real memory pressure.

### How Does a Memory Alarm Differ from an OOM Error?

A memory alarm is meant to fire **before** the node runs out of memory. An OOM (out-of-memory) condition can cause the runtime or OS/container killer to terminate the process—a far worse event that drops connections and forces recovery. Raising the memory watermark beyond physical capacity strips away this protection.

Key parameters to know:

- `vm_memory_high_watermark`: memory usage threshold used by RabbitMQ to trigger the alarm (configurable as relative or absolute).
- Container/host memory limits: determine the actual budget and how available RAM is calculated.
- RAM needed for the OS, Erlang VM, page cache, and other components: leave safety headroom.

**Clearing a memory alarm** usually requires restoring consumption speed, draining pending data, throttling publishing, optimizing payloads, or adding resources. Adjust watermarks only after understanding root causes and physical node limits.

## 4. Disk Alarms

A disk alarm triggers when monitored free disk space drops below **`disk_free_limit`**. This is especially critical for persistent messages, quorum queues, streams, and systems with heavy backlogs or dead-lettering.

Common causes:

- Publishers create backlog faster than consumption.
- Queues store persistent messages or replicated logs needing disk capacity.
- DLQs and retry queues grow unchecked without archival/processing workflows.
- The volume holding RabbitMQ data fills up with logs, broker data, or unrelated tasks.
- Disk capacity was not sized for how long the system must survive downstream outages.

RabbitMQ uses the disk threshold to protect write capability. **A disk alarm does not necessarily mean the disk is completely at zero bytes**; the limit reserves space for safe recovery. Raising/lowering limits carelessly or deleting data blindly increases the risk of message loss and instability.

### Metrics to Monitor

| Metric | How to Read It |
| --- | --- |
| Free disk space per **individual node** | Find which node is approaching or below `disk_free_limit` |
| Partition/volume holding RabbitMQ data | Check the exact broker volume, not just the OS root drive |
| `messages_ready` | Work waiting for consumers |
| `messages_unacknowledged` | Deliveries handed out but not yet acked |
| DLQ size and growth rate | Detect persistent processing failures or poison messages |
| Publish / deliver / ack rates | Tell whether ingress exceeds sustainable consumption rate |
| Quorum/stream storage and replication | Account for replicated log/retention footprint per queue type |

Never assume `messages_ready = 0` means disk is safe: log segments, unreclaimed space, and other files can still occupy space. Inspect disk usage and storage retention policies for the queue types in use.

## 5. Blast Radius Inside a RabbitMQ Cluster

In a RabbitMQ cluster, **one node triggering a resource alarm can cause all other nodes in the cluster to block publishing connections**. This prevents an application connected to a node with plenty of RAM/disk from continuing to pour messages into a pressured queue or component on another node.

Example:

```mermaid
flowchart TD
    P1[Publisher API] --> A["Node A<br/>Connection ingress"]
    P2[Publisher worker] --> C["Node C<br/>Connection ingress"]
    A -->|Publish across cluster| B["Node B<br/>Queue leader<br/>Low disk"]
    C -->|Publish across cluster| B
    B -.->|Disk alarm propagates in cluster| A
    B -.->|Disk alarm propagates in cluster| C
    A -.->|Block publisher connections| P1
    C -.->|Block publisher connections| P2
    D[Separate consumer] -->|Consume and ack when able| B
```

**Operational consequence:** moving publishers from A to C does not eliminate the cause while B remains in alarm. Scaling up publisher pods or reconnecting constantly can worsen broker load.

Distinguish:

1. **Connection ingress:** the node the publisher's TCP connection terminates on.
2. **Queue leader/host:** the node hosting/coordinating the target queue.
3. **Node in alarm:** the node under resource pressure; may be the same as or different from the first two.

When a cluster uses quorum queues, both leader and followers consume resources for writes and consensus. Do not check only the leader node; inspect **all members** and quorum health. One node being alive and accepting TCP connections does not prove every queue can accept publishes.

## 6. Which Operations Exactly Are Affected?

Resource alarms primarily aim to **prevent publishing connections from adding further pressure**. Consumers merely receiving and acking messages over separate connections can usually continue, allowing the system to drain backlog and free resources.

However, if **publisher and consumer share one connection**, that connection can be blocked due to publishing activity. Frame reading/writing on that shared connection may be impeded, preventing consumers from sending acknowledgements promptly and crippling the system's ability to drain backlog.

**Practical recommendation:** for loaded, high-availability systems, consider **separating publish connections from consume connections** so publisher blocking minimally disrupts consumer acks. In Spring AMQP, this must be backed by **separate physical connections/ConnectionFactory beans**; creating two channels on the same TCP connection does not remove the risk.

| Component | While Alarm Is Active | Notes |
| --- | --- | --- |
| Publisher on blocked connection | New publishes may stall or slow via socket backpressure | Do not treat timeout as proof the message failed |
| Publisher confirms | May delay, stay pending, or become uncertain if connection drops | Do not infer message never reached broker from confirm timeout |
| Consumer on separate consume-only connection | Can usually keep receiving and acking if queue/network are healthy | Watch idempotency and downstream capacity |
| Consumer sharing connection with publisher | Risks disruption from connection-level blocking | Separate physical connections when needed |
| Exchanges/bindings | Remain in topology | Alarms do not automatically alter routing rules |
| Quorum queues | Still subject to resource limits and quorum requirements | Do not ramp up publishing merely because replicas exist |
| Management/monitoring | Usually still displays nodes/connections/queues | Inspect alarms across multiple nodes to find root cause |

### Do Not Equate the Two Kinds of Acknowledgement

- **Publisher confirm (`basic.ack` on publisher channel)** reports broker acceptance per broker guarantees. When blocked, publishers may wait a long time for confirms.
- **Consumer acknowledgement (`basic.ack` on consumer channel)** reports a delivery was processed per application contract. It helps the broker finish the delivery lifecycle and can shrink backlog, yet **does not automatically resolve RAM/disk issues outside the queue**.

If a publisher receives no confirm after timeout, mark the message as having an **uncertain outcome**. Resending introduces duplicate risk; use `eventId`, idempotent consumers, and transactional outboxes when coupling publishes to data transactions.

## 7. `connection.blocked` and `connection.unblocked` Events

RabbitMQ extends AMQP 0-9-1 with **Connection Blocked Notifications**, informing capable clients when the broker temporarily pauses publishing on a connection due to a resource alarm.

- **`connection.blocked`**: broker notifies the client that the connection is blocked, along with a string reason (usually citing the resource alarm). This event arrives when the broker detects the connection is affected.
- **`connection.unblocked`**: broker notifies the client that the connection is unblocked once the relevant alarm conditions clear.

These are **connection-level notifications**, not per-message or per-channel. The client must support and advertise the corresponding capability. The RabbitMQ Java client provides `BlockedListener` to receive both events.

```mermaid
sequenceDiagram
    participant Pub as Java publisher
    participant MQ as RabbitMQ cluster
    participant W as Separate consumer
    Pub->>MQ: basic.publish(job-101)
    MQ-->>Pub: Publisher confirm (when accepted)
    Note over MQ: Memory / disk alarm triggered
    MQ-->>Pub: connection.blocked(reason)
    Note over Pub: Switch to throttled/safe wait mode
    Pub->>MQ: New publishes may stall
    MQ-->>W: Deliver messages already in queue
    W->>MQ: basic.ack on successful processing
    Note over MQ: Resources recover, alarm cleared
    MQ-->>Pub: connection.unblocked
    Pub->>MQ: Resume rate-limited publishing
```

This diagram shows a **conceptual sequence**. At alarm onset, unconfirmed messages may exist; when unblocking occurs and how fast backlog drains depend on cluster state, queue type, and consumers. Applications should not interpret `connection.unblocked` as "the entire system is completely healthy"; keep running health checks and watching latency.

### How Should Applications React to Both Events?

1. Mark the **publisher as send-restricted**, update metrics, and log the reason.
2. **Do not spin/retry continuously** every few milliseconds; use a *bounded* buffer or reject/defer requests per business contract.
3. Retain unconfirmed message state for reconciliation; never assume those messages were lost.
4. Let consumers on separate connections keep draining backlog if downstream systems are healthy and business rules permit.
5. Upon receiving unblocked, reopen publishing **gradually**, capping concurrency/in-flight work so the alarm does not immediately re-trigger.
6. If the connection closes or reconnects, handle it via the separate connection-failure flow; the listener does not replace reconnect logic.

Never run slow operations, synchronous DB calls, or long sleeps **directly inside** blocked/unblocked callbacks. Callbacks should update state and signal coordinators; business processing belongs on dedicated managed threads/workers.

## 8. Java Client Example: Detecting and Responding to Blocked Connections

This illustrative example uses `com.rabbitmq.client` with a long-lived connection. The app names the connection for easy lookup in RabbitMQ Management and registers `BlockedListener` immediately after opening it.

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.concurrent.atomic.AtomicBoolean;

public class ResourceAlarmObserver {
    private static final AtomicBoolean PUBLISH_BLOCKED =
            new AtomicBoolean(false);

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setPort(5672);
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // In real applications, keep the connection alive across the app lifecycle.
        try (Connection connection = factory.newConnection(
                    "invoice-api/prod/instance-01/publisher");
             Channel channel = connection.createChannel()) {

            connection.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason) {
                    PUBLISH_BLOCKED.set(true);
                    System.err.println("RabbitMQ publisher blocked: " + reason);
                    // Notify admission control and metrics.
                }

                @Override
                public void handleUnblocked() {
                    PUBLISH_BLOCKED.set(false);
                    System.out.println("RabbitMQ publisher unblocked");
                    // Resume with throttling; do not flood backlog at once.
                }
            });

            // Publisher confirms are a separate mechanism to handle in the app.
            channel.confirmSelect();

            // Keep a real application alive across its full lifecycle.
            // When sending: check PUBLISH_BLOCKED before enqueueing.
            // Never loop publishing infinitely inside callbacks.
        }
    }
}
```

**Limitations of the example:** `AtomicBoolean` only represents a **point-in-time observational flag**, not a guarantee the next message will be accepted by the broker. An alarm can fire **between** checking the flag and publishing; conversely, callbacks may arrive slightly behind broker state. You still need **bounded queues**, timeouts, publisher confirms, uncertain-publish handling, and application-level backpressure. In multi-instance publisher deployments, one connection's flag does not replace cluster-wide health/metrics.

Moreover, `try-with-resources` in the snippet only demonstrates listener registration; a real program keeps the connection open to receive events. A RabbitMQ Java client `Channel` **must not be arbitrarily shared across publishing threads**; pick a thread-safe channel management pattern suited to your app.

### Distinguishing Three Publish Outcomes

```text
Sent via client API
   ├─ Received publisher confirm ACK  → broker confirmed publish per queue semantics
   ├─ Received publisher confirm NACK → broker reported it did not accept that publish
   └─ Timed out / connection lost     → unknown whether the publish reached the broker
```

`connection.blocked` is not `basic.nack`; being blocked also does not settle the outcome of individual messages. When routing to multiple queues, confirms still differ from every consumer finishing business execution.

## 9. Separating Publisher and Consumer Connections with Spring AMQP

In Spring Boot, `RabbitTemplate` and `@RabbitListener` can share a single `CachingConnectionFactory`. Depending on configuration, multiple channels share one **physical connection**. If that connection blocks due to publishing, consumers on the same connection risk failing to send acknowledgements promptly and cannot effectively drain backlog.

Target configuration pattern:

```mermaid
flowchart LR
    API[Spring application] --> P["Publisher ConnectionFactory<br/>Connection P"]
    API --> C["Consumer ConnectionFactory<br/>Connection C"]
    P -->|publish and confirm| MQ[RabbitMQ]
    MQ -->|deliver| C
    C -->|ack / nack| MQ
```

Configuration-wise, create **two independent `CachingConnectionFactory` instances**, wiring the publisher factory to `RabbitTemplate` and the consumer factory to the listener container. Wiring snippet:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitRoleWiring {

    // Both separate ConnectionFactory beans must be configured/created beforehand.
    @Bean
    RabbitTemplate rabbitTemplate(
            @Qualifier("publisherConnectionFactory")
            ConnectionFactory publisherConnectionFactory) {
        return new RabbitTemplate(publisherConnectionFactory);
    }

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            @Qualifier("consumerConnectionFactory")
            ConnectionFactory consumerConnectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(consumerConnectionFactory);
        factory.setPrefetchCount(20);
        return factory;
    }
}
```

This is a **component wiring pattern**, not a standalone runnable app: you must define both `publisherConnectionFactory` and `consumerConnectionFactory` beans with proper host, credentials, vhost, TLS, connection names, and retry/reconnect settings. In Spring Boot, when defining multiple `ConnectionFactory` beans manually, check auto-configuration and `@Qualifier` usage so templates and listeners actually use the intended beans.

Each factory can receive a clear connection name for observability:

```java
publisherConnectionFactory.setConnectionNameStrategy(
        factory -> "invoice-api/prod/pod-17/publisher");

consumerConnectionFactory.setConnectionNameStrategy(
        factory -> "invoice-api/prod/pod-17/consumer");
```

These two lines assume the variables refer to **two distinct `CachingConnectionFactory` objects**. Naming does not create separate connections; physically separating the factories/connections creates the required boundary.

### What Else Must Be Designed for a Spring AMQP Publisher?

- Enable **publisher confirms**, typically via properties matching your Spring Boot/Spring AMQP version, and check `CorrelationData` callbacks or futures.
- Enable **publisher returns/mandatory** if unroutable messages must be detected.
- Bound **unconfirmed in-flight** messages and send buffer lengths.
- Design timeouts, retries with backoff, idempotency, and a transactional outbox when coupling events with data transactions.
- Track blocked connection counts, confirm latency, confirm timeouts, and unsent message age.

Basic configuration example when using the **Spring Boot auto-configured connection factory**:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5672,rabbit-b.internal:5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Note: when manually creating **two** `CachingConnectionFactory` beans, the properties above **may not automatically apply** to custom beans. Configure confirms and returns directly on the **publisher factory** and verify via testing.

### Should You Automatically Reconnect Right Away on `connection.blocked`?

Usually **no**. A resource alarm means the broker/cluster is protecting its resources; opening a new connection to another node in the same cluster does not clear the alarm. Reconnect only when the connection genuinely closes or experiences a recoverable transport error; when blocked, prioritize throttling inflow, observing alarms, and waiting for recovery while enforcing API/service-level policies.

## 10. Incident Response Runbook When Connections Are Blocked

When a publisher is detected as blocked, prioritize **stopping pressure from growing, preventing message loss, and preserving consumers' ability to drain backlog**. Then locate and resolve the underlying RAM/disk cause.

### Step 1 – Confirm This Is a Resource Alarm

Gather at least:

- Timestamp when `connection.blocked` first appeared, connection name, service, and instance.
- Status of the ingress node, queue leader, and other cluster members.
- Which node reports a **memory alarm** or **disk alarm**, current RAM/disk values, and configured watermark/limit settings.
- Publish, deliver, and ack rates; `ready` and `unacked` counts; DLQ and retry queues.
- Pending unconfirmed publish count, publish timeouts, and reconnect state.

RabbitMQ Management UI typically summarizes node alarms/resources and connection states. You can also run CLI commands from an authorized host or container:

```bash
# Check active alarms on the accessed node.
rabbitmq-diagnostics alarms

# Overview of broker resources and status.
rabbitmq-diagnostics status

# Analyze memory usage breakdown (when supported by CLI).
rabbitmq-diagnostics memory_breakdown

# Inspect connection state and pending send data, depending on version.
rabbitmqctl list_connections name user vhost state send_pend

# Check backlog in the relevant vhost.
rabbitmqctl list_queues -p /orders-prod name messages_ready messages_unacknowledged consumers
```

These commands are **read-only** and do not modify the broker. CLI syntax and fields can differ across versions; check help for your running RabbitMQ version. In a cluster, check **multiple nodes**; diagnostics on one node do not always show full volume details on another node.

If there is no memory/disk alarm yet connections show `flow`, focus on message flow and downstream processing capacity; do not immediately tweak watermarks.

### Step 2 – Reduce Ingress Rate

Depending on API contracts and message criticality:

1. **Rate-limit / admission-control** producers, reduce concurrency, or pause non-urgent jobs.
2. For deferrable requests, persist requests to a **pre-designed durable store**, such as a database outbox, and replay once the broker recovers.
3. If requests cannot be safely accepted, return a retryable overload response, such as HTTP `503 Service Unavailable` with appropriate retry/backoff guidance. Never return "completed" after merely attempting to publish.
4. For messages that expire in value, apply TTL or **business-approved** load shedding; avoid silently dropping mandatory data.

Never create unbounded in-memory buffers inside the publisher to "ride out" blocking. If the broker is short on RAM or disk, shifting the backlog into service heap simply moves the crash from the broker to the application.

### Step 3 – Keep Consumers Able to Process and Ack

Verify whether consumers run on a separate connection and queues remain available:

- If consumers are running but downstream DB/APIs are slow, resolve the bottleneck or cap in-flight work to prevent `unacked` buildup.
- If a bad consumer deploy caused failures, roll back to a stable release or fix the bug, then drain backlog cleanly.
- If messages repeatedly fail, implement **bounded retries** and **dead-lettering**. Check whether DLQs themselves are filling the disk.
- Before adding consumers, verify capacity of databases, third-party APIs, CPU/IO, and quorum queues. Scaling workers helps only if downstream can absorb it.

Do not raise prefetch blindly: overly high values pin many `unacked` deliveries on consumers, increasing RAM pressure and causing unfair distribution.

### Step 4 – Resolve the Underlying Resource Pressure

**If it is a memory alarm:** inspect memory breakdown, payloads, connection/channel counts, `unacked`, backlogs, and container limits. You may need to throttle producers, tune concurrency/prefetch, shrink payloads, rebalance load, or add memory. Only change memory watermarks after confirming physical bounds and testing.

**If it is a disk alarm:** locate the exact filesystem/volume storing RabbitMQ data; inspect usage and queue/DLQ growth. Expand storage/IOPS if needed, fix consumption throughput, and review stream retention or message storage policies. Never manually delete RabbitMQ data files, quorum logs, or purge queues/DLQs without business approval confirming data loss is acceptable.

**If both memory and disk alarms fire:** resolve every active alarm condition; fixing RAM while disk stays below its limit will not unblock connections.

### Step 5 – Confirm Unblock and Resume Sending Gradually

Watch `connection.unblocked`, broker status, and active alarms. Then:

1. Reopen only a small slice of publisher traffic; cap in-flight publishes.
2. Monitor publisher confirms and returned messages while reconciling uncertain requests.
3. Confirm consumers keep acking without triggering retry loops or DLQ spikes.
4. Watch queue age, free disk, RAM, alarm recurrence risk, and end-to-end latency.
5. Once stable, ramp traffic gradually toward SLO and sustainable consumption limits.

If the incident recurs immediately after unblocking, **ingress likely still exceeds sustainable processing rate** or an underlying resource issue remains unresolved.

### Step 6 – Post-Incident Review and Prevention

Record alarm start/end timestamps, triggering node, pressured queues, peak backlog, API impact, number of messages reconciled, and recovery duration. Then update alerts, load limits, capacity plans, runbooks, and resilience tests.

## 11. Estimating Backlog and Storage to Prevent Incidents

A simple calculation illustrates why queues grow and disk alarms trigger:

Suppose:

- Incoming publish rate: **900 messages/second**.
- Total sustainable consume/ack rate: **500 messages/second**.
- Traffic spike duration: **5 minutes = 300 seconds**.
- Average payload: **8 KB/message** (using decimal KB for quick estimation).

Without throttling or shedding, backlog grows by approximately:

\[
\Delta N = (900-500)\times 300 = 120\,000\text{ messages}
\]

Raw payload bytes alone for that added backlog:

\[
120\,000\times8\text{ KB}\approx960\text{ MB}
\]

If the queue is a **three-member quorum queue**, cluster-wide storage/replication footprint can be significantly larger than a single payload copy; actual disk usage **is not simply always exactly 3x payload**, due to encoding, metadata, logs, segments, optional compression, and space reclamation behavior. Measure actual usage per node via metrics.

Takeaway: for the broker to drain a spike backlog, **processing rate must exceed incoming message rate** for a period afterward. If ingress stays at 900/s forever while processing caps at 500/s, queues will never shrink after the alarm clears.

### Memory and Disk Thresholds Do Not Replace Queue Limits

Example syntax in `rabbitmq.conf`:

```ini
# Illustrative syntax ONLY, NOT general recommended values.
vm_memory_high_watermark.relative = 0.4
disk_free_limit.absolute = 8GB
```

Memory/disk thresholds are **broker safety nets**, usually broader in scope than a single queue. Queue length/byte caps, TTL, retention, max message size, and rate limiting must match business requirements, queue types, and broker version. Never lower `disk_free_limit` near 0 just to "silence" a disk alarm: doing so risks running the disk completely out of space.

In Kubernetes, coordinate:

- Appropriate CPU/memory requests and limits.
- Persistent volumes sized with sufficient capacity and IOPS; monitor every pod/node.
- Quorum queue/replica placement characteristics and storage growth under load.
- Topology backup/restore schedules, quorum readiness checks, and node upgrade/replacement policies.

Temporarily adding disk or RAM can clear an alarm, yet you must still fix the backlog/rate mismatch to avoid hitting the new ceiling.

## 12. Designing Proactive Monitoring and Alerting

| Metric Group | Early Warning to Watch | Action |
| --- | --- | --- |
| Memory used / limit / alarm per node | Steady rise or approaching watermark | Inspect queues, channels, unacked, and memory breakdown |
| Free disk / limit / alarm per node | Free space nearing limit or falling rapidly | Inspect volumes, growth rate, and replication overhead |
| Blocked publishing connections | Any connection blocked for a meaningful window | Throttle producers, analyze resource alarm |
| Publisher confirms | Rising confirm latency, high in-flight count, timeouts | Correlate alarms, disk IO, quorum, and publish retries |
| Queue `ready` / message age | Growing backlog and breached wait SLO | Scale valid bottlenecks or throttle traffic |
| Queue `unacked` | Spiking or failing to drain | Check prefetch, consumer logic, and downstream |
| DLQ, retry queues | Steady growth, aging messages | Fix consumer bugs, curb retry loops, schedule DLQ handling |
| Cluster/queue availability | Lost node, leader election, lost quorum | Recover members, inspect partitions/network |
| Business outcomes | Falling completion rate, tasks stuck `PENDING` past SLA | Handle incident based on user impact |

Alert thresholds should reflect **SLOs, actual traffic, node capacity, and expected recovery time**. For instance, "10 GB free disk" means very different things at 100 MB/min vs. 10 GB/min write speeds. Monitor both **current values** and **burn rate toward limits**.

### A Minimal Dashboard

Arrange four signal groups side by side:

```text
RABBITMQ CLUSTER
  Nodes: memory alarm | disk alarm | disk free | RAM used
  Connections: blocked | flow | reconnects | channel count
  Queues: ready | unacked | publish/deliver/ack rate | DLQ depth
  Business: publish success/unknown | job latency | job completed / failed
```

When broker metrics look healthy while users wait too long for jobs, check **business and consumer state**. Conversely, when APIs report success while publisher confirm timeouts climb, check whether APIs are returning success before reliably persisting requests.

## 13. Common Mistakes

### Mistake 1 – Reconnecting to Another Node When Blocked

**Why it is wrong:** alarms can apply cluster-wide, so reconnecting adds extra sockets and TLS/AMQP handshakes while the broker is already starved for resources. Reconnect only when a connection actually closes or hits transport failure; when blocked, throttle publishing and fix resource pressure.

### Mistake 2 – Raising Timeouts and Calling It Fixed

**Why it is wrong:** raising timeouts may suppress errors during brief blocks, yet does not shrink backlogs. You must fix the root cause and distinguish **uncertain publish outcomes** from confirmed failures.

### Mistake 3 – Raising Prefetch or Adding Workers Without Checking Downstream

**Why it is wrong:** consumers may hold even more `unacked` messages and stall on a DB or third-party API, worsening RAM usage and latency. Measure completion throughput, latency, concurrency, and downstream capacity first.

### Mistake 4 – Sharing One TCP Connection for Critical Publishing and Consuming

**Why it is wrong:** publisher blocking can interfere with consumer acknowledgements on the same connection, stalling queue drainage. Separate physical connections when appropriate.

### Mistake 5 – Deleting Queues or DLQs to Bypass a Disk Alarm

**Why it is wrong:** you can lose critical messages, audit data, or retry capability. Purge/delete only after confirming data may be discarded, archival/recovery plans exist, and business owners approve.

### Mistake 6 – Lowering Disk Limit or Raising Memory Watermark to Silence Warnings

**Why it is wrong:** this merely moves the safety guard closer to physical exhaustion. Adjust thresholds only based on resource budgets, workload behavior, and load testing.

### Mistake 7 – Treating `connection.unblocked` as "All Messages Were Processed"

**Why it is wrong:** unblocked only states the connection is no longer blocked by an alarm at that moment. Messages may still sit in queues, be in flight, await retries, or sit in DLQs; check publisher confirms, consumer acks, and business state.

## 14. Hands-On Exercise in a Test Environment

**Goal:** observe a resource alarm and application response without causing an incident in production.

Prepare a **dedicated test** RabbitMQ cluster or broker with Management UI enabled, a Java/Spring AMQP publisher with `BlockedListener`, a consumer on a **separate connection**, durable queues, and dashboard metrics.

Follow in sequence:

1. Start the publisher with client-provided name `alarm-demo/local/publisher`; give the consumer `alarm-demo/local/consumer`.
2. Publish a small batch of messages and verify normal publisher confirms and consumer acks.
3. Trigger a controlled test condition activating a **memory or disk alarm** using pre-prepared test settings. Bound message count, size, and duration; never fill a shared disk or adjust thresholds on production.
4. Observe alarms in Management UI/CLI, connection states, and logs from `handleBlocked(reason)`.
5. Verify the publisher **throttles/stops accepting new work** instead of retrying continuously; confirm the consumer still drains available messages where possible.
6. Restore test thresholds/resources, verify `handleUnblocked()`, publisher confirms, and declining queue backlog.
7. Test closing the publisher connection while unconfirmed messages exist; verify the app records uncertain state and applies retry/idempotency logic.
8. Record publish latency, in-flight counts, ack rate, and recovery time. Afterward, restore all test configuration to baseline.

**Passing criteria:** the app detects the alarm, avoids reconnect/retry loops, avoids unbounded RAM queues, never reports success for unrecorded work, and recovers cleanly after unblocking.

### Self-Check Questions

1. One node in a cluster is low on disk, while a publisher connects to another node. Why can the publisher still get blocked?
2. RabbitMQ Management shows a connection in `flow`, with no RAM/disk alarm. Should you raise `disk_free_limit`? What should you check first?
3. Upon receiving `connection.blocked`, should a publisher return `SUCCESS`, retry immediately without limits, or apply backpressure? Why?
4. Why can having consumers on the same connection as publishers delay clearing a resource alarm?
5. A message is published, and the connection drops before confirm. What design prevents **loss** and **duplicate processing**?
6. Queue `ready` dropped, yet the disk alarm stays active. List remaining causes to inspect.

**Answer hints:** (1) alarms can propagate cluster-wide; (2) `flow` is a separate throttling mechanism—check throughput/queues/downstream; (3) apply backpressure aligned with API contracts and durable persistence if needed; (4) acks on the shared connection are affected; (5) event IDs, confirms, cautious retries, outbox, and idempotent consumers; (6) unreclaimed logs/segments, DLQs, other volumes, other queues' data, disk limit, and other cluster members.

## 15. Conclusion

RabbitMQ blocks publishing connections during **memory/disk resource alarms** to protect the broker from resource exhaustion. A blocked connection **does not mean it closed**, nor does it mean messages were confirmed or lost. Applications should listen for `connection.blocked`/`connection.unblocked`, apply backpressure, bound queued data, distinguish uncertain publish outcomes, and enforce idempotency.

Operationally, inspect **the entire cluster**, pinpoint the exact node and resource triggering the alarm, keep consumers able to receive/ack on separate connections, and clear backlogs or add capacity in a controlled manner. **Do not rely on continuous reconnects, arbitrary purges, or threshold tweaks to hide root causes.** Safe recovery requires watching the broker, publisher confirms, consumer acknowledgements, and business completion states together.

### References for Further Study

- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarm principles and impact scope.
- [RabbitMQ – Flow Control](https://www.rabbitmq.com/docs/flow-control): distinguishing flow control from resource alarms.
- [RabbitMQ – Memory Use](https://www.rabbitmq.com/docs/memory): monitoring memory and configuring watermarks.
- [RabbitMQ – Disk Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk limits and monitoring.
- [RabbitMQ – Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing publisher confirms and consumer acknowledgements.
