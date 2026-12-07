# Monitoring Queues, Connection Counts, and Backlog Drain Capacity

## 1. Why Queue Depth Alone Is Not Enough to Assess System Health

A Java/Spring Boot payment service receives events from a message broker, buffers messages in a queue, and lets consumers process them asynchronously. A queue holding many messages is not automatically a failure: queues exist to absorb traffic bursts. Trouble starts when arrival rate exceeds processing capacity for too long, old messages violate SLOs, or consumers disconnect/stall.

Example snapshot at a point in time:

~~~text
Ready messages:           8,000
Unacknowledged/in-flight: 2,000
Total backlog:           10,000
Publish rate:               150 messages/s
ACK completion rate:        120 messages/s
Active consumers:            12
~~~

If both flow rates hold steady and no retries, expirations, purges, or dead-letter transfers alter the inventory, the backlog will **grow by roughly 30 messages/s**. Simply adding TCP connections is not guaranteed to help: consumers may be waiting on a database, calling an external service, or retrying the same message.

This lesson belongs to the **Operational Queries** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Its scope aligns with operating Prometheus across time-series metrics, scraping, discovery/relabeling, PromQL, label design, recording/alerting rules, TSDB storage, Grafana integration, and performance/cardinality control.

### After this lesson, you will be able to

1. Distinguish **ready**, **unacknowledged/in-flight**, and **total** message counts, oldest message age, and DLQs.
2. Select appropriate gauges, counters, and histograms for backlog, ingress, throughput, connections, and processing latency.
3. Write PromQL for publish rate, ACK rate, net growth, and backlog slope.
4. Estimate backlog drain time when processing capacity exceeds arrival rate, and recognize cases with **no finite ETA**.
5. Evaluate connection counts, consumers, and busy slots without equating them to actual throughput.
6. Design recording rules, alerts, and Grafana dashboards with accurate units and semantics.
7. Detect missing data, double-counting, label mismatches, and signs of retry storms.
8. Investigate a growing-queue incident systematically from broker to workers and downstream dependencies.

## 2. Stock-Flow Model of a Queue

~~~mermaid
flowchart LR
    P["Producer<br/>λ messages/s"] --> Q["Message broker"]
    Q --> R["Ready"]
    R --> C["Consumer<br/>Unacked / In-flight"]
    C -->|"ACK success"| D["Completed<br/>μ messages/s"]
    C -->|"Retry / requeue"| R
    C -->|"Dead-letter / reject"| E["DLQ"]
    C -->|"DB/API"| F["Downstream dependency"]
~~~

Each concept must be defined per the **actual broker**:

| Quantity | Metric type | Meaning |
| --- | --- | --- |
| Ready | Gauge | Messages waiting to be delivered to consumers |
| Unacked | Gauge | Messages delivered but not yet acknowledged |
| Total backlog | Gauge | Usually ready + unacked per broker definition |
| Published / enqueued | Counter | Messages arriving over the counter's lifetime |
| Acknowledged / completed | Counter | Messages confirmed complete or removed from the queue |
| Consumers | Gauge | Consumer registrations known to broker; not concurrent executing tasks |
| Connections | Gauge | Broker, DB, or pool connections per measurement scope |
| Dead-lettered / retried | Counter | DLQ moves or retry attempts; one message can be counted multiple times |
| Oldest message timestamp | Gauge | Business Unix timestamp of the oldest message in a given state |
| Processing duration | Histogram | Distribution of task execution times |
| End-to-end duration | Histogram | Distribution of total time from message creation to completion |

### 2.1. Balance equation

Let `B` be **total remaining backlog**, `λ` the arrival rate of new messages, and `μ` the rate of messages **permanently leaving the queue**:

~~~text
B(t + Δt) - B(t) ≈ arrivals - permanent removals
dB/dt ≈ λ - μ
~~~

In a simplified model, `μ` is measured via ACK rate. Depending on the broker, however:

- Messages can expire or be purged.
- Retries/requeues can return to the same queue or a separate retry queue.
- A single delivery attempt does not necessarily mean a message succeeded.
- Dead-lettering shrinks the main queue but **is not business completion**.
- Queues with partitions and consumer groups define backlog differently.

**Never assert `λ − μ` is exact before verifying counter sources and message lifecycle.** It is an operational model explaining trends that must be cross-checked against actual backlog gauges.

### 2.2. Falling Ready count does not mean work completed

If `ready` drops from 8,000 to 2,000 while `unacked` jumps from 2,000 to 8,000, `total` stays at **10,000**. The broker merely moved messages from waiting to delivered; consumers may not have ACKed a single message.

Dashboards should therefore show **ready**, **unacked**, and **total** side by side. A system with `ready=0` and `unacked=10,000` can still be completely stuck.

## 3. Safe Metric and Label Design

Metric names in the table below are **illustrative internal instrumentation names**, not mandatory Prometheus, RabbitMQ, or Kafka names.

| Illustrative metric | Type | Unit |
| --- | --- | --- |
| `work_queue_messages_ready` | Gauge | messages |
| `work_queue_messages_unacked` | Gauge | messages |
| `work_queue_messages_total` | Gauge | messages |
| `work_queue_published_total` | Counter | messages |
| `work_queue_acked_total` | Counter | messages |
| `work_queue_retried_total` | Counter | retry attempts |
| `work_queue_dead_lettered_total` | Counter | messages |
| `work_queue_consumers` | Gauge | consumers |
| `work_queue_oldest_message_timestamp_seconds` | Gauge | Unix seconds |
| `worker_active_connections` | Gauge | connections |
| `worker_connection_limit` | Gauge | connections |
| `worker_busy_slots` | Gauge | slots |
| `worker_max_slots` | Gauge | slots |
| `worker_processing_duration_seconds_bucket` | Classic histogram | observations per second bound |

Useful labels typically include:

~~~text
cluster, namespace, queue, service, instance, pool
~~~

Avoid unbounded label values like `message_id`, `order_id`, `user_id`, `trace_id`, or payloads. Even `queue` becomes a cardinality hazard if the application creates one queue **per user or per order**.

### 3.1. Choosing PromQL by metric type

| What you want to know | Data type | Tool |
| --- | --- | --- |
| Current backlog | Gauge | Selector, `sum`/`max` if scope fits |
| Is backlog trending up? | Gauge over time | `deriv(gauge[15m])` |
| Incoming messages/second | Counter | `rate(published_total[5m])` |
| ACKed messages/second | Counter | `rate(acked_total[5m])` |
| Total messages over 1 hour | Counter | `increase(counter[1h])` |
| Connections in use | Gauge | Instant value, quota ratio |
| Message age | Timestamp gauge | `time()-timestamp_seconds` |
| P95 processing duration | Histogram | `histogram_quantile` after `rate` and aggregation |

`rate()` is built for **counters** and handles resets. Never call `rate(work_queue_messages_total[5m])` and call it publish rate; queue depth is a **gauge**.

## 4. RabbitMQ Example and Differences from Kafka

Per RabbitMQ documentation, detailed queue metrics may include:

~~~text
rabbitmq_detailed_queue_messages_ready
rabbitmq_detailed_queue_messages_unacked
rabbitmq_detailed_queue_messages
rabbitmq_detailed_queue_consumers
rabbitmq_detailed_queue_head_message_timestamp
~~~

- `messages_ready`: ready messages.
- `messages_unacked`: delivered but unacknowledged.
- `messages`: ready plus unacked.
- `consumers`: consumer count on the queue.
- `head_message_timestamp`: timestamp of the head message, if provided by exporter/broker.

Detailed metrics may require explicit configuration and add overhead proportional to queue count. Never assume all listed metrics exist across every version or endpoint; verify the live endpoint and plugin docs.

**Kafka consumer lag** is an offset difference per partition and consumer group, not directly `ready+unacked` like RabbitMQ. With Kafka, clarify committed offset semantics, producer offsets, rebalances, and retention before applying deltas or ETA formulas.

### 4.1. Guarding against double-counting across cluster replicas

One exporter may emit each queue once, whereas another setup emits **the same cluster-wide value from every replica**. If two replicas both report `total=10,000`, running:

~~~promql
sum by(cluster,queue) (work_queue_messages_total)
~~~

returns 20,000—**wrong true backlog**.

Check first:

~~~promql
count by(cluster,queue) (work_queue_messages_total)
~~~

If your schema expects **one series per queue** and `count` exceeds 1, investigate. When all replicas report the same global gauge, `max by(cluster,queue)` deduplicates cleanly **once verified against the source**. For genuinely independent partitions, `sum` is required. Never pick `max` vs. `sum` just to make graphs look nicer.

## 5. Tracking Queue Depth, Ready, and Unacked

### 5.1. Reading current values

~~~promql
work_queue_messages_ready{cluster="prod"}
~~~

~~~promql
work_queue_messages_unacked{cluster="prod"}
~~~

~~~promql
work_queue_messages_total{cluster="prod"}
~~~

For a valid source showing:

~~~text
ready = 8,000
unacked = 2,000
total = 10,000
~~~

check whether `total` matches `ready+unacked`. If not, inspect metric definitions, scrape timing skew, broker features, or additional message states.

### 5.2. Inspecting top queues

Once normalized to **one accurate total gauge per queue**:

~~~promql
topk(10, work_queue_messages_total{cluster="prod"})
~~~

If each queue has multiple replica reports, this query can return 10 series from just a handful of queues. Deduplicate or aggregate by ownership **before** `topk()`.

### 5.3. Total backlog by service

When each queue has a single valid source, `service` denotes the owning service, and each queue belongs to one service:

~~~promql
sum by(cluster,service) (work_queue_messages_total)
~~~

Do not rely solely on service-wide backlog totals to catch every hot queue. One starved high-priority queue can be hidden inside normal aggregate numbers across many healthy queues.

## 6. Measuring Ingress, ACK Throughput, and Net Flow

### 6.1. Publish and completion rates

When metrics are per-queue counters:

~~~promql
rate(work_queue_published_total{cluster="prod"}[5m])
~~~

~~~promql
rate(work_queue_acked_total{cluster="prod"}[5m])
~~~

If series also carry `producer_instance` or `worker_instance`, aggregate across independent sources **after applying `rate` to each counter**:

~~~promql
sum by(cluster,queue) (
  rate(work_queue_published_total{cluster="prod"}[5m])
)
~~~

~~~promql
sum by(cluster,queue) (
  rate(work_queue_acked_total{cluster="prod"}[5m])
)
~~~

Every message must be counted once in the corresponding counters. Delivery/retry counters usually **do not** share semantics with ACK successes; if a message is delivered three times, delivery rate can exceed actual completed work.

### 6.2. Net arrival rate per queue

~~~promql
sum by(cluster,queue) (
  rate(work_queue_published_total[5m])
)
-
on(cluster,queue)
sum by(cluster,queue) (
  rate(work_queue_acked_total[5m])
)
~~~

Returns messages/s:

- Positive: per the model, the queue tends to **grow**.
- Negative: ACK rate exceeds ingress, giving potential to **drain**.
- Near 0: could be steady at a tiny backlog **or stuck at a huge backlog**.

If both sides lack identical labels, aggregate to a common key like `cluster,queue` before subtracting. If one side lacks samples, subtraction **does not default to 0**.

### 6.3. Hand-worked example

~~~text
Backlog B = 10,000 messages
Ingress λ = 150 messages/s
ACK μ = 120 messages/s

Net arrival = λ - μ = +30 messages/s
After 10 minutes, estimated growth = 30 × 600 = 18,000 messages.
~~~

This projection holds only if rates remain constant and no other removals occur. Always watch the real backlog gauge to spot divergences from the two-rate model.

### 6.4. Gauge slope

With one total series per queue:

~~~promql
deriv(work_queue_messages_total[15m])
~~~

`deriv()` computes linear regression slope on a gauge, roughly in **messages/second**.

Another option:

~~~promql
delta(work_queue_messages_total[15m])
~~~

`delta()` estimates gauge change across the window. It is neither counter `increase` nor an arrival count. Compare gauge slope against net flow to spot retries, expirations, or inconsistent telemetry.

## 7. Drain Capacity and ETA

### 7.1. Distinguish two questions

- **Producer stopped sending new work:** estimate `ETA ≈ B/μ` if completion rate is positive and steady.
- **Producer keeps sending at rate λ:** estimate `ETA ≈ B/(μ−λ)`, **only when μ > λ**.

Suppose consumer capacity scales so ACKs hit 200 messages/s while ingress stays 150 messages/s and backlog is 10,000:

~~~text
Net drain = 200 - 150 = 50 messages/s
ETA ≈ 10,000 / 50 = 200 seconds = 3 minutes 20 seconds.
~~~

Using `B/μ = 50 seconds` while producers keep publishing is wildly over-optimistic. When `μ ≤ λ`, there is no finite positive ETA under current rates.

### 7.2. Conditional ETA in PromQL

Assuming `work_queue_messages_total` is **one gauge per queue** labeled `cluster,queue`, and counters sum cleanly by queue:

~~~promql
(
  work_queue_messages_total
  /
  on(cluster,queue)
  (
    sum by(cluster,queue) (rate(work_queue_acked_total[10m]))
    -
    sum by(cluster,queue) (rate(work_queue_published_total[10m]))
  )
)
and on(cluster,queue)
(
  (
    sum by(cluster,queue) (rate(work_queue_acked_total[10m]))
    -
    sum by(cluster,queue) (rate(work_queue_published_total[10m]))
  ) > 0
)
~~~

The result is in **seconds**, emitted only when net drain is positive and all series exist. If the query returns no sample for a queue, it means either **it cannot drain at current rates** or **telemetry is missing**. Separate those states with other panels/rules.

**Never use `clamp_min(μ−λ,1e-9)` to "fix" ETA when μ≤λ:** it produces an enormous positive ETA that misleads operators about reality.

### 7.3. Limitations of ETA

ETA is an estimate, never a promise:

- Task durations vary and often have long tails.
- Worker concurrency, prefetch, DB connections, and quotas can shift.
- Producers have bursts or daily/weekly cycles.
- Retries and requeues make ACK counts misrepresent business completions.
- Expirations, purges, and dead-letters are omitted by simple flow models.
- Partitioned or priority queues can starve individual messages.
- As a queue nears empty, `μ` estimated from an older window may no longer apply.

Before using ETA for autoscaling decisions, also inspect actual backlog slope, message age, processing duration, and trends across multiple windows (5m/30m/1h).

## 8. Message Age and Deadlines/SLOs

### 8.1. Oldest ready age

A gauge holding Unix seconds of the oldest ready message:

~~~text
work_queue_oldest_message_timestamp_seconds{cluster="prod",queue="payments"} 1760000000
~~~

If the exporter guarantees these semantics, compute age:

~~~promql
time() - work_queue_oldest_message_timestamp_seconds
~~~

This is the **wait time of the oldest ready message**, not p95 latency across all messages.

If the exporter retains a stale timestamp or emits 0 when empty, guard with:

~~~promql
(
  time() - work_queue_oldest_message_timestamp_seconds
)
and on(cluster,queue)
(
  work_queue_messages_ready > 0
)
~~~

Both series must share the queue identity. When the timestamp metric **has no sample**, the age expression is absent and does not invent 0.

### 8.2. Message age alert

~~~promql
(
  time() - work_queue_oldest_message_timestamp_seconds > 300
)
and on(cluster,queue)
(
  work_queue_messages_ready > 0
)
~~~

The 300-second threshold (5 minutes) is illustrative; tune it to processing policies and real workload age requirements.

### 8.3. Ready age, unacked age, and end-to-end age

- **Ready age:** message waiting for delivery; uses head timestamp if broker supports it.
- **Unacked age:** message delivered yet held too long by a consumer; needs its own metric/timestamp.
- **Processing latency:** time from consumer pickup to completion.
- **End-to-end latency:** time from producer creation to business completion.

A queue with `ready=0` and 1,000 stuck unacked messages will not be caught by oldest **ready** age. If the SLO covers end-to-end latency, instrument duration or heartbeats across the pipeline.

### 8.4. Little's law is neither p95 nor drain ETA

Under steady-state conditions with consistent measurement boundaries, Little's Law states:

~~~text
L = λ × W
W ≈ L / λ
~~~

`L` is average work items in the **defined system**, `λ` is average throughput, and `W` is **average residence time** within that boundary.

Do not take backlog/throughput during a growing-queue incident and call it p95 end-to-end latency or a guaranteed deadline. True p95 requires measuring the per-message duration distribution, typically via histograms.

## 9. Connection Counts: Know Which Connections and Which Limits

A worker opens multiple connection types: broker TCP connections, DB connection pools, HTTP client connections. Their metrics and quotas **cannot be summed together**.

### 9.1. Per-instance connection utilization

Suppose:

~~~text
worker_active_connections{cluster="prod",service="payments-worker",instance="a"} 32
worker_connection_limit{cluster="prod",service="payments-worker",instance="a"} 40
~~~

Ratio:

~~~promql
100 *
worker_active_connections
/
on(cluster,service,instance)
worker_connection_limit
~~~

= **80%** for instance `a`. When an instance has multiple pools, include `pool` in the match key so pools do not collide.

### 9.2. Total connections and total limit by service

~~~promql
100 *
sum by(cluster,service) (worker_active_connections)
/
on(cluster,service)
sum by(cluster,service) (worker_connection_limit)
~~~

This is **total active / total limit**, not an average of per-instance percentages. When pools have different limits, averaging per-instance percentages gives a different answer.

One saturated instance can still hide behind a service-wide ratio. Inspect top instances too:

~~~promql
topk(
  5,
  worker_active_connections
  /
  on(cluster,service,instance)
  worker_connection_limit
)
~~~

### 9.3. Connection headroom

~~~promql
clamp_min(
  worker_connection_limit
  - on(cluster,service,instance) worker_active_connections,
  0
)
~~~

This shows remaining allocatable connections per **measured limit**, assuming both metrics match pool and scope.

Quota headroom never guarantees downstream health: a database at 100% CPU can serve queries very slowly even with free pool connections. If the exporter exposes pending-acquisition gauges or timeout/error counters, watch them alongside it.

### 9.4. Consumers do not equal connections or worker slots

- One TCP connection can multiplex multiple consumers/channels.
- One consumer can hold many unacked messages due to prefetch.
- A worker can have many slots yet block on network/DB calls.
- Autoscaling consumers does not boost throughput if broker partitions or external APIs are the bottleneck.
- High connection counts on a broker do not prove the queue is draining.

Hence **consumer count is a presence signal**, not a measure of tasks/s capacity.

## 10. Concurrency, Processing Time, and Throughput

Suppose workers expose:

~~~text
worker_busy_slots{service="payments-worker",instance="a"} 18
worker_max_slots{service="payments-worker",instance="a"} 20
~~~

Busy slot ratio:

~~~promql
100 *
sum by(service) (worker_busy_slots)
/
on(service)
sum by(service) (worker_max_slots)
~~~

If a worker has 20 slots and mean processing duration is ~0.5 seconds, steady-state theoretical capacity is roughly:

~~~text
20 / 0.5 = 40 tasks/s
~~~

However, assumptions like **slots always fed, no shared bottlenecks, independent tasks** rarely hold completely. Treat this as a hypothesis-forming estimate, not measured throughput.

### 10.1. P95 processing latency from a histogram

With a classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(worker_processing_duration_seconds_bucket[5m])
  )
)
~~~

Units are **seconds**, giving p95 execution duration within instrumentation scope. It **excludes queue wait time** if the timer starts only when the consumer picks up work.

### 10.2. Combined diagnostic patterns

| Queue/worker pattern | Hypothesis to check |
| --- | --- |
| Ready rising, unacked low, consumers=0 | No workers reading / broken subscription config |
| Ready falling, unacked surging | High prefetch or consumers slow to process/ACK |
| ACK rate falling, processing p95 rising | Workers or downstream dependencies slowed down |
| Consumer count up, ACK flat | Scaling cannot overcome external bottleneck |
| Connection ratio >90%, pending/timeouts up | Pool saturation or connection leak |
| Retry/DLQ rate rising | Failing tasks, poison messages, or dependency outage |
| Backlog climbs during sudden publish spike | Capacity trailing burst |
| Backlog steady while oldest ready age climbs | Priority starvation or stale exporter age reporting |

This table is an **investigative guide**, never a single-metric conclusion.

## 11. Reusable Recording Rules for Dashboards and Alerts

**Use this example only when** the broker/exporter emits a consistent per-queue total gauge. If every replica reports the same **global queue total**, `max by(cluster,queue)` deduplicates; if each replica reports a **distinct partition**, use `sum` instead.

~~~yaml
groups:
  - name: queue-operational
    interval: 30s
    rules:
      - record: queue:backlog:messages
        expr: |
          max by(cluster,queue) (
            work_queue_messages_total
          )

      - record: queue:published:rate5m
        expr: |
          sum by(cluster,queue) (
            rate(work_queue_published_total[5m])
          )

      - record: queue:acked:rate5m
        expr: |
          sum by(cluster,queue) (
            rate(work_queue_acked_total[5m])
          )

      - record: queue:net_arrival:rate5m
        expr: |
          queue:published:rate5m
          - on(cluster,queue)
          queue:acked:rate5m

      - record: queue:net_drain:rate5m
        expr: |
          queue:acked:rate5m
          - on(cluster,queue)
          queue:published:rate5m
~~~

**Remember:** `max` here deduplicates reports of **one shared total gauge**. If your design has a single exporter per queue, you can omit `max`; if each shard tracks its own backlog, aggregate across shards. Recording rules add new series to TSDB without deleting source series.

### 11.1. ETA built on recording rules

~~~promql
(
  queue:backlog:messages
  /
  on(cluster,queue)
  queue:net_drain:rate5m
)
and on(cluster,queue)
(
  queue:net_drain:rate5m > 0
)
~~~

Display in **seconds** in Grafana. When net drain is non-positive or metrics are missing, ETA emits no sample; dashboards should show a distinct state.

## 12. Behavior-Based Alerting Rules, Not Static Thresholds Alone

### 12.1. High and steadily growing backlog

~~~yaml
groups:
  - name: queue-health
    interval: 30s
    rules:
      - alert: QueueBacklogGrowing
        expr: |
          (queue:backlog:messages > 10000)
          and on(cluster,queue)
          (deriv(queue:backlog:messages[15m]) > 1)
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Backlog for {{ $labels.queue }} growing steadily"
          description: "Backlog exceeds 10,000 and slope exceeds 1 msg/s."
~~~

Here `deriv` computes slope on the **recorded gauge**. Tune 10,000 and 1 msg/s to each queue's behavior and SLO. A positive linear slope does not prove growth will continue forever.

### 12.2. Large backlog with near-stalled ACKs

~~~yaml
      - alert: QueueProcessingStalled
        expr: |
          (queue:backlog:messages > 1000)
          and on(cluster,queue)
          (queue:acked:rate5m < 0.1)
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Queue {{ $labels.queue }} has backlog with minimal ACKs"
~~~

If `queue:acked:rate5m` **disappears completely**, the RHS is empty and this alert will not fire. Maintain independent **missing-metrics** alerts.

### 12.3. Oldest ready age breaching SLO

~~~yaml
      - alert: QueueOldestReadyTooOld
        expr: |
          (
            time() - work_queue_oldest_message_timestamp_seconds > 300
          )
          and on(cluster,queue)
          (work_queue_messages_ready > 0)
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Queue {{ $labels.queue }} has message waiting over 5 minutes"
~~~

Applies only when the timestamp metric meaningfully tracks ready messages. A task stuck in `unacked` needs a different alert.

### 12.4. Queue has zero consumers

~~~yaml
      - alert: QueueNoConsumers
        expr: |
          (work_queue_consumers == 0)
          and on(cluster,queue)
          (work_queue_messages_total > 0)
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Queue {{ $labels.queue }} has backlog but no consumers"
~~~

If the consumers metric disappears completely, it **does not become 0**. Monitor exporter/target/metric absence separately.

### 12.5. Connection pool near saturation

~~~yaml
  - name: worker-pool
    interval: 30s
    rules:
      - alert: WorkerPoolConnectionsSaturated
        expr: |
          (
            worker_active_connections
            /
            on(cluster,service,instance)
            worker_connection_limit
          ) > 0.9
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Connection pool nearly saturated on {{ $labels.instance }}"
~~~

Include `pool` in the key if an instance runs multiple pools, guard against zero denominators, and keep deployment labels clean. Pair with pending gauges and timeout counters (if present) to confirm the pool is the bottleneck.

### 12.6. Missing-data alerts

An exporter target failing scrapes:

~~~promql
up{job="queue-exporter"} == 0
~~~

No targets left in the job:

~~~promql
absent(up{job="queue-exporter"})
~~~

A mandatory queue's metric disappeared:

~~~promql
absent(work_queue_messages_total{cluster="prod",queue="payments"})
~~~

Across **many mandatory queues**, a broad selector cannot tell which single queue disappeared if others remain. Use an expected-queue inventory metric or dedicated rules per stable queue.

**Never use `bool` comparisons directly in alerts**: 0-valued samples remain present and can trigger alerts. Use standard filtering `>`/`==` operators.

## 13. Minimum Viable Grafana Dashboard

| Panel | Expression or source | Unit / reading |
| --- | --- | --- |
| Queue ready and unacked | `work_queue_messages_ready` and `work_queue_messages_unacked` | Messages |
| Total backlog | `queue:backlog:messages` | Messages |
| Backlog trend | `deriv(queue:backlog:messages[15m])` | Messages/s (approx.) |
| Top queues | `topk(10,queue:backlog:messages)` | Messages |
| Publish rate | `queue:published:rate5m` | Messages/s |
| ACK rate | `queue:acked:rate5m` | Messages/s |
| Net drain | `queue:net_drain:rate5m` | Messages/s |
| Drain ETA | Backlog / net drain with >0 guard | Seconds; estimate only |
| Oldest ready age | `time()-work_queue_oldest_message_timestamp_seconds` | Seconds |
| Consumer count | `work_queue_consumers` | Consumers |
| Connection pressure | `active_connections/connection_limit` | Ratio or % |
| Worker concurrency | `worker_busy_slots/worker_max_slots` | Ratio or % |
| Worker processing p95 | `histogram_quantile(0.95, sum by(service,le)(rate(worker_processing_duration_seconds_bucket[5m])))` | Seconds |
| Retry/DLQ rate | `rate(work_queue_retried_total[5m])`, `rate(work_queue_dead_lettered_total[5m])` | Events/s |
| Exporter health | `up{job="queue-exporter"}` | 0/1 scrape |

### 13.1. Three UI states to keep distinct

1. **Backlog=0 with valid telemetry:** the queue is genuinely empty per metrics.
2. **Backlog>0 while μ≤λ:** the queue has backlog and no finite ETA under the model.
3. **No data:** metrics are missing or unmatched; never infer the queue is empty.

If Grafana forces No data to 0, explicitly document it as a **display policy**, not a Prometheus measurement. Name panels and units to match reality: *messages*, *messages/s*, *seconds*, *connections*, *percent*.

## 14. Runbook: Handling a Continuously Growing Backlog

### Step 1 — Verify exporter and queue source

~~~promql
up{job="queue-exporter"}
~~~

~~~promql
work_queue_messages_total{cluster="prod",queue="payments"}
~~~

Check label sets, series count per queue, target discovery status, and whether metrics follow per-node, per-partition, or cluster-wide semantics.

### Step 2 — Read ready/unacked/total

| Observation | Hypothesis to check |
| --- | --- |
| Ready climbing, unacked very low | Too few consumers or broker dispatching slowly |
| Ready low, unacked very high | Large prefetch, slow consumer ACKs, or blocked downstream |
| Both ready and unacked climbing | Ingress exceeds completion; sustained bottleneck |
| Ready hits 0, total stays high | Work is in-flight and not completing |
| Total drops suddenly while ACKs stay flat | Queue purged/expired/moved to DLQ, or broken telemetry |
| Oldest ready age climbs despite flat depth | Priority starvation, stuck message, or broken exporter age |

Never conclude root cause from a single gauge. Cross-check broker lifecycle, consumer code, and logs/traces.

### Step 3 — Compare ingress and throughput

~~~promql
queue:published:rate5m
~~~

~~~promql
queue:acked:rate5m
~~~

~~~promql
queue:net_arrival:rate5m
~~~

If history exists, compare against the same time yesterday:

~~~promql
queue:published:rate5m
-
on(cluster,queue)
queue:published:rate5m offset 1d
~~~

Requires sufficient retention, stable label schemas, and non-dynamic queue names. An `offset` query reads existing history; it cannot restore purged TSDB data.

### Step 4 — Check consumers and connections

~~~promql
work_queue_consumers{cluster="prod",queue="payments"}
~~~

~~~promql
worker_active_connections
/
on(cluster,service,instance)
worker_connection_limit
~~~

Also inspect HikariCP pending/timeouts if using a DB, CPU throttling, GC, consumer exceptions, broker flow control, network, and external API quotas.

### Step 5 — Check retries, poison messages, and DLQs

~~~promql
sum by(cluster,queue) (
  rate(work_queue_retried_total[5m])
)
~~~

~~~promql
sum by(cluster,queue) (
  rate(work_queue_dead_lettered_total[5m])
)
~~~

Rising ACKs/deliveries without rising business completions signals a **retry loop**. Check idempotency, backoff, poison messages, dead-letter handling, and duplicate processing counts.

### Step 6 — Choose remediation matching the bottleneck

- Scale consumers when worker capacity is genuinely lacking and downstream has headroom.
- Tune prefetch/concurrency when too many messages sit unacked.
- Resolve DB/API/connection-pool saturation before adding more consumers.
- Add retry backoff, circuit breakers, and dead-letter policies for failing dependencies.
- Throttle producers or apply backpressure if ingress sustainably exceeds capacity.
- Never purge/delete messages to "clean up a dashboard" without approved data-loss authorization.

### Step 7 — Verify after changes

Compare queue depth, oldest age, net drain, ACK rate, retry/DLQ, connection utilization, and processing p95 **before vs. after**. Actual backlog drain speed should roughly match estimates; if not, the stock-flow model or counters may not reflect reality.

## 15. Common Pitfalls and Fixes

| Symptom | Common mistake | Fix |
| --- | --- | --- |
| Queue total multiplied by replicas | Summing global gauge reports with `sum` | Verify ownership; avoid double-counting |
| Calling `rate(queue_depth[5m])` | Treating a gauge as a counter | Use `deriv`/`delta` on gauges and real counters |
| Negative ETA | Dividing `B/(μ−λ)` when `μ≤λ` | Compute only when net drain is positive |
| Over-optimistic ETA | Using `B/μ` while producers keep publishing | Use `B/(μ−λ)` if model holds |
| ETA shows No data | Unmatched rates or non-positive net drain | Check both sides; explicitly mark cannot forecast |
| High ACKs yet backlog does not fall | Retries/requeues or different counter semantics | Verify stock-flow, DLQ/expiry |
| `Ready=0` assumed to mean clean queue | Unacked remains huge | Inspect `total` and in-flight work |
| Absurdly huge oldest age | Timestamp=0, stale source, or empty queue | Filter `ready>0` and verify timestamp source |
| Consumer count up, throughput flat | DB/API/broker bottleneck or retry loop | Check processing p95, pools/timeouts, retries |
| Low average connection utilization | One saturated instance hidden by aggregation | Inspect per-instance `topk` and pending gauges |
| `count(queue_metric)` read as queue count | Multiple series exist per queue | Count distinct keys after normalization |
| Stalled-queue alert fails to fire | ACK counter vanished; RHS lacks samples | Monitor missing metrics separately |
| `up=0` misses vanished job | Target no longer in discovery | Add `absent(up{job="..."})` |
| Panel looks like backlog=0 | Grafana replaces No data with zero | Keep missing-data state separate |
| Retry counter called "unique failed messages" | One message can retry multiple times | Use business-outcome metrics |
| Connection count called processing capacity | One connection does not equal one worker slot | Measure concurrency and throughput |
| Cardinality explodes | Labels carry message/user IDs or dynamic queues | Normalize labels and bound sources |
| P95 alert silent when exporter dies | No histogram series left to evaluate | Alert on missing/target coverage separately |
| Replacing `sum(rate(counter))` with `rate(sum(counter))` | Counter resets masked by pre-summing | Compute `rate` per series before aggregating |
| Treating `predict_linear` as an ETA promise | Gauge regression ignores future arrivals/capacity | Use as reference signal with guards |

## 16. Practice Exercises with Answers

### Exercise 1 — Stock and flow

Given `ready=8,000`, `unacked=2,000`, `published_total=2,000,000`, `acked_total=1,990,000`. Which are gauges and which are counters?

**Answer:** `ready`/`unacked` are gauges; `published`/`acked` totals are counters. Snapshot backlog is 10,000 if `total=ready+unacked`. Never claim backlog always equals the difference of the two counters because of resets, lifecycles, retries, expirations, and DLQs.

### Exercise 2 — Backlog growth

Ingress=150 msg/s, ACK=120 msg/s, backlog=10,000. Assuming the flow model holds, roughly how much does backlog change after 10 minutes?

**Answer:** grows by `(150−120)×600=18,000` messages; backlog reaches roughly 28,000 if nothing else changes.

### Exercise 3 — Draining while producers stay active

Ingress=150 msg/s, ACK=200 msg/s, backlog=10,000. What is the estimated drain time?

**Answer:** net drain=50 msg/s; ETA ≈ **200 seconds**, not 50 seconds.

### Exercise 4 — Ready=0 yet unacked=2,000

Can you conclude the queue has finished all work?

**Answer:** No. Messages are delivered and awaiting ACK; total remains 2,000 under `ready+unacked`. Check workers, unacked age, and ACK throughput.

### Exercise 5 — Connections

Pool active=32, limit=40. Calculate utilization and headroom.

**Answer:** 80% utilization and 8 connections of quota headroom, though that alone does not prove workers can process faster.

### Exercise 6 — Multi-producer counter

Write publish rate by `cluster,queue` when the counter also carries `producer_instance`.

**Answer:**

~~~promql
sum by(cluster,queue) (
  rate(work_queue_published_total[5m])
)
~~~

Assuming each message is counted once and every producer series belongs to the right queue.

### Exercise 7 — Gauge slope

To estimate how many messages/second queue total increased on average over 15 minutes, use `rate` or `deriv`?

**Answer:** use `deriv(work_queue_messages_total[15m])`. `rate` is for counters.

### Exercise 8 — ETA with no sample

Queue holds 5,000 messages while ACK=100/s and publish=120/s. An ETA query guarded by `net_drain>0` returns an empty vector.

**Answer:** net drain=−20/s; there is no finite drain time under the model. Never treat an empty result as 0 seconds.

### Exercise 9 — Consumers and unacked

Consumers scale from 5 to 20, ACK rate stays flat, and `unacked` rises. Give three possible causes.

**Answer:** workers blocked on DB/API, overly high prefetch, broker throttling, error/retry loops, or effective concurrency not increasing. Check processing latency, pools/timeouts, and retries.

### Exercise 10 — No data after deploy

Grafana shows queue total=0 while `up{job="queue-exporter"}` has no samples at all. Can you conclude the queue is empty?

**Answer:** No. Check job discovery, relabeling, exporter target, `absent(up{job="queue-exporter"})`, and actual metrics before trusting a 0 state.

### Exercise 11 — Oldest age and SLO

A message sits ready for 12 minutes, then a consumer processes it in 2 seconds. If a timer starts only when processing begins, does it record 2 seconds or 12 minutes 2 seconds?

**Answer:** roughly **2 seconds** of processing duration. End-to-end latency (~**12 minutes 2 seconds**) requires timestamps carried across the pipeline.

### Exercise 12 — RabbitMQ ready/unacked

Ready=500, unacked=2,000, consumers=10. What should you check first?

**Answer:** check prefetch, processing latency, consumer ACK behavior, downstream dependencies, and retries. There is not yet enough evidence to claim all 10 consumers are hung.

## 17. Operational Checklist

- [ ] Understand exact broker semantics of `ready`, `unacked`, `total`, and DLQ.
- [ ] Use gauges for backlog/connections and counters for arrivals/completions.
- [ ] Apply `rate` before `sum` on counters to handle per-series resets.
- [ ] Use `deriv` or `delta` to track gauge trends.
- [ ] Verify whether metrics are per-node, per-partition, or cluster-wide before summing.
- [ ] Keep `cluster,namespace,queue` labels stable and aligned with scope.
- [ ] Avoid message IDs, user IDs, order IDs, and high-cardinality labels.
- [ ] Track both queue depth and trend rather than static thresholds alone.
- [ ] Monitor publish/ACK rates, retries, dead-letters, and real business outcomes.
- [ ] Never equate delivery attempts with completed work.
- [ ] Compute ETA only when net drain is positive and the flow model holds.
- [ ] Never replace SLOs with ETA or ignore oldest message age.
- [ ] Measure ready age, unacked age, and end-to-end duration per SLA needs.
- [ ] Never equate consumer count with connection count or concurrency.
- [ ] Monitor pool active/max, pending/timeouts, and busy worker slots.
- [ ] Check CPU, DB, network, and broker throttling before scaling workers.
- [ ] Write alerts for growing backlog, stalled ACKs, oldest age, missing consumers, and missing data.
- [ ] Never treat No data or empty series as zero backlog.
- [ ] Verify recording rules neither double-count nor drop critical labels.
- [ ] Cross-check scrape health, service discovery, and exporters when anomalies appear.
- [ ] Review query cost, series cardinality, remote write, and TSDB load.
- [ ] Maintain runbooks for retry storms, DLQs, and backpressure.
- [ ] Never purge/drop messages without an approved policy and sign-off.
- [ ] Re-verify backlog, age, rates, p95, and pool health after system changes.

**Key takeaway:** A healthy queue is not merely one with few messages. You must know **how much work is waiting, how much is in-flight, arrival and completion rates, how long the oldest message has waited, remaining consumer/connection capacity, and under what conditions backlog can drain**. PromQL ties these signals together, while reliable conclusions depend on verifying label schemas, metric scopes, data sources, and stock-flow assumptions.

## References

- [Prometheus — PromQL functions: rate, increase, deriv, delta, histogram_quantile, absent](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Operators: aggregation, comparisons, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
