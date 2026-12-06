# Estimating Backlog from Arrival Rate, Processing Rate, and Outage Duration in RabbitMQ

## Lesson Objectives

In an asynchronous messaging system, Java/Spring AMQP publishers send events to an exchange; the exchange routes them by binding/routing key to one or more queues; consumers process them and send acknowledgements. If the rate at which messages **arrive at a queue** exceeds the rate of completed processing, backlog grows. When consumers or a dependent service stop for several minutes, unprocessed messages can climb into the millions, bringing pressure on RAM, disk, quorum replicas, and business latency.

This lesson belongs to the **Performance and Capacity** chapter of the RabbitMQ module. The focus is turning three observable variables — **arrival rate, processing rate, and outage duration** — into forecasts for capacity, recovery time, early alerts, and scaling plans.

After this lesson, you will be able to:

1. Properly scope backlog **per queue**, distinguishing `ready` messages, `unacknowledged` messages, acknowledged messages, and backlog residing outside RabbitMQ.
2. Use flow-balance equations to estimate backlog after a consumer outage, when rates vary over time, or when only part of consumer capacity remains active.
3. Calculate **backlog drain time** and **minimum processing capacity** needed to meet recovery time objectives.
4. Estimate impacts on stored bytes, quorum queue replication, RAM/disk headroom, queue limits, and dead-letter/retry paths.
5. Measure real RabbitMQ behavior using CLI, Management UI/API, Prometheus, RabbitMQ PerfTest, and Java/Spring AMQP metrics.
6. Build runbooks for consumer outages, publisher surges, continuously growing backlogs, and recovery after resource alarms.

> The figures in this lesson are **hypothetical problems** for learning the methodology. They are not RabbitMQ throughput guarantees. When deploying, always measure with the actual queue type, replica count, message size, persistence, publisher confirms, consumer acknowledgements, network, CPU, storage, and business system latency.

## 1. Message Flow Map and Backlog Definition

Example order-processing application:

```text
Java / Spring publisher
        |
        | basic.publish(exchange="orders.events", routingKey="orders.created")
        v
RabbitMQ topic exchange
        |
        | binding "orders.created"
        v
orders.created.q   ---> consumer 1 ----> DB/API ----> basic.ack
  - messages_ready ---> consumer 2 ----> DB/API ----> basic.ack
  - messages_unacked-> consumer 3 ----> DB/API ----> basic.ack
        |
        +---- DLX / retry queue on processing failure (if configured)
```

RabbitMQ typically exposes two primary states for messages in an AMQP queue:

| Metric | Meaning | When Consumers Stop |
| --- | --- | --- |
| `messages_ready` | Messages in the queue **ready to be delivered** | Increases when publishers keep sending and consumers do not pull |
| `messages_unacknowledged` | Messages delivered to consumers but **not yet acknowledged to the broker** | May remain unchanged before connections drop; once connection/channel closes, unacked messages may be requeued |
| `messages` | Typically equals `messages_ready + messages_unacknowledged` in queue metrics | Reflects unacknowledged messages in the queue, not just ready |
| `message_bytes_ready` | Total body bytes of messages in ready state (if metric exists on the running version) | Useful for payload estimation, does **not** include all metadata/replication overhead |

**Important:** Increasing `messages_ready` does not mean consumers have completely stopped processing. Conversely, `messages_ready = 0` does not guarantee zero remaining work: consumers may be holding many `unacknowledged` messages due to a large prefetch.

In this lesson, we define:

- **Logical backlog `B(t)`**: number of messages in a queue not yet **successfully processed and acked**, approximately `messages_ready + messages_unacknowledged`.
- **Queue depth (ready)**: `messages_ready` alone; not a substitute for logical backlog when there are many in-flight deliveries.
- **External backlog**: events sitting in a transactional outbox, producer buffer, upstream broker/Federation link, or API request queue **not yet received by RabbitMQ**. It is **not** included in the broker's queue backlog metrics.

In quorum queues, additional states such as delayed retries or messages retained for **at-least-once dead lettering** can affect queue length limits and storage cost. Therefore, message counts on a dashboard cannot replace measuring **actual disk bytes**.

### 1.1. One Publisher Event Can Create Multiple Queue Messages

An exchange routes to three queues:

```text
                             +--> orders.billing.q
Publisher --> exchange ------+--> orders.analytics.q
                             +--> orders.notification.q
```

If the publisher emits `1,000 events/s` and all three bindings match, each queue can receive approximately `1,000 messages/s`, meaning **3,000 queue-message insertions/s** across the three queues. **Do not use total exchange publish rate as the ingress of any single queue** when the topology has fan-out, alternate exchanges, unroutable messages, TTL/DLX, or multiple publishers.

When calculating capacity and backlog drain time, always tabulate **per queue first**, then aggregate resources per node/cluster.

## 2. Variables to Measure and Units

| Symbol | Unit | Definition |
| --- | --- | --- |
| `λ(t)` (lambda) | messages/second | **Rate of messages actually admitted into the queue** under consideration, post-routing; in simple models treated as new arrivals |
| `μ(t)` (mu) | messages/second | **Rate of successful message completions/acks**, not merely delivery rate |
| `C` | consumers or workers | Number of consumers/workers able to process **concurrently** |
| `r` | messages/second/worker | Empirically measured useful processing rate per worker |
| `T` | seconds | Outage duration or duration of a load phase |
| `B_0` | messages | Backlog at the start of calculation |
| `B_max` | messages | Maximum backlog operations is willing to allow |
| `s_body` | bytes/message | Average/percentile payload size; must be measured for the actual workload |
| `s_effective` | bytes/message/replica | **Measured** effective storage cost, including appropriate overhead |
| `R` | replicas | Replica count of the queue; for quorum queues, replica placement must be known |
| `T_clear` | seconds | Time from consumer recovery until target backlog is drained |
| `ρ` | dimensionless | Relative load `λ/μ` when `μ > 0` and the measured system is stable |

**Units must be consistent.** If `λ` is measured in messages/minute and `T` is entered in seconds, convert units before multiplying. Never mix `MB` (10^6 bytes), `MiB` (2^20 bytes), `GB` (10^9 bytes), and `GiB` (2^30 bytes).

### 2.1. Distinguish Capacity from Observed Throughput

A consumer might read 200 messages/second when RabbitMQ has messages ready, yet only 60 messages/second if it must call a slow downstream API. Therefore:

- **`μ_nominal`**: theoretical capacity, e.g., worker count × messages/second/worker under ideal conditions.
- **`μ_effective`**: **actual successful ack rate**, accounting for DB/API time, CPU, network, retries, concurrency, queue leader bottlenecks, and failures.
- **`μ_recovery`**: effective processing rate measured **when the queue holds a large backlog after an outage**, which may differ from normal rates.

Only use measured `μ_effective` or `μ_recovery` to commit to backlog drain times. `message delivery rate` can exceed `ack rate` due to continuous retries/redeliveries.

### 2.2. Do Not Confuse "Publisher Sent" with "Queue Received"

If the broker has a memory/disk resource alarm, RabbitMQ can block publishing connections; at that point:

- The application still **wants** to send `2,000 events/s` but the queue actually admits fewer.
- Events not yet in the broker may sit in the **producer outbox** or upstream systems.
- Looking only at low queue ingress can mislead you into concluding that demand dropped.

For end-to-end sizing, measure **external arrivals**, **successful publisher confirms**, **per-queue ingress**, and **pending outbox**.

## 3. Fundamental Backlog Balance Equation

If over a short enough interval, arrival rate `λ` and ack throughput `μ` are nearly constant, ignoring TTL, rejects, DLX, net redeliveries, and other removal paths:

```text
B(t + Δt) = max(0, B(t) + (λ - μ) × Δt)

Where:
  B: unacked messages in a single queue
  λ: messages enqueued into the queue per second
  μ: messages successfully acked per second
  Δt: number of seconds
```

Continuous form, subject to conditions:

```text
B(t) ≈ max(0, B0 + ∫0..t [λ(τ) - μ(τ)] dτ)
```

The `max(0, ...)` expresses that a queue cannot have a negative backlog. Once the queue is empty, the **actual** ack rate cannot exceed available messages; even with spare worker capacity, there are no messages to process.

Inference table:

| Relationship | While Messages Remain | Conclusion |
| --- | --- | --- |
| `λ < μ` | Processing capacity exceeds arrival rate | Backlog shrinks; system can catch up |
| `λ = μ` | Each second processes exactly the newly arrived messages | Existing backlog **does not shrink** |
| `λ > μ` | Messages arrive faster than they are acked | Backlog grows; risk of queue/disk/alarm limits |
| `μ = 0`, `λ > 0` | Consumers stopped while broker still accepts messages | Backlog grows roughly `λ × duration` |
| `λ ≈ 0`, `μ > 0` | Publishers paused, consumers still running | Backlog drops roughly at ack throughput |

Model limitations: excludes TTL, `drop-head`, `reject-publish`, dead-lettering, priority, in-flight requeues, consumption across multiple routes, or skew between when an ack arrives and when a message actually completes its business transaction. When those factors are significant, measure them separately or extend the equation.

### 3.1. Example of Steady Backlog Growth

Suppose a queue already has `B0 = 50,000` messages, and currently:

```text
λ = 2,000 messages/s
μ = 1,600 messages/s
Δt = 600 seconds (10 minutes)

Net growth = 2,000 - 1,600 = 400 messages/s
B(600) = 50,000 + 400 × 600 = 290,000 messages
```

In 10 minutes the system added **240,000 messages** to the backlog even though consumers kept acking steadily. Left unchanged, the backlog keeps growing. Raising the "number of connected consumers" metric will not solve this if `μ_effective` stays at 1,600 messages/second.

### 3.2. Predicting Time to Hit Queue Capacity

If backlog grows steadily with `λ > μ`:

```text
T_to_Bmax = (Bmax - B0) / (λ - μ)
```

Example: `Bmax = 500,000` messages, `B0 = 100,000`, net growth `400 messages/s`:

```text
T_to_Bmax = (500,000 - 100,000) / 400
          = 1,000 seconds ≈ 16 minutes 40 seconds
```

This is a **constant-rate forecast time**, not a guarantee that the broker will hold exactly `500,000` messages. Queue length limits, memory/disk alarms, blocked publishers, message TTL, and queue-type differences can alter the outcome before that figure is reached.

## 4. Estimating Backlog After a Consumer Outage

### 4.1. Complete Consumer Stop While Broker Remains Active

If all consumers of a queue stop processing for `T_outage` seconds while publishers continue sending normally and RabbitMQ **keeps receiving/routing/confirming** messages:

```text
μ_outage = 0

B_after = B_before + λ_outage × T_outage
```

**Running example throughout this lesson:**

- Arrivals into `orders.created.q`: `2,000 messages/s`.
- Before the incident, queue is nearly empty: `B_before = 0`.
- Downstream database is unavailable for `15 minutes = 900 seconds`.
- Producers continue publishing and the broker keeps accepting messages.

```text
Backlog growth = 2,000 × 900
               = 1,800,000 messages
```

Unacknowledged messages increase by roughly **1.8 million**. Some may sit in `messages_unacknowledged` if consumers held deliveries before stopping, while most newly arrived messages sit in `messages_ready`. When consumer connections drop, unacked deliveries may be requeued; **do not add those redeliveries as new messages**.

### 4.2. Consumers Lose Only Partial Capacity

If remaining workers still process at `μ_outage = 500 messages/s`:

```text
Net growth = 2,000 - 500 = 1,500 messages/s
B_after   = B_before + 1,500 × 900
          = B_before + 1,350,000 messages
```

Over the same 15 minutes, backlog grows by `1.35 million`. In a capacity plan, model **multiple degradation levels**: 0%, 25%, 50%, and 100% remaining processing capacity.

### 4.3. Distinguishing Consumer Outage from Broker Outage

| Outage Type | Does RabbitMQ Queue Keep Accepting Messages? | Where Does Backlog Mainly Grow? | What to Measure |
| --- | --- | --- | --- |
| **Consumer/DB down, broker healthy** | Usually **yes** | RabbitMQ queue | `messages_ready + unacked`, ingress rate |
| **One consumer instance down, others up** | Yes | RabbitMQ queue, slower growth | Post-degradation ack rate |
| **Queue loses quorum** | Cannot safely commit on that queue | Producer outbox / upstream buffer; pending publishes ambiguous | Confirm timeouts/nacks, external pending |
| **RabbitMQ node/broker unreachable** | Likely no | External buffer/outbox; cannot assume broker stored messages | Publisher confirms, recovery logic |
| **Publisher stopped, consumer active** | No new arrivals | RabbitMQ backlog shrinks | Ready/unacked, ack rate |

**Dangerous mistake:** seeing a 15-minute DB outage and calculating `1.8 million messages in RabbitMQ` without checking whether the broker returned publisher confirms. If the broker was also down, data not yet in the queue must reside in an **outbox or other upstream source**; if the app has no persistence mechanism, events may be **lost**, not merely "backlogged".

## 5. Calculating Backlog Drain Time After Recovery

Once consumers return, publishers usually **keep sending**. Therefore you must subtract the new arrival rate when computing net backlog reduction:

```text
Net drain rate = μ_recovery - λ_after

If μ_recovery > λ_after:
    T_clear ≈ B_after / (μ_recovery - λ_after)

If μ_recovery <= λ_after:
    Backlog cannot self-drain with current capacity.
```

In the `1,800,000 messages` example from Section 4:

- Publishers continue sending `λ_after = 2,000 messages/s`.
- Consumers recover and ack `μ_recovery = 3,000 messages/s`.

```text
Net drain rate = 3,000 - 2,000 = 1,000 messages/s

T_clear = 1,800,000 / 1,000
        = 1,800 seconds = 30 minutes
```

**A 15-minute consumer outage can produce a 30-minute backlog drain time**, even when recovered consumers process **faster** than normal arrival rates.

### 5.1. Need to Drain Within a Fixed Deadline?

If there is a target to drain the backlog within `T_target` seconds:

```text
μ_required >= λ_after + B_after / T_target
```

With the same example, to drain completely in **10 minutes = 600 seconds**:

```text
μ_required >= 2,000 + 1,800,000 / 600
            = 2,000 + 3,000
            = 5,000 messages/s
```

Speeding workers up from 3,000 to 3,500 messages/s **misses** the 10-minute target:

```text
T_clear = 1,800,000 / (3,500 - 2,000)
        = 1,200 seconds = 20 minutes
```

Do not promise a 10-minute SLA if the system only measures `3,500 ack/s` under backlog/quorum/persistent-message conditions.

### 5.2. Headroom and Utilization

```text
ρ = λ / μ_capacity
```

In normal operation, `ρ < 1` is the minimum condition for long-term queue stability (assuming constant average arrival/service rates). However:

- `ρ = 0.99`, though less than 1, leaves **almost no headroom** and easily builds backlog on traffic bursts.
- `ρ = 0.70` leaves additional recovery capacity, though it is not a universal threshold for every service.
- `μ_capacity` must be measured with a sufficiently large backlog; if a queue is empty, **a low ack rate does not mean low processing capacity**.

Choose capacity targets based on peak arrival windows, downstream latency variance, node/consumer failure reserve, and post-incident backlog drain goals.

## 6. Hourly Rate Variations: Piecewise Backlog Calculation

In practice, publishers do not send uniformly all day. Slow networks, overloaded dependent databases, flash sales, or batch imports create distinct load phases.

A simple method is dividing time into intervals where `λ` and `μ` are roughly constant:

```text
B_next = max(0, B_current + (λ_phase - μ_phase) × duration_seconds)
```

Suppose `B0 = 200,000` messages:

| Phase | Duration | λ messages/s | μ ack/s | ΔB | B End of Phase |
| --- | --- | ---: | ---: | ---: | ---: |
| Before incident | Start | — | — | — | 200,000 |
| DB down | 15 min = 900 s | 2,000 | 0 | +1,800,000 | 2,000,000 |
| DB recovers, high traffic | 10 min = 600 s | 2,500 | 3,000 | −300,000 | 1,700,000 |
| Traffic drops to 1,800/s | Until backlog clears | 1,800 | 3,200 | −1,400/s | 0 after ~1,214.3 s |

Drain time starting from database recovery:

```text
Phase 1: 600 seconds = 10 minutes
Phase 2: 1,700,000 / 1,400 ≈ 1,214.3 seconds ≈ 20 minutes 14 seconds

Total T_clear ≈ 30 minutes 14 seconds from recovery time.
```

**Key takeaway:** you cannot take a full-day average of `λ` and promise consumers will keep up with peaks. Measure **at appropriate windows**: 1 minute, 5 minutes, 15 minutes, seasonal windows, and consecutive peaks.

### 6.1. Minimal Spreadsheet Model

You can build an Excel/Google Sheets table for capacity planning, with one row per phase:

| Column | Meaning | Formula |
| --- | --- | --- |
| A: Start time | Start of load segment | Input value |
| B: Duration (s) | Number of seconds | Input value |
| C: λ | Queue ingress/s | Measured/forecast value |
| D: μ | Successful ack/s | Measured/forecast value |
| E: Δ backlog | Change in messages | `=(C2-D2)*B2` |
| F: B end | Backlog at end of segment | `=MAX(0,F1+E2)` |
| G: Payload GiB | Estimated stored body bytes | `=F2*size_bytes/1024^3` |

In practice, add columns for retry rate, expired/dead-lettered messages, queue routing fanout, disk byte multiplier, and safety factor. **Do not treat spreadsheet output as broker metrics**; cross-check against tests and monitoring.

### 6.2. Watch When the Queue Hits Zero

When `B` drops to 0 mid-phase, `max(0, ...)` prevents negative values. Any spare `μ` capacity after the queue empties **cannot make the backlog negative**. If second-level SLA precision is required, determine the exact drain completion time before moving to the next phase.

## 7. Converting Message Counts to Storage Capacity

Estimating message count is only step one; a capacity plan needs **bytes**, especially for durable/quorum queues.

### 7.1. Body Bytes Are a Preliminary Estimate

```text
B_payload_bytes = B_messages × s_body_bytes
```

In the 15-minute consumer outage example: `1,800,000 messages`, average body `1 KiB = 1,024 bytes`:

```text
Payload bytes = 1,800,000 × 1,024
              = 1,843,200,000 bytes
              ≈ 1.84 GB (decimal)
              ≈ 1.72 GiB (binary)
```

This is **logical body payload** only; it excludes AMQP properties/headers, message index, storage representation, filesystem metadata, quorum Raft logs/segments, compaction, stream retention, or acked data not yet reclaimed.

### 7.2. Use `s_effective` Measured on Real Workloads

For disk forecasting, use empirical measurements:

```text
estimated_disk_per_replica
  ≈ B_messages × measured_effective_bytes_per_message

total_replica_data_across_nodes
  ≈ estimated_disk_per_replica × replica_count

planned_disk_capacity
  >= measured_peak_usage + operational_headroom + reserve_for_growth
```

Suppose testing shows a 1,024-byte payload message generates **about 1,400 effective storage bytes per replica** during the test period, assuming three replicas and no other workload:

```text
1,800,000 × 1,400 = 2,520,000,000 bytes / replica (estimate)
Three replicas ≈ 7,560,000,000 bytes total across three nodes

If applying a 1.5 reserve factor specifically for this growth:
    7,560,000,000 × 1.5 = 11,340,000,000 bytes

This is a planning calculation, NOT a per-node disk quota.
```

**Important:** `1,400 bytes/message` and the `1.5` factor are **illustrative assumptions**, not internal RabbitMQ constants. Measure with your actual traffic, message size distribution, queue type, replica settings, disk filesystem, and version. If three replicas sit on three nodes, do not mechanically allocate `11.34 GB` to **each node**; allocate per each node's actual workload, then add space for other queues/replicas and per-filesystem reserves.

### 7.3. Quorum Queue, Classic Queue, and Stream

| Resource | Factors Affecting Disk | Estimation Approach |
| --- | --- | --- |
| **Classic queue** | Message persistence, body/properties, queue store, queue index, requeue | Measure disk on the node holding the queue, including overhead and RAM/disk peaks |
| **Quorum queue** | **Each replica** holds data/log, WAL, segment files, compaction, ack/delayed retry state | Measure per replica/node; add headroom for log/compaction and recovery |
| **Stream** | Retention-based log segments, index, replication, time/byte retention | Use ingest bytes/s × retention time × replicas per **retention semantics**, not `messages_ready` |
| **DLQ/retry queue** | Messages moved to other queues may sit long; at-least-once DLX may hold source copy until destination confirms | Compute backlog/TTL/replicas for **each queue**, avoiding omissions or double-counting |

**Do not assume all messages in RabbitMQ sit in RAM.** Quorum queues and streams have disk-centric storage structures, yet RAM is still used for connections, queue state, in-flight deliveries, buffers, WAL, and the Erlang runtime. A full disk remains dangerous even when `messages_ready` is low.

### 7.4. Non-Uniform Message Size Distributions

A "1 KiB average" payload can hide a few huge messages. Measure:

- Mean, p50, p95, p99, max body size.
- Proportion of messages with large headers, persistent messages, compressed vs. uncompressed messages.
- Fan-out: how many queue copies an event produces.
- Replication factor, retry loops, DLQ retention.
- Disk byte growth during **burst scenarios** and compaction/reclaim times.

Do not scale disk solely on `N_messages × average_body`. In production, use a **conservative forecast** based on percentiles, measured storage efficiency, and reserves.

## 8. Backlog and Limits That Can Skew Calculations

### 8.1. Queue Length Limits Are Not Infinite Storage Mechanisms

RabbitMQ supports policies `max-length` (message count) and `max-length-bytes` (body bytes), however:

- For **classic queues**, length limits generally count **ready** messages, excluding unacked.
- For **quorum queues**, delayed retries and messages kept for at-least-once dead-lettering also count toward queue length; unacked consumer messages do not count toward this limit.
- `max-length-bytes` measures **body bytes**, not total overhead or replica disk footprint.
- When the limit is reached, overflow behavior can be **drop-head** or **reject-publish**; outcomes must be chosen by semantics rather than treating a queue limit as a "guarantee to hold the full backlog".

Example of setting a limit policy in a lab only:

```bash
# Lab example: maximum 2,000,000 messages for one queue;
# reject-publish so producers know when capacity is exceeded.
rabbitmqctl -p orders-prod set_policy \
  orders-capacity '^orders\.created\.q$' \
  '{"max-length":2000000,"overflow":"reject-publish"}' \
  --priority 10 --apply-to queues
```

**Do not deploy `2,000,000` directly to production**: if the system needs a larger backlog, publishers will be rejected and the app must handle nacks/confirms/returns, persist events in an outbox, or apply backpressure. This value can also conflict with other TTL/DLX policies; combine and verify effective policies.

### 8.2. TTL, Dead-Letter, Retries, and Poison Messages

If messages have a 30-minute TTL and consumers stop for 1 hour, remaining messages can be **fewer** than `λ × T` because messages expired. That represents **missed timeliness or movement to a DLQ**, not successful processing.

During continuous retries:

- Consumers may `nack/requeue` a message many times.
- **Delivery rate is high** while **successful ack rate is low**; models must use successful acks, not delivery rates.
- An event can exist in retry queues, DLQs, or delayed states; end-to-end business backlog spans multiple queues.
- Quorum queues have a delivery limit and can dead-letter/drop after a configured number of deliveries; capacity logic must define **what work is resolved in business terms**, not just queue depth.

Build a **data-flow inventory**: main queue → retry queue/delayed retry → DLQ → replay/manual repair, and define which state counts as "completed".

### 8.3. Blocked Publishers Due to Memory/Disk Alarms

RabbitMQ can trigger a **memory/disk resource alarm**, blocking publisher connections across the cluster. At that point:

```text
Business events generated/s = 2,000
RabbitMQ queue admitted/s   = 0..2,000 (may drop sharply)
Consumer ack/s              = depends on queue state

Backlog outside RabbitMQ can grow even while queue depth stands still.
```

Do not "fix" this by dropping `disk_free_limit` near 0 or pushing the memory watermark too high. Capacity plans must leave enough **disk/RAM headroom** for backlog growth rates and broker/OS operation.

## 9. How to Measure `λ` and `μ` from RabbitMQ and Applications

### 9.1. CLI and Management API

Target the exact vhost and queue, for example:

```bash
# Take queue snapshot; re-run periodically to compare over time
rabbitmqctl -p orders-prod list_queues \
  name type state messages_ready messages_unacknowledged \
  message_bytes_ready consumers

# Node resource alarms; related to publish throughput
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status
```

If a field is unsupported on your RabbitMQ version or queue type, check the CLI's supported fields list and use the corresponding Management API instead; never infer "0" when a command reports unsupported.

Management API (requires `rabbitmq_management`):

```http
GET /api/queues/orders-prod/orders.created.q
GET /api/queues/orders-prod
GET /api/nodes
```

Common fields:

```json
{
  "name": "orders.created.q",
  "vhost": "orders-prod",
  "messages": 1801000,
  "messages_ready": 1800000,
  "messages_unacknowledged": 1000,
  "message_stats": {
    "publish_details": { "rate": 2000.0 },
    "ack_details": { "rate": 3000.0 }
  }
}
```

The JSON above is **hypothetical illustrative data**. Field names and presence under `message_stats` can vary by version, sampling state, and queue type. Inspect rates on the **selected queue**, not aggregate exchange publish rates when fanout exists. `ack_details.rate` must also be cross-checked against actual ack semantics, batch acks, and redeliveries.

**Snapshot rate metrics** may be smoothed over a sampling interval; measure across multiple 1-minute/5-minute windows and check historical series. When `B` is near 0, ack rate is low for lack of messages; `μ_capacity` cannot be inferred from that snapshot.

### 9.2. Prometheus: Per-Queue Collection

With the `rabbitmq_prometheus` plugin on each node, RabbitMQ exposes `/metrics/detailed` and accepts metric family selection:

```text
http://rmq-a.internal:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics
```

Documented RabbitMQ 4.x metrics:

| Metric | Used For |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Ready message count |
| `rabbitmq_detailed_queue_messages_unacked` | Unacked delivery count |
| `rabbitmq_detailed_queue_messages` | Ready + unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter of acked messages on the queue; usable with `rate` |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter of redelivered deliveries |
| `rabbitmq_detailed_queue_consumers` | Consumer count on the queue |

PromQL examples for backlog and acks/s:

```promql
# Example label queue="orders.created.q"; adjust to actual output.
rabbitmq_detailed_queue_messages{
  queue="orders.created.q",
  vhost="orders-prod"
}

rate(
  rabbitmq_detailed_queue_messages_acked_total{
    queue="orders.created.q",
    vhost="orders-prod"
  }[5m]
)
```

Verify **labels and metric families** on your running exporter version. When the same queue is reported across multiple nodes, avoid **double-counting** a logical queue if the exporter reports per replica/leader; choose metric sources and aggregation carefully. Ack/s measures **observed acks**, not CPU capacity; measuring peak throughput requires a backlogged load test.

`rabbitmq_detailed_queue_messages` does **not automatically appear on `/metrics` with the same name and labels**: it belongs to the **detailed** endpoint. Scrape each node so alarms and queue leaders are not missed, while balancing cardinality in clusters with many queues.

### 9.3. Additional Measurements from Java/Spring AMQP

Important application metrics:

| Metric | Why It Is Needed |
| --- | --- |
| New business events/s | Business demand independent of the broker |
| Producer pending outbox | Events not yet confirmed by the broker |
| Publisher confirms ack/nack/timeout | Distinguish confirmed handoff from ambiguous outcomes |
| Consumer successfully committed/s | Closest to **business `μ`** |
| Consumer deliveries/s and redeliveries/s | Detect retry loops or duplicates |
| Consumer in-flight, prefetch, and concurrency | Analyze unacked work and saturation |
| DB/API latency p95/p99, error rate | Identify bottlenecks lowering `μ` |
| Oldest event age / end-to-end lag | Measure real experience instead of message count alone |

Do not treat `consumer.onMessage() invoked 3,000 times/s` as `μ=3,000` if only `2,000/s` commit to the DB successfully while the rest throw or requeue.

## 10. Consumer Capacity: Why Adding Workers Does Not Scale Linearly

Initial estimate:

```text
μ_ideal ≈ C × r_worker

μ_effective ≈ min(
    C × r_worker × efficiency,
    queue_bottleneck,
    database_or_external_service_capacity,
    network_or_storage_capacity
)
```

For example, if each worker averages 125 ms/message sequentially:

```text
r_worker_ideal = 1 / 0.125 = 8 messages/s
C = 400 workers  => μ_ideal = 3,200 messages/s
```

However, if the DB supports at most `2,500 transactions/s`, `μ_effective` **cannot reach 3,200/s** by adding more workers. Throughput may even drop as DB connection pools/schedulers saturate. A single RabbitMQ queue hot path can also become a bottleneck when routing extreme volumes through one queue.

### 10.1. Prefetch: In-Flight Limit, Not Processing Capacity

With manual acknowledgements, prefetch bounds unacked deliveries per consumer/channel according to RabbitMQ semantics. Prefetch:

- Too low can leave consumers idle waiting on network/ACKs.
- Too high can raise unacked counts, memory use, and unfair distribution across consumers.
- **Does not make the DB faster**; raising it from 100 to 5,000 will not turn `μ=2,000` into `μ=10,000`.
- Some queue types, such as quorum queues, impose specific bounds or behaviors.

Choose prefetch by measuring throughput, memory, and latency. RabbitMQ docs note roughly 100–300 works well for many workloads, but this is **not mandatory**; for slow handlers, a prefetch of a few dozen may fit better.

### 10.2. Spring AMQP: Controlled Configuration Example

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_consumer
    password: ${RABBITMQ_PASSWORD}

    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 50
        concurrency: 8
        max-concurrency: 16
```

This is a **lab example**; production should use TLS on 5671 and verify broker certificates/hostnames. `concurrency` and `max-concurrency` control container-managed concurrent consumers, while actual throughput must be measured. Each application replica/instance multiplies total concurrency; 4 pods × 8 consumers = **32 consumers**, but that does **not** imply 32× throughput.

Illustrative listener recording successful processing before ack:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

import java.io.IOException;

public class OrdersConsumer {
    private final OrdersService ordersService;

    public OrdersConsumer(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @RabbitListener(queues = "orders.created.q")
    public void receive(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();

        try {
            // Hypothetical method: read eventId from JSON, idempotent DB commit.
            // Ack only once the transaction has completed.
            ordersService.processOnceFromJson(message.getBody());
        } catch (Exception failure) {
            // Example only valid if DLX/retry queue is configured and verified;
            // without a DLX, requeue=false can drop the message!
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        channel.basicAck(deliveryTag, false);
    }
}
```

This assumes `OrdersService` provides an idempotent method; it is not a full retry/DLX implementation. In production, classify transient vs. permanent errors, use delayed retries and dead-letter policies, and never use infinite immediate `requeue=true` loops that cause redelivery storms. Delivery tags are valid only on the **channel that received the message**, not across channels after a reconnect.

When measuring `μ`, measure **successful business commits/s** and **acks/s**, not live listener thread counts.

### 10.3. Single-Queue Overload and Sharding Strategies

For flows needing 50,000 messages/s, a single queue can hit a queue leader CPU limit or hot contention; more consumers will not bypass that bottleneck. Options include:

- Splitting into multiple queues by business key/tenant/hash routing.
- Using a consistent-hash exchange or suitable topic routing.
- Considering RabbitMQ Streams/partitioned streams for log/replay/very-high-throughput workloads.
- Preserving per-key ordering if required by the business rather than partitioning blindly for aggregate throughput.

After sharding, compute `λ_i`, `μ_i`, and `B_i` per queue. **One hot partition** can accumulate backlog while overall cluster utilization looks low.

## 11. When to Use Little's Law and Message Age

In queueing theory, **Little's Law** states for a system in long-term steady state:

```text
L = λ_throughput × W

L: average number of jobs in the system
λ_throughput: average completion throughput
W: average time a job spends in the system (seconds)
```

If on average `20,000` messages are waiting/processing at a stable `2,000 messages/s`, average time in system is `W ≈ 10 seconds`, **provided** conditions are stable and the system boundary is consistent.

**Do not mechanically apply Little's Law during an active outage:** `λ` shifts rapidly, `μ=0` or backlog grows unbounded, so the system is not in steady state. Use the time-stepped backlog balance equation and **measure message age directly** to assess SLOs.

### 11.1. Oldest Message Age Can Matter More Than Queue Depth

A queue with 100,000 events draining at 20,000/s clears quickly; a queue with 10,000 events processed at 1/s holds events for hours.

For a business goal like "95% of orders updated within 60 seconds":

- Embed event creation or processing-start timestamps in payload/properties.
- At the consumer, measure `processing_completed_at - event_created_at`.
- Track p50/p95/p99 **end-to-end lag** and age of the **oldest unprocessed message** when safely observable.
- Distinguish delayed retries, TTL expiration, DLX movement, and dropped messages; fewer deliveries to consumers does not mean tasks completed.
- Define actions for business-expired events: compensating processing, controlled DLQ, or reconciliation, rather than blindly draining stale messages.

`T_clear` is the time to **empty the backlog**, not necessarily the time when every message's end-to-end lag meets SLA. Design recovery with **two goals**: clearing the backlog and keeping business latency acceptable.

## 12. Load Testing to Turn Forecasts into Real Capacity

### 12.1. Designing Tests with Production Semantics

RabbitMQ PerfTest is a benchmarking tool. For meaningful results, tests must match production across:

- Quorum vs. classic queue; replica count and queue placement; durability.
- Body size p50/p95/p99, headers/props, persistence.
- Publisher confirms (and max outstanding confirms), `mandatory`/returns if used.
- Manual consumer acknowledgements, prefetch, concurrency, batch acks if used.
- TLS, network, CPU, memory watermark, disk/PVC, storage IOPS, and log compaction.
- Downstream DB/API behavior when targeting **end-to-end processing rate**; standalone RabbitMQ PerfTest **does not simulate DB latency**.

**Publishing without confirms or with auto-ack can produce far higher throughput than a durable order system.** Never use that peak figure as `μ_recovery`.

### 12.2. Measurement Steps

1. Prepare an isolated staging cluster with ample disk reserve; create the exact queue type and replica layout.
2. Run baseline publisher/consumer with `λ` near normal traffic; measure stable queue depth, publish confirms, ack rate, disk/RAM.
3. Step `λ` upward in controlled increments to find `μ_effective` and where p95/p99 processing latency starts climbing.
4. Simulate consumer outage **without deleting queues or filling disks**; measure `B(t)` growth while publishers continue receiving confirms.
5. Restore consumers; measure `μ_recovery`, `λ_after`, and **actual time** to hit backlog target; compare against `B/(μ−λ)`.
6. Measure per-node disk before/after, RAM/FD shifts, compaction/reclaim, network/DB bottlenecks, and redeliveries/DLQ.
7. Repeat for peak bursts, node/consumer failures, leader changes, and producer backpressure.
8. Save test configurations, sample metrics, and forecast-vs.-actual gaps to calibrate capacity factors.

Illustrative lab PerfTest command **bounded in rate and duration**, using options verified in official docs (`-x` publishers, `-y` consumers, `-u` queue, `--rate` publishes/s, `-z` seconds):

```bash
java -jar perf-test.jar \
  -u capacity.test.q -x 1 -y 2 \
  --rate 2000 -z 60 \
  -f persistent -q 100 -c 100
```

Run in staging only when PerfTest connects to the approved node/vhost via `--uri` or environment configuration; avoid putting credentials on command lines or in history. Check `--help` on your version. `-f persistent` enables persistence; `-q 100` is prefetch, and `-c 100` bounds outstanding publisher confirms. PerfTest does not replace testing with a real database.

**Never run unbounded duration/rate benchmarks against production**, especially when disk and RAM are already near watermarks.

## 13. Monitoring and Alerting for Backlog/Capacity

A capacity-oriented RabbitMQ dashboard should include at least:

| Group | Metrics | What Triggers Alerts |
| --- | --- | --- |
| Demand | Business events generated/s; pending outbox | Events not reaching broker due to blocked/down publishers |
| Queue arrival | Per-queue ingress rate/s | `λ` rising above baseline/peak |
| Processing | Successful ack rate/s; business commit rate/s | `μ` dropping, slow DB/API, or consumers down |
| Backlog | Ready, unacked, total messages, message bytes | `B` exceeding budget or rising continuously |
| Latency | Oldest event age; end-to-end p95/p99 | SLO violation even when `B` looks small |
| Resources | RAM/watermark, disk free/limit, CPU, FD, I/O latency | Resource alarms, headroom exhausted |
| Replication | Quorum queue leader/online members, recovery/compaction | Loss of quorum or slow sync |
| Connectivity/reliability | Publisher confirm nack/timeout, blocked state, consumer reconnects, redeliveries/DLQ | Ambiguous outcomes, retry loops |

### 13.1. Model-Based Alert Thresholds

**Sustained backlog growth alert:**

```text
backlog_growth_rate = λ_5min - μ_5min

If backlog_growth_rate > 0 persists > N minutes
and B > business threshold:
    Alert on capacity or dependency bottleneck
```

**Unable-to-drain-in-time alert:**

```text
if μ_recovery <= λ_after:
    status = "cannot catch up"
else:
    predicted_clear_time = B / (μ_recovery - λ_after)

if predicted_clear_time > recovery_SLO:
    alert "recovery objective at risk"
```

**Approaching-limit alert:**

```text
if λ > μ and Bmax > B:
    time_to_queue_budget = (Bmax - B) / (λ - μ)

if time_to_queue_budget < response_lead_time:
    alert before queue / disk begins throttling
```

Avoid noisy alerts: evaluate over sufficiently long windows, prefer observed metrics, and check that `λ`/`μ` have adequate samples. If consumers run on a schedule, do not fire critical alerts merely because `μ=0` outside active hours.

### 13.2. When to Calculate in **Bytes/Second** Instead of Messages/Second

If message size varies widely, `messages/s` cannot accurately predict disk/network I/O. Add:

```text
incoming_payload_bytes_per_second
    ≈ λ × average_body_bytes

net_disk_growth_bytes_per_second
    = measured_actual_disk_usage_growth_rate
      (after replica layout, overhead, and compaction)
```

Use **actual broker/disk byte metrics** to evaluate headroom for quorum queues/streams; do not multiply average payload by replication factor and treat it as a guaranteed disk write rate.

## 14. Scenario-Based Runbooks

### 14.1. Consumers Stopped for 15 Minutes While Producers Keep Running

**Symptoms:** `consumer count` drops, `messages_ready` rises, publisher confirms remain normal.

**Steps:**

1. Confirm root cause (DB/API, deploy, auth error, consumer crash); compute `λ_actual` and `μ_actual`.
2. Forecast backlog via `B_after = B0 + λ × outage_seconds`; update every 1–5 minutes if rates change.
3. Compare message/disk growth against RabbitMQ's **safe capacity budget**, especially for quorum replicas.
4. Check RAM, disk free limit, quorum status, and confirm latency; if approaching alarms, throttle producers and scale safely.
5. Once consumers return, measure `μ_recovery`, forecast `T_clear = B/(μ−λ)`, and adjust concurrency **only if DB and queues permit**.
6. Monitor p95 lag/oldest age, DLQ/duplicates; declare the incident closed only when both throughput and SLOs recover.

### 14.2. Publisher Surge Causes Backlog Growth Despite Running Consumers

**Symptoms:** consumer count is steady, ack rate is high, yet publish rate is higher; `messages_ready` climbs continuously.

**Steps:**

1. Compare arrivals over 1–5 minute windows, peak × duration, and message size percentiles.
2. Compute `λ−μ` and forecast time to capacity budget.
3. Smooth publisher bursts via rate limiting/outbox, or scale consumer capacity if DB has headroom.
4. If one queue hot path saturates, evaluate partitioning/sharding or an appropriate stream architecture.
5. Check queue length/overflow policies, TTL, and DLX so events are not silently discarded.
6. Re-evaluate the forecast after changes rather than checking only that "consumers increased".

### 14.3. Broker Blocked While Queue Backlog Does Not Grow

**Symptoms:** RabbitMQ memory/disk alarm, delayed/timed-out publisher confirms, dropping queue ingress; rising application pending outbox.

**Steps:**

1. Identify the alarming node, disk/RAM headroom, and quorum state; relieve the pressure source.
2. Measure **external backlog** in outbox/producer buffers, not only `messages_ready` on the broker.
3. Ensure producers retain unconfirmed events and retry idempotently with backoff; never discard events whose confirm outcome is unknown.
4. Once the alarm clears, **throttle replay** from the outbox so a new spike does not immediately re-trigger broker alarms.
5. Combine `λ_live + λ_replay` when calculating `μ_required` and post-recovery disk headroom.

### 14.4. Retry Storm: High Delivery Rate, Low Completion Rate

**Symptoms:** high queue delivery/redelivery rates, low DB commits, unacked/ready churning, pressure on disk/quorum Raft logs.

**Steps:**

1. Measure `μ_success` independently of delivery rate.
2. Classify transient vs. permanent errors; use delayed retries and DLQs with bounded attempts.
3. Consider pausing toxic message classes or throttling producers per business rules; avoid continuous `basicNack(requeue=true)` loops.
4. Verify idempotency keys, duplicate business writes, TTL, and retry/DLQ retention.
5. Sum business backlog across **every queue in the pipeline** before planning remediation of the backlog.

## 15. Exercises and Answers

### Exercise 1 — 12-Minute Consumer Outage

A queue currently has no backlog. Ingress `λ=750 messages/s`. All consumers stop for exactly 12 minutes while RabbitMQ continues accepting publishes. Estimate the new backlog.

```text
12 minutes = 720 s
B = 750 × 720 = 540,000 messages
```

**Answer:** `540,000` messages, excluding retries/DLX and expired messages.

### Exercise 2 — Drain Within 6 Minutes

From Exercise 1, after consumers recover, `λ=750 messages/s`. What `μ` is needed to drain `540,000` messages in 6 minutes?

```text
T_target = 360 s
μ_required = 750 + 540,000 / 360
           = 750 + 1,500
           = 2,250 messages/s
```

**Answer:** at least `2,250 successful ack/s` in the ideal model; add headroom for variance and errors.

### Exercise 3 — Processing Rate Lower Than Arrival Rate

Producers send `1,200/s`, consumers process `1,000/s`, and the queue starts with `60,000` messages. What is the backlog after 20 minutes?

```text
Net growth = 200/s
20 minutes = 1,200 s
B = 60,000 + 200 × 1,200 = 300,000 messages
```

**Answer:** `300,000` messages; backlog will not self-drain at these rates.

### Exercise 4 — Fan-out

An exchange receives `3,000 events/s`, each routed to two independent queues. Consumer A acks `3,500/s`, Consumer B acks `2,000/s`. Which queue accumulates backlog?

> Queue A has capacity exceeding ingress and can drain prior backlog. Queue B grows at roughly **1,000 messages/s**, assuming every event hits both queues. Cluster-wide queue ingress is **6,000 queue-message ingress/s** even though the exchange publish rate is 3,000/s.

### Exercise 5 — Body Capacity and Replicas

After an incident, a quorum queue has `900,000` unacked messages, average payload `2 KiB`, three replicas. What are the logical payload bytes? What is the minimum total replica payload?

```text
One copy: 900,000 × 2,048 = 1,843,200,000 bytes ≈ 1.72 GiB
Three copies: 3 × 1,843,200,000 = 5,529,600,000 bytes ≈ 5.15 GiB
```

**Answer:** ~`1.72 GiB` logical payload, ~`5.15 GiB` payload across three replicas **excluding** WAL/index/headers/compaction/reserves.

### Exercise 6 — Low Queue Ready: Can We Say Zero Backlog?

A queue reports `messages_ready=0` and `messages_unacknowledged=80,000`.

> No. There are **80,000 unacked deliveries**. If consumers lost connections, RabbitMQ can requeue those messages. Monitor business completion/acks and redeliveries.

### Exercise 7 — Broker Quorum Loss and Publisher Confirm Timeouts

An application generates `500 events/s` for 5 minutes while a quorum queue cannot accept writes. You see `messages_ready` is flat. Can you report "no backlog"?

> No. Up to **150,000 generated events** may sit in an external outbox/producer buffer, or events may have been lost if the app lacks persistence. Check publisher confirms and external pending counts before determining true counts.

### Exercise 8 — Little's Law

A stable system has throughput `1,000 messages/s` and an average of `5,000` messages within the measured boundary. What is the average time W per Little's Law?

```text
W = L / λ = 5,000 / 1,000 = 5 s
```

**Answer:** approximately `5 seconds` **when** steady-state assumptions and consistent measurement boundaries hold. Do not apply this number directly to outage/catch-up phases.

## References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue ready/unacked, concurrency, queue bottlenecks, prefetch, and metrics.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): `messages`, `messages_ready`, `messages_unacknowledged`, HTTP API rates, and node/queue metrics.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): queue coarse/delivery metrics, `/metrics/detailed`, and metric names.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, overflow, and how RabbitMQ counts queue limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicas, Raft/WAL, storage limits and overhead, dead-letter/delayed retry.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): classic/quorum/stream storage characteristics and disk throughput significance.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): prefetch, successful acknowledgements, redelivery, and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting in-flight deliveries per consumer.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarms and their impact on publish rates.
- [RabbitMQ — RabbitMQ PerfTest](https://perftest.rabbitmq.com/): measuring throughput, persistence, publisher confirms, consumer rates, and message sizes.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, flow control, and blocked connections.

**Takeaway:** backlog estimation starts with **`B_next ≈ max(0, B_current + (λ−μ)×Δt)`**, but it only holds if `λ` and `μ` are measured **on the same queue and over the same time window**. When consumers stop, backlog accumulates at the broker-accepted arrival rate; on recovery, backlog drains only at **excess capacity `μ−λ`**. Realistic forecasting requires adding **fan-out, external backlog, redeliveries/DLX, queue type/replicas, disk/RAM headroom, and confirmed business completions**, then calibrating estimates against load tests.