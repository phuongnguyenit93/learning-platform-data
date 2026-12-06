# Tuning Prefetch, Concurrency, and Queue Count Based on Measurements

A RabbitMQ consumer can run slowly even when the broker has idle CPU, and conversely, hundreds of consumers can contend on one queue, raising latency while throughput barely moves. Three tuning levers often adjusted by guesswork are **prefetch**, **concurrency**, and **queue count**. They operate at three distinct layers: prefetch controls **how many deliveries await ACK**, concurrency controls **how many tasks can run in parallel**, and queue count controls **how many independent queue processing paths can spread across nodes/CPUs**. Raising all three at once is not tuning; it is an experiment that cannot isolate causality.

This lesson belongs to the **Performance and Capacity** chapter of the RabbitMQ module. We build a cycle of **measure → hypothesize → change one variable → re-measure → decide/rollback** for asynchronous messaging systems using Java/Spring AMQP, exchanges, queues, bindings, and routing. It connects publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, load limits, security, clustering, and observability. Throughput and prefetch figures below are **hypothetical examples**, not "universal optimal settings" for every RabbitMQ workload.

> **Guiding takeaway:** If a consumer starves waiting on round-trips/ACKs, test **prefetch**. If independent handlers can process more work without hitting downstream limits, test **concurrency**. If one queue/queue leader is saturated and adding consumers stops lifting throughput, measure and consider **sharding load across multiple queues**. If the real bottleneck is a database, disk, downstream API, or network, raising these three knobs can make the system worse.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain `basic.qos(prefetch)`, `messages_unacknowledged`, per-**consumer** prefetch, consumer concurrency, and queue parallelism.
2. Build a baseline from **publish/enqueue/deliver/ACK rates**, queue Ready/Unacked, oldest message age, consumer capacity, p95/p99 latency, memory/disk, and CPU.
3. Apply Little's Law `L = λ × W` to **estimate** required in-flight count and distinguish steady state from unbounded backlog growth.
4. Sweep prefetch from small to moderate values, avoiding unbounded `prefetch=0` or oversized prefetch when handlers consume lots of RAM.
5. Choose concurrent consumer counts for CPU-bound vs. I/O-bound workloads, thread/DB pools, and downstream quotas while preserving manual ACK/idempotency.
6. Understand the **single-queue hot path** limit and why multiple queues allow the broker to utilize more cores and spread quorum queue leaders.
7. Partition queues intentionally by key (tenant/order ID), protect ordering, avoid hot shards, and cap excessive queue proliferation.
8. Configure `SimpleMessageListenerContainer` and `DirectMessageListenerContainer` in Spring Boot 3.5, or `basicQos` in the Java Client.
9. Run safe benchmarks, compare the prefetch × concurrency × queue count matrix, and decide based on **SLOs + cost + data correctness**.
10. Write tuning/rollback runbooks and test under load, failover, redelivery, and retries.

## 2. Three Levers Tuning Three Different Places

```mermaid
flowchart LR
    P["Publishers\nλ_in events/s"] --> EX["Exchange + bindings"]
    EX --> Q1["orders.q.0\nqueue leader"]
    EX --> Q2["orders.q.1\nqueue leader"]
    EX --> Q3["orders.q.2\nqueue leader"]
    Q1 --> C1["Consumer C1\nprefetch P"]
    Q1 --> C2["Consumer C2\nprefetch P"]
    Q2 --> C3["Consumer C3\nprefetch P"]
    Q3 --> C4["Consumer C4\nprefetch P"]
    C1 --> DB["DB / downstream API"]
    C2 --> DB
    C3 --> DB
    C4 --> DB
```

| Lever | Direct Effect | Does Not Fix by Itself | Price Paid |
|---|---|---|---|
| **Prefetch P** | Bounds **unacked** deliveries per consumer; prevents pipeline starvation waiting for the next batch | Slow handler CPU, exhausted DB connections, single-queue broker bottleneck | In-flight RAM, unfair dispatch, large redeliveries on crash |
| **Concurrency C** | Number of consumers/subscriptions/handlers progressing independently | Saturated queue leader, overloaded DB, mandatory sequential ordering | Channels/threads/connections, contention, downstream load |
| **Queue count Q** | Multiple queue leaders/hot paths can spread across cores/nodes | Producer key skew, buggy consumer logic, insufficient RAM/disk | Metadata, queue processes, replicas, routing, ops/ordering complexity |
| **Replica count R** | Quorum queue HA/durability and consensus overhead | Single-queue throughput out of the box | Disk/network/Raft consensus, failover complexity |

**Warning:** `prefetch=100` does not mean one consumer runs **100 business handlers in parallel**. It only permits the broker to dispatch up to 100 unacked deliveries to that consumer. Actual execution concurrency depends on the listener threading model and async handling; high prefetch can leave **one thread buffering hundreds of waiting messages**.

## 3. Where Does a Message Travel When We Measure?

```mermaid
sequenceDiagram
    participant P as Java Producer
    participant B as RabbitMQ
    participant Q as Queue
    participant C as Consumer/handler
    participant D as DB/API
    P->>B: basic.publish(eventId)
    B->>Q: enqueue if routing matches
    B-->>P: publisher confirm ACK
    Q->>C: deliver (counted in Unacked)
    C->>D: business processing
    D-->>C: commit / result
    C-->>B: basic.ack (on receiving channel)
    Note over P,C: Never infer business success from publisher confirm
```

Key facts:

- `messages_ready` are **undelivered** messages, while `messages_unacknowledged` are messages **delivered but not yet ACKed by consumers**.
- `publisher confirm` reflects broker publish acceptance per queue semantics; it **does not prove** consumer processing.
- One publish can fan out to multiple queues, so **queue ingress rate need not equal publisher operation rate**.
- `basic.nack(requeue=true)` or connection loss triggers redeliveries. Redelivery count is not new business events.
- With **Spring AMQP** `acknowledge-mode=auto`, the container ACKs after the handler succeeds; it **differs from AMQP `autoAck=true`**, which settles deliveries immediately before processing.
- `prefetch` normally only applies when ACKs are tracked; under AMQP auto-ack, the broker does not keep deliveries unacked until handler completion.

## 4. Start with SLOs and Metrics, Not YAML

A tuning experiment requires at minimum:

| Group | Metrics | How to Read |
|---|---|---|
| **Ingress** | Publish attempts/s, broker confirmed/s, queue ingress/s | Separate attempts, confirms, and queue fanout |
| **Egress** | Consumer deliveries/s, ACKs/s, redeliveries/s, DLQ ingress/s | ACKs/s only measure settlement, not business success |
| **Backlog** | Ready, Unacked, total, oldest eligible message age | Separate waiting vs. in-flight processing |
| **Delivery readiness** | Consumers, consumer capacity, prefetch, active handlers | Capacity hints at immediate dispatch readiness, not CPU% |
| **Latency** | End-to-end p50/p95/p99, handler duration p95/p99, confirm p95/p99 | Tail latency can degrade even when throughput rises |
| **Broker** | CPU/schedulers, RSS/memory alarms, disk free/I/O, leader locations | A queue leader can saturate while node total CPU looks low |
| **Application** | CPU, GC, threads, heap, DB pool utilization, HTTP quotas | Concurrency only helps while downstream has headroom |
| **Correctness** | Duplicate side effects, idempotency hits, errors, requeues | Higher throughput that loses data is failure |

### Sample Measurement Contract

```text
Business case: orders.created.v1 (avg 2 KiB event)
Peak input target    : 2,000 events/s
End-to-end p95 target: < 2 s in steady state
Backlog recovery     : drain 1,000,000 events in 30 minutes
Durability           : 3-member quorum queue, publisher confirms
Correctness          : idempotent business eventId, zero double-charges
Service budget       : DB max 2,500 writes/s
Experiment window    : 10 min warmup + 20 min steady state
```

**These figures are synthetic** to guide experiment design. Adopt a configuration only when it satisfies **throughput, latency, correctness, resource headroom, and cost** together.

## 5. Three Scenarios with Similar Queue Depth Yet Different Fixes

| Snapshot | Initial Hypothesis | Next Test |
|---|---|---|
| Ready rising, Unacked low, low consumer capacity, low handler CPU | Consumer starved for deliveries or prefetch too small | Raise prefetch one step; watch ACK rate/p95 |
| Ready rising, Unacked near `C × P`, high handler p99, DB pool 100% | Downstream/handler is saturated | Investigate DB, reduce contention; do not raise concurrency |
| Ready rising, ACK rate flat despite raising C, broker queue leader core saturated | **Single-queue bottleneck** | Inspect queue topology; evaluate sharding across queues |
| Ready=0, Unacked high, large consumer lag | Most messages sit in handler/consumer buffers | Lower prefetch/in-flight; inspect long-running work |
| Ready rising, consumer_count=0 | Consumers not running, wrong permissions/vhost | Restore consumers before tuning |
| Ready low yet business events lost | Routing/TTL/overflow/consumer correctness bug | Check mandatory returns, DLQ, app audit; do not "speed up" |

**Do not assume 100% consumer capacity means consumers are fast enough.** RabbitMQ computes consumer capacity as the fraction of time a queue can dispatch immediately to consumers; an empty queue with idle connected consumers can still report 100% capacity.

## 6. Prefetch: What `basic.qos` Actually Means

RabbitMQ AMQP 0-9-1 uses `basic.qos` to bound **unacknowledged deliveries**; unlike the per-channel wording in the AMQP 0-9-1 spec, RabbitMQ normally applies `prefetch_count` **per consumer** on a channel.

```java
// RabbitMQ Java Client, on a manual-ACK consumer channel.
channel.basicQos(20); // RabbitMQ default is per-consumer prefetch.
channel.basicConsume("orders.created.q", false, deliverCallback, tag -> {});
```

If one channel hosts two consumers and calls `basicQos(20)`:

```text
consumer A: up to ~20 unacked deliveries
consumer B: up to ~20 unacked deliveries

Combined total can reach ~40, not a shared limit of 20.
```

This is specific to RabbitMQ's implementation; **do not transfer this interpretation to other AMQP brokers**. `basicQos(0)` typically means **unlimited**, which is dangerous if clients accept faster than they process. Starting in **RabbitMQ 4.3**, legacy global/channel-wide prefetch is **deprecated and disabled by default**; do not rely on `basicQos(n, true)` for new designs. Prefer per-consumer prefetch.

### Prefetch Is Not Batch Size

| Setting | Purpose |
|---|---|
| `prefetch=20` | Broker may dispatch up to ~20 unacked deliveries per consumer |
| `batchSize=10` in SMLC | Spring container may batch/ACK per config; **it can raise prefetch if prefetch < batchSize** |
| Concurrency=5 | Five consumers can execute concurrently per container |
| `messages_unacknowledged=100` | Snapshot may sit near `5 × 20` if all five consumers fill prefetch |
| Publisher message batch | Multiple logical events packed in one payload/transport; distinct semantics from QoS |

In Spring AMQP, prefetch and batch/transaction controls interact; never assume `prefetch=1` stays effective if `batchSize` or transaction size is larger.

## 7. Low, Moderate, and Excessive Prefetch

| Prefetch | Expected Impact | Use When |
|---|---|---|
| **1** | Conservative, fairer dispatch, minimal in-flight; can lower throughput via round trips | Very heavy jobs, strict low memory, sequential task handling |
| **5–20** | Cuts starvation while keeping client-side buffer moderate | I/O handlers, large payloads, or bounding blast radius |
| **50–100** | Can lift throughput for frequent ACKs and lightweight handlers | Memory and queue latency measured |
| **100–300** | RabbitMQ docs note this range often performs well for many workloads | **Only after measuring** with suitable payloads/handlers and headroom |
| **1,000+** | Diminishing returns; unfair dispatch and huge in-flight memory | Special benchmarked cases, never as a default |
| **0 (unlimited)** | No limit on unacked per consumer | **Avoid** in systems needing backpressure/reliability |

There is no **"best prefetch"**. With 1 MiB bodies and 50 consumers, prefetch 1,000 allows up to 50,000 unacked deliveries, creating severe RAM, bandwidth, and copy pressure. Conversely, tiny payloads with minimal I/O may tolerate higher prefetch without necessarily running faster.

### Fairness Across Consumers

With high prefetch, one consumer can buffer a large batch and process slowly while faster peers sit starved. For workloads with high service-time variance (10 ms jobs mixed with 30 s jobs), high prefetch creates **head-of-line blocking** in client buffers and worsens tail latency. Lowering prefetch sometimes **improves useful throughput or cuts p99**, even though the broker pushes fewer messages at once.

## 8. Estimating Prefetch via Little's Law and Resource Caps

**Little's Law** for steady-state systems:

\[
L = \lambda W
\]

Where:

- \(L\): average number of items **inside a defined measurement scope**;
- \(\lambda\): average completion throughput (messages/s) **of that scope**;
- \(W\): average time an item spends **inside that scope**, in seconds.

If one consumer averages \(\lambda_c=50\) messages/s and each delivery remains in-flight for an average \(W=0.10\) seconds, then:

\[
L_c \approx 50 \times 0.10 = 5
\]

This only suggests **average in-flight count**. An experiment might sweep prefetch 5, 10, and 20 to cushion variance—**never claim prefetch=5 is optimal**. For a single-threaded handler, \(L\) actually *executing business logic* may be 1, while remaining unacked deliveries **wait in the client buffer**. To size prefetch against network starvation, measure **delivery/ACK round-trip and consumption rate** specifically rather than blindly stuffing total system queue wait into \(W\).

### Soft RAM Bound

Given:

- \(C\): active concurrent consumers;
- \(P\): prefetch per consumer;
- \(B_{95}\): p95 payload size;
- \(K\): application memory overhead factor (object headers, deserialization, framework, buffers);
- \(M_\text{budget}\): app memory budget **solely for in-flight deliveries**.

A rough **upper-envelope estimate**:

\[
M_\text{in-flight} \lesssim C \cdot P \cdot B_{95} \cdot K
\]

This is not a strict mathematical upper bound: p95 **does not cap larger tail payloads**, and compression, off-heap buffers, or internal queues vary. For heavy-tailed payloads, inspect **max message size**, heap snapshots, and real GC behavior.

For example, \(C=20\), \(P=50\), \(B_{95}=16\,\text{KiB}\), \(K=2\) yields roughly **31.25 MiB** for this estimate alone; add all other memory needs and reserve headroom. Never pick prefetch by message count alone while ignoring body sizes.

### Total-Load Prefetch Guardrail

An easy guardrail check:

\[
\text{Outstanding}_{max,\text{theory}} \approx
\text{Pods} \times \text{Consumers per pod} \times \text{Prefetch}
\]

With 8 pods × 5 consumers/pod × prefetch 100, theoretical in-flight reaches **4,000 unacked deliveries**. If one consumer crashes, its unacked deliveries redeliver, spiking retry load. Measure **blast radius** and idempotency before raising P.

## 9. Concurrency Is Processing Tasks, Not Connection Count

In AMQP 0-9-1, one **TCP connection** multiplexes many channels; multiple consumer subscriptions normally use separate channels. Spring AMQP listener containers manage consumers/channels on the app's behalf. Raising concurrency adds processing slots **without requiring a new TCP connection per consumer**.

Distinguish:

| Concept | Example | Notes |
|---|---|---|
| Pods/instances | 4 replicas of `order-consumer` | Multiplies the same listener configuration |
| Listeners | One `@RabbitListener` watching one or more queues | One JVM may host multiple listeners |
| Consumer concurrency | 5 consumers per pod | Total ~20 consumers for that listener |
| Channels | Typically at least one channel per active consumer | Consumes Erlang/Java resources |
| Processing threads | Depends on SMLC/DMLC and executors | Not always equal to queue or channel count |
| Prefetch | 20 per consumer | Theoretical total in-flight can reach 400 |
| DB connections | 40-connection pool | If 20 consumers write DB concurrently, size pool and transaction duration |

### Basic Bounds for CPU-Bound vs. I/O-Bound Handlers

For CPU-heavy handlers (heavy JSON transforms, crypto, rule engines), raising consumers from 4 to 32 on a **4-CPU-core** pod rarely increases throughput and adds context-switching/GC overhead. When handlers spend most time waiting on I/O (DB/API), concurrency can exceed core count **provided** downstream pools/quotas and memory have headroom.

A common heuristic:

\[
C_\text{threads} \approx N_\text{cores}
\left(1+\frac{W_\text{wait}}{W_\text{compute}}\right)
\]

This is **not a rigid target** for configuring Spring listeners. It merely guides orientation when wait vs. compute times are measured. Real limits—DB pools, API rate limits, lock contention, thread memory, and consumer callback models—usually bite sooner than the formula predicts.

### Downstream Impact

Suppose a service has a 20-connection DB pool and each consumer holds a connection during most of its processing. Running 4 pods × 10 consumers sends up to 40 concurrent consumers at that 20-connection pool—half **block waiting for connections**, inflating p99 and Unacked. Scaling to 10 pods worsens contention and can even grow broker backlog via retries.

Measure:

- DB active/idle/pending connections, lock waits, query p95/p99.
- Concurrent active handlers, thread states, JVM heap/GC.
- API rate limits / HTTP 429/503 and circuit breakers/retries.
- RabbitMQ Ready/Unacked, ACK rate, consumer capacity.
- Broker queue leader CPU, disk I/O, and alarms.

**Consumer tuning must respect downstream capacity.** Backpressure, admission control, and delayed retries beat unbounded consumer counts.

## 10. Initial Concurrency Sizing Formula

If each consumer runs one handler sequentially with **mean service time** \(S\) seconds/message, ideal per-consumer throughput is roughly \(1/S\) messages/s. To meet target throughput \(\lambda_\text{target}\):

\[
C_\text{ideal} = \lceil \lambda_\text{target} \times S \rceil
\]

Example: target 500 messages/s, mean handler time 40 ms:

\[
C_\text{ideal} = \lceil 500 \times 0.04 \rceil=20
\]

20 is purely an **ideal average floor**, omitting p95/p99 variance, network, ACKs, GC, retries, batching, and downstream pool contention. You might test 20, 24, and 32 consumers **if** DB/API have capacity; otherwise optimize handlers or scale downstream first.

### Why Not Multiply Directly by p99?

Multiplying \(\lambda_\text{target}\) by handler p99 wildly over-provisions concurrency. Capacity sizing needs real distributions and load tests: p99 governs tail SLAs, whereas **throughput** is driven by workload mix, queueing, and downstream saturation. Measure mean, p95, p99, and saturation via simulation/benchmarks rather than one formula.

### System-Wide Consumer Count

```text
Pod replicas          = 6
SMLC concurrentConsumers per pod = 4
Active consumer count ≈ 6 × 4 = 24
Prefetch per consumer = 30
Theoretical outstanding deliveries ≈ 24 × 30 = 720
```

This counts **one listener/queue**. With two `@RabbitListener`s at similar concurrency or DMLC across multiple queues, total consumers are **higher**. Read actual consumer counts from Management UI/Prometheus after rollout rather than guessing from config.

## 11. Spring AMQP: `SimpleMessageListenerContainer`

In **Spring Boot 3.5** (Spring AMQP 3.x), `SimpleMessageListenerContainer` (**SMLC**) assigns a worker thread per consumer and uses an internal queue to hand deliveries from the RabbitMQ Client thread to consumer threads. It supports fixed concurrency or min/max dynamic scaling.

Controlled baseline example:

```yaml
spring:
  application:
    name: order-consumer
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    dynamic: false
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 3
        max-concurrency: 6
        batch-size: 1
        default-requeue-rejected: false
```

Meaning:

- `concurrency: 3` sets the **initial/minimum** consumers per SMLC listener.
- `max-concurrency: 6` lets SMLC scale up based on activity/idle triggers under sustained load—**it does not guarantee 6 always run**.
- `prefetch: 20` caps unacked deliveries per consumer.
- `batch-size: 1` prevents the container from implicitly raising prefetch for batch ACKs.
- `acknowledge-mode: auto` in Spring means the **framework sends ACK after handler success**, not RabbitMQ `autoAck`.
- `default-requeue-rejected: false` is shown to prevent requeue loops; requires a configured **DLX or error strategy** so failed messages aren't dropped. Never copy to production without retry/DLQ design.
- `dynamic: false` disables Boot's default auto-creation via `AmqpAdmin`; topology should be pre-provisioned so runtime services need only read queues.

To test **fixed concurrency 6** fairly, set both `concurrency: 6` and `max-concurrency: 6`, rather than 3–6 while assuming 6 run constantly.

### Auto Concurrency Is Not CPU-Based Autoscaling

SMLC adds/removes consumers using container activity and idle thresholds (`consecutiveActiveTrigger`, `consecutiveIdleTrigger`, `startConsumerMinInterval`, `stopConsumerMinInterval`). It does not read Prometheus, DB pools, or SLOs. Benchmark with fixed concurrency first; enable auto-scaling only once trigger dynamics are understood and downstream quotas are safe.

### `@RabbitListener` Overrides Concurrency

```java
@RabbitListener(
    id = "order-listener",
    queues = "orders.created.q",
    concurrency = "4-8")
public void onOrder(String payload) {
    process(payload);
}
```

With SMLC, `"4-8"` sets min/max for this listener and **overrides factory configuration**. Never diagnose why a pod shows 8 consumers by reading `application.yml` while ignoring `@RabbitListener(concurrency=...)`.

## 12. Spring AMQP: `DirectMessageListenerContainer`

`DirectMessageListenerContainer` (**DMLC**) executes listener callbacks **directly on the RabbitMQ Java Client thread**, skipping SMLC's internal handoff queue. Concurrency is set via **consumersPerQueue**, and across multiple queues consumer instances scale as **queues × consumersPerQueue**.

Example:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        consumers-per-queue: 2
        prefetch: 25
        default-requeue-rejected: false
```

A DMLC listener subscribed to four queues with `consumers-per-queue: 2` spawns **8 consumer subscriptions**. DMLC needs a sufficiently sized Java Client/connection factory thread pool; if threads are starved, raising `consumersPerQueue` will not raise actual parallel handler execution.

| Trait | SMLC | DMLC |
|---|---|---|
| Handler execution | Listener invoker threads reading internal queue | Directly on Java Client dispatch thread |
| Tuning concurrency | `concurrency`, `max-concurrency`, or `@RabbitListener("m-n")` | `consumers-per-queue` or integer on `@RabbitListener` |
| Multiple queues | Workers can pull across multiple queues | Consumer subscriptions per queue |
| Thread pool to watch | SMLC `taskExecutor` + Java client dispatch | **Java Client dispatch executor** is critical |
| Scaling up/down | SMLC dynamic min/max logic | Adjusts consumers per queue |
| When benchmarking | Fix `min=max` then sweep one variable | Record `queues × consumersPerQueue` |

**Never compare SMLC `concurrency=4` against DMLC `consumersPerQueue=4` on 10 queues and call both "4 workers".** They differ in subscription count, threads, channels, and fairness.

## 13. Java Client: Controlling Prefetch and Manual ACK Properly

Simple consumer using prefetch 20 and ACKing post-processing. Assumes `orders.created.q` already exists:

```java
package example.rabbitcapacity;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.concurrent.atomic.LongAdder;

public final class ManualAckConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv().getOrDefault(
                "RABBITMQ_HOST", "localhost"));
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/");
        factory.setAutomaticRecoveryEnabled(true);

        Connection conn = factory.newConnection("capacity-consumer");
        Channel channel = conn.createChannel();
        channel.basicQos(20);
        LongAdder processed = new LongAdder();

        channel.basicConsume("orders.created.q", false,
            (consumerTag, delivery) -> {
                try {
                    // TODO: replace with idempotent logic + DB commit.
                    processBusinessEvent(delivery.getBody());
                    channel.basicAck(
                            delivery.getEnvelope().getDeliveryTag(), false);
                    processed.increment();
                } catch (Exception failure) {
                    // Demo: reject without requeue; topology needs
                    // DLX/DLQ to retain messages for investigation.
                    channel.basicNack(
                            delivery.getEnvelope().getDeliveryTag(),
                            false, false);
                }
            },
            consumerTag -> System.out.println(
                    "Consumer cancelled: " + consumerTag));
        System.out.println("Consumer ready. Stop process gracefully.");
        // Listener lives for process lifetime in this example;
        // production needs shutdown hooks and lifecycle management.
    }

    private static void processBusinessEvent(byte[] body) {
        // No-op lab handler. Never log raw payloads containing PII.
    }
}
```

**Limitations:** this illustrates basic lifecycle; clean shutdown must close channels/connections gracefully rather than `System.exit` mid-ACK/DB commit. ACK/NACK must use the **delivery tag on the channel that received the message**. For parallel callbacks, manage channel thread safety carefully; never call multi-threaded `basicAck(..., multiple=true)` when workers finish out of order.

### Never Trade Manual ACK for "Artificial" Throughput

AMQP `autoAck=true` can report high delivery throughput because messages count as settled the moment they are dispatched; if the app crashes mid-processing, data is lost. Benchmarks must keep **production ACK semantics**, otherwise throughput numbers violate data-safety boundaries.

## 14. Stepping Up Concurrency via Throughput Curves

A hypothetical matrix (constant 2 KiB workload, persistent messages, manual ACK, quorum queue, 3-node cluster, fixed prefetch 50):

| Consumers C | Observed ACK/s | Handler p95 | Avg Unacked | DB Pool | Notes |
|---:|---:|---:|---:|---:|---|
| 2 | 150 | 20 ms | 20 | 5% | Under-provisioned consumers |
| 4 | 290 | 25 ms | 35 | 12% | Nearly linear scaling |
| 8 | 535 | 30 ms | 70 | 25% | Healthy |
| 16 | 780 | 55 ms | 150 | 52% | Diminishing returns begin |
| 32 | 805 | 190 ms | 410 | 95% | DB bottleneck, poor tail |
| 64 | 770 | 650 ms | 970 | 100% | Over-concurrency |

**These numbers are synthetic for analytical practice**, not a RabbitMQ benchmark. A good operating point might be **C=8 or C=16** depending on throughput/latency SLOs and headroom. C=32 gains barely any throughput over C=16 while spiking DB saturation and p95; C=64 is both slower and costlier.

### When to Stop Raising C

1. Hold payload, prefetch, queue count, durability, producer pattern, and pod count fixed.
2. Step C upward in safe increments (`1, 2, 4, 8, 16, ...`).
3. At each step run warm-up, steady-state, and recovery; record ACK/s, business errors, p95/p99, Ready/Unacked, and consumer capacity.
4. Watch for the **knee**: throughput slows while p99, memory, or DB pressure rises sharply.
5. Pick a setting with **headroom** rather than peak messages/s.
6. Roll back if retries/DLQ, latency SLOs, or downstream quotas fail—even if ACK/s climbed.

**Raising concurrency before prefetch can be out of order** when consumers are simply waiting for deliveries with low Unacked. Conversely, when Unacked is full and handler CPU is 100%, raising prefetch first is also wrong.

## 15. Why More Consumers Do Not Turn One Queue into Multiple Queues

A RabbitMQ queue is a stateful resource; in a quorum queue, the **leader replica** coordinates state transitions and replicates via Raft to followers. RabbitMQ documentation notes that **a single queue replica's hot code path is bounded by one CPU core**. That does not mean a queue cannot span Erlang processes or run on multi-core hosts—it means once **one queue's** hot path saturates, throwing 100 more consumers at it cannot spread that hot path across 100 cores.

```mermaid
flowchart TB
    X["Publisher 100k events/s"] --> E["Exchange orders.events"]
    E --> Q["Single queue orders.created.q\nleader hot path"]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    Q --> C4["Consumer ... 100"]
    Q -.->|"Queue throughput limit"| BOT["Adding consumers may not help"]
```

Distinguishing bottlenecks:

| Symptom | Possible Meaning | How to Verify |
|---|---|---|
| ACK/s stays flat as C goes 8→16→32 | Some pipeline stage is saturated | Check handler/DB/queue leader p95 and CPU |
| Total node CPU 25% on 8 cores, one queue very busy | One queue hot path may have maxed one core | Erlang scheduler/process/queue metrics, perf test |
| Handlers idle, high capacity, or few messages | Not lacking consumers | Check queue ingress/leader/transport |
| Quorum disk I/O and confirm p99 high | Disk/replication is limiting | Per-node disk latency, quorum members |
| Queue Ready rising, consumer Unacked low despite many consumers | Queue dispatch/leader/network may bottleneck | Consumer capacity, queue process load |
| Queue Ready rising, Unacked full, DB pool 100% | Downstream bottleneck | DB/query spans; don't shard queues yet |

**Adding queues is not a cure-all for every backlog.** If the database is the bottleneck, four queues simply funnel four streams into an already saturated DB.

## 16. Increasing Queue Count for Additional Parallelism

Replace one hot queue with \(Q\) independent queues, e.g., `orders.created.q.0` through `orders.created.q.3`. Each queue has its own processing path/leader and consumer group that can spread across nodes and CPUs. This is workload **sharding/partitioning**, not fanning out copies of every event to all queues.

```mermaid
flowchart LR
    P["Producer with orderId"] --> ROUTER["Stable partition\nhash(orderId) % 4"]
    ROUTER -->|"shard.0"| Q0["orders.q.0\nleader mq-a"]
    ROUTER -->|"shard.1"| Q1["orders.q.1\nleader mq-b"]
    ROUTER -->|"shard.2"| Q2["orders.q.2\nleader mq-c"]
    ROUTER -->|"shard.3"| Q3["orders.q.3\nleader mq-a"]
    Q0 --> C0["Worker group 0"]
    Q1 --> C1["Worker group 1"]
    Q2 --> C2["Worker group 2"]
    Q3 --> C3["Worker group 3"]
```

**Each event must route to exactly one shard** when the goal is **work distribution**. Using a fanout exchange to send every message to **all four queues** multiplies total work by 4× rather than load-balancing it.

| Change | Benefit | Trade-Off |
|---|---|---|
| 1 → 4 queues | Multiple queue hot paths / leader processes | More queue processes, metadata, and routing |
| 4 → 16 queues | Can spread load across more cores/nodes | More consumers, channels, monitoring series |
| 16 → 1,000 queues | Can isolate specialized workloads | Heavy metadata, quorum replicas, management overhead |
| 1,000 → 100,000 queues | Not "free" | Scheduler processes, memory, Raft/disk, startup/recovery, cardinality |

**Never choose Q merely equal to CPU core count.** For quorum queues, each shard carries **multiple replicas**: Q=64 with 3 members/queue creates 192 queue replica members plus metadata/CPU/disk/I/O. Increasing queue count raises throughput up to a point, after which overhead drags performance back down.

### Leader Placement and Locality

Creating 16 queues with all leaders sitting on **one node** fails to utilize the cluster. For quorum queues, inspect leader/member placement via `rabbitmq-queues quorum_status` and leader distribution metrics; use the `queue-leader-locator` policy or rebalance per your version's docs where appropriate.

Never assume **every cluster node holds copies of every queue's messages**: replication depends on queue type and member placement. Classic queues differ from quorum queues in data locality; RabbitMQ Streams/Super Streams handle partitions, offsets, and consumer groups differently from AMQP work queues.

## 17. Three Ways to Partition Messages

### Method A: App Chooses Shard by Stable Business Key

The producer holds `orderId`, computes `shard = hash(orderId) mod Q`, and publishes to a **direct exchange** with routing keys `shard.0` .. `shard.Q-1`. Pros: explicit sharding logic and partition-key control. Cons: **changing Q remaps many keys**, requiring migration/cutover.

```java
// Simple Java-only lab example; apply identical rule across all publishers.
static int shardOf(String orderId, int queueCount) {
    return Math.floorMod(orderId.hashCode(), queueCount);
}

// Never use timestamps or random values as partition keys if
// events for the same order must land in the same queue.
String key = "shard." + shardOf(orderId, 4);
rabbitTemplate.convertAndSend("orders.sharded", key, payload);
```

`String.hashCode()` is deterministic for identical strings in Java, yet **is not a cross-language/cross-system hash contract**. Across polyglot producers (Java/Go/Node) or when changing Q, standardize the algorithm (e.g., Murmur3/xxHash), encoding, signedness, seed, version, and ownership; consider **rendezvous hashing / consistent hashing** to minimize key movement when adding shards.

### Method B: Consistent-Hash Exchange Plugin

RabbitMQ offers the `rabbitmq_consistent_hash_exchange` plugin (`x-consistent-hash`), hashing the routing key or headers to distribute across bound queues by weight. It avoids hash logic in application code, though:

- The plugin must be enabled and supported across cluster nodes.
- Binding weights, queue membership changes, and hashing algorithms affect key mapping.
- Ordering, retry/replay, failover, and version compatibility must be tested.
- **It cannot balance shards evenly** if one hot customer/order key generates 80% of traffic.

Choose this when workload and cluster support it; the plugin is optional, not mandatory.

### Method C: Domain-Natural Topic Routing Keys

When the business has natural boundaries (`payments.eu`, `payments.us`, `billing.batch`), assign separate queues bound to matching routing keys. This partitions **by domain/region/priority** without hashing. Avoid overlapping topic bindings that send one event into multiple queues when shared work distribution is desired.

## 18. Ordering, Fairness, and Idempotency When Sharding

A queue provides conditional **enqueue/delivery ordering** semantics; that **does not mean ordered business side effects** across multiple consumers, retries, or redeliveries. Once sharded, keys in different queues execute **in parallel and finish out of global order**.

| Requirement | Suggested Design | Trade-Off |
|---|---|---|
| Independent orders, high scale | Hash by `orderId` | Different orders run concurrently |
| Events within **one order** must run in sequence | Route to same shard, enforce **one active consumer per shard** or sequence guards | Per-shard throughput is bounded |
| At-least-once delivery and side effects | Idempotent inbox keyed by `eventId` | DB transaction/cost |
| One massive tenant | Dedicated shard/queue for the hot tenant | Uneven queue sizes |
| Fairness across tenants | App-level queues, fair scheduling, quotas/admission control | Higher operational complexity |
| Exactly one active consumer at a time | Single Active Consumer (**SAC**) on queue | Adding standby consumers **does not raise parallel execution inside an SAC queue** |

**Crucial caveat:** With Single Active Consumer, only one consumer actively processes a queue at any time; extra consumers act only as standbys. Raising `consumers-per-queue` on an SAC queue will not raise throughput—consider **multiple shards each running SAC**, provided business ordering and state transitions allow it.

### When Shard Count Changes

Under `hash(key) mod Q`, changing Q=4 to Q=8 can route the **same `orderId`** to a different shard. If old events sit in the old queue while new events hit the new queue, **per-order ordering** breaks.

Safer migration patterns:

1. **Versioned routing topology:** `orders.v1.q.0..3` and `orders.v2.q.0..7`.
2. **Drain then cutover:** pause old emissions, drain inbox/outbox/ACKs, then switch to the new mapping cleanly.
3. **Fencing/sequence numbers:** consumers reject stale events that would overwrite newer state.
4. **Consistent hashing with key-migration plan:** limits remapping, though in-flight coordination is still required.
5. **Pre-size a reasonably large fixed shard count** with balanced leaders, scaling consumers before adding shards.

Never "just add one queue" directly into a live hash ring carrying payment traffic without testing old/new in-flight sequencing.

## 19. The Q × C × P Product: Small Numbers Multiply Quickly

Suppose:

```text
Q = 12 shards (12 queues)
C = 3 consumers/queue
P = 40 prefetch/consumer
R = 3 quorum members/queue

Consumer subscriptions ≈ 12 × 3 = 36
Max outstanding deliveries (estimate) ≈ 36 × 40 = 1,440
Quorum queue replica members ≈ 12 × 3 = 36
```

Scaling the app from 1 pod to **5 pods**, each subscribing to all 12 queues with C=3/queue:

```text
Total consumers ≈ 5 × 12 × 3 = 180
Total in-flight ceiling ≈ 180 × 40 = 7,200 deliveries
```

**Risk:** Per-pod YAML looks modest, yet the cluster holds thousands of unacked deliveries and hundreds of channels. At p95 body 64 KiB, 7,200 × 64 KiB already equals roughly **450 MiB of raw body data alone** in-flight, before copies, deserialization, heap, prefetch buffers, and broker memory. Real buffers/byte representations differ; always measure.

### Selecting Queue Count from Benchmarks

| Queue Shards Q | Illustrative ACK/s | Broker p95 Enqueue Latency | Leaders on 3 Nodes | Interpretation |
|---:|---:|---:|---|---|
| 1 | 2,000 | 14 ms | 1 leader | Single hot queue |
| 2 | 3,400 | 16 ms | 2 leaders | Added parallelism |
| 4 | 5,200 | 18 ms | 4 leaders | Clear gain |
| 8 | 6,100 | 25 ms | 8 leaders | Diminishing returns begin |
| 16 | 6,150 | 40 ms | 16 leaders | Near downstream ceiling |
| 32 | 5,900 | 75 ms | 32 leaders | Overhead outweighs benefit |

**These numbers are synthetic for teaching evaluation**, not a RabbitMQ benchmark. If the downstream DB maxes out at 6,000 writes/s, 32 shards will not turn it into 10,000 writes/s. Inspect CPU per queue leader, node load, disks, handlers, ACK rate, and SLOs together.

## 20. Quorum Queues, Classic Queues, and Streams Serve Different Goals

| Type | Tuning Strengths / Limits | What to Measure |
|---|---|---|
| **Classic queue** | Non-replicated quorum data; fits some workloads, yet node/disk loss risks data | Node locality, disk IO, Ready/Unacked, durability |
| **Quorum queue** | Raft leader+followers, durable replicated queue; writes/ACKs pay disk/replication cost | Leader placement, quorum status, disk IO, confirm latency, member count |
| **Stream** | Append-only log with retention/replay and consumer offsets; fits high-throughput event streams | Offset lag, segments/retention, stream replicas/clients |
| **Super Stream** | Partitioned logical stream for higher parallelism across stream partitions | Partition skew, per-partition lag, stream consumer load balancing |

**Never benchmark a classic non-persistent auto-ack queue against a durable quorum queue + publisher confirms and conclude quorum is "too slow".** You compared two different data guarantees. With quorum queues, more replicas improve availability at higher consensus/disk/network cost; size replicas for availability requirements—**never strip replication arbitrarily just for messages/s**.

RabbitMQ 4.1+ added optimizations for quorum queues; legacy RabbitMQ 3.x or classic mirrored queue metrics are no longer equivalent baselines for 4.x. Classic queue mirroring was removed in RabbitMQ 4.0.

### Single-Queue Hot Path Implications

RabbitMQ docs note that for extreme throughput, consider **streams or partitioned streams** (RabbitMQ Stream Protocol) rather than forcing an AMQP work queue to act like an unbounded event log. Pick queue types by **required semantics**: AMQP work-queue retries and ACKs differ fundamentally from stream retention, offsets, and replay.

## 21. Queue Count Also Carries Operational Cost

Raising Q brings:

- Extra exchange bindings, queue metadata, Erlang processes, file descriptors, and metric time series.
- For quorum queues: more Raft groups/replica logs, disk writes, leader elections, membership checks, and recovery work.
- More effort for IaC provisioning, permission regexes, DLX/retry queues, TTL/policies, and backups/cutovers.
- Consumer subscriptions multiplying by **queues × consumers-per-queue × app replicas**.
- Heavier Management UI/HTTP API/Prometheus per-object scrapes at high queue counts.
- Hot shards still bottlenecking if partition keys skew; more queues do not guarantee balanced load.
- Complexity resizing shard maps while messages remain in-flight.

**Solution:** Establish **budgets for shards**, replica members, channels, consumers, metric series, and peak memory; treat them as finite resources like DB connections.

### Avoid "One Queue per User" as a Default Pattern

Creating a queue per customer or order across hundreds of thousands of entities overwhelms management, metadata, and consumer orchestration. Use queue-per-tenant only when strict isolation is required and tenant counts fit benchmarked budgets. Most high-throughput workloads fit a **fixed shard count**, routed by key, with competing consumer groups.

## 22. Benchmark Method: One Variable at a Time

Recommended test sequence:

1. **Define goals:** sustained business throughput, p95/p99, max backlog drain time, allowed error/retry rates, memory/disk/CPU budgets.
2. **Select representative workload:** message size distribution, routing keys, hot-key skew, CPU vs. I/O mix, downstream pools, durability, ACK semantics.
3. **Measure baseline** with fixed queue count, fixed concurrency, fixed prefetch, and matching cluster/node type.
4. **Sweep prefetch** while holding concurrency, queue count, and load steady.
5. Lock a sensible prefetch, then **sweep concurrency**; monitor DB/API saturation and tail latency.
6. If the queue hot path saturates rather than downstream, **sweep Q** using designed routing/shard keys.
7. **Re-test combinations** near optimal points; variables interact, so individually best settings may not combine cleanly.
8. Add **peak-burst**, failover, consumer crash/redelivery, retry, DLQ, and backlog drain tests.
9. Verify topology/ACLs/TLS/throughput on production's exact RabbitMQ version and queue type.
10. Canary rollout, compare against a control group, and roll back on SLO breach.

### Factors to Hold Constant Across Runs

| Factor | Why It Must Stay Constant |
|---|---|
| RabbitMQ version, Erlang/OTP, hardware/container quotas | Upgrades and limits shift throughput |
| Queue type, durable/persistent, quorum members, policies | Different reliability changes speed |
| Publisher confirms / mandatory returns | Never drop confirms for prettier numbers |
| Consumer ack mode, retries, idempotency | Never turn safe processing into at-most-once |
| Payload p50/p95/p99, fanout, and routing | Data volume heavily drives performance |
| Producer rate, burst distribution | Never compare 100 msg/s against 10,000 msg/s |
| Downstream DB schema/pool, API quotas | Easy to mistake DB bottlenecks for broker limits |
| Connection count, channels, client version | Alters resource usage and recovery |
| Warm-up, run duration, scrape interval | Avoids cold-start bias or noisy short windows |
| Pre-run dataset / initial backlog | Never contaminate runs with leftover messages |

### Why "Messages/s" Is Not Enough

A setup can show **5,000 deliveries/s** while suffering **4,000 redeliveries/s** and only **1,000 successful business commits/s**. Reporting "throughput=5,000" from deliveries misrepresents success. Track separately:

```text
Publisher attempted/s
Publisher confirmed/s
Publisher returned/unroutable/s
Queue enqueued/s
Consumer delivered/s
Consumer ACKed/s
Consumer redelivered/s
Business processed-success/s
Business duplicate-suppressed/s
Business error/retry/DLQ/s
```

**One business event can produce multiple deliveries** via fanout or retries. Track a consistent `eventId` and count unique successful events when evaluating business performance.

## 23. Verification Lab Using Docker and Spring Boot

**Lab scope:** a **single-node** RabbitMQ instance with **classic durable queues** to demonstrate prefetch/concurrency/queue sharding simply—**not representative of HA**. To size production quorum queues, repeat the full benchmark on an **at-least-three-node cluster** with quorum queues and real disks/network/replicas.

### 23.1. Start Local Broker and Prometheus Exporter

```bash
docker run --rm -d \
  --name rabbitmq-capacity-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=bench_user \
  -e RABBITMQ_DEFAULT_PASS=bench_local_only \
  rabbitmq:4-management

docker exec rabbitmq-capacity-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-capacity-lab rabbitmq-diagnostics status
docker exec rabbitmq-capacity-lab rabbitmq-diagnostics alarms
```

- AMQP endpoint: `127.0.0.1:5673`.
- Management UI: `http://127.0.0.1:15673`.
- Prometheus exporter: `http://127.0.0.1:15693/metrics`.
- Ports bind strictly to **loopback**; the demo password is for a **disposable local container only**. Never copy to shared/prod.
- `--rm` uses no named volume: stopping the container deletes lab data. **Never use for environments needing persistence.**

### 23.2. Topology: One Direct Exchange, N Queues for N Shards

Create `BenchTopology.java` in a project with `com.rabbitmq:amqp-client` (version managed via BOM):

```java
package example.rabbitcapacity;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class BenchTopology {
    public static final String EXCHANGE = "lab.orders.sharded";

    public static ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5673);
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        f.setVirtualHost("/");
        return f;
    }

    public static void main(String[] args) throws Exception {
        int q = Integer.parseInt(
                System.getenv().getOrDefault("BENCH_QUEUE_COUNT", "1"));
        if (q < 1 || q > 32) {
            throw new IllegalArgumentException("Lab Q must be 1..32");
        }
        try (Connection connection = factory().newConnection();
             Channel ch = connection.createChannel()) {
            ch.exchangeDeclare(EXCHANGE, BuiltinExchangeType.DIRECT, true);
            for (int i = 0; i < q; i++) {
                String queue = "lab.orders.q." + i;
                ch.queueDeclare(
                        queue, true, false, false,
                        Map.of("x-queue-type", "classic"));
                ch.queueBind(queue, EXCHANGE, "shard." + i);
                System.out.println("Provisioned: " + queue);
            }
        }
    }
}
```

**Run provisioning before producer/consumer**, setting `BENCH_QUEUE_COUNT` to Q for the run. Cap at 32 queues in this lab. In production, separate provisioning credentials from runtime read/write, use quorum queues where HA/durability are required, and avoid active redeclarations that clash on queue type/x-args.

When switching from Q=1 to Q=4, prior Q=1 queues still exist unless reset; for clean comparisons, start a **fresh lab broker or delete only target demo queues intentionally**, never mixing backlog from earlier runs.

### 23.3. Java Producer with Batched Publisher Confirms

Create `BenchPublisher.java`, reading `BENCH_MESSAGES` and `BENCH_QUEUE_COUNT` from environment variables. It hashes order IDs to mimic key distribution; hold seed/distinct key counts constant across runs.

```java
package example.rabbitcapacity;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public final class BenchPublisher {
    public static void main(String[] args) throws Exception {
        int q = Integer.parseInt(
                System.getenv().getOrDefault("BENCH_QUEUE_COUNT", "1"));
        int n = Integer.parseInt(
                System.getenv().getOrDefault("BENCH_MESSAGES", "10000"));
        if (q < 1 || q > 32 || n < 1 || n > 1_000_000) {
            throw new IllegalArgumentException("Use lab limits");
        }
        AtomicInteger returns = new AtomicInteger();

        try (Connection c = BenchTopology.factory().newConnection();
             Channel ch = c.createChannel()) {
            ch.confirmSelect();
            ch.addReturnListener(returned -> {
                returns.incrementAndGet();
                // Never dump bodies or credentials into logs.
            });
            long started = System.nanoTime();
            for (int i = 0; i < n; i++) {
                String orderId = "ORDER-" + (i % 10_000);
                int shard = Math.floorMod(orderId.hashCode(), q);
                String eventId = "BENCH-" + i;
                byte[] body = (
                        eventId + "," + orderId + ",synthetic-payload")
                        .getBytes(StandardCharsets.UTF_8);
                ch.basicPublish(
                        BenchTopology.EXCHANGE,
                        "shard." + shard,
                        true, // mandatory=true: detect unroutable.
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        body);
                if ((i + 1) % 500 == 0) {
                    ch.waitForConfirmsOrDie(30_000);
                }
            }
            ch.waitForConfirmsOrDie(30_000);
            double seconds = (System.nanoTime() - started) / 1e9;
            System.out.printf(
                    "attempted=%d, confirm_waits_completed=true, returned=%d,"
                  + " elapsed=%.3fs, publishRate=%.1f/s%n",
                    n, returns.get(), seconds, n / seconds);
            if (returns.get() > 0) {
                throw new IllegalStateException(
                        "Messages returned as unroutable");
            }
        }
    }
}
```

**Measurement caveat:** `publishRate` here is **producer-side rate sending N messages and waiting on 500-message confirm batches**, not "consumer business throughput". Report differences against ACKs/DB commits separately. `mandatory=true` plus the return listener detects unroutable publishes. If connection drops mid-confirm, outcomes can be **UNKNOWN**; this lab example lacks a transactional outbox to reconcile, so **never use it as a real data publisher**.

With `q=1`, all messages enter `lab.orders.q.0`. With `q=4`, order IDs distribute across 4 queues while **each event enters exactly one queue**. Distribution may not be perfectly uniform depending on key set/hash; watch per-queue ingress/Ready to spot skew.

### 23.4. Spring Boot Consumer Listener for Measuring C and P

Create a Spring Boot 3.5 project (Java 17+) with `spring-boot-starter-amqp`, `spring-boot-starter-actuator`, and `micrometer-registry-prometheus`:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Run the app with **one fixed configuration** per benchmark run. Use **DMLC** so C cleanly represents consumers-per-queue.

```yaml
spring:
  application:
    name: capacity-bench
  rabbitmq:
    host: 127.0.0.1
    port: 5673
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    dynamic: false
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        prefetch: ${BENCH_PREFETCH:20}
        consumers-per-queue: ${BENCH_CONSUMERS_PER_QUEUE:1}
        default-requeue-rejected: false

benchmark:
  queue-count: ${BENCH_QUEUE_COUNT:1}
  handler-delay-ms: ${BENCH_HANDLER_DELAY_MS:25}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

**Do not mix** `BENCH_PREFETCH`, `BENCH_CONSUMERS_PER_QUEUE`, and `BENCH_QUEUE_COUNT` across processes in the same run; all producers/consumers must agree on Q, routing contract, and broker.

Generate the queue list dynamically from Q:

```java
package example.rabbitcapacity;

import java.util.stream.IntStream;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class CapacityBenchApplication {
    public static void main(String[] args) {
        SpringApplication.run(CapacityBenchApplication.class, args);
    }

    @Bean("benchQueueNames")
    String[] benchQueueNames(
            @Value("${benchmark.queue-count:1}") int count) {
        if (count < 1 || count > 32) {
            throw new IllegalArgumentException("Lab Q must be 1..32");
        }
        return IntStream.range(0, count)
                .mapToObj(i -> "lab.orders.q." + i)
                .toArray(String[]::new);
    }
}
```

```java
package example.rabbitcapacity;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class BenchOrderListener {
    private final MeterRegistry registry;
    private final long delayMillis;

    public BenchOrderListener(
            MeterRegistry registry,
            @Value("${benchmark.handler-delay-ms:25}") long delayMillis) {
        this.registry = registry;
        this.delayMillis = delayMillis;
    }

    @RabbitListener(queues = "#{@benchQueueNames}")
    public void handle(String payload) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            // Simulates an I/O-bound handler in lab only.
            // Production: validate eventId, transaction + idempotency.
            Thread.sleep(delayMillis);
            registry.counter(
                    "lab.rabbitmq.business.processed",
                    "outcome", "success").increment();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            outcome = "failure";
            throw new IllegalStateException(
                    "Lab handler interrupted", interrupted);
        } finally {
            sample.stop(Timer.builder("lab.rabbitmq.handler.duration")
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
```

**Do not confuse synthetic `Thread.sleep(25)` with a database benchmark.** It creates synthetic I/O wait to exercise concurrency mechanics; production sizing requires real workloads/DB/API and realistic data distributions. `default-requeue-rejected=false` in this lab can reject/drop failed messages if no DLX exists, so **use synthetic payloads only**. Production requires retries/DLQs and verified business commit/ACK tracking.

`@RabbitListener(queues = "#{@benchQueueNames}")` resolves the queue list bean via SpEL at container startup, avoiding hardcoded four-queue arrays. With DMLC Q=4 and `consumers-per-queue=2`, total consumer subscriptions equal **8**. Ensure the **RabbitMQ Java Client dispatch executor** has enough threads; if cgroup CPU/thread caps starve callbacks, raising C will not improve throughput.

### 23.5. Collecting Lab Metrics

```bash
# Aggregated node metrics:
curl --fail \
  'http://127.0.0.1:15693/metrics'

# Per-queue metrics with family filter:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

# Per-queue delivery/ACK/redelivery:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_delivery_metrics'

# RabbitMQ CLI snapshot:
docker exec rabbitmq-capacity-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Application metrics if Actuator exposes localhost:8080:
curl --fail 'http://127.0.0.1:8080/actuator/prometheus'
```

**Note:** RabbitMQ `/metrics` aggregates at node level and is **not per-queue**. To graph per queue, scrape `/metrics/detailed` with targeted families or use Management HTTP API; never read a missing series as 0. Verify exact metric names before writing PromQL, especially across RabbitMQ/Prometheus plugin versions.

### 23.6. Repeatable Execution Steps

1. Start the local broker from Step 23.1.
2. Export environment variables **per terminal** (Linux/macOS example; PowerShell uses `$env:...`):

   ```bash
   export RABBITMQ_USERNAME=bench_user
   export RABBITMQ_PASSWORD=bench_local_only
   export BENCH_QUEUE_COUNT=1
   export BENCH_MESSAGES=10000
   export BENCH_PREFETCH=20
   export BENCH_CONSUMERS_PER_QUEUE=1
   export BENCH_HANDLER_DELAY_MS=25
   ```

3. Run `BenchTopology.main()` to create exchange/queues/bindings via IDE or `java` with built classpath (Spring Boot app and helper classes share the package).
4. Start `CapacityBenchApplication`; verify logs have zero `NOT_FOUND`, `ACCESS_REFUSED`, or channel errors.
5. Verify **actual** consumers in Management UI and `list_queues` before publishing.
6. Run `BenchPublisher.main()`. Observe confirm batches, return count, message counts, ACK rate, Ready/Unacked, and app processed count.
7. Wait for queues to **drain to 0** and verify total business successes/unique event IDs. Record any rejected/dropped counts; the synthetic lab omits production DLQs.
8. Record results and **reset the disposable broker / lab queues cleanly** before testing another setup; never mix runs over leftover backlogs.
9. Change **only one variable**, repeating with identical volume/burst/payload. Record machine CPU load so uncontrolled background work on a laptop does not skew tests.

**This is a manual lab walkthrough, not an automated benchmark suite.** The Java publisher fires a burst and waits for confirms; to measure sustained throughput at a fixed arrival rate, use a rate-paced generator (such as [RabbitMQ PerfTest](https://rabbitmq.github.io/rabbitmq-perf-test/stable/htmlsingle/)) or a paced test harness with explicit run durations. Never cite the speed of a 10,000-message burst as proof of sustaining a 24-hour peak.

### 23.7. Minimum Experiment Matrix

Keep test data, RabbitMQ instance/version, ack mode, and producer behavior constant. These sweeps are starting points:

| Phase | Q | Consumers/Queue in **One Pod** | Prefetch | Purpose |
|---|---:|---:|---:|---|
| Baseline | 1 | 1 | 1 | Minimum baseline, RAM-safe |
| Prefetch scan | 1 | 1 | 5, 20, 50, 100 | Find starvation-reduction step |
| Concurrency scan | 1 | 1, 2, 4, 8 | Pin 20 from above | Measure speedup and downstream pressure |
| Queue scan A | 1 | 8 | 20 | Total consumers ≈ 8 |
| Queue scan B | 2 | 4 | 20 | Total consumers ≈ 8 |
| Queue scan C | 4 | 2 | 20 | Total consumers ≈ 8 |
| Queue scan D | 8 | 1 | 20 | Total consumers ≈ 8 |
| Interaction | 4 | 2 | 10, 20, 50 | Check P and Q interaction |
| Burst/failover | Best Q | Best C | Best P | Verify reliability and recovery |

**Changing Q while simultaneously multiplying total consumers from 8 to 64** obscures whether gains came from queues or consumers. During queue scans, hold **total consumers roughly constant** to isolate Q. When moving to a 3-node quorum cluster, test leader placement and replication separately—never treat single-node lab results as production SLOs.

### 23.8. Sample Results Log Sheet

```text
Run ID           : capacity-lab-Q4-C2-P20
Timestamp UTC    : ...
RabbitMQ version : ...
Queue type       : classic (local lab only)
Message body     : synthetic ~40 B, persistent
Publishing mode  : mandatory + batched confirms
Q / C / P        : 4 / 2-per-queue / 20
Actual consumers : 8 (read from broker)
Published        : ...
Returns          : ...
Consumer ACKed   : ...
Business successes / unique events : ...
Redeliveries/DLQ : ...
Drain time       : ...
ACK rate p50/p95 : ...
Handler p95/p99  : ...
Node CPU / RSS   : ...
Ready max/Unacked max : ...
DB pool/API quota: not applicable in synthetic sleep lab
SLO pass? / Why? : ...
```

**Never store passwords/secrets or raw message bodies in benchmark reports.** Record fixture hashes, schema versions, and config commits for safe reproducibility.

### 23.9. Lab Cleanup

```bash
# Stop only the container created for this lesson.
docker stop rabbitmq-capacity-lab
```

Because the container uses `--rm` without a persistent volume, demo data clears with the container. In production, never run `purge`, `delete_queue`, `reset`, or broker restarts to "prep a benchmark"; use isolated test brokers under approved change control.

## 24. Prometheus/Management API to Measure P, C, and Q Accurately

RabbitMQ exposes node/connection/channel/queue metrics. During tuning, inspect at minimum:

| Metric | Source | When Useful |
|---|---|---|
| `messages_ready` | Queue gauge | Producers outpacing consumers or queue leader lag |
| `messages_unacknowledged` | Queue/channel gauge | Seeing if `C × P` inflates in-flight counts |
| `consumers` | Queue gauge | Verifying actual registered concurrency post-deploy |
| Consumer capacity | Queue UI/API | Whether the queue can dispatch immediately or consumers are bottlenecked |
| Delivered/ACK/redelivered counters | Detailed queue metrics | Separating useful throughput from retries |
| Confirmed/unroutable returned | Exchange/app metrics | Verifying publish acceptance and routing |
| Resource alarms, memory/disk, FDs/channels | Node/cluster metrics | Checking if tuning triggers backpressure |
| Queue leader/quorum status | CLI/Management | A queue lacking majority cannot be "fixed" by adding consumers |
| Handler duration, DB/API timers | App Actuator/Micrometer | Pinpointing actual downstream bottlenecks |

**RabbitMQ Prometheus plugin** listens on port 15692 by default inside containers. `/metrics` returns node-level aggregates; `/metrics/detailed` returns per-queue/family metrics when filtered.

PromQL examples:

```promql
# Per-queue Ready (scrape /metrics/detailed?family=queue_coarse_metrics).
rabbitmq_detailed_queue_messages_ready{job="rabbitmq-queues"}

# Per-queue Unacked; compare against configured C*P.
rabbitmq_detailed_queue_messages_unacked{job="rabbitmq-queues"}

# Actual consumer registrations.
rabbitmq_detailed_queue_consumers{job="rabbitmq-queues"}

# 5-minute average per-queue ACK throughput.
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues"
  }[5m]
)

# 5-minute redelivery rate to spot retry/requeue storms.
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues"
  }[5m]
)
```

Metric names follow current RabbitMQ Prometheus docs; verify exact endpoints, versions, and labels on your system. **Never apply `rate()` to Ready/Unacked gauges and call it ACKs/s**, and never triple-count cluster-wide metrics across three scraped nodes. If a queue metric exports across multiple replicas/nodes, check export/deduplication semantics before `sum by (queue)`.

### Investigation Table When "Tuning Has No Effect"

| Measured Signal | Suspected Cause | Action to Take |
|---|---|---|
| Ready > 0, Unacked ≈ 0, consumers online | Prefetch/consumer starvation, uneven dispatch | Inspect capacity, callbacks/connections/network, test raising P |
| Unacked ≈ consumers × prefetch | In-flight budget full | Inspect handler/DB p99 before raising P |
| Ready rising, handler CPU 20%, hot queue leader | Single-queue bottleneck | Test Q > 1 holding total C constant |
| Ready rising, DB at 100% saturation | Downstream bottleneck | Optimize DB / admission control; do not raise Q/C |
| ACK/s rises while business success/s stays flat | Retries, duplicates, or ACK-before-commit | Fix correctness and instrumentation |
| P 100→500 leaves throughput flat while Unacked 5× | Diminishing returns | Lower P back to better p99 setting |
| C 8→32 worsens confirm p99 | Broker/disk contention or shared downstream | Check queue leader/IO/DB; balance load |
| Q 4→16 leaves all leaders on one node | Skewed placement/locality | Check leader distribution and placement policies |

## 25. Backlog, Arrival Rate, and Drain Time

Without TTL/dead-lettering or duplicates, in an approximately steady regime:

\[
\Delta B/\Delta t \approx \lambda_\text{enqueue} - \mu_\text{remove}
\]

Where \(B\) is queue backlog, \(\lambda_\text{enqueue}\) is queue enqueues/s, and \(\mu_\text{remove}\) is queue removals/s (ACKs plus rejects/purges/TTL—which must be **distinguished** in business accounting). For normal work queues dominated by completions, **successful ACK/commit rate** approximates drain capacity.

Example:

```text
Initial queue backlog = 1,000,000 events
Producer keeps enqueuing 2,000 events/s
Consumer success/ACK rate = 2,500 events/s
Net drain ≈ 500 events/s
Time to drain ≈ 1,000,000 / 500 = 2,000 s ≈ 33 minutes 20 seconds
```

If SLO mandates draining in **30 minutes**, required success throughput is roughly:

\[
\mu_\text{required} \gtrsim
2000 + \frac{1{,}000{,}000}{1800}
\approx 2556\ \text{events/s}
\]

Raising prefetch only helps if it lifts **useful throughput** to that target; if the DB caps out at 2,500 writes/s, RabbitMQ tuning alone cannot meet the 30-minute target without scaling downstream or throttling ingress.

### Watch Out for Backlog Snapshots

- `Ready` can drop simply because messages moved to `Unacked` without finishing.
- `messages = Ready + Unacked` can drop via TTL/overflow/purge/DLX rather than success.
- Redeliveries/cancels/reconnects can spike `Ready` without any new messages arriving.
- Multi-queue totals must respect **namespaces/bindings** to avoid double-counting fanout.
- Verify backlog drain via **unique successful event IDs**, not queue depth alone.

### Little's Law When Backlog Grows Unbounded

Little's Law applies to stable steady states with consistent flow and boundaries. When \(\lambda_\text{in} > \mu_\text{out}\) persists, backlog grows and queue latency has no steady state; **never plug an arbitrary fixed W** to size prefetch/concurrency while the queue grows without bound. First reduce arrivals, raise useful service capacity, or execute a backlog plan.

## 26. Autoscaling on Backlog: Set Guardrails First

An HPA/KEDA/custom autoscaler can scale consumer pods when queue Ready or lag climbs. However:

```mermaid
flowchart TD
    B["Ready / oldest age rising"] --> D{"Where is the bottleneck?"}
    D -->|"Need more consumers; DB/API has headroom"| SCALE["Scale consumer pods/C with caps"]
    D -->|"Queue leader hot path"| SHARD["Evaluate Q and leader placement"]
    D -->|"DB/API saturated"| FIX["Fix downstream / throttle ingress / backpressure"]
    D -->|"Broker disk/memory alarm"| BROKER["Restore broker resources"]
    SCALE --> VERIFY["Monitor ACK/s, p99, DLQ, duplicates, cost"]
    SHARD --> VERIFY
    FIX --> VERIFY
    BROKER --> VERIFY
```

### Mandatory Scaling Guardrails

1. **Max replicas/consumers:** never spawn unbounded subscriptions.
2. **Total in-flight budget:** \(Pods \times C \times P\) must stay within RAM, duplicate, and DB limits.
3. **Downstream quotas:** scaling must not blow connection pools, API rate limits, or DB writes/s.
4. **Cooldown/stabilization:** prevent 10-second scale oscillation causing reconnect churn.
5. **Oldest message age/SLO:** 10,000 trivial messages may matter less than 100 payments delayed 20 minutes.
6. **Useful throughput:** keep scaling only if processed successes/s climb without violating p95/p99 SLOs.
7. **Quorum availability:** scaling consumers cannot recover a queue that lost majority.
8. **SAC/ordering:** extra standby pods on an SAC queue do not raise active consumers on that queue.
9. **Graceful shutdown:** drain/cancel consumers cleanly; abrupt channel close redelivers Unacked messages, requiring inbox/idempotency.
10. **Scale-to-zero rules:** avoid scaling to 0 while critical in-flight or low-latency consumers must stay online.

### Why Autoscalers Must Not Scale on `Ready` Alone

With very high prefetch, messages shift from Ready to Unacked **before handlers process them**. An autoscaler watching only Ready sees 0 and scales down while thousands of deliveries sit buffered inside consumers. Combine **Ready + Unacked + oldest age + ACK throughput + handler latency**, without blindly adding them into one number and calling it business lag.

## 27. Case Studies and Parameter Selection

### Case A — I/O-Bound Email Service

**Observations:**

```text
Incoming: 800 messages/s
Mean consumer service time: 50 ms
8 consumers; prefetch=1
CPU < 30%; DB/API quota has 60% remaining
Ready rising, Unacked usually ≤ 8
Low consumer capacity
```

**Reasoning:** Consumers suffer delivery/ACK round-trip stalls while each handler waits on an external API. With \(\lambda S \approx 800 \times 0.05 = 40\) ideal concurrent slots, 8 sequential consumers cannot keep up regardless of prefetch.

**Experiment:** step prefetch 1→10 at fixed C=8 to clear dispatch starvation; then step C=8→16→32→48 **as long as** API quota, CPU/heap, and thread pools allow. Measure actual successful emails/s, external HTTP p95, Unacked, and returns/timeouts/retries rather than trusting consumer capacity alone.

**Decision:** if C=32 achieves 700 successes/s and triggers HTTP 429s, stop before C=64; tune API rate limiting/backoff, let the queue buffer bursts, and shape ingress. Queue count is not the primary lever while the queue leader isn't saturated.

### Case B — CPU-Bound JSON Signature Validation

**Observations:** 4-vCPU pod, 15 ms CPU per handler, C=32, prefetch=200, high GC CPU, climbing p99, Ready rising while broker queue leader stays healthy.

**Reasoning:** Ideal CPU throughput is capped around \(4 / 0.015 \approx 267\) messages/s per pod if 100% of time is handler CPU with zero overhead. C=32 does not create 32 cores. Prefetch 200 allows up to 6,400 in-flight deliveries on 32 consumers, inflating memory and GC.

**Experiment:** keep Q=1, cut P to 10–50, cut C closer to 4–8, and measure throughput/CPU/GC/p99. For higher total throughput, add **pods/CPU quota** or optimize validation; shard queues only if the queue hot path bottlenecks after app CPU scales.

### Case C — Single Queue Leader Hits Ceiling

**Observations:** 3-node cluster, 3-member quorum queue. Publisher confirm p99 jumps above 10,000/s input; raising C=8→64 leaves ACK rate flat; handlers/DB have headroom; one queue leader runs hot while other nodes have spare CPU.

**Reasoning:** Single-queue hot path limits throughput; adding consumers adds channels without adding leader hot paths. Sweep Q=2/4/8, route by stable `orderId`, spread leaders across nodes, and keep total consumers and durability fixed.

**Expected check:** throughput can rise if the queue leader was truly the bottleneck, yet verify returns/unroutable, shard skew, processing p95, quorum replication/disk I/O, and ordering correctness. If Q=8 saturates the DB or raises end-to-end lag, stop and tune downstream.

### Case D — Poison Message and Retry Loop

**Observations:** Huge delivery rate, low ACK/s, redeliveries/s near deliveries/s, growing DLQ, Ready oscillating wildly.

**Conclusion:** Neither prefetch nor queue count is missing. Consumers are failing repeatedly; raising C creates a retry storm that hammers DB/APIs.

**Action:** inspect error classes/exceptions, add retry backoff, enforce attempt/delivery limits, DLX bindings, and idempotency. Isolate failing queues or pause broken consumers per runbook; benchmark performance only after fixing the failure loop.

## 28. Production Configuration Change Runbook

### Step 1 — Establish Baseline

Record RabbitMQ version/queue type/member count, app version, SLOs, peak ingress, payload sizes, p50/p95/p99, Ready/Unacked, consumer capacity, confirms, redeliveries, DB pool, broker node resources, and routing topology.

### Step 2 — State Hypothesis and Success Criteria

Example:

> "Raising prefetch from 10 to 40 while holding C=8 and Q=4 constant will lift ACK successes/s by at least 15%, keep p99 under 500 ms, keep Unacked under 1,280, avoid DLQ growth, and retain >30% node RSS headroom."

**Change only one variable first**, recording rationale, old/new values, scoped pods/queues/vhosts, and evaluation window.

### Step 3 — Monitored Canary Rollout

- Target a small subset of pods or shards rather than the entire cluster at once.
- Verify graceful shutdown, readiness/liveness probes, and that restarts do not cause consumer storms.
- Observe at least through warm-up and an equivalent peak window.
- Maintain a control group; never compare before/after across two different traffic periods and attribute changes to tuning.
- Never alter DB pools, broker version, message format, or quorum members simultaneously when isolating a variable.

### Step 4 — Rollback Triggers

Roll back if:

- P95/p99 latency or oldest message age breaches SLO.
- Publish confirms/returns report errors or business processing success drops.
- Redeliveries/DLQ exceed thresholds or duplicate side effects occur.
- JVM heap/GC, DB pool/API quotas, or broker memory/disk alarms worsen.
- Queues/shards lose consumers, lose quorum, or break ordering.
- Throughput gains fail to justify CPU/memory/operational cost.

**Never roll back by `purge`-ing queues.** Revert configuration, let consumers drain/recover, reconcile in-flight/outbox/inbox state, and investigate duplicated/redelivered events. Changing **queue/shard count** requires a **routing map/migration plan** to roll back, not a single YAML revert.

### Step 5 — Quantitative Sign-Off

```text
Change ID            : PERF-42
Before Q/C/P          : 4 / 2 per queue / 10
After Q/C/P           : 4 / 2 per queue / 40
Samples               : 3 runs / 20-min steady state each
Confirmed publish/s   : before ... ; after ...
Successful events/s   : before ... ; after ...
End-to-end p95/p99    : before ... ; after ...
Unacked max           : before ... ; after ...
Redeliver/DLQ         : before ... ; after ...
DB pool p95 / CPU/GC  : before ... ; after ...
Broker alarms         : none
Decision              : keep / rollback / next experiment
Owner and date        : ...
```

**Tuning must produce reviewable evidence**, not just "the system feels faster".

## 29. Common Tuning Mistakes

| Anti-Pattern | Why It Fails | Better Practice |
|---|---|---|
| Setting `prefetch=1000` whenever Ready rises | Prefetch adds zero CPU/DB capacity and inflates Unacked/RAM | Check Unacked, consumer capacity, and handler latency first |
| Using `prefetch=0` on manual-ACK consumers | Unbounded in-flight deliveries | Cap based on RAM and retry blast radius |
| Confusing `prefetch=100` with 100 processing threads | Prefetch is a delivery window, not concurrency | Measure active handlers and threading model |
| Setting global `basicQos(n, true)` on RabbitMQ 4.3+ | Deprecated/disabled by default | Use per-consumer prefetch |
| Spawning 100 Spring listeners over a 10-connection DB pool | Downstream saturation and timeouts | Budget C against DB/API quotas |
| Raising C without checking actual registered consumers | Effective config may differ (overrides, thread pool, crashes) | Verify in Management UI/metrics |
| Calling DMLC `consumersPerQueue=10` on 30 queues "10 consumers" | Creates 300 subscriptions/pod | Multiply `Q × C × Pods` |
| Changing Q, C, and P simultaneously | Cannot isolate root cause | Sweep one variable at a time, then test interactions |
| Scaling Q via fanout | Multiplies work and duplicates side effects | Hash/direct routing to a single shard |
| Changing `hash(key)%Q` without draining | Same key splits across queues, breaking order | Versioned topology, cutover, or fencing |
| Trusting `queue.messages=0` alone | TTL/purge/drop can empty a queue without success | Track successful business events |
| Treating publisher confirm as consumer commit | Broker ACK is not business ACK | Outbox, inbox, and DB audits |
| Benchmarking non-persistent autoAck and applying to quorum/manual ACK | Mismatched reliability semantics | Match production delivery guarantees |
| Spawning huge queue counts to chase CPU | Metadata, replica, process, and cardinality overhead | Find the knee of Q vs. throughput/cost |
| Ignoring SAC when scaling consumers | Only one active consumer per SAC queue | Shard with SAC per shard if needed |
| Raising prefetch when redeliveries climb | Accelerates retry storms | Fix poison messages, backoff, and DLQs |
| Autoscaling purely on Ready | Deliveries shift to Unacked and still wait | Add oldest age, ACK rate, p99, and caps |
| Optimizing for peak raw throughput over SLOs | Tail latency, duplicates, and cost blow up | Use a multi-objective scorecard |
| Testing quorum loss in production | Risks availability and data | Isolated test cluster or approved DR drill |

## 30. Self-Check Questions

1. At which three layers do prefetch, concurrency, and queue count operate?
2. How does RabbitMQ apply `basicQos(20)` when one channel has two consumers?
3. What does `basicQos(0)` mean and why is it dangerous?
4. What changed in RabbitMQ 4.3+ regarding global/channel-wide QoS?
5. Does `prefetch=200` guarantee a consumer executes 200 business operations concurrently?
6. Why can rising queue Ready with low Unacked suggest prefetch starvation?
7. When Unacked nears `C × P` and DB p99 is high, should you raise C or investigate downstream first?
8. What conditions and measurement scope does Little's Law `L=λW` require?
9. With 40 ms mean handler time and a 500/s target, what is the ideal initial concurrency?
10. Why shouldn't you multiply handler p99 by target throughput to lock C immediately?
11. How do SMLC and DMLC differ in threading model and concurrency config?
12. With DMLC across 4 queues, 2 consumers/queue, and 3 pods, how many subscriptions exist?
13. How does Spring `acknowledge-mode=auto` differ from AMQP `autoAck=true`?
14. Why can a single queue replica hot path cap performance even when the node has spare CPU?
15. Does raising queue count Q guarantee linear throughput scaling?
16. What overheads do additional queues introduce alongside higher CPU usage?
17. When scaling Q from 4 to 8, what risk does `hash(orderId)%Q` introduce?
18. How does Single Active Consumer alter the effect of adding consumers?
19. What does a publisher confirm ACK say about consumer business commits?
20. Does `queue.messages=0` prove zero data loss?
21. Which metrics separate queue backlog from consumer in-flight deliveries?
22. When a publisher fans out to 3 queues, how can queue enqueues differ from publish counts?
23. Why can't a single-node classic queue benchmark predict three-node quorum throughput?
24. With a 1,000,000 backlog, 2,000/s incoming, and 2,500/s ACK success, roughly how long to drain?
25. Why can an autoscaler watching only Ready scale down mistakenly?
26. If raising C triggers downstream HTTP 429s, what should you do?
27. Why must Q, C, P, durability, and payloads all be recorded in reports?
28. When choosing Q, why check leader placement and hot-key skew?
29. Is rolling back queue sharding as simple as rolling back prefetch?
30. What defines successful tuning beyond "higher messages/s"?

**Suggested answers:** (1) delivery window, handler concurrency, queue parallelism; (2) per consumer, up to ~40 Unacked total; (3) unlimited, memory risk; (4) global mode deprecated/disabled by default; (5) no; (6) consumers hold few deliveries and may wait on round trips; (7) investigate downstream; (8) steady state, consistent scope/window; (9) 20; (10) p99 does not govern mean capacity; (11) SMLC worker threads vs. DMLC Java Client dispatch threads, distinct properties; (12) ~24; (13) Spring ACKs post-handler, AMQP auto-ack settles upon delivery; (14) single-core hot path; (15) no; (16) metadata/replicas/IO/channels/metrics; (17) remaps order keys, breaks ordering; (18) only one active per SAC queue; (19) broker publish acceptance only; (20) no; (21) Ready, Unacked, consumers, capacity, ACK; (22) up to 3×; (23) HA/replication/IO differ; (24) ~33 min 20 s; (25) deliveries shift from Ready to Unacked; (26) rate-limit/backoff, stop raising C; (27) reproducibility; (28) balance hot paths; (29) needs migration/routing cutover; (30) meeting latency, throughput, correctness, and resource-budget SLOs.

## 31. Takeaway

- **Tune from measurements**, never from a universal "standard prefetch". Baseline first, vary one parameter, re-measure, and check SLOs and cost.
- **Prefetch** caps **unacked deliveries per consumer**; it is not thread count. Excessive prefetch inflates in-flight memory, unfair dispatch, and redelivery blast radius.
- **Concurrency** expands parallel execution only while handlers and downstream retain headroom; a saturated DB pool or API will not speed up from extra consumers.
- **Queue count** adds queue processing paths/leaders to utilize more CPUs, yet demands stable routing, partition keys, ordering guarantees, idempotency, balanced leaders, and metadata/replica budgets.
- **RabbitMQ's single-queue hot path** limits per-queue parallelism; at extreme loads consider sharded queues or RabbitMQ Streams/Super Streams where semantics fit.
- In Spring AMQP, **SMLC** uses `concurrency/max-concurrency` and **DMLC** uses `consumers-per-queue`; always multiply consumers across queues and pods.
- Preserve **manual ACK semantics, publisher confirms/returns, idempotency, and retry/DLQ** in benchmarks; stripping safety invalidates throughput comparisons.
- A 3-member quorum queue is a replicated resource incurring Raft/disk/leader-placement costs; single-node classic labs never replace production capacity tests.
- Monitor **Ready, Unacked, oldest age, consumer capacity, successful ACKs, redeliveries/DLQ, p95/p99, DB pools, and node resources** together.
- The best outcome is **sustainable business throughput meeting SLOs with verified latency, correctness, cost, and resource headroom**.

## References

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): RabbitMQ per-consumer QoS semantics, `prefetch=0`, global-prefetch deprecation since 4.3.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, publisher confirms, prefetch throughput, and redeliveries.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer capacity, concurrency, queue parallelism, Single Active Consumer.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): single-queue hot code path/CPU core, queue performance, and sharding implications.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader/member placement, replica performance/cost, consumer prefetch.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): log/offset/retention models distinct from AMQP work queues.
- [RabbitMQ — Super Streams](https://www.rabbitmq.com/docs/streams#super-streams): partitioned streams for higher parallelism.
- [RabbitMQ — Consistent Hash Exchange Plugin](https://github.com/rabbitmq/rabbitmq-server/tree/main/deps/rabbitmq_consistent_hash_exchange): broker-side sharded routing when the plugin fits.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue Ready/Unacked, consumer capacity, channel/node metrics.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, family filters, collection/cardinality.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher backpressure under node resource pressure.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicQos`, channel lifecycle, callbacks, publisher confirms/returns.
- [RabbitMQ — PerfTest](https://rabbitmq.github.io/rabbitmq-perf-test/stable/htmlsingle/): rate-controlled load generation/benchmarking over AMQP.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC min/max/auto scaling and DMLC consumers-per-queue.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC vs. DMLC execution models.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, batch size, executors, concurrency interactions.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.listener.simple.*` and `listener.direct.*`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Actuator performance telemetry.