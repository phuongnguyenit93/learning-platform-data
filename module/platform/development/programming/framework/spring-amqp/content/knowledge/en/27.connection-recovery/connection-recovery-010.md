# Blocked Connections Due to Memory or Disk Limits

## 1. Why Can an Open RabbitMQ Connection Fail to Send Messages?

When building asynchronous systems with **Spring AMQP**, `RabbitTemplate` publishes messages through an **exchange**, **bindings** route them to **queues**, and `@RabbitListener` pulls messages for processing. Two common misconceptions are: "if the TCP connection is still open, publishers can always send normally," or "if sending hangs, reconnecting fixes it."

RabbitMQ uses **resource alarms** to protect itself when node resources approach exhaustion:

- **Memory alarm:** RabbitMQ memory consumption exceeds the configured `vm_memory_high_watermark`.
- **Disk alarm:** available free disk space drops below the configured `disk_free_limit`.

When an alarm triggers, the broker **stops reading from connections that publish messages**, applying backpressure. The connection stays alive, yet publishing slows down, blocks, and may time out or raise I/O errors. Once the alarm clears, the broker allows publishing to resume. This is a **blocked connection**, distinct from a TCP disconnect.

**Topic of this lesson:** how to recognize, prevent, and handle blocked connections caused by RAM/disk limits in **RabbitMQ + Spring AMQP**, while distinguishing connection restoration from **end-to-end message delivery reliability**.

After this lesson, you will be able to:

1. Explain memory/disk alarm thresholds, blocking/unblocking mechanics, and cluster-wide impact.
2. Interpret RabbitMQ's `connection.blocked`/`connection.unblocked` signals and Spring AMQP's corresponding events.
3. Separate producer and consumer connections so workers can still drain resources.
4. Diagnose alarms using RabbitMQ Management, CLI tools, logs, and Spring Boot metrics.
5. Handle publisher confirms, timeouts, retries, outboxes, and recovery without losing or duplicating business effects.

> This document covers **RabbitMQ AMQP 0-9-1** and **Spring AMQP 2.x/3.x**. Exact API/config names and default watermarks vary across RabbitMQ, Spring Boot/Spring AMQP versions, and container runtimes. Always verify against your running version rather than assuming fixed defaults across every environment.

## 2. Broker Resource Alarm Mechanics

### 2.1. Memory Alarm

RabbitMQ uses RAM for queue state, connections/channels, consumers, buffers, metadata, and internal operations. When usage reaches the node's `vm_memory_high_watermark`, RabbitMQ raises a **memory alarm** to throttle publishers from adding more data.

This threshold can be configured as a fraction of broker-detected RAM or an absolute byte limit. In containers/Kubernetes, broker-detected host RAM and the container's cgroup memory limit may diverge from expectations; documentation often recommends absolute thresholds inside containers. **Never raise the watermark close to 100% of RAM just to silence alarms:** the OS can still kill the RabbitMQ process on OOM.

### 2.2. Disk Alarm

RabbitMQ requires disk space for messages, queue metadata, and internal files. If free space falls below `disk_free_limit`, the broker throttles publishers to avoid running completely out of disk.

Key points:

- **Disk alarms measure free disk space**, not directly the total number of queued messages.
- Durable queues, persistent messages, quorum queues, and storage engines generate varying disk footprints.
- Only adding disk space or draining legitimate data resolves the root cause; lowering the limit arbitrarily makes things worse.
- Actual disk usage may not drop instantaneously as messages get ACKed; it depends on RabbitMQ segment files and compaction/garbage collection.

### 2.3. Who Gets Blocked?

~~~text
                  RabbitMQ cluster
                 +------------------+
Node A ----------| MEMORY alarm     |
                 | or DISK alarm    |
                 +------------------+
                          |
                 Cluster-wide alarm
                          |
      +-------------------+-------------------+
      |                                       |
      v                                       v
Producer connection                     Consumer-only connection
RabbitTemplate.publish                  @RabbitListener receive/ACK
      |                                       |
      v                                       v
Broker stops reading publishes          Continues consuming
      |                                 (if on separate connection)
      v                                       |
Pending confirm / timeout                     v
                                        Queues get a chance to drain
~~~

**Cluster alarms have cluster-wide scope:** if **any single node** triggers a memory/disk alarm, all other nodes enforce the same block on publishing connections. Changing DNS or pointing publishers to a healthy node will not necessarily clear the block.

RabbitMQ prioritizes keeping consumption active so consumers can read and ACK messages, relieving resource pressure. However, if **producers and consumers share the same TCP connection**, blocking a publisher can stall other traffic sharing that connection too. This is why Spring AMQP recommends **a dedicated publisher connection** when appropriate.

In RabbitMQ Management/CLI, connections show statuses such as:

| Status | Alarm-Related Meaning |
| --- | --- |
| `running` | Connection is operating normally. |
| `blocking` | Broker is in publish-blocking mode, though this connection has not yet published in a way that halts it. |
| `blocked` | Connection attempted to publish and the broker is currently pausing reads on it. |
| `flow` (when displayed by version/UI) | **Transient** backpressure/flow control due to publish rate, distinct from prolonged resource alarms; inspect further metrics. |
| `closed` / lost connection | TCP/AMQP connection is no longer active; a separate recovery scenario. |

Never assume "the alarm is gone" just because a connection has not entered `blocked`: the broker may be in `blocking`, or the app hasn't attempted a publish yet. Always check **per-node alarms** and cluster state.

## 3. What Happens When the Broker Blocks a Publisher

Example order service sending `order.created`:

~~~text
10:00:00  RabbitTemplate.convertAndSend("orders.x", "order.created", ...)
10:00:01  RabbitMQ node A crosses memory watermark.
10:00:01  Resource alarm takes effect cluster-wide.
10:00:01  Broker sends connection.blocked notification (to capable clients).
10:00:02  New publishes on the connection are throttled/blocked.
10:00:05  Publisher confirms slow down or caller/futures time out.
10:00:10  Consumers keep processing and freeing resources.
10:00:12  Alarm clears across all relevant nodes.
10:00:12  Broker sends connection.unblocked.
10:00:13  Publishing resumes; app reconciles uncertain-outcome messages.
~~~

This timeline is **illustrative**, not a RabbitMQ timing guarantee. Note:

- `connection.blocked` is a **broker notification**, not a TCP connection close.
- The broker may stop reading frames from the client; publishes and publisher confirms can stall or fail.
- If both memory and disk alarms are active, `connection.unblocked` arrives **only after all active resource alarms clear**; no duplicate blocked notifications are sent per additional alarm.
- The broker suspends heartbeat checks on connections blocked by resource alarms under its protocol rules. Even so, the app can hit socket, transaction, caller, or HTTP timeouts; never assume requests will wait forever and succeed cleanly.

**Critical property:** if `RabbitTemplate.convertAndSend()` ran and the application **has not received a publisher confirm**, it cannot know whether the broker received the message. Retrying after a timeout risks duplicating a message the broker actually accepted.

## 4. Distinguishing Blocked Connections, Disconnections, and Publisher Flow Control

| Scenario | Connection Still Open? | Signals | Primary Response |
| --- | --- | --- | --- |
| **Memory/disk alarm** | Usually yes | `connection.blocked`, `blocking/blocked` state, RabbitMQ alarms, delayed confirms. | Relieve RAM/disk pressure, throttle publishing, keep consumers running. |
| **Network drop/broker restart** | No or unstable | Shutdown, IOException, reconnect/recovery, closed channels. | Recover connections/topology, reconcile uncertain publishes. |
| **Transient flow control** | Yes | `flow` state, slower publishing when ingress outpaces downstream handling. | Tune producer/consumer rates, inspect throughput. |
| **Misconfigured routing** | Yes | Publisher return/unroutable (if mandatory enabled), target queue empty. | Fix exchange, routing key, binding, or queue; adding RAM/disk will not help. |
| **Consumer backlog** | Yes | Growing queue depth, consumer lag, high processing latency; can later trigger alarms. | Tune consumers, prefetch, concurrency, and message retention policies. |

**Blocked connections are not "cured" by aggressive reconnect loops.** The broker remains under the same resource pressure and will block new connections too; reckless reconnecting adds connections, consumes more RAM, and obscures the real cause.

## 5. Monitoring Blocked/Unblocked Events in Spring AMQP

RabbitMQ supports the AMQP 0-9-1 extension:

- `connection.blocked`: broker notifies the client that the connection is blocked, optionally with a reason.
- `connection.unblocked`: broker notifies the client that the block has cleared.

The RabbitMQ Java client supports `com.rabbitmq.client.BlockedListener`. Since **Spring AMQP 2.0**, Spring's connection abstraction supports blocked listeners; `AbstractConnectionFactory` publishes **`ConnectionBlockedEvent`** and **`ConnectionUnblockedEvent`** to the Spring application event bus.

Example event observer (Spring Boot + `spring-boot-starter-amqp`):

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitConnectionAlarmObserver {
    // Simple example for a single-connection publishing flow.
    private final AtomicBoolean blocked = new AtomicBoolean(false);

    @EventListener
    public void onBlocked(ConnectionBlockedEvent event) {
        blocked.set(true);
        System.err.println("RabbitMQ connection blocked: " + event);
        // Production: update metrics, incident status, or admission control.
    }

    @EventListener
    public void onUnblocked(ConnectionUnblockedEvent event) {
        blocked.set(false);
        System.out.println("RabbitMQ connection unblocked: " + event);
        // Production: resume at a controlled rate; avoid bursting all backlog at once.
    }

    public boolean isBlocked() {
        return blocked.get();
    }
}
~~~

**Production note:** events may arrive from **multiple connections** (including dedicated publisher connections). A single `AtomicBoolean` here only illustrates observation; with multiple connections, track **state per connection/instance** or pair broker metrics with a publisher circuit breaker. Never use this flag as the sole source of truth for whether messages were sent.

In Spring AMQP **prior to 2.0**, these Spring events did not exist. On legacy stacks needing client signals, look at registering a `BlockedListener` directly on the RabbitMQ Java client connection with lifecycle management; do not copy Spring event code onto older versions.

### Keep Event Callbacks Lightweight

Event handlers should only flip state, record logs/metrics, and trigger rate limits. **Never run slow queries, batch publishes, long sleeps, or call `RabbitTemplate` inside a `connection.blocked` callback**: the callback may execute on a connection-event thread and worsen congestion.

## 6. Separating Publisher and Consumer Connections

### 6.1. Why Separate Them?

Suppose a `@RabbitListener` receives a message and then publishes a notification via `RabbitTemplate` **on the same TCP connection**. When the broker blocks that connection due to a memory/disk alarm, publishing can stall connection activity and hinder the consumer from ACKing and freeing messages. The system can enter a deadlock-like loop:

~~~text
Memory pressure -> blocks publisher on shared connection
       ^                             |
       |                             v
       +-- RAM not freed <- consumer/ACK also impacted
~~~

With Spring AMQP support, configure `RabbitTemplate` to use a separate publisher connection:

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitPublisherConnectionsConfig {
    @Bean
    RabbitTemplate rabbitTemplate(CachingConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setUsePublisherConnection(true);
        return template;
    }
}
~~~

With a compatible `CachingConnectionFactory`, `RabbitTemplate` now uses a separate **publisher connection**, while listener containers use the consumer connection. `setUsePublisherConnection(true)` is supported since Spring AMQP **2.0.2**; in Spring Boot, note that defining a custom `RabbitTemplate` bean replaces the auto-configured template, so verify `MessageConverter`, `mandatory`, retry, confirms, and callbacks are preserved.

This **separates TCP connections within the same broker/cluster**—it does not bypass resource alarms. When RabbitMQ runs low on resources, the separate publisher connection still gets blocked, yet the consumer connection retains a path to read and ACK messages to relieve pressure.

**Important exception:** if a producer publishes inside a **transaction started by a listener container**, Spring AMQP may reuse the listener transaction's channel even when `usePublisherConnection` is true. In that case, absolute isolation is not guaranteed; decouple publishing from the listener transaction using an outbox or another messaging pattern.

### 6.2. When to Use Two Separate `CachingConnectionFactory` Beans?

In complex setups, you can define two distinct `CachingConnectionFactory` beans with different limits/settings for producers and consumers. Fully configure credentials, SSL, heartbeats, publisher confirms, exception handling, and `RabbitAdmin` wiring for each factory. Be careful not to accidentally declare **exclusive/anonymous queues** on the publisher connection and try consuming them on another connection, because exclusive queues are tied to their owning connection.

For most modern Spring AMQP apps, try `setUsePublisherConnection(true)` before introducing two separate connection factories.

## 7. Adapting Publishers to Backpressure and Uncertain Outcomes

### 7.1. What Should the Application Do When Blocked?

1. **Shift publishing into load-shedding mode**: throttle rates, cap in-flight requests, or pause picking up new publish work. Never buffer unbounded requests in RAM.
2. **Keep pending outbound work in a durable store** (transactional outbox, job table, or durable event log) before publishing.
3. **Never promise a message was delivered** just because `RabbitTemplate.convertAndSend()` returned. Under blocked connections, distinguish Java method completion from broker acceptance.
4. **Bound confirm wait times**; on timeout, record the outcome as **UNKNOWN** rather than assuming `NOT_PUBLISHED`.
5. **Once unblocked**, replay at a controlled pace with the same business event ID and check publisher confirms; consumers must be idempotent.

### 7.2. Publisher Confirms and Returns

In Spring Boot, enable publisher confirms and returns:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

A publisher attaching a stable message ID across attempts:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReliableOrderEventPublisher {
    private final RabbitTemplate template;

    public ReliableOrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData publishOrderEvent(String eventId,
                                             String payload) {
        CorrelationData cd = new CorrelationData(eventId);

        template.convertAndSend(
                "orders.events.x",
                "order.created",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                cd
        );
        return cd;
    }
}
~~~

The caller or outbox dispatcher inspects `cd.getFuture()` and `cd.getReturned()` according to the **matching Spring AMQP version's** confirm/return mechanics:

~~~java
CorrelationData cd = publisher.publishOrderEvent(eventId, payload);

cd.getFuture().whenComplete((confirm, error) -> {
    if (error != null || confirm == null || !confirm.isAck()) {
        // No proof the broker accepted the publish.
        // Record retry/UNKNOWN per policy, keeping eventId unchanged.
        return;
    }

    if (cd.getReturned() != null) {
        // Broker may confirm ACK yet return the message as unroutable.
        // Fix topology/routing before retrying.
        return;
    }

    // Publish confirmed by broker with no returned message.
    // Still does not prove a consumer processed the business logic.
});
~~~

**Assumptions for this example:**

- Exchange `orders.events.x` exists with matching type/arguments.
- Queue `orders.created.q` is bound with routing key `order.created`.
- Publisher confirm type is `correlated`; `mandatory`/returns are enabled.
- Callback results are persisted durably; the code above shows only the **decision branches**, omitting the repository/outbox and timeout handling.

With the custom `RabbitTemplate` from section 6, Spring Boot's `spring.rabbitmq.template.mandatory` property may not auto-apply as it does on the auto-configured bean. **Set `template.setMandatory(true)` explicitly** if mandatory returns are required, and verify all settings against the live factory.

### 7.3. Unknown Outcomes and Idempotency

When the broker accepts a publish and the publisher gets blocked or disconnected before receiving the confirm, **retrying** can deliver the message twice. Safety pattern:

~~~text
business operation ID = ORDER-123-CREATED
              |
              v
outbox(eventId = fixed UUID, state = PENDING)
              |
       publish attempt #1 ------> confirm timeout / UNKNOWN
              |
       retry attempt #2 with same eventId
              |
              v
Consumer inbox UNIQUE(eventId)
  first time  -> execute business action
  later times -> skip duplicate
~~~

Never change the event ID after a timeout. Consumers need business-layer idempotency, such as a unique constraint on `event_id` recording results within the same database transaction. Especially when messages trigger payments, emails, or shipments, never rely on default broker **exactly-once delivery**.

## 8. Analyzing Alarms with RabbitMQ Management and CLI

### 8.1. Broker Inspection Commands

Run **on a RabbitMQ node** with CLI privileges (or inside its container). These commands **observe** state without altering thresholds:

~~~bash
# List active resource alarms across the cluster.
rabbitmq-diagnostics alarms

# Health check: non-zero exit code while any alarm is active.
rabbitmq-diagnostics check_alarms

# Node status (memory, disk, runtime).
rabbitmq-diagnostics status

# Memory usage breakdown by category.
rabbitmq-diagnostics memory_breakdown

# Inspect publisher/consumer connections and blocking/blocked state.
rabbitmqctl list_connections name state

# Inspect queues, ready/unacked counts, and consumer counts.
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
~~~

In a cluster, pass `--node`/`-n` per your CLI version's syntax to inspect **individual nodes**, because an alarm can originate on a node other than the one your app connects to. With multiple virtual hosts, specify the target vhost when listing queues.

### 8.2. Quick Investigation Table

| Symptom | First Check | Practical Meaning |
| --- | --- | --- |
| `connection.blocked` and memory alarm | `rabbitmq-diagnostics alarms`, `memory_breakdown`, queue backlogs, connection/channel counts. | Broker needs lower memory footprint or appropriate capacity increase. |
| Disk alarm | `alarms`, `status`, filesystem/quota/PVC, logs, and queue storage. | Low free space; address storage consumption or capacity. |
| Publishing hangs with no blocked events | Broker connection states, confirm latency, I/O, client version/capabilities. | Could be flow control, network congestion, channel pool exhaustion, or missing metrics. |
| Consumers fail to drain queue | Check `messages_ready`, `messages_unacknowledged`, concurrency, prefetch, and consumer errors. | Consumers stalled or not ACKing; scale workers only after finding root cause. |
| Broker shows alarms cleared, yet retries keep failing | Check publisher connection, sockets, confirms, topology, and circuit breakers. | Unblocking does not mean previously pending publishes succeeded. |

### 8.3. Metrics and Alerts

Monitor both the broker and applications:

| Area | Metrics/Signals Needed | Suggested Action |
| --- | --- | --- |
| Broker memory | RAM used, `vm_memory_high_watermark`, `memory_alarm`. | Alert **before** hitting watermark; identify RAM-heavy queues/connections. |
| Broker disk | Free disk space, disk limit/alarm, write rate. | Expand storage or enforce valid retention; keep draining consumers healthy. |
| Broker connections | `blocked`/`blocking` counts, block duration, connection/channel counts. | Detect backpressure and improper connection sharing. |
| Broker queues | Ready/unacked messages, oldest message age, consumer throughput. | Detect backlogs and resource growth drivers. |
| Publishers | Publish attempts, confirm ACK/NACK/timeouts, returned messages, in-flight count. | Separate successes, failures, and unknown outcomes. |
| Business | Outbox age, pending events, consumer intake, end-to-end lag. | Know whether business processing has stalled. |

Avoid using per-message IDs as Prometheus/Micrometer metric labels due to high cardinality. Keep event IDs in logs, traces, and outbox/inbox tables.

## 9. Recovering Properly When the Broker Runs Low on Memory or Disk

### 9.1. Memory Alarm Runbook

1. Identify which node triggered the alarm and compare usage against the active watermark/limit; inspect `memory_breakdown`.
2. Check queue backlogs, high `unacked` counts, oversized prefetch, stalled consumers, connection/channel spikes, and huge payloads.
3. Let **healthy consumers keep ACKing** over a separate connection; slow down publishing or pause fetching new outbound tasks.
4. Fix the root cause: scale consumers or fix slow handlers, cap backlogs/payloads, patch leaks, or allocate more RAM as appropriate.
5. Once the alarm clears, confirm `connection.unblocked`, dropping confirm latencies, active consumers, and controlled outbox draining.

Avoid **purging queues** to free RAM unless you have verified the messages can safely be discarded; purging destroys unprocessed business data. Also avoid raising `vm_memory_high_watermark` arbitrarily to hide alarms.

### 9.2. Disk Alarm Runbook

1. Check filesystems/PVCs running out of space, quotas, logs, RabbitMQ files, and the data directory mount.
2. Identify queues, persistent message traffic, aged messages, DLQ backlogs, and retention policies driving disk growth.
3. Expand storage or apply approved retention cleanup while keeping consumers able to drain queued messages.
4. Never manually delete files inside the **RabbitMQ data directory** while the broker is running; doing so can corrupt queue state.
5. Wait until the broker sees free space above threshold and all alarms clear, then verify publishers, consumers, and message integrity.

Systems using quorum queues or replication must account for space across each node and replica. One node running out of disk can throttle publishers across the entire cluster.

### 9.3. Why Not Recover via Mass Reconnects?

While a resource alarm is active, reconnecting does not add RAM or disk and creates extra connection/channel churn, increasing memory overhead. Once the alarm clears, existing healthy connections receive `connection.unblocked` and resume. Reconnect only when **a connection actually fails**; use backoff/jitter and attempt limits rather than cycling thousands of connections.

## 10. Tricky Case: A Consumer Also Publishes Downstream Events

For example, a listener processes `payment.completed` and then publishes `invoice.created` before ACKing. If publisher and consumer share a connection, a resource alarm can stall queue draining. Separating connections as in section 6 lowers that risk, yet key questions remain:

- If **publishing `invoice.created` ends with an unknown outcome**, should the consumer ACK `payment.completed` or not?
- If the listener retries, will it create two invoices?
- If publishing occurs inside a consumer transaction, does it actually use the separate publisher connection?

A resilient pattern is the **transactional outbox**:

~~~text
@RabbitListener receives payment.completed
           |
           v
DB transaction:
  1. Persist idempotency record for payment event
  2. Save/update invoice state
  3. Insert outbox event invoice.created
           |
           v
DB commit -> listener ACKs
           |
           v
Separate dispatcher publishes outbox with confirms/returns
           |
           v
Alarm -> retain outbox row, retry with backoff
Unblock -> resume publishing, keep eventId immutable
~~~

This way, the consumer does not **block waiting on `RabbitTemplate` publishes** to finish business processing while the broker is resource-constrained. The outbox prevents losing events between DB commit and publish; inbox/idempotency prevents duplicate side effects on redeliveries.

## 11. Verification Lab

**Context:** A Spring Boot service with a `RabbitTemplate` sending `order.created`, a `@RabbitListener` consuming `orders.created.q`, and RabbitMQ running in an **isolated test environment**.

### 11.1. Prepare Topology

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderQueueTopology {
    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events.x", true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable("orders.created.q").build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue,
                          DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    @RabbitListener(queues = "orders.created.q")
    public void handle(String eventId) {
        // In production, persist processed eventId to prevent duplicates.
        System.out.println("Consumed order event: " + eventId);
    }
}
~~~

### 11.2. Test Steps

1. Start the broker, producer, and consumer. Ensure the `order.created` binding works; observe normal publish confirms and consumer ACKs.
2. Enable listeners for `ConnectionBlockedEvent`/`ConnectionUnblockedEvent`; observe connection state in Management UI.
3. **Only in an isolated test environment**, have an administrator simulate a memory or disk alarm via controlled threshold tuning. **Record initial thresholds and restore them accurately after the test.** Never deliberately fill real disks or test on shared clusters.
4. While the alarm is active, publish several fixed event IDs; log timestamps for `convertAndSend` and publisher confirms (if any). Observe `blocking/blocked`, timeouts, and consumer behavior.
5. Enable a separate publisher connection via `setUsePublisherConnection(true)` and compare whether consumers keep receiving/ACKing while publishers are blocked.
6. Restore resources/thresholds; wait for `connection.unblocked` and confirm `rabbitmq-diagnostics check_alarms` reports clean. Verify producers gradually drain backlogs.
7. Deliberately induce a publish **without a clear confirm**, then replay the same event ID via the outbox. Verify the idempotent consumer produces only one business outcome.
8. Test an invalid queue/routing key to distinguish **publisher return** from **resource blocked**.

Record observations per step:

| Timestamp | Broker Alarm | Connection State | Event ID | Publisher Confirm/Return | Consumer Received | Conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| Before alarm | None | `running` | `evt-01` | Confirm ACK | Yes | Normal path. |
| During alarm | Memory/disk | `blocked` | `evt-02` | None/timeout | Unknown | **Do not conclude the message was lost.** |
| After unblock | None | `running` | `evt-02` | Re-checked | Yes or no | Reconcile by eventId. |

### Self-Check Questions

**Q1.** RabbitMQ emits `connection.blocked`, yet the Java app has not lost its TCP connection. Will immediately reconnecting resolve a memory alarm?

**Answer:** No. The resource alarm remains active and can block new connections too. Relieve resource pressure, throttle producers, let consumers process/ACK, and verify `unblocked`.

**Q2.** A producer publish times out while the broker is blocked. Can you conclude the message never reached RabbitMQ?

**Answer:** No. The outcome is uncertain; retries must preserve `eventId` and consumers must enforce idempotency against duplicates.

**Q3.** Can you connect to node B to avoid an alarm caused by node A running out of disk in the same cluster?

**Answer:** Do not expect that to work. Resource alarms apply **cluster-wide**; resolve the alarmed node.

**Q4.** With `setUsePublisherConnection(true)` enabled, do publishes inside a consumer transaction always use the separate connection?

**Answer:** No. Spring AMQP may reuse the listener transaction's channel; verify configuration and consider an outbox to decouple them.

**Q5.** Does receiving `ConnectionUnblockedEvent` mean all prior publishes succeeded?

**Answer:** No. The event only signals the broker lifted the block; prior operations/confirms still require verification, reconciliation, and safe retries for uncertain outcomes.

## 12. Common Design Mistakes

| Mistake | Consequence | Proper Approach |
| --- | --- | --- |
| Treating `blocked` as connection down. | Constant reconnects adding extra broker load. | Distinguish alarms, blocked state, and socket errors. |
| Sharing one connection between publisher and consumer when consumers must drain backlogs. | Circular stall risk and delayed ACKs. | Consider a separate publisher connection; note transaction exceptions. |
| Ignoring publisher confirms/returns. | Unknown whether broker accepted and routed messages. | Enable correlated confirms and mandatory returns where needed. |
| Retrying with a new event ID after timeout. | Consumers may execute side effects twice. | Keep business event IDs stable and enforce idempotency. |
| Buffering unsent messages only in RAM. | Producer crashes lose pending work. | Use a transactional outbox or durable source job queue. |
| Raising watermarks or lowering disk limits blindly. | Masks real issues, risking OOM or full disk failures. | Use capacity planning and analyze resource consumers. |
| Monitoring only queue depth. | Misses unpublished messages, in-flight confirms, or post-ACK tasks. | Monitor outbox, broker, consumers, and business outcomes together. |

## 13. Key Takeaways

A **blocked connection** caused by a **memory/disk resource alarm** is RabbitMQ's self-protection mechanism that **pauses accepting publishes** while TCP connections remain alive. Alarms apply cluster-wide and clear only when resources satisfy thresholds; switching nodes or reconnecting rarely fixes the cause. In **Spring AMQP**, monitor **ConnectionBlockedEvent/ConnectionUnblockedEvent**, separate publisher and consumer connections where appropriate (`RabbitTemplate.setUsePublisherConnection(true)`), and combine publisher confirms/returns, backpressure, outboxes, bounded retries, and idempotency for reliable recovery. Even after receiving `unblocked`, **always reconcile messages with uncertain publish outcomes**.

### Official References

- [RabbitMQ: Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms) — alarm triggers and cluster-wide scope.
- [RabbitMQ: Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked) — `connection.blocked`, `connection.unblocked`, and `BlockedListener`.
- [RabbitMQ: Memory Threshold](https://www.rabbitmq.com/docs/memory) — calculating and configuring memory watermarks.
- [RabbitMQ: Diagnostic CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8) — `alarms`, `check_alarms`, and `memory_breakdown`.
- [Spring AMQP: Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html) — Spring connection events and separating connection paths.
- [Spring AMQP: RabbitTemplate and Separate Publisher Connection](https://docs.spring.io/spring-amqp/reference/amqp/template.html) — `setUsePublisherConnection` and transactional limitations.
