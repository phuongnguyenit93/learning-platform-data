# Producer Throttling, Flow Control, and Broker Resource Limits

> **Chapter:** Performance. **Context:** In **SPRING_AMQP**, an application uses `RabbitTemplate` to publish events via exchanges, routing keys, and bindings to RabbitMQ; `@RabbitListener`s process asynchronously, handling ACKs, retries, dead-lettering, and occasionally transactions. This lesson focuses on **keeping publish rates and unconfirmed in-flight messages within bounds**, understanding broker **flow control/resource alarms**, and designing **backpressure** so the system stays stable whenever producers outpace RabbitMQ or consumers.

## 1. Why a "Very Fast" Publisher Can Slow Down the Whole System

Suppose an order API receives 10,000 requests per second. Each request writes to the database and publishes `OrderCreated` via `RabbitTemplate` to exchange `orders.events` with routing key `created`. The exchange binds to queue `orders.jobs`, while three `@RabbitListener` replicas together process only around 6,000 orders/second.

```mermaid
flowchart LR
    HTTP[Order API<br/>10,000 event/s] --> P[Producer<br/>RabbitTemplate]
    P --> EX[orders.events]
    EX --> Q[(orders.jobs)]
    Q --> C[Consumers<br/>6,000 event/s]
    P -.publisher confirms.-> G[In-flight confirmations]
    Q -.ready / unacked.-> M[Broker metrics]
    M --> RATE[Throttle producer]
    G --> RATE
    RATE -.rate & admission limit.-> P
```

When ingress exceeds sustainable processing speed, the backlog grows:

```text
Backlog growth ≈ max(0, publish_rate - consume_rate)

Example:
10,000 event/s - 6,000 event/s = +4,000 event/s
After 5 minutes: ~1,200,000 backlogged events (if rates remain constant).
```

Messages also consume disk, metadata memory, queue indexes, network bandwidth, CPU, quorum replication, and crash-recovery time. Some queue types must persist/replicate data before confirming publishes; the broker can incur confirm latency and resource pressure even while TCP stays healthy. If the application keeps pushing without bound, RabbitMQ must eventually **throttle** it or trigger **memory/disk alarms** to protect the node.

**Key point:** producers must have a **budget for pending work**. You can increase consumer capacity or shard across multiple queues for suitable workloads, yet that is never a license to maintain an unbounded backlog.

## 2. Distinguishing Four Throttling Mechanisms and Two ACK Types

| Mechanism | Where Does It Happen? | Observable Signal | What Should the Producer Do? |
| --- | --- | --- | --- |
| **Application rate limiting** | API / producer service | Token bucket empty, returns 429/503 or defers sending | Slow down before writing to the socket |
| **In-flight limit** | Producer awaiting publisher confirms | Max outstanding attempts reached, no permits left | Stop sending; wait for confirms or store in outbox |
| **Transient flow control** | RabbitMQ when a downstream stage lags behind publisher | Connection/channel state **`flow`** | Slow down, watch confirm latency and queues/backlogs |
| **Memory/disk resource alarm** | RabbitMQ node/cluster | Connection state **`blocking` / `blocked`**, `connection.blocked` | Stop raising publishes, isolate consume paths, fix resource cause |
| **TCP backpressure** | Socket/OS/network | Slow writes, full buffers, timeouts, connection errors | Avoid tight retries; enforce deadlines and preserve uncertain messages |
| **Consumer prefetch** | Broker → consumer | `messages_unacknowledged` and consumer count | Bounds deliveries pushed to consumers; **does not** limit publishing |

Never confuse publisher confirms with consumer ACKs:

- **Publisher confirm**: the broker confirms a publish according to durability/queue type. A confirm ACK does not mean the consumer finished processing, and can still accompany a mandatory return if the message was unroutable.
- **Consumer acknowledgement**: the consumer confirms a delivery after processing. `@RabbitListener` with `AcknowledgeMode.AUTO` means **the Spring container ACKs after the method completes cleanly**, unlike protocol-level `autoAck=true`.

```mermaid
sequenceDiagram
    participant P as RabbitTemplate
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as @RabbitListener
    P->>B: publish(eventId=E42)
    B->>Q: route + store/replicate
    B-->>P: publisher confirm ACK
    Q-->>C: deliver E42
    C->>C: Commit business work
    C-->>B: consumer ACK
```

The two ACKs happen independently; the broker can confirm while tens of thousands of events sit unprocessed in the queue. **Proper design** monitors both producer → broker and broker → consumer.

## 3. What Are RabbitMQ `flow`, `blocked`, and `blocking` Really?

### 3.1. Transient Flow Control: Throttling Many Times per Second

RabbitMQ applies automatic flow control whenever downstream processing lags behind a publisher: queue processes, disk I/O, quorum replication, or network. A publishing connection can display **`flow`** in the Management UI, `rabbitmqctl`, and HTTP API.

Key facts:

1. `flow` is not necessarily an error. The broker frequently blocks/unblocks socket reads to pace ingress.
2. Applications may simply observe lower effective bandwidth or slower confirms.
3. Flow control needs no manual activation; it is built-in broker protection.
4. Flow control usually **differs** from memory/disk alarms: during transient `flow`, the broker may still have resource headroom; throttling simply comes from a slower processing stage.

**Do not use** AMQP 0-9-1 `channel.flow` as an application self-throttling mechanism. It is not the modern API RabbitMQ recommends for proactive producer rate limiting. Instead use token buckets, bounded in-flight windows, and metric observation.

### 3.2. Resource Alarms: Memory or Disk Crosses Threshold

When a RabbitMQ node's memory exceeds its **high watermark** or free disk drops below its **low watermark**, the broker triggers a **resource alarm**. In AMQP 0-9-1, the server can send `connection.blocked` to publishing connections; once all alarms clear, it sends `connection.unblocked`.

| State in Management UI | Interpretation |
| --- | --- |
| `running` | Connection operating normally |
| `flow` | Connection under transient flow control, typically alternating block/unblock |
| `blocking` | Resource alarm active; connection has not published yet so not fully blocked |
| `blocked` | Publishing connection paused by broker while alarm remains active |

Memory/disk alarms are **cluster-wide** in a RabbitMQ cluster: if one node raises an alarm, publishing connections across cluster nodes can be blocked. The broker prioritizes letting consumers continue pulling and ACKing messages to free resources; **consume-only** connections are normally not blocked like publishing connections. However, if producer and consumer share one physical connection, shared resources can still stall.

**When blocked:** it does not mean RabbitMQ cleanly "rejected each individual message". The broker may stop reading the TCP socket; the client keeps writing briefly until kernel buffers fill, then writes block/time out. Messages written to the socket without a publisher confirm must be treated as **uncertain**. Never drop an event just because a send timed out.

### 3.3. Connection Blocked Events in Spring AMQP

`CachingConnectionFactory` translates broker notifications into Spring `ConnectionBlockedEvent` and `ConnectionUnblockedEvent`. You can use them as an **additional signal** to pause accepting new publish work:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class BrokerPublishGate {
    private final AtomicBoolean brokerBlocked = new AtomicBoolean();

    @EventListener
    public void onBlocked(ConnectionBlockedEvent event) {
        brokerBlocked.set(true);
        // Record broker alarm, connection, reason and timestamp in logs/metrics.
    }

    @EventListener
    public void onUnblocked(ConnectionUnblockedEvent event) {
        brokerBlocked.set(false);
    }

    public boolean allowsNewPublishes() {
        return !brokerBlocked.get();
    }
}
```

**Important:** with multiple publisher connections, the single boolean above illustrates only one connection/gate. Across multiple connections, track state per connection so an `unblocked` event from connection A never opens the gate for connection B while it remains blocked. Moreover, delayed events or full disconnects do not mean the broker is healthy; **the gate must work alongside confirm timeouts, circuit breakers, metrics, and connection state**.

### 3.4. Fix the Alarm Cause, Not Just the Timeout

| Symptom | Check First | Appropriate Action |
| --- | --- | --- |
| Memory alarm | Memory used vs. watermark, queue backlog, message sizes, Erlang VM, OS/container limits | Throttle ingress, let consumers drain, scale capacity if needed, trim payloads |
| Disk alarm | Free disk, low watermark, queue storage partition, retention/TTL | Cut publishing, drain queues, expand disk, purge/expire **per policy** |
| Sustained `flow` | Confirm latency, throughput, disk I/O, replication, queue leader, consumer capacity | Tune publish rate/batching, distribute workload sensibly |
| Long-blocked connection | Alarms across all nodes, whether consume path still works | Split publisher/consumer connections and resolve resource pressure |
| Channel creation errors | `channel_max`, channel churn, cache size, thread count | Stop unbounded channel opens, size cache adequately, enforce cap and timeout |

Never raise watermarks or lower disk limits just to silence alerts without evaluating real capacity. Resource alarms are the **broker's emergency brakes**, not a substitute for proactive producer throttling.

## 4. Capacity Thinking: Rate, In-Flight Count, and Bytes on the Wire

### 4.1. Three Quantities Requiring a Budget

1. **Rate**: messages/second or bytes/second admitted into the pipeline.
2. **Concurrency/in-flight**: publishes sent whose confirm outcomes remain undecided.
3. **Queue/buffer depth**: events awaiting send in app/outbox and messages awaiting processing in the broker.

Little's Law for a relatively stable pipeline:

```text
L ≈ λ × W

L = average publishes awaiting confirmation
λ = sustainable publish rate (publishes/second)
W = average confirm wait duration (seconds)

Example λ = 2,000 publish/s, W = 0.050 s:
L ≈ 100 outstanding publishes.
```

If confirm p99 climbs to 500 ms, outstanding counts can surge even at constant ingress. `L ≈ λW` is a steady-state average relationship—**never plug in p99 directly** expecting a guaranteed slot count. Size based on peak load, confirm latency distributions, instance counts, and measured headroom.

### 4.2. Cluster-Wide Rate Budget

If the broker sustains 20,000 events/s for this workload, and 10 producer replicas each configure 20,000 events/s, the combined ceiling is **200,000 events/s**—many times broker capacity. Budget per instance:

```text
producer_rate_budget_per_instance
    ≈ sustainable_cluster_publish_rate × safety_factor / active_instances

Illustrative example:
20,000 event/s × 0.70 / 10 instances = 1,400 event/s per instance.
```

This is only a **starting heuristic**: throughput depends on message bytes, queue type, binding counts, replication, disk, TCP, CPU, publisher confirms, and consumers. As autoscaling changes replica counts, recalibrate budgets; if you need a **hard cluster-wide cap**, use coordinated distributed rate limiting or upstream admission control.

### 4.3. Byte Budgets Instead of Message Counts Alone

Two workloads both running at 1,000 messages/s can behave drastically differently:

| Workload | Mean Payload | Raw Payload Ingress |
| --- | ---: | ---: |
| A — small events | 1 KiB | ~0.98 MiB/s |
| B — large events | 256 KiB | ~250 MiB/s |

These figures **exclude** metadata, protocol overhead, compression, queue storage, and replica writes. Bounding by **in-flight bytes** and payload size is therefore often more protective than message counts alone. A 128-permit semaphore will not protect the heap if each permit carries a 50 MiB payload.

## 5. Broker Queues Are Not Infinite Buffers

RabbitMQ enforces multiple **guardrails** at node, vhost, user, connection, and queue levels:

| Scope | Example Limits | Purpose |
| --- | --- | --- |
| Node | `max_connections`, `channel_max_per_node`, `max_message_size` | Stop clients from opening excessive connections/channels or huge payloads |
| Connection | `max_channels_per_connection` (legacy alias `channel_max`) | Prevent channel leaks |
| User/vhost | Connection/channel/queue limits | Protect shared resources |
| Queue | `max-length`, `max-length-bytes`, `overflow` | Prevent unbounded growth of one queue |
| Quorum queue | `delivery-limit`, queue-specific limits, replication | Stop infinite poison redeliveries, protect quorum |
| Stream | Segment `max-age`, `max-length-bytes` | Manage log retention; not a classic ACKed backlog queue |

### 5.1. Example Queue Limit Policy

In a test environment, you can set a policy on `orders.` queues:

```bash
# Lab example: allow at most 100,000 waiting messages or 256 MiB of bodies.
# When full, reject new publishes rather than silently dropping from head.
rabbitmqctl set_policy orders-cap '^orders\.' \
  '{"max-length":100000,"max-length-bytes":268435456,"overflow":"reject-publish"}' \
  --apply-to queues
```

With **`overflow=reject-publish`**, the broker can **NACK** rejected publishes instead of silently dropping oldest messages under the default `drop-head`. Enable publisher confirms and define retry/backoff policies; never treat a `RabbitTemplate.convertAndSend` call returning without exception as proof the message entered the queue.

**Cautions:**

- Queue length limits measure **ready** messages per queue-type semantics; unacked messages generally do not count directly toward `max-length`. Quorum queues carry additional semantics for delayed messages and at-least-once dead-lettering.
- Queue length policies do not bound all broker memory/disk, since metadata, unacked messages, replicas, and message properties still consume resources.
- If a message routes to multiple queues, publisher confirm outcomes depend on every destination queue; test rejection/return semantics on your exact queue type and topology.
- Policies serve as **safety nets**, not substitutes for producer quotas/throttling. In production, align with SLOs and operator policies, never altering another team's queue policies unilaterally.

### 5.2. Do Not Confuse Queue Depth with Business Latency

`messages_ready` measures messages waiting for dispatch; `messages_unacknowledged` measures dispatched messages awaiting ACK. With large consumer prefetch, ready can drop to 0 while thousands of messages sit in client buffers or worker executors.

A "0 ready" backlog never guarantees all orders are done. To measure end-to-end latency, capture timestamps from business event creation to consumer commit, alongside producer confirms and queue metrics.

## 6. Configuring Spring AMQP So Publishers Cannot Consume Unbounded Resources

### 6.1. Publisher Confirms, Returns, and Separate Connections

For a Spring Boot 3.x application using AMQP 0-9-1, a baseline configuration may look like:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 64
        checkout-timeout: 2s
```

Meaning:

- `publisher-confirm-type: correlated`: Spring correlates confirms to each `CorrelationData` to report broker ACK/NACK.
- `publisher-returns: true` and `template.mandatory: true`: capture unroutable messages instead of dropping them silently. The broker can **return before confirm ACK**, so inspect both.
- `cache.channel.size`: channels retained for reuse. By default in `CachingConnectionFactory`, **cache size is not a cap on open channels**.
- `cache.channel.checkout-timeout > 0`: turns cache size into a **per-connection concurrent channel cap**; once exhausted, threads wait up to the configured timeout and may receive `AmqpTimeoutException`.

**Version note:** this YAML illustrates **Spring Boot 3.x**. For Boot 4.x, check updated RabbitMQ starter and property namespaces; the Java `CachingConnectionFactory`/`RabbitTemplate` snippet below shows direct Spring AMQP 0-9-1 APIs.

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class PublisherConnectionConfig {
    @Bean
    CachingConnectionFactory connectionFactory() {
        CachingConnectionFactory factory =
            new CachingConnectionFactory("localhost");
        factory.setPort(5672);
        factory.setChannelCacheSize(64);
        factory.setChannelCheckoutTimeout(2_000);
        factory.setPublisherConfirmType(
            CachingConnectionFactory.ConfirmType.CORRELATED);
        factory.setPublisherReturns(true);
        // Credentials / TLS / addresses come from actual environment config.
        return factory;
    }

    @Bean
    RabbitTemplate rabbitTemplate(CachingConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setMandatory(true);
        template.setUsePublisherConnection(true);
        return template;
    }
}
```

**These two configurations are alternatives:** in an auto-configured Boot app, do not duplicate manual beans with the same names just to re-apply properties. Pick a single owner for connection factories and credentials. When enabling a separate publisher connection, measure total connections/channels created by the app; extra connections are not "free" for the broker.

### 6.2. Why Separate Producer Connections from Consumer Connections?

Spring's `RabbitTemplate.setUsePublisherConnection(true)` (on supporting factories) uses a **dedicated physical connection** for publishing instead of sharing the listener container's connection. This is especially valuable when the broker is **blocked** by a memory/disk alarm: sharing one connection for both publishing and consuming can let blocked publishes stall ACK/consumer progress on that same connection.

```text
Consumer connection:
  @RabbitListener --> fetch/consume --> business DB --> basic.ack

Publisher connection:
  RabbitTemplate --> basic.publish --> publisher confirms/returns

Resource alarm:
  Publisher connection: may be blocked
  Consumer-only connection: can keep consuming/freeing resources
```

**Important exception:** do not blindly split connections for a publisher participating in **the same RabbitMQ transaction** as a consumer thread. That requires sharing the consumer's transaction-bound channel; a separate publisher connection would break transaction semantics.

**Topology warning:** if a `RabbitAdmin` uses a template with `usePublisherConnection=true` to declare an exclusive queue, that queue binds to the publisher connection and becomes unusable by consumers on another connection. Keep admin/topology declaration responsibilities cleanly separated on the right connection.

### 6.3. Channel Cache vs. Application Semaphores

| Tool | What It Limits | What It Does Not Limit |
| --- | --- | --- |
| `channelCacheSize=64`, checkout timeout 0 | How many idle channels are cached | Does **not** cap open channels |
| `channelCacheSize=64`, checkout timeout >0 | Concurrent checked-out channels on one connection | Logical publishes awaiting confirms across multiple connections |
| RabbitMQ `max_channels_per_connection` | AMQP channels per connection | Publish/byte/message rate per channel |
| Producer `Semaphore(128)` | Unresolved application **publish attempts** | Body sizes and broker consumer/queue counts |
| Token bucket 1,500 tokens/s | Mean publish attempt rate | Outstanding messages awaiting confirms if RTT climbs |

**Never use channel cache as a rate limiter.** Caching avoids channel open/close overhead; forcing channel checkout waits to throttle publishing blocks request threads with confusing timeouts. Place throttling in the business layer where rejections/deferrals and metrics are explicit.

## 7. Bounded Producer: Limiting Unconfirmed Publishes

A clean implementation pattern for `RabbitTemplate` uses a **`Semaphore`**. Every publish acquires a permit before sending and releases it only when the confirm callback/future finishes. When permits run out, no extra pending requests accumulate in memory.

> **Assumption:** examples use Spring AMQP 3.x/4.x, where `CorrelationData.getFuture()` returns `CompletableFuture`. This component illustrates capacity control and broker outcomes; production adds outbox persistence, metrics, deadlines, and circuit breakers from section 8.

### 7.1. Defining Events and Publish Outcomes

```java
import java.util.UUID;

record OutboundEvent(
    UUID eventId, String exchange, String routingKey, String payloadJson) {
}

enum PublishState {
    ACK_ROUTED,
    UNROUTABLE,
    NACK,
    UNCERTAIN,
    SATURATED,
    PAUSED
}

record PublishResult(PublishState state, String description) {
}
```

### 7.2. Producer Acquiring a Permit Before Publishing

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Semaphore;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class BoundedConfirmPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final BrokerPublishGate gate;
    private final Semaphore outstanding = new Semaphore(128);

    BoundedConfirmPublisher(RabbitTemplate rabbitTemplate,
                            BrokerPublishGate gate) {
        this.rabbitTemplate = rabbitTemplate;
        this.gate = gate;
    }

    int availableSlots() {
        return outstanding.availablePermits();
    }

    CompletableFuture<PublishResult> publish(OutboundEvent event) {
        if (!gate.allowsNewPublishes()) {
            return CompletableFuture.completedFuture(
                new PublishResult(PublishState.PAUSED, "Broker blocked"));
        }
        if (!outstanding.tryAcquire()) {
            return CompletableFuture.completedFuture(
                new PublishResult(PublishState.SATURATED,
                    "128 outstanding publishes in progress"));
        }

        CompletableFuture<PublishResult> outcome = new CompletableFuture<>();
        // Attempt ID used to correlate confirms.
        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        try {
            rabbitTemplate.convertAndSend(
                event.exchange(), event.routingKey(), event.payloadJson(),
                message -> {
                    MessageProperties p = message.getMessageProperties();
                    p.setMessageId(event.eventId().toString());
                    p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

            correlation.getFuture().whenComplete((confirm, error) -> {
                PublishResult result;
                if (error != null || confirm == null) {
                    result = new PublishResult(
                        PublishState.UNCERTAIN, "Confirm unavailable");
                } else if (correlation.getReturned() != null) {
                    result = new PublishResult(
                        PublishState.UNROUTABLE, "Mandatory return");
                } else if (!confirm.isAck()) {
                    result = new PublishResult(
                        PublishState.NACK, String.valueOf(confirm.getReason()));
                } else {
                    result = new PublishResult(
                        PublishState.ACK_ROUTED, "Broker confirmed");
                }

                outstanding.release();
                outcome.complete(result);
            });
        } catch (RuntimeException error) {
            // An error after starting send still does not prove the broker never received it.
            outstanding.release();
            outcome.complete(new PublishResult(
                PublishState.UNCERTAIN, error.getClass().getSimpleName()));
        }
        return outcome;
    }
}
```

**Usage:** APIs can reject or ask callers to retry later upon `SATURATED`/`PAUSED`; outbox relays stop polling more events until permits free up. On `UNCERTAIN`, keep the event record for safe retries with the same `eventId` and idempotent consumers. **Never mint a new event ID when republishing**.

**Four details never to overlook:**

1. `tryAcquire()` is **non-blocking**: when capacity is exhausted, it returns immediately with zero unbounded JVM queue.
2. Permits are held until **the confirm future settles** (ACK/NACK/return/error), never released right after `convertAndSend(...)`.
3. `CorrelationData.id` is **fresh per attempt**, while `messageId=event.eventId` stays **fixed** for retries/dedup. `getReturned()!=null` must be checked before treating a confirm ACK as successfully routed.
4. Callbacks only classify outcomes and release permits; **never perform slow blocking JDBC/HTTP calls inside callbacks**. If outbox updates are needed, hand off to a bounded-queue executor and monitor its failures.

**Intentional limitation of this example:** if a confirm future **never completes**, its permit remains held; that is **fail-closed** behavior preventing infinite sending, requiring a **watchdog** and `UNCERTAIN` recovery to restore sending capacity. Do not simply call `orTimeout(...)` on the future and automatically release all permits to keep firing at full rate: physical publishes may still be queued at the broker, pushing true in-flight counts past your cap. Section 8 details safe recovery.

### 7.3. Sizing Permits Against Real Resources

With ~2 KiB payloads, 128 permits carry roughly 256 KiB of pending bodies (before metadata/replicas). With 512 KiB payloads, pending bodies reach ~64 MiB on the producer alone, plus heap objects, serialization, and network buffers.

Thus when payload sizes vary widely, bound **both count and bytes**:

```text
admit(event) when:
  count_in_flight < max_messages
  AND bytes_in_flight + event_size <= max_bytes
  AND rate_tokens >= cost(event_size)
  AND broker_not_blocked
```

A large event may consume multiple byte/token permits. Handle overflow math safely and release budgets along every completion/error path. Never let a single event larger than `max_bytes` block forever waiting.

## 8. When Blocked or Losing Confirms: Preventing Retry Storms and Lost Events

### 8.1. Four Distinct Outcome Branches

| Situation | What You Actually Know | Decision on Event |
| --- | --- | --- |
| **ACK**, no mandatory return | Broker handled publish and routed per mandatory semantics | Mark `PUBLISHED` after persisting outcome durably |
| **Mandatory return** (may still get confirm ACK) | Message routed to zero queues per topology/mandatory | Mark `BLOCKED_ROUTING`, fix binding/key, avoid hot retries |
| **NACK** | Broker reports inability to accept publish responsibility | Retry with backoff and same event ID |
| **Timeout/connection reset** or missing confirm | **Unknown** whether broker persisted it | Mark `UNCERTAIN`, retain event, retry same event ID after reconciliation |
| **Rate-limited before sending** | Code definitely never called `convertAndSend` on this attempt | Wait for slots/tokens; never count as a broker publish failure |

When a broker hits a memory/disk alarm, spawning more threads to retry `convertAndSend` will not clear the alarm. If threads stay blocked on sockets, the app can exhaust HTTP worker pools, heap, and channel pools before RabbitMQ recovers.

**Minimum policy:**

1. When `ConnectionBlockedEvent` fires or confirm p99 spikes abnormally, throttle new admissions; open a circuit breaker pausing direct publishes if needed.
2. Never create an unbounded `LinkedBlockingQueue` buffer. Unsent event storage must be **durable** (outbox/DB/retained log), or upstream callers must receive backpressure to retry cleanly.
3. Retry with **exponential backoff + jitter**, capping total attempts/second under a budget. Replicas must jitter independently.
4. **Never equate "called send" with success.** Track publisher confirms/returns and record event status only after persisting the outcome.
5. After `ConnectionUnblockedEvent`, **ramp up** rate gradually within capacity instead of dumping the entire backlog at maximum concurrency.

### 8.2. A Transactional Outbox Is a Durable Buffer, Not an Infinite Queue

Order-creation service example:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant R as Outbox Relay
    participant MQ as RabbitMQ
    API->>DB: Commit Order + Outbox Event (same DB transaction)
    API-->>API: Return response per SLO
    R->>DB: Claim small batch with lease
    R->>R: Acquire rate token and in-flight permit
    alt Budget available and broker healthy
        R->>MQ: Publish eventId E42
        MQ-->>R: Publisher confirm ACK / NACK / return
        R->>DB: Finalize status (lease token)
    else PAUSED / SATURATED
        R->>DB: Leave event pending; no spin/hot retry
    end
```

With an outbox, business rows and events commit atomically; a relay reads later and paces sends against confirm capacity. If the publisher times out or crashes after sending, the event may already be in the broker while the DB was not updated; subsequent retries **can create duplicates**. `@RabbitListener` consumers must be idempotent by `eventId`.

**An outbox is not infinite either:** monitor `oldest_pending_event_age`, row count, DB disk/transaction load, `UNCERTAIN` counts, and delivery SLAs. If backlogs keep growing, scale capacity or **throttle incoming business requests**; dumping unbounded pressure into the DB only relocates the bottleneck.

### 8.3. Timeouts and Permit Lifecycles

A subtle part of bounded publishers is that **a timeout does not cancel the publish on the broker**. For example:

```text
T0       Producer publishes E42; acquires one permit.
T0+10s   No confirm yet; business logic marks UNCERTAIN.
T0+11s   Broker may still be persisting/replicating E42.
T0+12s   Late confirm ACK arrives (or connection dropped).
T0+15s   Relay may retry E42 with the same event ID.
```

If the app frees the permit at T0+10s and resumes full-rate sending, **actual** in-flight publishes on the broker can exceed your configured cap. Two main strategies exist:

- **Fail-closed / circuit breaker:** when many confirms miss deadlines, pause new publishes, resolve connection state (reconnect if needed), and reconcile the outbox. Lingering permits trigger liveness alerts/recovery rather than sleeping forever.
- **Separate logical permits from physical outstanding budgets:** track attempt state and deadlines; mark logical outcome `UNCERTAIN`, yet only free connection capacity upon observing a terminal event or reconnect. This requires more complex state and metric management.

In both models, the outbox retains durable state for safe resends; never treat `CompletableFuture.orTimeout` alone as "done" with a broker publish. If HTTP requests need tighter bounds, **request deadlines** can be shorter than confirm reconciliation—clearly telling callers the request was accepted rather than claiming the broker has guaranteed delivery.

## 9. Rate-Based Throttling: Token Buckets, Bursts, and Adaptive Rates

A semaphore bounds **concurrent** attempts, yet does not limit rate when the broker confirms ultra-fast. If RabbitMQ confirms in 1 ms, 128 permits allow the producer to push huge event rates per second.

### 9.1. Two-Parameter Token Bucket

```text
capacity = 300 tokens     (max burst)
refillRate = 1,000 tokens/s
cost = 1 token / small event

If insufficient tokens: do not publish immediately.
Option A: API returns HTTP 429/503 + appropriate Retry-After
Option B: Outbox relay waits for the next dispatch interval
```

Token buckets permit short bursts while bounding **average rate**. Use a battle-tested implementation (such as Bucket4j or Resilience4j RateLimiter with matching semantics) rather than writing unbounded schedulers or calling `Thread.sleep` on HTTP threads.

Points to weigh:

| Situation | Policy |
| --- | --- |
| Light traffic, tokens available | Publish if in-flight permit is free and broker healthy |
| Burst exceeds bucket | Return overload or queue into bounded outbox |
| Multiple replicas | Partition per-instance budgets or use a distributed token bucket if cluster-wide cap needed |
| Large messages | Charge tokens by **byte cost** or use dual count+byte budgets |
| Slow quorum queue confirms | Lower in-flight count / adjust rate to confirm p95/p99 |
| Broker blocked | Gate pauses; avoid building unbounded pending queues in app memory |

### 9.2. An Explicitly Ordered Admission Decision

```text
Incoming event
  -> Validate size/schema
  -> Check rate budget
  -> Check broker health / circuit breaker
  -> Check bounded in-flight slots
  -> Publish + correlationId
  -> Handle ACK/NACK/RETURN/UNCERTAIN
  -> Persist outcome durably (if using outbox)
```

If code **fails** to acquire a token or slot, it **never published**, so it can accurately classify `NOT_ATTEMPTED`. If it already called publish and hit a network exception, classify **`UNCERTAIN`**, not `NOT_ATTEMPTED`.

### 9.3. Adaptive Throttling Based on Broker Health

A simple controller can dial rates down when confirm p99 spikes, resource alarms fire, or queue age breaches SLO, then step back up once stable:

```text
If broker_blocked == true:
    rate = 0 (pause direct publishing)
Else if confirm_timeout_rate rises or p99 > threshold:
    rate = max(minRate, rate * 0.5)
Else if stable for 5 minutes and backlog within SLO:
    rate = min(maxRate, rate + step)
```

This is **controller pseudocode**, not built-in Spring AMQP configuration. A real controller needs sampling windows, hysteresis, floors/ceilings, anti-oscillation damping, and tenant/workload priorities. Never rely on **queue depth alone** as the signal: a queue with too few consumers can grow a backlog while the broker has plenty of headroom, and pushing producer rate higher will only worsen SLOs.

## 10. Consumer Throughput Directly Affects Producer Backpressure

When consumers lag behind publishers, RabbitMQ must hold messages longer. You can raise listener concurrency, balanced against downstream DB/HTTP capacity and queue type.

Example `SimpleRabbitListenerContainerFactory`:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrderConsumerCapacityConfig {

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(16);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersListener {
    private final OrderService orderService;

    OrdersListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
        queues = "orders.jobs",
        containerFactory = "ordersListenerFactory")
    public void handle(String eventJson) {
        orderService.process(eventJson);
        // Success -> container sends consumer ACK per AUTO mode.
    }
}
```

`OrderService` is your application service. `prefetchCount=16` and concurrency 2–6 are **illustrative values to benchmark**; sum across replicas:

```text
Approximate max unacked messages:
  replica_count × concurrent_consumers_per_replica × prefetch_per_consumer

Example: 10 replicas × 6 consumers × prefetch 16 = 960 unacked deliveries.
```

This is a theoretical client-prefetch ceiling (actual counts depend on queues, deliveries, and runtime state). If each task holds 1 JDBC connection for 2 seconds, 60 concurrent listeners can exhaust JDBC pools or cause timeouts before raising throughput; align concurrency with DB capacity.

**Key point:** `prefetch` **does not cap producer publish rates** and cannot cure a broker disk alarm. It only regulates how many unacknowledged messages the broker pushes to consumers. Lowering prefetch sometimes improves fairness and cuts unacked memory; raising prefetch can lift throughput when consumers sit idle over high RTT, provided downstream can keep up.

### 10.1. Consumers Stalling Because They Republish

A `@RabbitListener` may process an event and publish a follow-up event:

```java
@RabbitListener(queues = "orders.jobs")
public void handleOrder(String payload) {
    repository.save(...);
    rabbitTemplate.convertAndSend("orders.events", "processed", payload);
}
```

If the broker blocks publishers and the listener shares **the same connection**, the worker thread can stall on publish, fail to send its ACK, and make the backlog grow even worse. Separate the publisher connection where transaction semantics allow, and consider an **outbox** for follow-up events so business transactions are never held hostage by the broker.

Do not set `RabbitTemplate.setUsePublisherConnection(true)` if the publisher must participate in **the same transactional channel** bound to the consumer. In that case, revisit your transaction/outbox architecture rather than forcing separate connections.

## 11. Publisher Confirms and Throughput: Never Await Each Message Sequentially

RabbitMQ publisher confirms tell producers the broker accepted responsibility for a publish; they are the primary mechanism for **data safety** while shaping how throughput is tuned.

| Strategy | Behavior | Throughput Impact | Complexity |
| --- | --- | --- | --- |
| **Publish → wait confirm** per message | Each publish awaits ACK before sending next | Low, tightly bounded by confirm RTT | Very easy, unsuitable under high load |
| **Publish batch → wait all** | Send N messages, wait for batch confirms | Better, though batch stalls on slowest confirm | Moderate |
| **Streaming publish + async confirms** | Send many messages, correlate callbacks/futures | Higher when in-flight is bounded properly | Must manage outstanding, timeouts, failures |

**Never call `channel.waitForConfirms()` after every `basicPublish`** when throughput matters. With `RabbitTemplate` and `CorrelationData.getFuture()`, use streaming async confirms as in section 7, keep a unique correlation ID per attempt, and measure `confirm_latency`.

### 11.1. Never Optimize by Disabling Publisher Confirms

Dropping confirms makes publish loops faster in benchmarks, yet blinds the publisher to whether the broker actually persisted messages during network or node failures. For critical events, that **trades correctness for meaningless throughput numbers**.

For **persistent** messages and **durable/quorum** queues, confirms reflect the broker/queue persistence steps required per queue type and workload. Benchmark with your **exact queue type, delivery mode, and real topology**, not transient queues on a laptop.

`RabbitTemplate.setChannelTransacted(true)` is not a "faster substitute for confirms". AMQP channel transactions use a different mechanism with heavy overhead; never mix them on a publisher-confirm channel. When database + event atomicity is required, use a transactional outbox or suitable orchestration.

### 11.2. Concurrency Does Not Scale Throughput Linearly

If a RabbitMQ node or queue leader can only sustain a certain publish rate for the current message profile, raising publisher threads from 4 to 100 can:

- Increase queue/channel contention and CPU context switching.
- Inflate outstanding confirms and heap retaining `CorrelationData`.
- Worsen confirm p99 latency, triggering false timeouts/retries.
- Push more connections into `flow`.
- Pressure journals, disks, and quorum replication.

**Signs you passed the sweet spot:** throughput flattens while confirm p99 latency, memory, channel churn, or failure rates rise. Reduce in-flight limits/threads/rates instead of adding more.

## 12. Measuring via RabbitMQ Management and Prometheus

For every producer-throttling experiment, capture at least three metric groups:

1. **Admission:** request rate, rejected/saturated/paused counts, outbox pending age, and app in-flight slots.
2. **Broker:** publish/deliver/ACK rates, queue ready/unacked, connection states `flow/blocked`, memory/disk alarms, disk I/O, and replication.
3. **Consumer:** consumer count, listener duration, business success/error rates, JDBC/HTTP latency, retries/redeliveries/DLQ.

### 12.1. Management UI: Checking Publishing Connection State

Open RabbitMQ Management UI → **Connections**, inspect named app connections and states `running`, `flow`, `blocked`, `blocking`. Use a meaningful `ConnectionNameStrategy`/client-provided name to distinguish publisher and consumer connections.

Via HTTP API:

```bash
# Read-only status check; requires an account with monitoring permissions.
curl -fsS -u monitoring-user \
  'http://localhost:15672/api/connections' \
  | jq '.[] | {name, state, channels, recv_oct, send_oct}'

curl -fsS -u monitoring-user \
  'http://localhost:15672/api/nodes' \
  | jq '.[] | {name, mem_used, mem_limit, disk_free,
                disk_free_limit, mem_alarm, disk_free_alarm}'

curl -fsS -u monitoring-user \
  'http://localhost:15672/api/queues/%2F/orders.jobs' \
  | jq '{messages_ready, messages_unacknowledged,
          consumers, message_stats}'
```

**Explanation:** the default vhost `/` URL-encodes as `%2F`. `message_stats` may be absent on some versions or idle queues. With large numbers of queues/connections, avoid polling huge lists over HTTP API every second; use the dedicated Prometheus plugin.

### 12.2. Prometheus Plugin: Node and Queue Metrics

With `rabbitmq_prometheus` enabled, the default endpoint is `http://broker:15692/metrics`. Scrape **every node individually** (node-local) rather than scraping a single load-balanced VIP and pretending you captured the whole cluster.

To pull queue metrics labeled by `vhost`/`queue` without returning all per-object metrics, query:

```bash
curl -fsS \
  'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics'
```

Key metrics on `/metrics/detailed`:

| Metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Dispatched messages awaiting ACK |
| `rabbitmq_detailed_queue_consumers` | Consumer count |
| `rabbitmq_detailed_queue_messages_acked_total` | Consumer ACK counter |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Redelivery counter |
| `rabbitmq_detailed_process_resident_memory_bytes` | RabbitMQ node resident memory (requires matching node metric family) |
| `rabbitmq_detailed_resident_memory_limit_bytes` | Memory watermark/limit metric |
| `rabbitmq_detailed_disk_space_available_bytes` | Available disk space |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | Disk free low watermark |

Only requested metric families appear from `/metrics/detailed`; the curl example above **omits `node_coarse_metrics`/`node_metrics`**, so add those families to retrieve memory/disk metrics. `rabbitmq_detailed_*` names do not always match aggregated `/metrics` names. Verify exact metric names against your running RabbitMQ output before writing alerts.

### 12.3. PromQL to Watch Choke Points

```promql
# Waiting messages on target queue.
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="orders.jobs"
}
```

```promql
# Unacked: dispatched but not yet confirmed by consumer.
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="orders.jobs"
}
```

```promql
# Consumer ACKs/second (using rate on counter).
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="orders.jobs"
  }[5m])
)
```

```promql
# Rising retry/redelivery rate may indicate a poison-message loop.
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="orders.jobs"
  }[5m])
)
```

```promql
# With node metrics family enabled:
rabbitmq_detailed_process_resident_memory_bytes
/
rabbitmq_detailed_resident_memory_limit_bytes
```

```promql
# Disk headroom relative to disk watermark:
rabbitmq_detailed_disk_space_available_bytes
/
rabbitmq_detailed_disk_space_available_limit_bytes
```

**Limitations:** with quorum queues, replicas, or multi-node scrapes, one queue can emit series that should not be summed blindly. Inspect actual labels and queue placement. Use `rate` on **`_total` counters**, never on gauges like `messages_ready`. Include node exporter/OS metrics (CPU, disk latency, network) for deeper root-cause analysis.

### 12.4. Producer Metrics to Instrument Yourself

| Suggested Application Metric | Type | Low-Cardinality Label Hints |
| --- | --- | --- |
| `app.rabbit.publish_attempts_total` | Counter | `result=ack/return/nack/uncertain/paused/saturated` |
| `app.rabbit.publish_confirm_duration_seconds` | Timer / histogram | `exchange` or `event_type` if bounded |
| `app.rabbit.publish_inflight` | Gauge | `service`, `cluster` |
| `app.rabbit.publish_admission_rejected_total` | Counter | `reason=rate/slot/blocked` |
| `app.rabbit.outbox_oldest_pending_age_seconds` | Gauge | `service` or `priority` |
| `app.rabbit.outbox_uncertain_total` | Gauge | `service` |
| `app.rabbit.producer_pending_bytes` | Gauge | `service` |

These are **application-defined suggested names**, not guaranteed built-in Spring/RabbitMQ metric names. With Micrometer, exported Prometheus names may normalize; verify in your registry. Never put `eventId`, `orderId`, correlation IDs, raw payloads, or exception strings into labels due to high cardinality.

### 12.5. Actionable Alerts Matter More Than Dashboards Alone

| Signal | Interpretation | Initial Action |
| --- | --- | --- |
| `publish_inflight` pinned at cap | Slow broker confirms or stalled publisher | Throttle admissions, inspect confirm p95/p99 and connection state |
| `publish_admission_rejected_total` rising | App actively protecting capacity | Check upstream retry policy and SLO |
| Connection in `flow` for minutes | Broker throttling ingress | Inspect queue/replication/disk, lower target publish rate |
| `ConnectionBlockedEvent` or memory/disk alarm | Broker protecting resources | Pause direct publishes, keep consumers draining if possible |
| `orders.jobs` ready climbing steadily | Consumer throughput below ingress | Check ACK/s, consumer count, downstream health |
| Confirm timeouts rising, ACK/s dropping | Publish outcomes may be uncertain | Outbox `UNCERTAIN`, bounded retries, never delete events |
| Connection/channel churn rising | Reconnect storm or channel thrashing | Inspect caches/pools, auth/heartbeats, backoff jitter |

**Never set a static `"ready > 0"` alert** across every queue. Small normal backlogs happen routinely. Alert on **message/event age**, growth rate, and SLOs, paired with a `for` duration to ignore brief spikes.

## 13. Proper Benchmarking: Find Sustainable Speed, Not Just Peak Publish

When benchmarking RabbitMQ, measuring "`RabbitTemplate.convertAndSend` calls per second" alone is incomplete: calls may return before broker confirms, or messages may pile up in the queue waiting for consumers.

### 13.1. Build a Production-Representative Workload

| Condition | Why Keep It Production-Like? |
| --- | --- |
| **Queue type**: classic vs. quorum | Quorum replication and durability yield very different confirm latencies |
| **Payload bytes**: p50/p95/p99 and headers | Larger payloads consume far more network, heap, buffers, and disk |
| **Durable/persistent** messages | Measure the real data-safety guarantees your app uses |
| **Exchange + bindings** | Fanout or multi-queue routing multiplies routing/storage cost |
| **Publisher confirms + mandatory returns** | Measure the safe path rather than dropping confirms for pretty numbers |
| **Consumer processing** | Producer-only runs don't show whether backlogs are sustainable |
| **RabbitMQ cluster** and network | Single-node localhost misses quorum traffic and real RTT |
| **SLO**: confirm p99, oldest event age, retries | Peak raw rate may violate SLOs |

Measure **two configurations**: (1) producer-only to characterize ingress/broker capacity, and (2) producer + consumer + DB/HTTP downstream to find **sustainable end-to-end throughput**. If backlog grows throughout the run, you have not found a sustainable steady state.

### 13.2. Step Load Gradually

```text
Warm-up phase:
  2 minutes for connections/channels/queues to stabilize

Hypothetical rate steps:
  500 -> 1,000 -> 1,500 -> 2,000 -> 3,000 msg/s
  hold each step 5 minutes, recording confirm p50/p95/p99

At each step:
  measure in-flight count, saturated, pauses, blocked events
  measure ready/unacked, consumer ACK rate, oldest event age
  measure broker memory/disk/CPU and quorum replication

Select long-term operating point:
  highest rate keeping queue age and broker headroom within SLO,
  zero sustained backlog growth across intervals,
  with margin for bursts / failover.
```

These numbers are a **process template**, not universal RabbitMQ throughput expectations. When production payloads span varied sizes, benchmark the real size distribution rather than a single 100-byte payload.

### 13.3. Record Comparative Data

| Load Step | Admission msg/s | Broker Confirms/s | Consumer ACK/s | Confirm p99 | Max Ready | Max In-Flight | Connection State | Conclusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 500 | Measure | Measure | Measure | Measure | Measure | Measure | Measure | Stable? |
| 1,000 | Measure | Measure | Measure | Measure | Measure | Measure | Measure | Stable? |
| 1,500 | Measure | Measure | Measure | Measure | Measure | Measure | Measure | Stable? |
| 2,000 | Measure | Measure | Measure | Measure | Measure | Measure | Measure | Stable? |
| 3,000 | Measure | Measure | Measure | Measure | Measure | Measure | Measure | Stable? |

**When raising rate makes confirm p99 spike, ready accumulate, or connections frequently enter `flow`, you hit a pipeline limit.** Step back down and locate the bottleneck before adding more publisher threads.

## 14. Hands-On Testing of Flow Control and Resource Limits

Environment: isolated RabbitMQ, Spring Boot, producer and `@RabbitListener` from above, Prometheus/Management UI. **Never intentionally fill memory/disk on a production broker**, as it affects other apps and risks data loss.

### 14.1. Experiment A — Comparing Unbounded vs. Bounded Producer

1. Prepare 100,000 small events in a lab dataset using identical exchange, queue, and persistence settings.
2. Run a producer **without a semaphore** briefly; measure send call rate, outstanding confirms (if tracked), memory, and p99 latency.
3. Run a producer with **128 in-flight permits** and a 1,500 event/s rate budget, preserving `eventId`.
4. When permits run out, measure `SATURATED` rate; **never** silently drop admitted business events. Return busy responses on APIs, or hold pending in an outbox.
5. Compare peak heap, confirm p99, queue depth, and retry counts.

**Expected:** the bounded producer may show lower peak send/s, yet uses resources far more predictably; valid results balance throughput, tail latency, backlog, and real processed events.

### 14.2. Experiment B — Consumer Slower Than Producer

1. Run two consumers with intentionally slow simulated work **in the lab environment**.
2. Push producer rate above consumer ACK rate for several minutes.
3. Observe `ready` climbing, `unacked` tracking prefetch, rising latency, and possible broker flow control.
4. Throttle producer rate down near consumer throughput. Observe backlog growth leveling off.
5. Increase consumer concurrency within downstream limits; if DB pool bottlenecks, step back down.

**Never raise prefetch endlessly** just to make `ready` drop faster: messages simply shift from queue ready into unacked without completing faster.

### 14.3. Experiment C — Prolonged Missing Confirms

Use fault injection or a test double for the confirm future so an attempt never resolves. Verify:

| Behavior | Expected Outcome |
| --- | --- |
| All 128 permits occupied | New `publish(...)` calls return `SATURATED` immediately without queuing pending work in JVM |
| Confirms do not arrive | Watchdog/alerts flag outstanding age exceeding threshold |
| Outbox has `IN_FLIGHT` events | After lease expiry or reconciliation, treat attempt as `UNCERTAIN` |
| Republish | Keep **same event ID** with idempotent consumer |
| Broker recovers | Controller ramps up gradually instead of dumping the full backlog at once |

Never use `Thread.sleep(1000)` in a `while(true)` loop inside HTTP handlers or unbounded queues to hide exhausted permits. Without capacity, either **reject, durably defer, or bound queues**.

### 14.4. Experiment D — Observing `connection.blocked`

In a disposable lab, apply controlled resource pressure via synthetic load or **test-only** watermark configs, then restore normal resources. Prepare stop-load controls and config rollback beforehand.

Observe:

- `ConnectionBlockedEvent` and `ConnectionUnblockedEvent` firing when alarms activate/clear.
- Publishing connection entering `blocked`, producer gate switching to `PAUSED`.
- Consume-only connection continuing to ACK and drain backlog.
- After alarms clear, gate reopening gradually with rate control rather than causing a retry storm.
- If the broker disconnects abruptly, producer persisting `UNCERTAIN` rather than guessing success/failure.

**Safety warning:** pushing disk free or RAM below thresholds on a real cluster can halt publishing across the entire cluster; practice only on disposable single-node/test clusters.

### 14.5. Experiment E — Queue Overflow

Create a queue with a small `max-length` policy and `overflow=reject-publish`; publish faster than consumers drain. Observe broker NACKs or corresponding outcomes and verify:

- Does the producer enable **publisher confirms** and classify NACKs?
- On NACK, do events retry after backoff rather than spinning tightly?
- Are `rejected`/`unroutable` rates clearly recorded?
- When one message routes to multiple queues and only one hits its limit, how does your lab's broker topology behave?

Do not assume all queue types react identically. For instance, RabbitMQ quorum queues can differ from classic queues on length/overflow policies and at-least-once dead-lettering; verify against your broker version before production.

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Better Alternative |
| --- | --- | --- |
| `while(true) { rabbitTemplate.convertAndSend(...); }` | Unbounded rate, heap/CPU/socket exhaustion | Token bucket + in-flight cap + backpressure |
| Immediate retry in `catch` without backoff | Retry storm while broker is blocked | Outbox + exponential backoff/jitter + circuit breaker |
| Unbounded `ConcurrentLinkedQueue` pending buffer | JVM OOM when broker goes down | Bounded queue or transactional outbox with admission |
| Using `channelCacheSize` as a throughput cap | Cache does not cap concurrent channels when checkout timeout = 0 | Producer-layer permits; separate channel checkout timeout |
| Adding publisher threads when confirms slow down | Worsens tail latency/replication/disk choke | Lower rate, cap in-flight, find bottleneck |
| Disabling confirms on critical events | No idea if broker received messages | Correlated confirms + returns + retries/idempotency |
| Checking confirm ACK while ignoring mandatory returns | Unroutable messages marked successful | Check `getReturned()`, enforce topology contracts |
| Using RabbitMQ transactions per message "to go faster" | Heavy AMQP tx overhead | Publisher confirms, outbox when needed |
| Sharing physical connection for publish + consume under blocks | Consumer ACKs can stall | Split connections absent transaction coupling |
| Checking only `messages_ready` for health | Hides unacked and slow downstream | Monitor ready + unacked + ACK/s + business latency |
| Purging queues immediately on disk alarms | Data loss | Investigate backlog and follow approved runbooks |
| Low queue cap with unnoticed `drop-head` overflow | Old messages silently evicted | Choose overflow policy deliberately and test with confirms |

## 16. Production Deployment Checklist

| Area | Questions to Answer |
| --- | --- |
| Workload | Measured payload sizes, routing fanout, queue type, durability, and real replication? |
| SLO | Defined confirm p99, end-to-end event age, backlog delay, and failure rate targets? |
| Rate budget | Enforced events/s or bytes/s limits per instance and cluster-wide? |
| In-flight | Bounded unconfirmed publishes and pending bytes with zero unbounded queues? |
| Confirmation | Correlated confirms, mandatory returns, handling ACK/NACK/return/uncertain? |
| Admission | On `SATURATED`/`PAUSED`, are upstream callers rejected or events durably stored? |
| Outbox | Admitted events durably persisted with leases/fencing, same-ID retries, and dedup? |
| Connection safety | Publisher/consumer connections split where appropriate, transactional channel exceptions documented? |
| Channel budget | `channelCacheSize`, `channelCheckoutTimeout`, and broker channel limits aligned? |
| Broker alarms | Monitoring `flow`, `blocked`, memory/disk watermarks with incident runbooks? |
| Queue policies | `max-length`, `max-length-bytes`, `overflow`, DLX, and retention chosen deliberately? |
| Consumer | Concurrency/prefetch matched to downstream, post-commit ACKs, bounded retries/DLQ? |
| Recovery | Ramp-up and jitter after `blocked/unblocked` or broker restarts to prevent storms? |
| Observability | Per-node Prometheus scrapes, app confirm/admission metrics, end-to-end traces? |
| Validation | Tested overload, timeouts, network loss, overflow, and duplicates on test brokers? |

## 17. Self-Check Questions

1. If a producer sends 10,000 events/s and consumers sustain only 6,000 events/s, how big does the backlog grow after five minutes at constant rates?
2. How does RabbitMQ connection state `flow` differ from `blocked`, and why do they call for different responses?
3. How do memory/disk alarms affect producer-only vs. consumer-only connections?
4. Does `channelCacheSize=64` actually cap open channels if `channelCheckoutTimeout=0`?
5. When is `RabbitTemplate.setUsePublisherConnection(true)` helpful, and when must it not be used?
6. Is a publisher confirm ACK enough to prove a message reached the intended queue and the consumer committed to the database?
7. Why should confirm callbacks only record fast state / hand off to a bounded executor instead of running slow JDBC queries directly?
8. With 128 in-flight permits and 50 ms average confirm RTT, what is the ideal throughput estimate via Little's Law in a balanced pipeline? Why can reality differ?
9. When a confirm times out though the broker may have received it, why must retries never generate a new `eventId`?
10. How does a producer rate-limited before calling send differ from an attempt that called send and hit a connection reset?
11. Why can a queue with `ready=0` still have unfinished business work?
12. What does `overflow=reject-publish` tell the producer? Why are confirms and queue-type-specific testing still required?
13. When multiple replicas reconnect after a disk alarm clears, why must ramp-up include jitter?
14. If channel churn rises alongside high broker CPU, should you raise `channelCacheSize` or `max_channels_per_connection` first? What data settles the choice?

## 18. Official References

- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): `flow` state, automatic backpressure, and why publishers get throttled.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): `blocked`/`blocking`, cluster-wide resource alarms, and consume-only connections.
- [RabbitMQ — Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked): `connection.blocked`/`connection.unblocked`.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, async confirm throughput, and republishing unconfirmed messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK vs. consumer ACK; data safety by queue type.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, `overflow`, `reject-publish`, and queue-specific semantics.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): connection/channel/user/vhost limits and guardrails.
- [RabbitMQ — Memory Threshold](https://www.rabbitmq.com/docs/memory): memory high watermark settings and container-specific guidance.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk free low watermark and broker responses.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed` and queue/node families.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel cache/checkout limits, publisher connections, blocked/unblocked events.
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, returns/mandatory, confirm callbacks, and channel cache notes.
- [Spring AMQP — RabbitTemplate API](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): `setUsePublisherConnection` and template options.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, concurrency, and acknowledgments.

**Key Takeaway:** Broker **flow control and resource alarms are last-resort safeguards**, not an adequate application rate limiter. A high-performing Spring AMQP producer must **bound publish rate, in-flight attempts, and pending bytes**, track **publisher confirms/mandatory returns**, treat timeouts as **uncertain**, separate publisher–consumer connections when appropriate, and monitor **broker queues/bottlenecks** alongside **business throughput**. Sustainable performance is the speed that **builds no unbounded backlog while upholding delivery guarantees**, not the highest rate of `convertAndSend` calls.
