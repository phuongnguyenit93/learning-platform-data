# Defining Throughput, Latency, and Required Safety Levels

> **Chapter:** Performance and Capacity  
> **Scope:** RabbitMQ AMQP 0-9-1, Spring AMQP/Java, classic queues, quorum queues, SLO definition, resource budgeting, and load testing on a dedicated broker/cluster. The numbers in this article are **illustrative assumptions**, not RabbitMQ performance guarantees.

## 1. The Problem: How Fast Is Fast Enough?

An e-commerce platform uses RabbitMQ for `order.created`, `payment.captured`, and `notification.requested`. During normal hours, producers send 1,000 messages/second, and during peak hours they send 6,000 messages/second. Some events are routed to two queues. Consumers call a database, an external API, and ACK after processing.

The development team ran a benchmark with a 12-byte payload, a single queue, no publisher confirms, and no consumer ACKs, and achieved very high throughput. From that, they concluded the production system could handle peak load. This conclusion lacks basis: real traffic has larger payloads, multiple queues, persistent messages, quorum replication, network TLS, databases, and retries. A faster benchmark does not necessarily indicate the **safety level when a node fails or a consumer slows down**.

Questions that must be answered before choosing node count, machine sizing, prefetch, or worker count:

1. How many messages/s and bytes/s arrive at **ingress**, and how long do spikes last?
2. Into **how many queues** is one message routed? Are there fanout, retry, or DLQ paths?
3. What **p95/p99** latency must the broker, publisher, and consumer meet, and at which segment of the journey?
4. Is message loss acceptable? Are duplicates/redeliveries acceptable? Is ordering required?
5. How must the system behave when a node or an availability zone fails?
6. What backlog limits, drain time, RAM, disk capacity, and publisher backpressure are needed?
7. What measurement method reveals **sustainable capacity** rather than peak burst numbers?

**Learning objectives:** Know how to translate business requirements into measurable SLIs/SLOs, capacity models with transparent assumptions, safe resource thresholds, reproducible benchmarks, and go/no-go criteria before production.

## 2. Three Requirement Axes: Throughput, Latency, and Safety

| Axis | Must Define | Common Misconceptions |
| --- | --- | --- |
| **Throughput** | Publishes/s, queue enqueues/s, ACKs/s, bytes/s, business successes/s | Fast publishing equals fast business processing |
| **Latency** | Publish → confirm time, queue wait, listener processing, end-to-end; p50/p95/p99 | Low average latency means every customer experiences fast processing |
| **Safety/Reliability** | Acceptable loss, duplicates, recoverability, RPO/RTO, headroom | A three-node cluster and durable queues automatically provide exactly-once |

Example of a **hypothetical SLO agreement**:

| Metric | Illustrative Target | Measurement Conditions |
| --- | --- | --- |
| Peak ingress traffic | 6,000 events/s for 15 minutes | Payload and routing match real traffic |
| Healthy-state capacity | At least 6,000 events/s **with headroom** | No sustained backlog growth, no alarms |
| Capacity after one-node failure | Still meets critical peak or approved shedding | Quorum maintains majority; cluster has converged |
| Publisher confirm p99 | No more than 300 ms | Persistent publish, real queue type/load, measured at producer |
| Queue waiting p99 | No more than 2 seconds | Measured from enqueue to consumer start |
| End-to-end p99 | No more than 5 seconds | From event creation to business DB commit |
| Message loss | Zero loss of **events confirmed per contract** | Publisher confirms, outbox, durable queues |
| Duplicate handling | At-least-once, idempotent business processing | Stable event ID, inbox/unique constraint |
| RTO after one-node failure | E.g., stream recovery within 60 seconds | Controlled test, including reconnect and leader election |
| Backlog recovery | E.g., drain within 10 minutes after outage | New traffic continues arriving |

All figures in the table are solely to **illustrate how to write requirements** and must be finalized by the system owner based on actual load and risk. Do not treat `p99=300ms` as a technical specification guaranteed by RabbitMQ for every workload.

## 3. Distinguishing Types of Throughput Before Measuring

In RabbitMQ, a publish to an exchange and a consumer ACK are not interchangeable:

```mermaid
flowchart LR
    P["Publisher: 1 publish"] --> X{{"Topic/Fanout exchange"}}
    X --> Q1[("Orders queue")]
    X --> Q2[("Analytics queue")]
    Q1 --> C1["Consumer orders"]
    Q2 --> C2["Consumer analytics"]
    C1 -->|"consumer ACK"| Q1
    C2 -->|"consumer ACK"| Q2
    X -. "publisher confirm" .-> P
```

| Unit | Example | How to Use |
| --- | --- | --- |
| Event/s | Unique business event with `eventId` | Evaluate demand and side effects |
| Publish/s | Producer calls to `basic.publish` | Evaluate producer and exchange |
| Enqueue/s | Messages routed into queues | Evaluate load per queue |
| Delivery/s | Messages delivered (may include redeliveries) | Evaluate broker/consumer |
| ACK/s | Deliveries acknowledged by consumers | Evaluate processing progress on broker |
| Business success/s | Committed orders or completed API calls | Evaluate **true** system capacity |
| Bytes/s | Total payload, protocol overhead, replication | Evaluate network, disk, and cost |

**Fanout example:** 1,000 publishes/s entering an exchange bound to three queues can generate 3,000 enqueues/s on the broker. If messages are redelivered, deliveries/s can exceed enqueues/s. Never use total deliveries/s as the count of successful business events.

**Another distinction:** A publisher confirm ACK confirms that the broker handled the publish according to the queue type's semantics; it does **not** confirm that a consumer wrote to the DB. A consumer ACK does not prove that the publisher cannot retry and create a duplicate message ID.

### 3.1. Sustainable Capacity Differs from Peak Capacity

- **Burst throughput:** the rate achieved briefly before queues/memory/disk/backlog accumulate.
- **Sustained throughput:** the rate maintainable over a longer period with stable p95/p99, backlog, disk, and resource alarms.
- **Degraded throughput:** the rate when a node/zone/backend fails while the business must keep running.
- **Recoverable throughput:** the rate **exceeding incoming traffic** sufficiently to drain backlog after an incident.

A chart showing 20,000 publishes/s for 30 seconds does not guarantee the system can process 20,000/s for an hour.

## 4. Latency Must Be Broken Down by Stage

For message `evt-123`:

```mermaid
sequenceDiagram
    participant B as Business service
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    participant D as Database
    B->>P: Create event
    P->>R: basic.publish
    R-->>P: Publisher confirm
    Note over P,R: Publish-to-confirm latency
    R->>C: basic.deliver
    Note over R,C: Queue waiting latency
    C->>D: Process and commit
    D-->>C: Commit OK
    C-->>R: basic.ack
    Note over B,D: End-to-end from event creation to business commit
```

Different milestones to measure:

| Latency Metric | Start | End | Meaning |
| --- | --- | --- | --- |
| Publish API latency | Before calling `convertAndSend` | Call returns | Application-side send/write time, **not** confirm |
| Publisher confirm latency | At publish time | Confirm ACK/NACK callback | Time until broker emits confirmation |
| Queue waiting latency | When message enters queue | When consumer starts processing | Backlog delay, queue scheduling |
| Consumer processing latency | Listener starts | Business commit | DB/API/CPU and processing logic |
| Consumer ACK latency | Listener receives | Broker receives/counts ACK | Includes processing and ACK transmission time |
| End-to-end latency | Business event created | Side effect committed or business outcome completed | Closest SLI to system experience |

**Do not sum individual p99 values to claim an exact "end-to-end p99".** The percentile of a sum generally does not equal the sum of the stage percentiles; you must measure the **actual end-to-end distribution**.

### 4.1. Measuring p50, p95, p99, and Tail Latency

Suppose 10,000 events have completion times:

- p50 = 120 ms: half are faster than or equal to this value.
- p95 = 700 ms: roughly 95% are no slower than this level.
- p99 = 2,500 ms: roughly 1% of messages are slower than this level.

If the business requires p99 under 1 second, the system **fails**, even if the average is only 180 ms.

Collect samples and build proper windowed histograms/timers, distinguishing **measurement bias** from clock skew. Use a monotonic clock (`System.nanoTime()`) for latency within the **same process**. For timestamps across two machines, NTP synchronization and trace propagation are required, factoring clock drift into interpretation.

### 4.2. Percentiles Do Not Describe Everything

Include throughput, timeout rate, message age, max latency, error/duplicate rate, and backlog. If a test drops timed-out requests from the histogram, the p99 of **only successful requests** can look great while users are encountering errors.

A system handling 1,000 messages/s with 0.5% timeouts must report both **success latency p99** and **timeout/loss** over the same window.

## 5. Define "Safety Level" Before Optimizing

The term "safety" in capacity planning must cover multiple layers:

| Guarantee | Question to Ask | Mechanism / Measurement |
| --- | --- | --- |
| Delivery | Can messages already accepted from upstream be dropped? | Outbox, confirms, queue persistence, logs |
| Processing | Is duplicate processing allowed after redelivery? | Idempotent consumer, inbox, unique constraint |
| Ordering | Is global queue ordering or per-`orderId` ordering required? | Partition/consumer concurrency control, reorder policy |
| Availability | When one node is lost, must the queue continue processing? | Quorum replica count/leader, failure test |
| RPO | Maximum acceptable data loss during an incident | Defined by **business event** and confirm status |
| RTO | Time until normal processing resumes | Reconnect, election, backlog drain |
| Capacity headroom | How much load increase before overload? | Measured utilization limits |
| Resource safety | Are disk full, RAM exhaustion, and file descriptor exhaustion prevented? | Watermarks, guardrails, quotas, alarms |

**At-least-once** is usually appropriate when the business must retain events: accept redelivery/duplicates and handle them idempotently. **End-to-end exactly-once** does not appear automatically just by enabling durable queues + quorum + confirms; transaction boundaries and deduplication must be designed in the business data layer.

Never lower data safety just to hit a benchmark number: enabling no-ack, disabling confirms, and using non-persistent messages can increase throughput while breaking the agreed contract.

## 6. Capture a Workload Profile from Real Applications

Before calculating capacity, you must have a **workload profile**. A record requires:

| Attribute | Hypothetical Example | Why It Matters |
| --- | --- | --- |
| Business event types | `order.created`, `payment.captured` | Each type has different SLO/retention |
| Baseline arrival | 1,000 events/s | Normal operating scale |
| Peak arrival | 6,000 events/s for 15 minutes | Peak-hour scenario |
| Burst shape | 12,000 events/s for 20 seconds | Buffers, network, and tail latency |
| Payload p50/p95/p99 | 1 KiB / 2 KiB / 8 KiB | Byte throughput, disk/network, serialization |
| Fanout | Average 2 queues/event, max 4 | Total enqueues/deliveries; copy count |
| Queue type | Classic, quorum, stream | Disk/replication/consumer semantics |
| Publisher confirm | Enabled, `correlated`, bounded outstanding | Latency and durability |
| Consumer ACK | Manual/Spring AUTO, no no-ack | Throughput and redelivery |
| Processing time | p50 50 ms, p99 300 ms | Worker concurrency, backlog |
| Retention/retry | TTL, DLQ, retry policy | Disk capacity, hot loops |
| Failure domain | 3 nodes, tolerate 1 node loss | Degraded capacity |
| Traffic topology | N producers, M consumers, vhost/queue | Connection/channel/file descriptor budget |

These numbers are **not measured data from a specific system**. Obtain them from business forecasts, logs, metrics, traces, and tests using real payloads with sensitive data masked.

Observe the **distribution**, not just the average: an 8 KiB message in the 1% tail affects disk/network and processing more than a 1 KiB message. If the workload has fanout, determine ratios by **event type** and **destination queue**, not only an unconditional average.

## 7. Capacity Modeling: Calculate Events, Deliveries, and Bytes Separately

A preliminary set of formulas:

```text
R_event     = business events per second
F           = number of queues receiving an event, averaged by actual routing
R_enqueue   ≈ R_event × F

B_payload   = average payload bytes/event (excluding overhead)
B_ingress   ≈ R_event × B_payload
B_enqueue   ≈ R_enqueue × B_payload

R_delivery  = R_enqueue + redelivery extra + backlog drain
              - messages still waiting (in window)

R_success   = committed business transactions / second
```

**Do not treat the formulas above as exact RabbitMQ internal counters.** Quorum queue replication, protocol frames, headers, TLS, quorum logs, disk WAL/index, paging, retries, and dead-lettering all add overhead beyond payload. `R_delivery` also depends on queue lag and no-ack semantics.

### 7.1. Peak Load Example

Suppose:

- `R_event = 6,000 events/s`.
- Each event routes to an average of 2 queues.
- Average payload is 2 KiB (2,048 bytes).
- Producer uses confirms; consumer requires ACK.

We have:

```text
R_enqueue   = 6,000 × 2 = 12,000 enqueues/s
B_ingress   = 6,000 × 2 KiB = 12,000 KiB/s ≈ 11.72 MiB/s
B_enqueue   = 12,000 × 2 KiB = 24,000 KiB/s ≈ 23.44 MiB/s
```

This is **logical payload traffic**. Do not treat 23.44 MiB/s as "exact disk write/s" or "exact cluster network traffic" because it depends on queue type, replication, compression, and overhead.

If both queues need dedicated consumers, the application must handle up to **12,000 deliveries/s** in a zero-backlog/zero-redelivery state. If one queue only needs 1,000/s, adding both queues together and claiming "12,000/s is enough" can hide the fact that the critical queue is lagging.

### 7.2. Include Consumer Capacity

If one worker takes 50 ms on average with **no internal concurrency**:

```text
Theoretical service rate per worker ≈ 1 / 0.05 s = 20 messages/s

To process 6,000 msg/s:
  theoretical minimum ≈ 6,000 / 20 = 300 concurrent worker slots
```

**This example illustrates the rate–time law, not a recommendation to run 300 threads.** Many async I/O workloads permit models other than one worker/thread; thread pools, DB connection pools, external API quotas, and CPU determine real throughput. Real tests must measure **business successes/s** and processing latency in a production-equivalent configuration.

## 8. Little's Law, Backlog, and Catch-Up Capability

**Little's Law** in steady state:

\[
L = \lambda W
\]

Where:

- `L`: average number of items in the system under observation.
- `λ`: stable completion rate (work/s) of **that same flow**.
- `W`: average time an item spends in the system.

If queue+consumer steadily processes 2,000 messages/s and the average time from enqueue to ACK is 0.25 seconds, the system can have approximately **500 messages on average in-flight/in-system** according to the measurement boundary.

**Critical condition:** Little's Law applies to averages in a sufficiently stable state with a consistent system definition. Do not multiply p99 latency by peak arrival rate and call it Little's Law.

### 8.1. When Arrival Rate Exceeds Processing Rate

Suppose a queue receives `λ=6,000 msg/s` while consumers only ACK `μ=4,000 msg/s` for 10 minutes, with no TTL/drops and accumulation consisting mostly of unfinished messages.

```text
Backlog growth ≈ max(0, λ - μ) × duration
               = (6,000 - 4,000) × 600
               = 1,200,000 messages

Body-only at 2 KiB/message ≈ 2.29 GiB
```

For a quorum queue with three replicas, the bodies alone *across three stored copies* correspond to roughly **6.87 GiB of replicated logical data** if all messages are retained and each replica stores the same payload. This is **not a disk usage forecast**, because RabbitMQ has metadata, segments, logs/compaction, and disk reclamation is not instantaneous.

### 8.2. Backlog Drain Time

Suppose after an outage, consumers process `μ=8,000 msg/s`, while producers **keep sending 6,000 msg/s**:

```text
Net drain rate     = μ - λ = 2,000 msg/s
Time to clear      = backlog / net drain rate
                   = 1,200,000 / 2,000
                   = 600 seconds = 10 minutes
```

If `μ ≤ λ`, the backlog cannot drain while new traffic remains unchanged; you must increase processing, reduce ingress, or accept a longer drain time. Test backlog recovery SLAs **while producers are still active**, not only after stopping producers in a benchmark.

## 9. Headroom: Do Not Design to Run at the Limit

**Headroom** is spare capacity to absorb bursts, growth, retries, and failures. A planning formula using **benchmarked sustainable capacity**:

```text
Peak required business rate = R_peak
Target utilization of measured capacity = U_target (e.g., 70%)

Minimum demonstrated sustainable rate >= R_peak / U_target

R_peak = 6,000 events/s; U_target = 0.70
=> Must demonstrate sustainable capacity >= 8,572 events/s
```

**70% is only a hypothetical operational reserve target**, not a hard RabbitMQ recommendation or CPU/RAM limit. A single queue can saturate its leader/disk path before cluster CPU reaches 70%.

### 9.1. Capacity When One Node Is Lost

In a three-node cluster, do not assume losing one node = losing exactly 1/3 of throughput. Queue leader distribution, quorum replicas, disk, network, and client reconnects create non-linear effects.

Measure separately:

1. **Healthy:** three nodes active, meeting throughput and p99 SLO.
2. **N-1:** stop one node in the **test** cluster, wait for leader election and client reconnects. Measure throughput during transition, after convergence, and recovery time.
3. **N-1 zone:** when architecture requires surviving an availability zone failure, test zone loss; it differs from losing a single node.

If critical peak 6,000 events/s must continue after N-1, capacity **measured in the N-1 state** must reach 6,000 events/s with approved headroom. Quorum still having a majority **does not imply performance SLOs are still met**.

| Scenario | Test Traffic | Pass Criteria |
| --- | --- | --- |
| Baseline | 1,000 events/s continuous | No growing backlog, stable latency |
| Peak | 6,000 events/s for 15 minutes | p99 and resources within SLO, consumers keep up |
| Burst | 12,000 events/s for 20 seconds | Zero loss of confirmed events, backlog drains on time |
| Node failure | Critical peak under N-1 | Queues keep quorum, clients recover, success rate met |
| Slow consumer | Peak + simulated DB latency | Backpressure and disk/RAM stay within guardrails |
| Recovery | Producer continues peak, workers recover | Backlog returns to threshold within RTO/drain SLO |

## 10. Budgeting CPU, RAM, Disk, Network, and Connections

Throughput cannot be reduced to a generic msg/s number:

| Resource | Consumers of Resource | Metrics to Observe |
| --- | --- | --- |
| CPU | Routing, TLS, quorum consensus, many connections | CPU, Erlang scheduler/run queue |
| RAM | Queue metadata, buffers, connection/channel state | `mem_used`, `mem_limit`, memory alarm |
| Disk | Persistent messages, quorum logs, retry/DLQ, index, fsync | Disk free, IOPS, write latency, disk alarm |
| Network | Publisher ingress, consumer egress, fanout, replication | Bytes/s on NIC and intra-cluster links |
| File descriptors | Sockets, files, queue internals | `fd_used` and `fd_total` |
| Erlang processes | Connection, channel, queue processes | `proc_used` and `proc_total` |
| Publisher | Pending confirms, outbox, connection pool | Confirm p99, outstanding count, retry rate |
| Consumer | DB/API quota, thread pool, heap, prefetch | Processing p99, business success/s, Unacked |

### 10.1. Memory Alarms and Publisher Backpressure

RabbitMQ uses `vm_memory_high_watermark` to protect nodes. Per Production Deployment Guidelines, the default is typically `vm_memory_high_watermark.relative = 0.6` based on usable RAM detected by RabbitMQ. When reaching the watermark, the broker can **block publisher connections** to avoid exhausting resources.

**Do not raise the watermark near 100% just to boost benchmark numbers.** OS page cache, filesystem, network buffers, and other processes also consume RAM. When the broker blocks publishing, producers must have backpressure/retries and a bounded outbox. Watch `connection.blocked`, confirm latency, and backlog rate; do not watch RAM usage alone.

### 10.2. Disk Free Limit, Backlog, and Log Replication

RabbitMQ has `disk_free_limit`. The default is very small and suited more to local development than production; when free disk is low, the broker can block publishing, and if disk actually fills up there is risk of severe failure.

```text
Disk to provision ≳
  persistent message bodies
+ replication/log/metadata/index overhead
+ retry queue + DLQ + retained messages
+ backlog during a bad yet plausible incident
+ free-space safety margin before disk alarm
```

For example, `body bytes × 3` for a three-member quorum group only approximates **logical payload that may be replicated**, not an exact disk usage forecast. Journals, segments, fsync, compaction, and ACKed data not yet reclaimed from disk can make the footprint larger. You must **measure actual disk footprint** during a sufficiently long benchmark.

Never intentionally fill disks on a cluster serving other applications. Use an isolated environment/quotas and controlled rollback.

### 10.3. Network, File Descriptor, and Client Capacity

An event fanned out to multiple queues and quorum-replicated across nodes can multiply actual network bandwidth many times over ingress payload. Check both AMQP-receiving nodes and leaders/replicas receiving intra-cluster traffic.

High connection/channel counts can raise `fd_used`, process count, and memory even at low message rates. Conversely, adding connections does not always raise throughput; sometimes it heats up TCP/TLS handshakes, thread scheduling, or broker metadata. Benchmark with producer/consumer counts close to reality.

## 11. Choosing Queue Type Based on Safety Contracts

| Criterion | Classic Queue | Quorum Queue | Stream |
| --- | --- | --- | --- |
| Purpose | General work queue | Queue with replication/consensus for higher safety | Event log with retention and replay |
| Queue data HA | No quorum-style replication in RabbitMQ 4.x | Leader and replicas, requires majority | Dedicated replication/consumer offset mechanism |
| Confirms | Needed for critical messages | Essential to confirm quorum acceptance | Use confirms/acks suited to stream protocol |
| Consumer | ACK for at-least-once | ACK, with delivery limit/poison handling | Offset tracking different from regular AMQP queues |
| Cost | Depends on persistence, topology | Disk I/O, replication, consensus, payload size | Depends on retention and subscribers |
| Best suited for | Risk-tolerant worker queues | Orders, payments, commands requiring node-failure survival | Replay, audit, large fanout, long backlogs |

A quorum queue confirms a publish once it is **accepted by a majority of members** per quorum queue semantics. It typically demands fast disks and is affected by payload size, replica count, and topology. That alone does not create end-to-end exactly-once.

**Do not pick the "fastest queue" from an apples-to-oranges benchmark:** Fix message size, queue count, replication, confirms, consumer ACK, network, and resource SLOs before comparing.

### 11.1. RPO, RTO, Duplicates, and Ordering

- **RPO:** acceptable loss of **events confirmed per contract**.
- **RTO:** time from failure until the system processes within SLO again.
- **Duplicate:** a producer can lose a confirm after broker acceptance and retry; a consumer can also receive redeliveries after connection failure. Use a stable `eventId` and inbox/idempotency.
- **Ordering:** increasing concurrency/prefetch/retries can cause processing results to fall out of event order; if per-`orderId` ordering is required, design partitioning/serialization and measure throughput separately.
- **Outbox:** if DB commit and publish are two independent operations, a transactional outbox or equivalent pattern is needed so events are not lost between systems.

**Do not claim exactly-once simply by enabling publisher confirms + durable queues + consumer ACKs.** They address different failure modes and still leave an uncertainty window on connection failure.

## 12. How Safety Controls Affect Throughput

| Mechanism | Impact on Performance | Risk When Misused |
| --- | --- | --- |
| Publisher confirms | Adds confirmation, may raise latency | Waiting synchronously per confirm makes throughput very low |
| Confirm window | Multiple outstanding publishes utilize the pipe | Too large makes memory/pending and recovery hard to control |
| Consumer ACK | Ensures requeue if unacknowledged | ACKing before commit loses business effects |
| Prefetch | Keeps consumer supplied with messages | Too large increases Unacked/fairness issues |
| Retry + backoff | Mitigates transient failures safely | Unbounded retries create a redelivery hot loop |
| DLQ | Isolates poison messages | DLQ also needs bounds/monitoring; messages may sit long |
| TTL | Limits data age allowed by contract | Messages expire, unsuitable when data loss is forbidden |
| Queue max-length/overflow | Prevents backlog from exceeding budget | `drop-head` can delete messages, `reject-publish` forces producer error handling |
| Backpressure/outbox | Keeps upstream from overloading broker | Outbox also needs quota, drain rate, error handling |

**Do not lower safety levels for prettier benchmark numbers.** When event preservation is required, test with confirms, persistent messages, ACKs, and contract-compliant retry/idempotency. If overflow drops messages to protect the broker, it must be approved by the business.

### 12.1. Prefetch and Concurrency

20 consumers with `prefetch=100` can hold roughly **2,000 unacked deliveries** given enough traffic, but that is not 2,000 concurrent processing threads. Raising prefetch can improve throughput by reducing idle wait, but also raises Unacked, causes uneven distribution, and increases redeliveries after failure.

Raising concurrency only helps when worker count is the bottleneck. If the database pool or external API is exhausted, adding workers can worsen p99. Change one parameter at a time or run controlled experiments, measuring capacity and latency together.

## 13. Spring Boot Configuration for Production-Like Load Tests

Example with Spring Boot 3.5 + Spring AMQP on a **dedicated lab cluster with TLS**:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-a.internal.example:5671,rabbit-b.internal.example:5671,rabbit-c.internal.example:5671"
    virtual-host: perf.lab
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
```

This is a **hypothetical testing baseline**, not an "optimal configuration" for every RabbitMQ setup. TLS listeners/certificates must genuinely work; prefetch/concurrency must be measured alongside DB/API bottlenecks. `default-requeue-rejected=false` can cause **drops** if the queue has no DLX configured; use it only with an appropriate dead-letter/retry policy or when message rejection/discard is acceptable.

**Do not use `convertAndSend` call count as proof of safe publishing.** When confirms are enabled, measure ACK/NACK callbacks, publisher returns, outstanding confirms, timeouts, and confirm p99.

### 13.1. Example: Measuring Asynchronous Confirm Latency

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final MeterRegistry metrics;

    public ConfirmedOrderPublisher(
            RabbitTemplate rabbitTemplate, MeterRegistry metrics) {
        this.rabbitTemplate = rabbitTemplate;
        this.metrics = metrics;
    }

    public String publish(byte[] payload) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);
        long started = System.nanoTime();

        data.getFuture().whenComplete((confirm, error) -> {
            metrics.timer("app.rabbitmq.confirm.latency")
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);

            if (error != null || confirm == null || !confirm.isAck()) {
                metrics.counter("app.rabbitmq.confirm",
                        "result", "failure").increment();
                // Production: mark pending in outbox, bounded retry.
                return;
            }

            if (data.getReturned() != null) {
                metrics.counter("app.rabbitmq.confirm",
                        "result", "returned").increment();
                // Confirm ACK but could not be routed to any queue.
                return;
            }

            metrics.counter("app.rabbitmq.confirm",
                    "result", "ack").increment();
        });

        rabbitTemplate.convertAndSend(
                "perf.events", "order.created", payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                data);
        return eventId;
    }
}
```

**Example limitations:** The code measures confirms and distinguishes ACKs/returns; it does not yet implement an outbox, future timeout, outstanding publish limit, or exception handling on `convertAndSend` when the connection fails. Those must be added for production. `CorrelationData#getReturned()` requires mandatory publisher returns to be enabled. **Do not use `eventId` as a metric label** because of extreme cardinality.

### 13.2. Measuring Consumer Business Success Separately from Broker ACK

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    private final OrderService service;
    private final MeterRegistry metrics;

    public OrderWorker(OrderService service, MeterRegistry metrics) {
        this.service = service;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "perf.orders")
    public void onOrder(String payload) {
        Timer.Sample sample = Timer.start(metrics);
        try {
            service.processAndCommitIdempotently(payload);
            metrics.counter("app.rabbitmq.order.completed",
                    "result", "success").increment();
        } catch (RuntimeException e) {
            metrics.counter("app.rabbitmq.order.completed",
                    "result", "failure").increment();
            throw e;
        } finally {
            sample.stop(metrics.timer(
                    "app.rabbitmq.order.processing.duration"));
        }
    }
}
```

`OrderService` is an **application-defined** service, not a RabbitMQ class. The contract of `processAndCommitIdempotently` must ensure side effects are committed before returning; Spring's `AUTO` listener then ACKs the delivery. The success metric here **does not replace** transaction/idempotency controls. Also measure queue wait time and end-to-end latency from standardized timestamps/correlation.

## 14. Collecting SLIs Across Three Layers: Broker, Application, and Infrastructure

**Do not use a single RabbitMQ counter to declare an end-to-end SLO met.** Over a synchronized measurement window, collect at minimum:

| Layer | Metrics | Question |
| --- | --- | --- |
| Broker / exchange | Publish in, publish out, unroutable | How are messages received and routed by the broker? |
| Broker / queue | Ready, Unacked, delivery, ACK, redelivery | Is there a backlog, slow consumer, or retry loop? |
| Publisher | Confirm ACK/NACK/timeout, returns, confirm p99, pending confirms | Are messages confirmed by the broker or ambiguous? |
| Consumer | Business success/s, processing p95/p99, DB latency | Are business commits keeping up? |
| Node / cluster | CPU, RAM alarm, disk free, IOPS, NIC, queue leaders | Is a resource saturated or quorum lost? |
| End-to-end | Event created → business commit, error/timeout/duplicate | Are users/business flows meeting SLO? |

**RabbitMQ Management API:** `GET /api/overview` and `GET /api/queues/{vhost}/{qname}` show `message_stats.*`, `messages_ready`, and `messages_unacknowledged`. `message_stats.publish` is a counter, whereas `message_stats.publish_details.rate` is a rate over a sampling window, not a raw count.

**Prometheus Plugin:** `/metrics` is a lightweight aggregate; `/metrics/detailed` lets you select metric families and scope to reduce cardinality.

```bash
# Endpoint on lab RabbitMQ only; do not expose metrics port 15692 publicly.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&family=exchange_metrics&vhost=%2F"
```

Common detailed metric names:

| Metric | Type | Role |
| --- | --- | --- |
| `rabbitmq_detailed_exchange_messages_published_total` | Counter | Publishes into exchange |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | Consumer ACKs per queue |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redelivered deliveries |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Messages waiting for delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Messages awaiting ACK |

PromQL examples:

```promql
sum by (vhost, exchange) (
  rate(rabbitmq_detailed_exchange_messages_published_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

**Do not use `rate(messages_ready[5m])`**: Ready is a gauge, and `rate()` is for counters. Scrape each node when node-local metrics are needed, but check cluster-wide labels/metrics to avoid double-summing. Metric names must be verified on the running plugin version.

### 14.1. Latency Histograms and "Coordinated Omission"

If the system is overloaded, timed-out requests have no success latency. If you sample **only completed requests**, the p99 histogram can look good while many requests fail. Add:

- Total events generated, accepted, confirmed, committed, expired, dead-lettered, and deduplicated duplicates.
- Timeout/failure rate, dropped/rejected publishes, publisher backpressure.
- Latency histograms covering both event-level completions and counts of events **without results yet**.
- Clock synchronization when measuring across nodes; use a monotonic clock for intra-process latency.

Define histogram buckets aligned with your SLO. If the requirement is p99 ≤ 300 ms but buckets are only 1s, 10s, and 60s, the results are hard to use for SLO verification.

## 15. RabbitMQ PerfTest: Benchmarking with Publisher Confirms and Consumer ACKs

**RabbitMQ PerfTest** supports message sizes, persistent delivery mode, publisher confirms, consumer ACKs, prefetch, fixed/variable rates, and latency metrics. It is useful for broker baselines, but it does not simulate DB transactions or external APIs unless paired with application tests.

Run only on an **owned test cluster/vhost**, with `perf-test.jar` downloaded from official releases and version-pinned. Assume the `PERFTEST_URI` environment variable is supplied via a secret manager or points only to a local broker; never print credentials into terminal/CI logs.

### 15.1. Steady Test with Contract-Compliant Durability

```bash
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "perf-safe-baseline" \
  -x 1 -y 1 \
  -u "perf.lab.orders.001" \
  -s 2048 \
  -f persistent \
  -q 200 \
  -c 200 \
  --rate 1000 \
  -z 180
```

| Flag | Meaning |
| --- | --- |
| `-x 1` / `-y 1` | One publisher and one consumer |
| `-u` | Test queue |
| `-s 2048` | 2,048-byte body |
| `-f persistent` | Persistent delivery mode |
| `-q 200` | Consumer QoS/prefetch 200 |
| `-c 200` | Enable publisher confirms, allow max 200 outstanding publishes |
| `--rate 1000` | **Per publisher**, emit up to 1,000 messages/s |
| `-z 180` | Stop after 180 seconds |
| `--id` | Run name to identify report |

**`--rate` is per producer**: `-x 2 --rate 3000` targets roughly 6,000 publishes/s total, if client and broker can keep up. `--consumer-rate` likewise applies **per consumer**.

For quorum queues, create the topology with the right queue type first, then configure PerfTest to use that queue with compatible version/flags. Do not redeclare a queue of the same name with different type/arguments; that can cause `PRECONDITION_FAILED`. Verify the actual queue type on the broker before measuring.

### 15.2. Burst Profile and Queue Backlog

```bash
# Variable-rate with one publisher so each level equals total.
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "perf-burst" \
  -x 1 -y 1 \
  -u "perf.lab.orders.burst" \
  -s 2048 -f persistent -q 200 -c 200 \
  --variable-rate 1000:180 \
  --variable-rate 6000:900 \
  --variable-rate 12000:20
```

Each `RATE:DURATION` specifies the msg/s rate for that many seconds, then the cycle repeats. Use `-z` to cap total runtime. Record **actual publish/confirm/ACK rates**; do not treat targets as proven throughput.

```bash
# Consumer slower than producer, simulating backlog on a test queue.
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "perf-backlog" \
  -x 1 -y 1 \
  -u "perf.lab.orders.backlog" \
  -s 2048 -f persistent -q 100 -c 200 \
  --rate 4000 \
  --consumer-rate 2500 \
  -z 180
```

In this example with one publisher and one consumer, the target is 4,000 publishes/s vs. 2,500 consumes/s; backlog grows if real traffic reaches those rates. Observe `Ready`, `Unacked`, disk footprint, confirm p99, and when the broker starts applying backpressure. This is only a rate simulation and **does not replace** an application performing real DB processing.

### 15.3. Limitations of a Synthetic Benchmark

- PerfTest typically measures a simple queue; production may have hundreds of queues/exchanges and fanout.
- Running no-ack/no-confirms can increase throughput but does not represent safety SLOs.
- With multiple consumers, check the **topology PerfTest created**: do not assume it is one competing-consumer group like Spring.
- The load generator can saturate CPU/network/GC before the broker.
- A 30-second run may not trigger disk fsync/compaction, retention, long queues, or memory alarms.
- Localhost tests can omit TLS, load balancers, WAN, and production disk characteristics.

Therefore PerfTest is only **one benchmark layer**; business successes/s and end-to-end p99 require complementary application-level load testing.

## 16. Reproducible Benchmark Plan

1. **Declare workload:** events/s, peak/burst, payload histogram, fanout, queue types, TTL, retry/DLQ, exchange, routing key.
2. **Fix safety:** persistent, publisher confirms, consumer ACK, outbox, idempotency, replica count.
3. **Fix environment:** RabbitMQ/Erlang version, CPU/RAM, storage, NIC, placement, TLS, limits, and plugins.
4. **Isolate:** Dedicated broker/vhost, run-ID-tagged queues; never purge queues of other environments.
5. **Warm-up:** Connections, channels, JIT/GC, file cache, initial topology; sample after warm-up.
6. **Baseline/peak:** Run long enough to observe disk and queue trends, not just a burst screenshot.
7. **Ramp-up:** Step load upward until p99 violates SLO or backlog begins growing; record the saturation point.
8. **Burst/drain:** Inject burst while keeping producers running; measure drain time and disk growth.
9. **N-1:** Stop one node **in the test cluster**; measure leader election, reconnect, and business p99.
10. **Consumer impairment:** Slow DB/API, retries, or consumer restart; measure redelivery and headroom.
11. **Soak:** Run long to spot memory leaks, disk segments/retention, and file descriptors.
12. **Repeat:** Multiple runs, quantify variance, keep metrics/logs/trace artifacts.
13. **Go/no-go by SLO:** Include throughput, p95/p99, timeout/loss, quorum health, and resource budgets.

**Every benchmark must record achieved rates and safety state**, rather than taking max published/s and declaring production readiness.

## 17. Diagnosing Bottlenecks Using Metrics

| Symptom | Likely Bottleneck | Further Checks |
| --- | --- | --- |
| Low producer rate, high producer CPU | Serialization/JVM/GC/load generator | CPU profile, channel count |
| High confirm p99, high broker disk latency | Persistent writes/quorum replication | Disk IOPS, leaders/replicas |
| Very high CPU on one node | Hot queue, leader concentration | Queue leader placement, routing |
| Ready rising, low ACKs | Slow consumer/DB | Processing p99, DB pool, prefetch |
| Unacked rising, Ready low | Consumers holding many deliveries | Worker threads, transaction time |
| Broker memory alarm | RAM watermark, queue/connection growth | `mem_used`/`mem_limit`, blocked connections |
| Disk alarm | Backlog, retention, DLQ, insufficient capacity | Disk free, reclaim lag |
| High redeliveries, low business success | NACK requeue/hot loop/connection churn | Listener exceptions, retry config |
| Publishes rising but queues receive nothing | Wrong binding/unroutable | Returns, publish out |
| N-1 keeps TCP connection open but queue times out | Quorum lost majority or election | Replica/leader health |
| Good broker p99 but slow end-to-end | Queue waiting/DB/API/client | Trace event journey |

One symptom often has multiple causes; apply tuning changes (prefetch, concurrency, shard count, node count) **under control**, and re-measure fully to avoid raising throughput while breaking tail latency or safety.

## 18. End-to-End Calculation Example for an Order System

Consolidating the article's assumptions into a scenario ready for architecture review:

| Variable | Assumed Value | Source to Verify |
| --- | --- | --- |
| Baseline arrival | 1,000 business events/s | Historical metrics |
| Peak arrival | 6,000 business events/s for 15 minutes | Forecast + history |
| Burst | 12,000 business events/s for 20 seconds | Peak/burst data |
| Average fanout | 2 queues/event | Actual exchanges/bindings |
| Average payload | 2 KiB/event | Payload histogram |
| Queue type | Quorum queue, 3 replicas (example) | RabbitMQ definitions |
| Consumer ACK | After business commit, idempotent | Code and integration tests |
| Publisher safety | Persistent, correlated confirms, outbox | Code and traces |
| Target headroom | 30% of measured capacity | SRE decision |
| Degraded mode | Survive one-node loss, retain critical workload | Architecture/SLO |
| Queue waiting p99 | ≤ 2 seconds (example) | End-to-end trace |
| End-to-end p99 | ≤ 5 seconds (example) | Business completion timing |

**Rate calculation:** 6,000 events/s × 2 queues/event = 12,000 enqueues/s. Ingress body payload is approximately 11.72 MiB/s, and total logical enqueued body traffic is approximately 23.44 MiB/s.

**Headroom calculation:** To use at most 70% of proven sustainable capacity, benchmarks must reach at least 8,572 events/s in healthy state **and separately measure N-1 capacity** against critical SLOs.

**Backlog calculation:** If only 4,000 events/s are processed for 600 seconds while 6,000 events/s arrive, the deficit is 1.2 million events. That is an example in **event units on one stream**; multiply by actual fanout/queue-specific rates to estimate per-queue backlog.

**Drain calculation:** After the incident, if 8,000 events/s are processed while new traffic stays at 6,000 events/s, net drain = 2,000 events/s; for a 1.2 million backlog, draining takes about 600 seconds. However, you must verify **latency and safety during the drain phase**, because high processing rates can overload DB or broker resources.

**What is still missing:** Node count/CPU–RAM–disk specs, replica placement, per-queue actual traffic, retry/DLQ ratios, p99 processing, disk IOPS, and failure-mode latency. Only after benchmarks and app tests provide those numbers can you conclude capacity sufficiency; do not deduce "need a 16-core/64 GiB machine" from body-byte math alone.

## 19. Eight Lab Exercises with Clear Measurement Criteria

Run all exercises on a **test broker or cluster** that you own; never use any production/shared queue, and never run chaos tests on a cluster used by others.

### Exercise A — Build an SLA/SLO Table from Business Requirements

1. Pick an event type, e.g., `order.created`.
2. Write baseline, peak, burst, payload histogram, fanout, and ACK/confirm policy.
3. Choose end-to-end p95/p99, timeout budget, RPO/RTO, and duplicate strategy.
4. Identify required failure scenarios (one node, one zone, DB timeout).
5. List the **measurement source** and owner for every metric.

**Pass:** Every figure has a unit, scope, measurement window, and verification method; no "expected to meet" metric is marked "achieved".

### Exercise B — Benchmark Persistent + Confirms

1. Prepare a queue on the lab broker/vhost.
2. Run PerfTest with `-f persistent`, `-c`, manual consumer acknowledgements, and 2 KiB payload.
3. Measure publish confirmed/s, ACK/s, confirm p95/p99, ready/unacked.
4. Repeat at least at three rate levels with sufficient warm-up and steady periods.
5. Compare with a no-confirm run **only to observe the trade-off**; never use no-confirm numbers as capacity SLOs if the system requires safety.

**Pass:** Have a throughput–latency–resource chart for the same workload.

### Exercise C — Fanout and Bandwidth

1. Create an exchange with two separate queues in the lab.
2. Publish 1,000 events/s and measure per-queue enqueues and network bytes.
3. Change payload from 1 KiB to 8 KiB while keeping events/s similar.
4. Compare CPU, memory, disk, and NIC before/after.
5. Explain why bytes/s and disk cost differ at the same publishes/s.

**Pass:** Distinguish events/s, enqueues/s, and bytes/s.

### Exercise D — Backlog and Drain Time

1. Create a test queue with consumer rate lower than producer rate for a bounded duration.
2. Measure `Ready`, `Unacked`, and `disk_free`.
3. Estimate backlog growth using `(λ-μ) × time`.
4. Increase consumer processing capacity in the lab while keeping the producer running.
5. Compare measured drain time with `backlog/(μ-λ)`; explain discrepancies from retries, overhead, and concurrency.

**Pass:** Report both backlog growth rate and drain rate, not just the final message count.

### Exercise E — Prefetch and Concurrency

1. Keep payload, queue, and publisher load constant.
2. Test `prefetch` sequentially at 10, 50, and 200; record ACK/s, Unacked, and p99.
3. Test controlled concurrency increases when DB/API have sufficient capacity.
4. Evaluate fairness across consumers and redelivery after consumer restart.
5. Choose values satisfying both throughput SLO **and** tail latency/Unacked budget.

**Pass:** Do not pick the highest prefetch solely because one max-throughput run was high.

### Exercise F — Quorum Queue on One-Node Loss

1. Create a three-node lab cluster and a quorum queue with full replicas; verify placement.
2. Enable persistent messages, publisher confirms, and consumer ACKs.
3. Measure baseline/peak and prepare a recovery plan.
4. Stop **one** test node; observe leader election, connection recovery, p99, and queue availability.
5. After cluster recovery, verify backlog, event IDs, and business success counts.

**Pass:** Measure the degraded state instead of only proving connections stay open.

### Exercise G — Hot Retry Loop and Safety

1. In the lab, create a consumer that intentionally NACK-requeues a poison message.
2. Measure redeliveries/s, ACKs/s, processing CPU, and backlog.
3. Stop the experiment as soon as sufficient evidence is captured.
4. Replace with bounded retries/backoff/DLQ.
5. Compare good-message throughput before and after the change.

**Pass:** Recognize when high delivery rate does **not** equate to high business throughput.

### Exercise H — Complete the Go/No-Go Report

1. Gather workload profile, topology, and raw metrics.
2. Report publish confirmed rate, ACK/business success rate, p95/p99, error/loss/duplicate, and Ready/Unacked.
3. Include CPU, memory/disk alarms, disk growth, NIC, and fd usage.
4. Separate healthy, peak, burst, N-1, and soak results.
5. State PASS/FAIL/PENDING for each SLO, root cause, and action owner.

**Pass:** Another engineer can re-run the measurement and verify the same conclusion.

## 20. Pre-Production Go/No-Go Criteria Table

| Item | Pass When | Fail When |
| --- | --- | --- |
| Sustainable throughput | Business success/s meets peak with chosen headroom | Only published/s is high while ACK/business lags |
| Tail latency | Publisher confirm p99 and end-to-end p99 under SLO | Only average looks good or timeouts are excluded from histogram |
| Backlog | No sustained growth at peak; bursts drain on time | Ready/Unacked grows continuously |
| Safety | Confirms/ACK/outbox and idempotency are verified | Had to disable confirms/no-ack to reach throughput |
| HA | N-1 test meets availability/capacity requirements | Measured only when the full cluster is healthy |
| RAM/disk | No resource alarms; safety margin remains | Hits alarms or disk nearly full |
| Network | No significant bottleneck on client/replication links | NIC saturated or TLS proxy becomes SPOF |
| Reliability | Retry/DLQ bounded; duplicates handled properly | Poison-message loop or lost events |
| Observability | Broker + app + OS metrics and event IDs for reconciliation | Only Management UI screenshots |
| Reproducibility | Versions, configs, workload, reports, and run IDs saved | Benchmark parameters shift between compared runs |

**Never use assumed PASS.** When a test has not been run yet, mark `PENDING MEASUREMENT`; when it fails, record the bottleneck and plan a re-test.

## 21. Common Mistakes

| Anti-pattern | Risk | Correct Approach |
| --- | --- | --- |
| Using 12-byte/no-ack/no-confirm results for production | Inflates capacity estimates for safe workloads | Benchmark with real payloads, persistence, confirms, ACKs |
| Picking "highest msg/s" without checking p99 | Tail latency/timeouts fail SLO | Report a throughput–latency curve |
| Comparing publish rate against total ACKs across fanout queues | Wrong units and scope | Separate events, enqueues, deliveries, ACKs per queue |
| Concluding Ready=0 means processing is finished | Unacked can be large | Measure Ready + Unacked + business success |
| Using memory watermark as the sole RAM budget | OS/page cache can exhaust first | Monitor OS and broker, preserve headroom |
| Sizing disk from payload size × count alone | Misses replication, WAL, compaction, DLQ | Compare with disk usage after a soak run |
| Assuming three nodes means 3× throughput | Hot leader/replication/disk bottleneck | Measure N-1 and leader distribution |
| Increasing prefetch without bound | Unacked, fairness, redelivery increase | Tune against end-to-end p99 and DB capacity |
| Using infinite retries | Hot loop yields high delivery rate, low ACK | Bounded retries, DLX/DLQ, backoff |
| Measuring backlog drain only with producers stopped | Underestimates recovery duration | Keep incoming traffic running during drain |
| Using queue length drop-head when loss is forbidden | Intentional data loss | Backpressure, bounded outbox, proper reject policy |
| Unbounded outstanding confirms | App memory/latency explodes when broker blocks | Controlled semaphore/window and timeouts |
| Benchmarking only the broker | Misses DB/API/serialization bottlenecks | App-level load tests and business commit metrics |
| Not holding benchmark conditions constant | Cannot compare or reproduce | Save versions, flags, topology, raw reports |
| Load testing directly on shared environments | Affects other teams' queues | Dedicated lab cluster/vhost with owner and cleanup |

## 22. Self-Check Questions

1. Why is publishes/s insufficient to represent business throughput?
2. How should enqueues/s be calculated for an event fanned out to three queues?
3. What reasons can cause deliveries/s to exceed publishes/s?
4. When a producer calls `convertAndSend` successfully, has the broker confirmed it?
5. How do publish API latency and publisher confirm latency differ?
6. Why is the sum of per-stage p99s not equal to end-to-end p99?
7. How can low p50 but high p99 hurt the business?
8. Under what conditions does Little's Law apply? Why should you not multiply p99 by peak arrival?
9. If a queue receives 6,000/s and processes only 4,000/s for 10 minutes, how much does backlog grow?
10. If consumers reach 8,000/s while producers continue 6,000/s, how long to drain a 1.2 million backlog?
11. How is "30% headroom" defined in this article? Why is it not a RabbitMQ rule?
12. Why can't N-1 throughput be estimated by subtracting exactly 1/3?
13. How many active members does a three-replica quorum queue need?
14. Why are durable queues and persistent messages not enough to replace publisher confirms?
15. Why must consumer ACK happen after business commit and still require idempotency?
16. Why can raising prefetch increase Unacked without increasing throughput?
17. How do memory alarms and disk alarms affect publishers?
18. Why is RabbitMQ's default free disk threshold not a production safety margin?
19. How does payload bytes/s calculation differ from actual disk/network traffic?
20. Why is it necessary to distinguish byte throughput from message throughput?
21. In PerfTest, does `--rate` apply per publisher or to the entire run?
22. What do PerfTest flags `-c` and `-q` control/measure?
23. Why are no-confirm/no-ack benchmarks usually invalid for safety SLOs?
24. Why should warm-up, steady-state, burst, and soak be separated?
25. When must you run an application-level load test instead of PerfTest alone?
26. Which metrics indicate a broker disk bottleneck vs. a consumer DB bottleneck?
27. Does a publisher confirm ACK guarantee that a consumer processed the message successfully?
28. When a NACK/requeue loop occurs, how do deliveries/s, redeliveries/s, and ACKs/s behave?
29. How does omitting timeouts from a histogram distort reported p99?
30. Why should `eventId` never be placed in a Prometheus label?
31. What must be verified before declaring that a cluster meets SLO after losing one node?
32. If disk backlog grows while queue Ready shrinks, what causes should you check?
33. For events requiring low RPO and long-term replay, what queue type/retention should be considered?
34. Should an unmeasured capacity result be marked `PASS` or `PENDING MEASUREMENT`?
35. When should bottleneck remediation optimize DB/concurrency rather than adding broker nodes?

## References

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — RabbitMQ PerfTest](https://perftest.rabbitmq.com/)
- [RabbitMQ — Performance Tuning](https://www.rabbitmq.com/docs/performance)
- [RabbitMQ — Monitoring and Metrics](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Configurable Limits](https://www.rabbitmq.com/docs/limits)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/publisher-confirms-returns.html)
- [Spring AMQP — RabbitTemplate Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring Boot — AMQP Messaging with RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Prometheus — rate, increase and histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)