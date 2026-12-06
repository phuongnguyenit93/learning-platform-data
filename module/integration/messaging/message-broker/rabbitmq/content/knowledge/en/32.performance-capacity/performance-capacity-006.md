# Impact of Persistence, Confirms, and Replica Count on Latency

## 1. Scenario: Increasing Durability Slows Down the Publisher

An `Order Service` uses Spring AMQP to emit `OrderCreated` events to RabbitMQ. Initially, the team tested on a single broker, sending `non-persistent` messages without waiting for publisher confirms, and observed the application "sending" very quickly. Later, the system switched to persistent messages, three-member quorum queues across three hosts, and correlated publisher confirms, and noticed p95/p99 confirmation times climbed. The team concluded: "RabbitMQ gets slow when reliability is enabled."

That conclusion lacks context. The first test likely measured only **how fast the client call returned**, whereas the second measured **how long until the broker accepted responsibility for the publish** along a write path that may include durable storage and replication. The two measurements have different meanings and guarantees. Performance tuning requires defining durability requirements before comparing latency figures.

This lesson belongs to the **Performance and Capacity** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module focuses on building asynchronous messaging systems with exchanges, queues, bindings, routing, Java Client/Spring AMQP; combining publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

**Objectives after this lesson:**

1. Distinguish `durable` queues, `persistent` messages, publisher confirms, consumer ACKs, and replica membership.
2. Explain a publish's path from client through exchange, queue, storage, replicas, and confirm signal.
3. Understand why replica count, inter-node RTT, disk I/O, queue type, and batching affect latency and throughput.
4. Write a Spring AMQP publisher tracking correlated confirms, returned messages, logical event IDs, and confirmation duration.
5. Compute basic throughput bounds, forecast storage capacity, and evaluate p50/p95/p99.
6. Design fair benchmarks, separating safe optimizations from accidentally disabling reliability guarantees.

## 2. The Publish Path: Measuring the Right Milestone

Calling `RabbitTemplate.convertAndSend(...)` normally dispatches bytes onto a client connection/channel; it **does not mean** a consumer received the message, disk persisted it, or the broker issued a publisher confirm. For a confirmed publish:

```mermaid
sequenceDiagram
    participant P as Java / Spring AMQP Publisher
    participant X as RabbitMQ Exchange
    participant Q as Queue leader / Storage
    participant R as Replica members
    participant C as Consumer
    P->>X: basic.publish(message)
    X->>Q: Route to queue
    opt Replicated queue type
        Q->>R: Replicate per queue mechanism
        R-->>Q: Members satisfy commit condition
    end
    Note over Q: Queue type / durability / disk / batching
    Q-->>P: Publisher confirm ACK/NACK
    Q->>C: Deliver message
    C-->>Q: Consumer ACK after processing
```

This diagram is a **conceptual model**. RabbitMQ may dispatch to consumers before or after different internal milestones depending on queue type and load; do not treat every arrow as a strict universal timeline across all versions.

### Distinct Latency Metrics

| Measurement Name | Start | End | Question Answered |
| --- | --- | --- | --- |
| **Send-call latency** | Just before `convertAndSend`. | Call returns or throws synchronously. | How fast does the client submit the send? |
| **Publisher confirm latency** | Before the specific publish attempt. | Confirm ACK/NACK or timeout received, matched via `CorrelationData`. | How long until the broker reports publish confirmation? |
| **Queueing delay** | Message enters queue by observable metric. | Delivery begins to consumer. | How long did the message wait in backlog? |
| **Consumer processing latency** | Consumer receives delivery. | Business operation commits/completes. | How long did handler/DB/downstream API take? |
| **End-to-end business latency** | Business event created or recorded in outbox. | Business side effect committed at destination. | How long until users/systems see the outcome? |

Measuring send-call latency on Configuration A and confirm latency on Configuration B and claiming "B is slower than A" is **unfair**. Hold measurement boundary, workload, confirmation strategy, durability/queue type, and load level consistent before comparing.

### Publisher Confirms Are Not Consumer Acknowledgements

- **Publisher confirm:** broker notifies acceptance or rejection on the **publish channel** when confirm mode is enabled.
- **Consumer ACK:** consumer signals delivery completion on the **consume channel** per application workflow.
- **Returned message:** with `mandatory=true`, the broker returns messages that cannot route to any queue. A publish can still receive a **confirm ACK alongside a returned message**; confirmation does not prove successful routing.
- **DB commit:** guaranteed by neither confirms nor consumer ACKs alone. Systems need separate transactions and idempotency.

When tuning, be explicit whether you are optimizing **send calls**, **confirm latency**, **consumption latency**, or **business completion**.

## 3. Four Reliability Choices That Must Not Be Merged into One

| Mechanism | What It Controls | What It Does **Not** Guarantee Alone |
| --- | --- | --- |
| **Durable queue/exchange** | Recovers resource definitions after restart per broker semantics. | Does not automatically make every message in the queue durable. |
| **Persistent message** | On queue types distinguishing delivery mode, requests persistent handling (`delivery_mode=2`). | Does not guarantee zero loss if unconfirmed by broker or on severe queue/disk loss. |
| **Publisher confirms** | Tells publisher whether the broker accepted/rejected a publish per queue/exchange/version rules. | Does not prove consumer processing, DB commit, or queue routing unless returns are checked. |
| **Replicated queue (quorum/stream)** | Replicates data/consensus per queue type and configured membership. | Does not automatically provide cross-service exactly-once; cannot operate if majority is lost. |

### 3.1. `durable` Is Not Synonymous with `persistent`

On traditional classic queues, distinguish:

```text
Queue durable = true
Message delivery_mode = 2 (persistent)
Publisher confirms = enabled
Consumer ACK = after business processing
```

This is a sensible baseline for many reliability-sensitive cases, **not** an absolute promise against every failure mode such as simultaneous replica loss, memory/disk corruption, misconfiguration, or operator deletion.

Quorum queues use a durable replicated log model distinct from classic queues; quorum queues must be durable, and messages follow quorum durability semantics. **Do not assume** flipping `delivery_mode` from persistent to transient turns a quorum queue into an "in-memory-only quorum benchmark" comparable to classic. Always document **queue type and RabbitMQ version**.

### 3.2. Delivery Mode in Java

Java Client 5.x:

```java
import com.rabbitmq.client.AMQP;

// AMQP.BasicProperties for a persistent message (delivery_mode = 2).
AMQP.BasicProperties persistentProps =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .messageId("evt-order-101")
                .contentType("application/json")
                .build();

// channel.basicPublish(exchange, routingKey, true, persistentProps, body);
// Confirms require channel.confirmSelect() and separate ACK/NACK handling.
```

Spring AMQP:

```java
import org.springframework.amqp.core.MessageDeliveryMode;

rabbitTemplate.convertAndSend(
        "perf.orders.x",
        "orders.created",
        jsonPayload,
        message -> {
            message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            message.getMessageProperties().setMessageId("evt-order-101");
            return message;
        });
```

These snippets illustrate **message properties only**, not complete publishers with confirm/return/retry handling. Spring AMQP defaults to persistent messages in common send paths, yet explicit configuration clarifies benchmark intent. Durable guarantees and handling on the **actual queue type** must still be verified.

## 4. Why Can Durability Raise Latency?

When a broker accepts a message solely in RAM, the execution path can be shorter than one requiring persistent writes and/or replication. For persistent messages, steps along the path to a publisher confirm can include:

1. Parsing AMQP frames, routing across exchanges and bindings.
2. Scheduling the queue leader or queue process, updating metadata and memory.
3. Appending data to the queue type's storage structures.
4. Disk I/O, batching, and flushing/committing per version durability mechanisms.
5. If replicated, transmitting log/data to members and waiting for commit conditions.
6. Returning the confirm frame over the publish channel and network to the publisher.

**Do not equate one persistent message with one dedicated `fsync` syscall.** RabbitMQ, the OS, and storage layers perform buffering, batching, and queue-specific optimizations; the broker can confirm multiple publishes together in one batch. Read your version's durable/confirm semantics and **benchmark on identical storage** rather than inferring from an idealized diagram.

### Batching Changes the Comparison

Publishing one message at a time and blocking the thread for each confirm wastes huge time waiting on individual round trips. Having multiple messages in-flight lets the broker batch storage/disk writes, lets clients process ACKs asynchronously, and utilizes the network better. Trade-offs:

- More messages are pending on process crash unless backed by a durable outbox.
- Outstanding confirms must be bounded to prevent unbounded RAM and instability when the broker slows.
- When a publish hits an **unknown** outcome, retries must retain the logical event ID for consumer deduplication.
- Never collapse a batch into one "success" flag when individual messages may be NACKed or returned.

### Disk Speed and p99

Two disks both rated at 500 MB/s sequential throughput can differ sharply in **sync latency**, random I/O, shared-volume contention, and p99 under load. When benchmarking persistent/quorum queues, measure:

- Disk write/flush latency, utilization, IOPS, and I/O queue depth.
- Disk alarms, free-space margins, and impact of snapshots/backups.
- CPU/GC, memory, and inter-node replica network traffic.
- Publisher confirm latency p50/p95/p99, never average alone.
- Queue depth and consumer rate so workload backlogs are not mistaken for storage faults.

A benchmark showing great p50 during the first 30 seconds while caches are warm and data is tiny rarely reflects steady-state behavior under disk contention.

## 5. Publisher Confirms: Paying for Visibility into Broker Handling

AMQP 0-9-1 publisher confirms are enabled per publish channel (e.g., `confirmSelect()` in Java Client). The broker emits `basic.ack` or `basic.nack` referencing publish sequence numbers on that channel—distinct from consumer `basic.ack`.

### Common Strategies

| Strategy | Sending Pattern | Impact on Throughput / Latency | Risks to Control |
| --- | --- | --- | --- |
| **No confirms** | Send and never wait for broker confirmation. | Send calls look fast; no broker-accepted milestone to measure. | Cannot tell which publishes reached the broker on connection loss. |
| **Wait per message** | Send one message, block thread for confirm, repeat. | Simple, yet heavily constrained by RTT, disk/replication, and serialization. | Easily bottlenecks small-message throughput. |
| **Batch wait** | Send a group, wait for confirm of the whole group. | Improves throughput via batching; earlier messages in batch wait longer. | Ambiguous batch failures require tracking per-publish ACK/NACK; never assume all succeeded. |
| **Asynchronous/correlated confirms** | Multiple publishes in-flight, per-send callback/future. | Often delivers higher throughput with per-publish latency metrics. | Must bound outstanding confirms and handle timeouts, NACKs, returns, and reconnects. |

No single strategy is guaranteed fastest for every workload: with large messages, quorum queues, saturated disks, or slow links, raising concurrency can worsen p99. **Never measure throughput alone**; check pending confirms, RAM, queue backlog, disk, retries, and stability.

### 5.1. Correlated Confirms in Spring Boot

```yaml
# application.yml — test environment example.
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

- `publisher-confirm-type: correlated` correlates confirmations to `CorrelationData`.
- `publisher-returns: true` and `mandatory: true` surface publishes with no matching queue binding per return semantics.
- Never hardcode passwords or credential-bearing AMQP URIs in Git. Across untrusted networks, enforce TLS per policy.
- Verify configuration against the **correct broker/vhost**; enabling confirms does not declare queues or bindings.

### 5.2. Why Correlated Confirms Need a Fresh ID per Attempt

Suppose the app emits logical event `evt-101`. Attempt 1 times out, yet the broker may have received it; the app retries:

```text
eventId = evt-101          # logical event ID, UNCHANGED across retries
workflowId = flow-77       # business correlationId if needed
attemptId = pub-001        # CorrelationData.id for attempt 1

Retry:
eventId = evt-101          # preserved
workflowId = flow-77
attemptId = pub-002        # newly generated for attempt 2
```

If attempt 1 succeeded while its confirm was lost, consumers can receive **two copies of the same event**. Accurate confirm tracking **does not replace** idempotent consumers, transactional outboxes, or business deduplication.

### 5.3. Naming Confirm Outcomes Precisely

| Result | Interpretation | Typical Required Action |
| --- | --- | --- |
| **Confirm ACK, not returned** | Broker confirmed the publish along its path; no return observed. | Mark publish confirmed; do **not** call it consumer-completed yet. |
| **Confirm ACK and returned** | Broker confirmed the publish, yet `mandatory` returned it as unroutable. | Inspect exchange/routing/bindings; do not assume delivery to target queue. |
| **Confirm NACK** | Broker failed to confirm the publish. | Record failed attempt, retry/outbox per policy, check broker health. |
| **Send exception** | Client send call threw an error. | Check connection/channel; depending on timing, never assume the broker definitely did not see it. |
| **Timeout/disconnect unknown** | No ACK/NACK evidence within deadline. | Mark outcome **unknown**, keep event ID on retry, plan for duplicates. |

With multiple routed queues or complex topologies, confirm timing reflects exchange/queue-type and version semantics—never assume all consumers processed it. Unrouted messages require `mandatory`/returns, alternate exchanges, or topology checks by design.

## 6. Quorum Queues: Multiple Replicas Change the Write Path and Fault Tolerance

Each quorum queue has one **leader** and a set of voting members/replicas. It uses Raft to maintain a replicated log and consensus; every write requires majority commit, not waiting on every live member on every publish.

```mermaid
flowchart TB
    P[Publisher] --> E[Exchange]
    E --> L["Quorum queue leader: node A"]
    L --> B["Replica member: node B"]
    L --> C["Replica member: node C"]
    B -. replication progress .-> L
    C -. replication progress .-> L
    L --> F["Publisher confirm per commit condition"]
    F --> P
```

### 6.1. Member Count and Majority

| Voting Members `N` | Majority `⌊N/2⌋ + 1` | Max Members Lost While Keeping Majority | Notes |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | No redundancy on member loss. |
| 2 | 2 | 0 | Both must be up for majority. |
| 3 | 2 | 1 | Common choice to tolerate one member failure across failure domains. |
| 4 | 3 | 1 | No higher fault tolerance than 3 by simple majority math. |
| 5 | 3 | 2 | Tolerates two member failures at higher storage, network, and operational cost. |

This table reflects **mathematical majority** only, assuming surviving members have connectivity and capacity. It does not promise zero disruption when a leader fails: leader election, reconnects, storage, and resource contention can pause traffic or spike p99.

### 6.2. Why Going from Three to Five Replicas Can Increase Cost

Adding quorum members means:

- Each additional member stores a copy of data/logs per queue semantics, consuming **disk and I/O**.
- The leader handles extra replication traffic/housekeeping, raising network bytes and CPU pressure.
- Majority of five needs **3/5** confirmations instead of **2/3**.
- One slow member does not necessarily stall every commit if the remaining majority is healthy; still, majority paths, network scheduling, catch-up replication, and disk contention can shift tail latency.
- Quorum queues do not automatically switch to five members just because a cluster has five nodes; **verify replica placement per queue**.

Important: **cluster node count ≠ queue voting member count**. Adding a RabbitMQ node does not automatically grow existing quorum queues from N=3 to N=4 or N=5. Use version-appropriate tooling/Management API to inspect and adjust queue membership deliberately.

### 6.3. Network Distance and Failure Domains

Quorum queues rely on consensus; placing replicas across high-RTT, lossy, or WAN-partitioned regions raises write latency and quorum-loss risk. Never stretch a RabbitMQ cluster across a WAN just for "extra backup copies" without analyzing:

1. Inter-member RTT p50/p95/p99.
2. Network stability, retransmissions, bandwidth, and partition risk.
3. Disk latency on leader and followers.
4. Replica placement across failure domains/AZs, leader location, and node failover policies.
5. Publish-confirm SLOs, fault-tolerance requirements, and realistic RTO/RPO.

A 3-member queue split **two in Region A, one in Region B** still loses majority in B if Region A fails completely, even though B holds a copy. Running two independent RabbitMQ clusters bridged via Shovel/Federation/application bridge often fits cross-region integration better without cross-WAN consensus; the trade-off is eventual delivery and idempotency.

### 6.4. Quorum, Classic, and Stream Have Different Performance Profiles

| Queue Type | Relevant Performance Traits | Invalid Inferences |
| --- | --- | --- |
| **Classic queue** | Traditional queue implementation; durability and data location depend on config/version. | "3-node cluster = classic queue has 3 replicas." |
| **Quorum queue** | Replicated Raft log, majority commit, durability, and member fault tolerance. | "N=5 must be faster than N=3 because more machines." |
| **Stream** | Log-oriented storage, different replication/retention and consumer model; suited to high-throughput/replay. | "Stream protocol latency matches AMQP quorum queue." |

Benchmarks must treat queue type as a **primary independent variable**—never mix classic, quorum, and stream numbers onto one chart labeled simply "RabbitMQ".

## 7. Path to Confirmation: What Actually Drives p99?

A simple mental breakdown:

```text
Publisher confirm latency
  ≈ client scheduling/serialization
  + client → broker network
  + broker routing/queue scheduling
  + storage/replication/commit path per queue type
  + broker → client confirm network
  + callback scheduling
```

This is a **conceptual decomposition**, not independent additive steps directly readable from one metric; stages overlap with batching and queueing. One publish can also route to multiple queues, making confirmation depend on routing topology/queue types and destination load.

### Common Contributors

| Factor | When Latency Climbs | How to Verify |
| --- | --- | --- |
| **Publisher → broker RTT** | Remote client or unstable network. | Measure RTT, retransmissions, TLS/network logs, timeouts. |
| **Leader → replicas RTT** | Replicas in distant AZs, congested inter-node network. | Measure inter-node latency, partitions, replication health. |
| **Storage sync/batching** | Contended disks, high flush tail latency. | Disk latency/IOPS/utilization and confirm latency at constant load. |
| **Queue depth** | Broker/consumers lag behind, resource contention climbs. | `messages_ready`/`unacknowledged`, consumer throughput, memory/disk alarms. |
| **Excessive outstanding publishes** | In-flight memory, channel contention, scheduling grow. | Pending confirms, heap, GC, p99, and throughput together. |
| **Large payloads** | Serialization, copies, network/disk bytes grow. | Message-size distribution and bytes/s, not just messages/s. |
| **Queue/leader hot spot** | One leader or node absorbs heavy writes. | Per-node metrics, queue leader distribution, and CPU. |
| **Slow consumer DB** | Queue backlog, heavy redeliveries/retries. | End-to-end latency and DB timings; do not blame everything on confirms. |

### Interpreting p50/p95/p99 Properly

- **p50** describes the median publish, hiding rare outliers.
- **p95/p99** reveal tail latency when a small fraction of publishes hit queueing, disk flushes, GC, or slow replication paths.
- **Throughput** counts successfully confirmed publishes over time; never count raw "attempts" as "delivered" when NACKs/returns/unknowns occur.
- **SLOs** should specify **valid confirmed** messages and exact timing bounds, e.g., "p99 broker-confirm latency under X with payload Y, N=3 quorum queue, and throughput Z", rather than "fast publishing".

## 8. Spring Boot Example: Measuring Per-Message Confirm Latency Properly

Uses Java 17+, Spring Boot 3.x, and Spring AMQP 3.x. Demonstrates a producer using a quorum queue **in a lab environment** with Micrometer recording histograms tagged by **finite-cardinality outcomes**. Check API compatibility if using another version.

### 8.1. Intentionally Declaring Test Topology

With `spring-boot-starter-amqp` and `spring-boot-starter-actuator`, `src/main/java/example/performance/PerfTopology.java`:

```java
package example.performance;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class PerfTopology {
    public static final String EXCHANGE = "perf.orders.x";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "perf.orders.quorum.q";

    @Bean
    DirectExchange perfExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue perfQueue() {
        return QueueBuilder.durable(QUEUE).quorum().build();
    }

    @Bean
    Binding perfBinding(Queue perfQueue, DirectExchange perfExchange) {
        return BindingBuilder.bind(perfQueue)
                .to(perfExchange).with(ROUTING_KEY);
    }
}
```

Here `QueueBuilder.durable(...).quorum()` sets the **queue type**; it does not guarantee every RabbitMQ cluster automatically provisions three voting members. Actual replica placement and member count depend on broker configuration, queue leader/membership, and RabbitMQ version—verify rather than assuming from code. Declaring topology inside the app here is strictly for local use; production should use IaC/a topology owner with `configure` rights while runtime publishers hold only write rights.

### 8.2. Correlated Publisher with Latency Histogram

Create `src/main/java/example/performance/ConfirmedOrderPublisher.java`:

```java
package example.performance;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ConfirmedOrderPublisher.class);

    private final RabbitTemplate rabbitTemplate;
    private final MeterRegistry registry;

    public ConfirmedOrderPublisher(
            RabbitTemplate rabbitTemplate, MeterRegistry registry) {
        this.rabbitTemplate = rabbitTemplate;
        this.registry = registry;
    }

    public enum Outcome {
        ACK, RETURNED, NACK, UNKNOWN
    }

    public record PublishResult(
            String eventId, String attemptId, Outcome outcome) {}

    public CompletableFuture<PublishResult> publishAsync(
            String eventId, String jsonBody) {
        // Caller/outbox owns eventId and keeps it unchanged across retries.
        String attemptId = UUID.randomUUID().toString();
        long startedNanos = System.nanoTime();
        CorrelationData confirmation = new CorrelationData(attemptId);
        CompletableFuture<PublishResult> result = new CompletableFuture<>();

        // Register callback before sending so fast confirms are not missed.
        confirmation.getFuture().whenComplete((confirm, error) -> {
            Outcome outcome;
            if (error != null || confirm == null) {
                outcome = Outcome.UNKNOWN;
            } else if (!confirm.isAck()) {
                outcome = Outcome.NACK;
            } else if (confirmation.getReturned() != null) {
                outcome = Outcome.RETURNED;
            } else {
                outcome = Outcome.ACK;
            }
            completeOnce(result, eventId, attemptId, outcome, startedNanos);
        });

        try {
            rabbitTemplate.convertAndSend(
                    PerfTopology.EXCHANGE,
                    PerfTopology.ROUTING_KEY,
                    jsonBody,
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(eventId);
                        message.getMessageProperties()
                                .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        message.getMessageProperties()
                                .setContentType("application/json");
                        return message;
                    },
                    confirmation);
        } catch (AmqpException sendError) {
            // Sync error does not prove the broker never saw the message.
            completeOnce(result, eventId, attemptId,
                    Outcome.UNKNOWN, startedNanos);
            log.warn("rabbit.publish.send_error eventId={} attemptId={} errorType={}",
                    eventId, attemptId, sendError.getClass().getSimpleName());
        }

        return result;
    }

    private void completeOnce(
            CompletableFuture<PublishResult> future,
            String eventId, String attemptId,
            Outcome outcome, long startedNanos) {
        PublishResult value = new PublishResult(eventId, attemptId, outcome);
        if (!future.complete(value)) {
            return; // Avoid double-recording if send error and confirm race.
        }

        Timer.builder("rabbitmq.publisher.confirm.latency")
                .description("Time from publish attempt to confirm outcome")
                .tag("queue_type", "quorum")
                .tag("outcome", outcome.name().toLowerCase())
                .publishPercentileHistogram()
                .register(registry)
                .record(System.nanoTime() - startedNanos, TimeUnit.NANOSECONDS);

        log.info("rabbit.publish.outcome eventId={} attemptId={} outcome={}",
                eventId, attemptId, outcome);
    }
}
```

Key points:

1. `eventId` is the logical key for consumer deduplication; `attemptId` is a distinct `CorrelationData.id` per **send attempt**.
2. `System.nanoTime()` is suited for elapsed durations within a single process; avoid wall-clock timestamps for intra-JVM latency.
3. `whenComplete(...)` may run on another thread. Keep it brief: record metrics/logs, **never block** on HTTP/DB calls or `Thread.sleep`.
4. `UNKNOWN` is assigned conservatively on missing confirms or sync send errors; production code should classify errors in detail for runbooks. For missing callbacks, callers must apply a separate **deadline/scheduler** and persist pending state durably.
5. `RETURNED` requires `mandatory`/`publisher-returns`, and you should verify your Spring AMQP version guarantees returned messages attach to `CorrelationData` before the future completes. Without returns, ACK does not prove queue routing.
6. The histogram tags only `queue_type` and `outcome`—**never** tag `eventId`/`attemptId` as metric labels due to extreme cardinality.
7. This is a measurement demo lacking bounded in-flight confirms, retry/outbox management, pending-future TTLs, and publisher lifecycle handling; add all of these before production.

Usage example inside a controller or service:

```java
String eventId = UUID.randomUUID().toString();
publisher.publishAsync(eventId, "{\"eventType\":\"OrderCreated\"}")
        .thenAccept(result -> {
            // Mark event published per business contract
            // only if outcome == ACK. Handle RETURNED, NACK, UNKNOWN separately.
            if (result.outcome() != ConfirmedOrderPublisher.Outcome.ACK) {
                log.warn("Publish incomplete eventId={} outcome={}",
                        result.eventId(), result.outcome());
            }
        });
```

This snippet is illustrative and expects imports/dependencies plus `publisher`/`log` from its enclosing class. **Never** call `publishAsync(...).join()` on every request thread if the benchmark aims to pipeline multiple in-flight messages; doing so turns it into wait-per-message.

### 8.3. Interpreting Measurements from the Example

- `rabbitmq.publisher.confirm.latency` measures from attempt setup until the confirm future completes or a sync send error is caught—including **client overhead**.
- Do not conflate this metric with `consumer processing latency`.
- Attempts **neither confirmed nor timed out** do not appear in the histogram yet; ignoring them can make p99 look great right when the broker hangs. Track **pending confirms, timeout/unknown counts, and max in-flight age** alongside it.
- When comparing versions or queue types, slice attempts by outcome. Never mix ACK with NACK/RETURNED and report a "successful p99".
- Define both success rate and deadline SLOs: e.g., broker-confirm ACK within time bound, **not returned**, under specified load.

## 9. Quick Math: Latency, Concurrency, and Throughput

### 9.1. Waiting per Confirm Bounds Throughput

Suppose one publisher thread sends a message and **waits before sending the next**; assume 15 ms average confirm latency:

```text
Theoretical max throughput with window 1:
  ≈ 1 / 0.015 seconds
  ≈ 66.7 confirmed messages/second
```

This is not a RabbitMQ benchmark; it describes client-side serialization on a single thread. With a faster broker and parallel publishers/channels, limits change.

### 9.2. Pipelining Improves Write-Path Utilization

By Little's Law for **steady-state averages**, approximate in-flight messages:

\[
L \approx \lambda W
\]

Where `L` is publishes awaiting confirm, `λ` is successful confirms/second, and `W` is average send-to-confirm time in seconds.

For example, targeting `5,000 confirms/s` at `W = 20 ms`:

```text
L ≈ 5,000 × 0.020 = 100 outstanding publishes.
```

If the max window is capped at `10` in-flight at that latency, throughput hits a client ceiling around `10 / 0.020 = 500 confirmed messages/s` before even reaching broker limits. Setting a window around 100 or higher relieves the client bottleneck, though it **does not guarantee** the broker achieves 5,000/s.

**Never substitute p99 for `W` and treat it as an exact law:** Little's Law applies to **averages** under appropriate conditions. To absorb p99 spikes, add headroom and bounded in-flight control, then load test.

### 9.3. Replica Count and Byte Cost

Suppose a queue receives `4,000 messages/s`, average payload `2 KiB`:

```text
Logical ingress payload:
  4,000 × 2 KiB = 8,000 KiB/s ≈ 7.81 MiB/s

N = 3 (one copy per member):
  Raw model total replica payload ≈ 3 × 7.81 = 23.44 MiB/s

N = 5:
  Raw model total replica payload ≈ 5 × 7.81 = 39.06 MiB/s
```

This is only a **first-order estimate of payload bytes stored across replicas**, not exact IOPS, network throughput, or disk write rates. Account for AMQP framing, logs/metadata, filesystem, batching, replication protocol, GC, rebalancing, consumers, and real disk amplification.

Going from N=3 to N=5 raises majority fault tolerance from 1 to 2 failed members while adding network/disk work under the same load. **There is no basis to conclude p99 scales strictly by 5/3**, because quorum commits wait on majority alongside batching, parallelism, and other bottlenecks.

### 9.4. When Consumers Are Slower Than Publishers

Suppose:

- Publishers confirm `3,000 messages/second`.
- Consumers actually commit and ACK `2,200 messages/second`.
- The gap persists for `15 minutes`.

```text
Backlog growth ≈ (3,000 - 2,200) × (15 × 60)
               = 720,000 messages
```

Adding publisher threads here simply grows the queue faster and worsens p99 via disk/resource pressure. Examine consumer concurrency, prefetch, DB throughput, retries, DLQs, storage capacity, and load-shedding policies. **A publisher confirm ACK does not mean downstream is keeping up.**

## 10. Designing Fair Benchmarks for Persistence, Confirms, and Replicas

To compare configurations, hold all factors steady except the variable under test. Changing queue type, replica count, publisher connections, and message size in the same run makes it impossible to attribute why p99 shifted.

### 10.1. Define the Workload Before Testing

Document a minimal test plan:

| Attribute | Lab Example | Why It Matters |
| --- | --- | --- |
| RabbitMQ / Erlang version | Pin the exact pair across all runs. | Storage/queue semantics and performance vary by version. |
| Queue type | `classic` or `quorum`, never mixed. | Storage paths and replication differ. |
| Quorum member count | `N=1, N=3, N=5` if test cluster allows. | Isolate replica factor impact. |
| Durable/persistent | Durable queue + persistent publish, or intentional classic transient. | Defines the durability under test. |
| Confirm strategy | None, wait-one, batch wait, or correlated async. | Major driver of client throughput. |
| Message size | `1 KiB`, `8 KiB`, `64 KiB` as separate suites. | Bandwidth/serialization/disk scale with bytes. |
| Publisher concurrency | Specific connections/channels/worker threads. | Windows and contention alter throughput. |
| In-flight limit | E.g., `64/128/256` pending confirms. | Separates client bottleneck from broker saturation. |
| Consumer rate | Fast consumers, slow consumers, or intentionally paused. | Separates write path from backlog/read contention. |
| Payload/body | Consistent test data, similar schema across runs. | Avoids bias from compression, size, and converters. |
| Placement | Leader/replica nodes and identical disks/AZs. | Network RTT and storage are huge variables. |
| Duration | Warm-up then steady-state, also after queue data builds. | Avoids cherry-picking a few flattering seconds. |

**Valid comparison axes:**

- **Classic durable queue:** compare transient vs. persistent messages with all else equal, documenting the durability difference.
- **Same classic persistent workload:** compare no-confirm, wait-one, batch, and async; report **send-call rate** separately from **confirmed rate**.
- **Quorum queue with same payload/confirm policy:** compare N=1/N=3/N=5 while verifying actual members/leader; never assume adding a RabbitMQ node grew replica count.
- **Fixed N=3:** compare storage/network placements or disk classes at identical load and worker counts.

Never plot "transient classic vs. persistent quorum N=5" and claim how much latency `persistent` alone added: you changed **multiple variables** simultaneously.

### 10.2. Metrics to Record

| Metric | Where Collected | How to Interpret |
| --- | --- | --- |
| `publish_attempts_per_second` | Publisher app/load generator. | Total attempts including retries and errors. |
| `broker_confirmed_per_second` | CorrelationData/future/confirm listener. | Valid ACKs, excluding returns when routing is required. |
| `publish_confirm_latency_ms` p50/p95/p99 | Publisher, `nanoTime` from send to confirm. | Tail latency of broker-accept path. |
| `confirm_nack_rate` / `unknown_rate` | Publisher outcome ledger/metrics. | These attempts cannot be counted as successful. |
| `inflight_confirms` and oldest in-flight age | Publisher outstanding map/window. | Catches stalled brokers even when ACK histograms look good. |
| `messages_ready` / `messages_unacknowledged` | RabbitMQ Management API/Prometheus or CLI. | Backlog and pending deliveries, not business completions. |
| `consumer_processed_per_second` and business p99 | Consumer/DB app metrics. | True rate of completed business work. |
| CPU, heap/GC, disk latency, network bytes | Broker node, OS, and client. | Pinpoints resource bottlenecks. |
| Quorum leader/members and replication health | Broker queue status/version tooling. | Verifies the exact topology benchmarked. |
| Error rates, redeliveries, DLQ | Broker + application. | Was reliability sacrificed to boost TPS? |

High `publish_attempts_per_second` does not equal high `broker_confirmed_per_second` if the client ignores NACKs, returns, or unknowns. A fair benchmark counts **valid broker-confirmed logical events per second**, not raw `convertAndSend` invocations.

### 10.3. Execution Order

1. Prepare a dedicated test cluster/broker **not shared** with other workloads, with isolated data volumes and permissions.
2. Verify RabbitMQ/Erlang versions, queue types, actual quorum members, leaders, exchanges/bindings, and delivery modes.
3. Start test publishers/consumers on a light baseline; verify confirms, returns, DLQs, and business outcomes work accurately.
4. Warm up properly, excluding startup samples when appropriate while preserving cold-start/catch-up metrics separately.
5. Run ascending offered-load steps over representative durations; record successful confirms and errors.
6. Note where throughput **plateaus** while p99, pending confirms, or resource utilization climb.
7. Repeat with identical inputs/placement to measure variance; never keep only the fastest run.
8. For HA requirements, include **single-member loss** and recovery/catch-up tests in the cluster.
9. Afterward, shut down clients and clean test queues per runbook, ensuring zero backlog or test artifacts leak to production.

### 10.4. Observation Tools and CLI

When your RabbitMQ version supports these fields, on the lab broker:

```bash
rabbitmq-diagnostics status
rabbitmqctl cluster_status

# Inspect queue types and backlogs; check field names via help
# because RabbitMQ versions can vary CLI flags.
rabbitmqctl list_queues -p perf \
  name type durable messages_ready messages_unacknowledged

# Check quorum_status syntax and replicas/leader
# before running on your exact broker version.
rabbitmq-queues help quorum_status
rabbitmq-queues quorum_status -p perf perf.orders.quorum.q
```

`-p perf` is meaningful only if vhost `perf` exists; the earlier `application.yml` defaulted to vhost `/`, so **never mix** results without aligning vhosts. Verify tooling, options, and fields via `help` or Management API on your deployed version. These commands only observe; they do not create vhosts or queues.

When using RabbitMQ PerfTest or another generator, verify tool availability and supported versions. Explicitly set publish confirms, message persistence, queue type, connection/channel counts, rate, and message size rather than relying on undocumented defaults. Crucially, **never let the generator alter topology between runs** when comparing another variable.

### 10.5. Result Table Template

Fill in **actual measured data**—do not treat placeholder entries below as existing benchmark results:

| Scenario | Queue / Replicas | Delivery Mode | Confirm Strategy | Confirmed/s | p50/p95/p99 | Timeout / NACK / Returned | Disk / Network |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | Classic | Persistent | Sequential | *Fill after test* | *Fill after test* | *Fill after test* | *Fill after test* |
| S2 | Classic | Persistent | Async bounded | *Fill after test* | *Fill after test* | *Fill after test* | *Fill after test* |
| S3 | Quorum N=3 | Persistent semantics | Async bounded | *Fill after test* | *Fill after test* | *Fill after test* | *Fill after test* |
| S4 | Quorum N=5 | Persistent semantics | Async bounded | *Fill after test* | *Fill after test* | *Fill after test* | *Fill after test* |

Never compare S1 and S4 to conclude "persistence alone slows things down by X", because S4 also changed queue type, replication, and confirm strategy.

## 11. Optimizing Performance While Preserving Reliability Goals

When a setup misses SLOs, work through these steps in order:

1. **Lock required guarantees:** queue type, durable/persistent semantics, voting members, publisher confirms, DLQ, consumer ACK/idempotency. Never strip guarantees just to beautify benchmarks.
2. **Locate the bottleneck:** client send path, confirm latency, broker storage/replication, downstream consumer, or backlog.
3. **Eliminate client-side serialization:** move from wait-one to bounded async confirms if the client is RTT-bound.
4. **Tune concurrency carefully:** step up publishers/channels or in-flight limits while watching p99 and pending counts; stop once throughput plateaus or errors worsen.
5. **Balance leaders and resources:** check hot queues/hot nodes, CPU/GC, disks, and network; distribute workload across the topology properly.
6. **Shrink payloads:** trim events sensibly, offloading oversized files/binaries to object stores via references when appropriate.
7. **Reduce storage contention:** use disks with suitable latency/IOPS; avoid heavy snapshots/backups on queue leaders during peaks where architecture allows.
8. **Tune consumers:** prefetch/concurrency/DB so backlogs and redeliveries do not accumulate instead of only speeding up publishers.
9. **Size replicas by fault tolerance:** pick N=3/N=5 based on SLOs and failure domains, never add or drop replicas over a single TPS chart.
10. **Test real faults:** voting member loss, reconnects, confirm timeouts, disk alarms, and backlog catch-up in staging, measuring both availability and p99.

### "Optimizations" That Quietly Break Semantics

| Action | Why It Looks Faster | Risk |
| --- | --- | --- |
| Disable publisher confirms | Stops waiting for broker publish ACKs. | No visibility into whether broker accepted publishes on connection loss. |
| Switch persistent → transient | Drops durable-write overhead where supported. | Messages can be lost on restart/crash per transient semantics. |
| Switch quorum N=3 → single classic queue | Removes replication/consensus path. | Loses quorum queue node-fault tolerance. |
| Shrink N=3 → N=2 | Drops one copy and potential write overhead. | Majority is 2/2—**cannot survive a single member failure**. |
| Unbounded in-flight | Temporarily sends more requests concurrently. | Client OOM, massive pending confirms, timeout storms, and terrible p99. |
| ACK consumer before DB commit | Drains queue unacked faster. | Crash between ACK and commit loses business side effects. |
| Drop DLQ/retry budget | Less happy-path overhead. | Poison messages loop infinitely or lose diagnostic paths. |
| Shrink disk free margin / disable alarms | Broker keeps accepting publishes near disk full. | High risk of storage corruption/failure and service outage. |

There is no "free configuration" that simultaneously minimizes latency while maximizing throughput, durability, and availability under every condition. Good engineering **optimizes within agreed reliability boundaries**.

## 12. Backpressure: Bounding Pending Confirms

A publisher using asynchronous confirms can issue many unconfirmed sends. If disk/replication slows the broker, pending count climbs while the histogram **records only completed publishes**, creating a false impression of health.

### Window Control Rules

```text
While pending_confirms < MAX_IN_FLIGHT:
    accept/send another publish attempt
    allocate one pending slot for that attempt

When publish receives confirm ACK/NACK/returned:
    record outcome and latency
    release that exact pending slot

On timeout or connection error:
    classify outcome as unknown
    keep logical event in outbox for reconciliation/retry
    release slot per explicit timeout policy

When pending >= MAX_IN_FLIGHT:
    apply backpressure upstream or pause new work
    NEVER queue unboundedly in RAM
```

This is pseudocode. When implementing with a `Semaphore`, `CompletableFuture`, or outstanding map, ensure each slot is released **exactly once** even if send exceptions, timeouts, and late confirms race. Never perform blocking DB/HTTP work inside RabbitMQ confirm callbacks; offload long work to controlled executors and keep callbacks lightweight.

### A Deadline Does Not Prove Non-Delivery

If no callback arrives after `5 seconds`:

- The broker may not have received it, or may have received it while the confirm was lost, or the queue faces disk/replication pressure, or the connection dropped.
- Retrying with the same logical event ID requires **consumer idempotency**.
- Never delete an outbox event simply because send was called; mark published only upon valid contract confirmation.
- Never let events stay pending forever: enforce timeout policies, alerts, and state reconciliation.

In production Spring AMQP apps, reconnect and topology recovery must coordinate with bounded in-flight tracking and producer lifecycles. If endpoint A drops, the client may reconnect to another cluster node; **in-flight publishing and pending confirms** still require explicit recovery handling.

## 13. Root-Cause Analysis When Confirm p99 Spikes

### 13.1. Capture Accurate Before/After Context

When an alert fires for "confirm p99 exceeded threshold", record:

- Service, RabbitMQ cluster/vhost, exchange, routing key, queue type, and matched queue count.
- Start/end timestamps, app and broker versions, recent deploys, leader rebalances, or backups.
- Offered load, confirmed rate, pending confirm count, and outcome breakdown.
- Message payload size distribution, publisher channel/connection counts.
- Queue backlog, consumer rate, disk/memory alarms, and quorum member state.
- Publisher network zone, leader/replica locations, and inter-node RTT.

Do not inspect `rabbit.publish.confirm_ack` averages alone: many pending publishes may **still be excluded from the latency histogram** while clients are already timing out.

### 13.2. Diagnostic Table

| Symptom | Hypothesis to Test | Appropriate Action |
| --- | --- | --- |
| Fast send calls, high confirm p99 | Storage/replication/queue scheduling/RTT dominates wait. | Measure disk latency, replica health, network, and pending confirms. |
| Send calls also climb sharply | Client serialization, network buffers, connection/channel contention, or backpressure. | Profile JVM, CPU/GC, thread dumps, and connection metrics. |
| N=5 p99 higher than N=3 | Extra members/network/disk work, different majority path. | Check actual queue members, placement, leaders, disks, and RTT under equal load. |
| N=3 with only 1 member online | Quorum queue lost majority. | Restore member/network per playbook; longer timeouts won't fix lost quorum. |
| Confirm ACK yet message missing in target queue | Missing binding/mandatory return or wrong topology. | Enable returns, check exchange/routing/bindings and queue type. |
| Sudden confirm timeouts after node change | Leader election, replica catch-up, or client reconnect. | Check cluster/quorum status and event history; retry with stable event ID. |
| Higher throughput worsens p99 and pending | In-flight window too large; system past saturation. | Reduce concurrency/window, apply backpressure, re-measure steady state. |
| Low broker CPU yet slow confirms | Disk latency, network link, or other contention is the bottleneck. | Check I/O wait, disk queues, RTT, connection scheduling. |
| Queue ready climbs steadily | Consumers slower than publishers, retries, or slow downstream DB. | Measure consumer commits/s, redeliveries, DLQ; don't just scale producers. |
| Periodic p99 spikes around backups | Snapshots or shared-storage contention. | Correlate disk I/O timestamps with latency; adjust backup schedules/mechanisms. |
| Broker disk alarm | Broker applies flow control / blocks publishing to protect resources. | Reclaim/provision valid capacity, throttle ingest, clear backlog. |
| Persisted queue loses message after crash | Misconfigured confirms/delivery mode/queue type, unconfirmed publish, or severe storage bug. | Audit confirm evidence, logs, retention, storage, and incident playbooks; never judge from one setting. |
| Consumer receives duplicates after failover | Lost ACK or producer retried an unknown confirm. | Durable idempotency, outbox, dedup keys, analyze retry windows. |
| Lag from OrderCreated to InventoryReserved grows while confirms stay fast | Queue waiting or slow consumer/DB. | Measure ready/unacked and E2E transactions; don't tune the publisher. |
| Low latency histogram while failures climb | Only measuring successful ACKs, omitting pending/NACK/unknown. | Track all outcome rates, timeouts, and outstanding age. |

### 13.3. Six-Step Runbook

1. **Verify measurement validity:** does the metric span publish attempt to confirm, have enough p99 samples, and separate ACK from returned/timeout?
2. **Isolate the bottleneck:** measure send-call latency, confirm latency, end-to-end latency, and backlog over the same window.
3. **Check topology:** verify queue type, durable/persistent semantics, actual quorum members/leader, and routing bindings match expectations.
4. **Check resources:** disk I/O, CPU/GC, memory/disk alarms, network retransmissions, inter-node RTT, queue leader balance, and consumer rate.
5. **Apply bounded mitigation:** throttle offered load if needed to protect durability; adjust bounded in-flight or capacity per diagnosed cause.
6. **Re-verify:** compare p50/p95/p99, confirmed/s, pending, NACK/returned/unknown, and single-replica-loss resilience—not just throughput.

If production hits a disk alarm or loses majority, that is an **availability/reliability incident**, not merely a throughput tuning exercise. Halt uncontrolled load tests and prioritize queue recovery per active playbooks.

## 14. Performance and Reliability Test Matrix

Run intentional node stops, disk slowdowns, network drops, or huge backlogs **only in an isolated lab/staging cluster** using synthetic data. Never induce disk alarms or network partitions on production/shared brokers.

| Case | Setup / Action | What to Prove |
| --- | --- | --- |
| **T1 — Baseline classic transient** | Test classic queue, non-persistent messages, fixed workload. | Record send-call throughput, baseline lack of durability; never compare directly against quorum to blame persistence. |
| **T2 — Classic persistent** | Same durable classic queue, persistent delivery mode. | How confirm/throughput/latency differ from T1 under equal conditions. |
| **T3 — Sequential confirms** | Wait for ACK per message before sending next. | Identify client RTT/confirm ceiling rather than mistaking it for broker max capacity. |
| **T4 — Batch confirms** | Send multiple messages then wait per API batch. | Whether confirmed/s rises, batch tail latency, and per-message NACK handling. |
| **T5 — Async correlated** | Multiple in-flight, per-attempt correlation IDs, bounded window. | Measure per-publish confirmed/s and p99 without losing unknown/returned tracking. |
| **T6 — In-flight sweep** | Test limits `16, 64, 128, 256`. | Find steady throughput before pending/GC/p99 spike. |
| **T7 — Quorum N=1** | Single-member quorum queue in lab, same persistent/confirm config. | Quorum-type baseline with zero member fault tolerance. |
| **T8 — Quorum N=3** | Three members, compatible storage/network. | 2/3 majority and throughput/p99 under load. |
| **T9 — Quorum N=5** | Five members, same message size/offered load/confirm policy. | 3/5 majority, extra replication cost, and two-member fault tolerance. |
| **T10 — Slow replica** | In lab, throttle one member of N=3/5 quorum. | Distinguish one slow member from a slow majority; measure p99 and catch-up. |
| **T11 — Lose leader** | Stop leader in test cluster with remaining majority. | Leader election, client reconnect, unknown confirm handling, and business idempotency. |
| **T12 — Lose majority** | Lab cluster only, simulate losing majority. | Confirm queue cannot commit normally; longer timeouts do not "fix" lost majority. |
| **T13 — Storage pressure** | Vary disk class/workload contention in lab. | Effect on p95/p99, disk I/O, and publisher confirm latency. |
| **T14 — Message size sweep** | `1 KiB` → `8 KiB` → `64 KiB`, fixed queue/confirm strategy. | Determine byte/s vs. message/s bottleneck. |
| **T15 — Routing failure** | Mandatory publish to exchange with no matching binding. | Returned + confirm ACK can happen together; do not count as delivered. |
| **T16 — Consumer slowdown** | Lower consumer throughput/DB capacity. | Queue backlog climbs while confirms stay fast; business latency diverges from confirm. |
| **T17 — Client restart** | Restart publisher holding pending confirms in lab. | Detect unknown outcomes, retry same event ID, verify zero duplicate consumer side effects. |
| **T18 — Long-running steady-state** | Run long enough to observe retention/disk/GC and periodic tasks. | Confirm p99 and errors hold steady beyond warm-up/cold cache. |

### Post-Case Report Dataset

```text
Scenario ID:
RabbitMQ version / Erlang version:
Queue type / durable / delivery mode:
Actual quorum members / leader / placement:
Publisher concurrency / outstanding max:
Confirm mode / mandatory returns:
Message size (p50/p95/max) / offered rate:
Confirmed ACK/s / NACK/s / returned/s / unknown/s:
Confirm latency p50 / p95 / p99 (ms):
Client send-call latency p50 / p99 (ms):
In-flight max / age of oldest pending:
Ready / unacked / consumer committed/s:
Broker disk IO / CPU / network / alarms:
Fault injection performed (if any):
End-to-end business outcome / duplicate counts:
```

Never record credentials, Erlang cookies, internal host secrets, or sensitive business payloads in test reports. In Prometheus metrics, **never** use message IDs or attempt IDs as labels; keep individual IDs in structured logs, traces, or appropriately secured ledgers.

## 15. Data Interpretation Pitfalls and How to Avoid Them

### 15.1. "Five Replicas Make It Three Times Slower"

Often inferred from larger total stored bytes. Yet quorum confirmation depends on majority, parallel replication, network, disk, queue leader, and batching. **Measured p99 can rise or even drop** depending on load and placement; no exact factor derives directly from replica count.

What is mathematically certain about majority: N=3 tolerates at most one unavailable member when other conditions hold; N=5 tolerates at most two. Latency and throughput must be **measured** on the target system.

### 15.2. "Disabling Confirms Makes RabbitMQ Many Times Faster"

`convertAndSend` returns per second can jump because the client stops waiting for confirmation. Yet you changed the definition of "success" from **broker confirmed** to **client invoked send**. If reliability matters, that is not an equivalent optimization. Keep confirms and optimize **asynchronous correlated** strategies before altering guarantees.

### 15.3. "Persistent Means an `fsync` per Message"

Persistent requests durability per queue type, while exact batching, log writes, and flushing depend on implementation/version. Never assume a rigid latency law like "every message = 1 fsync + 2 network RTTs". Measure disk latency, confirm timing, and real workloads while specifying queue type.

### 15.4. "Confirm ACK Means the Customer Received the Order"

Confirm ACK applies strictly to the broker publish boundary. A queue can hold confirmed events while consumers are disconnected or downstream DBs are failing. Proving business completion requires consumer transactions, status records, idempotency, and end-to-end monitoring.

### 15.5. "Good p99 Means the System Has No Issues"

If histograms record only arrived confirms, stalled brokers leave pending publishes **absent from latency statistics**. Watch outstanding age, timeout/error rates, confirmed throughput, and logical event backlogs together. p99 also needs adequate sample volume; over a few dozen publishes, a 99th percentile is unreliable for capacity decisions.

## 16. Practical Exercises

### Exercise A — Two Measurements That Look Similar

In an isolated RabbitMQ lab, using the same Java publisher:

1. Send 1,000 1-KiB events timed around the send call. Record calls/s and return duration.
2. Enable correlated confirms, track `CorrelationData`, and record ACK/NACK/returned/unknown per attempt.
3. Measure **confirm latency** from before the send call until the result future completes.
4. Compute true success rate, max pending count, and compare both latencies.

**Question to explain:** Why can't Step 1's send calls/s serve as "RabbitMQ accepted messages/s" without broker confirms? If a send fails or the connection drops, how will you handle unknown publish outcomes?

### Exercise B — Comparing Classic Persistent vs. Non-Persistent

Prepare a test classic queue matching your RabbitMQ version, holding exchange/binding, payload, consumer, and publisher concurrency constant. Run both delivery modes with the **same confirm strategy** as a baseline. Report:

- Confirmed/s and p50/p95/p99 confirm latency.
- Disk I/O, queue ready/unacked, retry counts.
- Acceptable durability policy for each scenario.

Never restart a broker carrying real data just to "demonstrate message loss", and never infer from classic transient behavior that quorum queues share the same write path.

### Exercise C — Comparing Quorum N=3 vs. N=5

Use a test cluster with five nodes/failure domains. Provision a three-member quorum queue, verify leader/members, and benchmark. Then create or migrate to an equivalent five-member quorum queue **via supported RabbitMQ tooling**; wait for replicas to stabilize while holding workload and producer/consumer conditions equal.

Record:

1. Actual membership and majority in each run.
2. Confirmed/s and p99 at identical offered load.
3. Inter-node bytes/s and per-member disk utilization.
4. Latency when one member is throttled in the lab cluster.
5. Theoretical fault tolerance and observed failover behavior.

**Never run membership changes simultaneously with the benchmark** and attribute fluctuations to replica count: catch-up and reconfiguration generate their own load. Separate steady-state runs from rolling membership changes.

### Exercise D — Finding the In-Flight Confirm Saturation Point

With an N=3 quorum queue in the lab, step in-flight publish limits sequentially: `16 → 64 → 128 → 256`. At each step, record:

- Confirmed throughput (not raw send attempts).
- p50/p95/p99 latency and pending confirm age.
- Publisher CPU/GC and broker RAM/disk/network.
- Unknown/timeout/NACK/returned rates.

Tabulate or plot confirmed/s and p99 against the in-flight limit. Pick a level preserving **headroom** rather than peak TPS where p99/timeouts climb steeply.

### Exercise E — Connection Loss and Deduplication

In the test cluster, emit an event carrying a durable `eventId` and intentionally sever the publisher connection before confirms arrive. On recovery:

1. Record the first attempt's **unknown** outcome.
2. Retry with the same logical event ID and a fresh `CorrelationData.id`.
3. Use a consumer with a transactional unique constraint on `processed_event(eventId)` to block duplicate side effects.
4. Compare final business commit counts against total message deliveries.

**Goal:** show why confirms verify broker handling of an attempt without creating exactly-once business side effects.

### Exercise F — Capacity and Queue Backlog

With offered load `3,000/s`, consumer commit rate `2,200/s`, and `2 KiB` payloads:

1. Compute backlog after 15, 30, and 60 minutes (assuming constant rates).
2. Estimate payload bytes before overhead/replication, then propose a disk reserve margin.
3. Suppose consumers scale up to `4,000/s` while publishers remain at `3,000/s`. Compute net drain rate and time to clear the 60-minute backlog back to 0.
4. Propose a backpressure/overflow policy if disks near full without using `drop-head` on mandatory no-loss events.
5. Compare publisher confirm latency with business completion time during heavy backlog.

## 17. Production Checklist: Faster Yet Still Reliable

### Defining Guarantees and Topology

- [ ] Defined RPO/RTO and any business-acceptable data loss.
- [ ] Recorded classic/quorum/stream type and RabbitMQ/Erlang versions for benchmarked queues.
- [ ] Distinguished durable resources, message persistence, confirms, consumer ACKs, and replication.
- [ ] Verified actual N, leader, voting members, AZs, and majority for quorum queues.
- [ ] Did not raise/lower replica factors solely from broker node counts or TPS charts.
- [ ] Evaluated storage class, disk latency, network RTT, and failure domains.

### Measuring Latency and Throughput

- [ ] Used the same milestone across compared configs: send-call or broker confirm, never mixed.
- [ ] Separated confirm outcomes into ACK, NACK, returned, timeout/unknown, and send error.
- [ ] Collected p50/p95/p99 histograms with sufficient samples and representative durations.
- [ ] Measured valid `confirmed/s`, not raw `publish attempts/s`.
- [ ] Monitored pending confirms, max pending age, and timeout rate.
- [ ] Recorded offered rate, payload size distribution, concurrency, and in-flight limit in benchmarks.
- [ ] Changed one variable at a time; kept workloads/topologies consistent across compared runs.
- [ ] Tested under steady-state, backlog, and failover, not empty queues alone.

### Spring AMQP and Reliability

- [ ] Used `publisher-confirm-type: correlated` when per-attempt tracking is needed.
- [ ] Enabled `mandatory`/returns or equivalent routing checks to catch unbound messages.
- [ ] Preserved logical `eventId` across retries; generated unique `CorrelationData.id` per attempt.
- [ ] Kept confirm callbacks free of blocking DB/HTTP/heavy logic.
- [ ] Enforced bounded pending confirms plus timeout/cleanup to prevent memory leaks.
- [ ] Never marked unknown outcomes as "definitely failed"; retried with consumer deduplication.
- [ ] Consumer ACKs occur after durable business commits, backed by idempotency/transactions/outbox as needed.
- [ ] Never treated confirm ACK as consumer finished or DB committed.

### Operations and Alerting

- [ ] Monitored confirm latency, throughput, unknown/NACK/return, ready/unacked, and DLQ.
- [ ] Collected per-node disk/CPU/memory/GC/network/replication metrics.
- [ ] Excluded high-cardinality `eventId`/`attemptId` from Prometheus labels.
- [ ] Prepared runbooks for disk alarms, leader elections, lost majority, and slow confirm callbacks.
- [ ] Tested node/connection recovery in lab, verifying duplicate handling and post-failover p99.
- [ ] Planned capacity headroom, load shedding, and upgrade/version compatibility.
- [ ] Documented approved optimizations—never silently disabling persistence/confirms to "cut latency".

## 18. Self-Assessment Questions

1. Does a durable queue automatically ensure every non-persistent message survives a restart?
2. What does `delivery_mode=2` mean for classic queues? Can it turn a quorum queue into an in-memory queue?
3. What does a publisher confirm ACK prove? Does it prove consumer ACK or DB commit?
4. Why can a message receive a confirm ACK yet still be returned under `mandatory=true`?
5. Why can't send-call latency be compared directly against publisher-confirm latency?
6. How must `CorrelationData.id` and `messageId` differ when publishers retry?
7. Why does wait-one-confirm-per-message throttle throughput under high RTT or confirm latency?
8. With 20 ms mean confirm latency and window 10, roughly how many confirmations/s does Little's Law bound client-side before broker bottlenecks?
9. To reach 5,000 confirms/s at 20 ms mean confirm latency, roughly how many in-flight publishes are needed?
10. Does every persistent message map to exactly one `fsync` call? Why or why not?
11. What are the majority counts for N=3 and N=5 quorum queues?
12. How many unavailable members can a five-member quorum queue tolerate while keeping majority?
13. Why does adding a broker node to a cluster not automatically add replicas to existing queues?
14. Must every commit wait for one slow replica? Which condition determines this?
15. Why does N=5 generate more disk/network work than N=3 without p99 necessarily scaling mechanically by 5/3?
16. Which components can push publisher-confirm p99 higher: disk, network, leader contention, or client callbacks?
17. Why can ACK confirm p99 look healthy while pending confirms pile up?
18. When a broker confirm times out, can you be sure the broker never accepted the message?
19. Why do consumers need idempotency when publishers retry after unknown outcomes?
20. With producers at 3,000/s and consumers at 2,200/s, how much backlog builds in 15 minutes?
21. Does benchmarking classic transient vs. quorum N=5 isolate the exact cost of persistent messages alone?
22. Why must benchmarks record queue leaders, replicas, payload sizes, confirms, and offered load?
23. If queue ready grows while publisher confirms stay fast, should you tune the publisher first or check downstream capacity?
24. In a run with NACKs/returns/timeouts, should "successful throughput" count raw attempts or valid confirms?
25. Which optimizations make latency look better while **actually reducing data durability**?

**Completion criteria:** learners can explain why persistent storage, publisher confirms, and quorum replication introduce distinct write/confirmation paths and costs; distinguish send-call latency, confirm latency, and end-to-end business latency; measure confirmed throughput alongside p50/p95/p99, pending counts, returns, and errors; use Spring AMQP correlated confirms to track each publish attempt; and size replicas, in-flight budgets, and disk/network capacity against availability/durability targets. Optimization is valid only when **achieving target performance without hiding NACKs/unknowns, quorum loss, message loss, or duplicate business side effects**.