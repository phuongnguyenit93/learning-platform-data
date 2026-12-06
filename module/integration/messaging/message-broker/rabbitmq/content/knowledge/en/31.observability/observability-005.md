# Consumer Capacity, Consumer Count, and Detecting Insufficient Processing Capacity

> **Chapter:** Observability  
> **Scope:** RabbitMQ AMQP 0-9-1, classic/quorum queues, Java, and Spring AMQP. Focuses on **consumer capacity**, consumer count, active consumers, prefetch, delivery/ACK rates, `messages_ready`, `messages_unacknowledged`, backlog age, bottleneck isolation, scaling, Prometheus alerting, and load testing practice. Stream protocol/offset lag metrics are distinguished separately.

## 1. Scenario: 20 Consumers Connected Yet Orders Keep Piling Up

An ordering application publishes events to RabbitMQ at an average rate of 240 messages/second. The dashboard shows:

- `orders.created.q` has **20 registered consumers**.
- `messages_ready` climbs from 5,000 to 20,000 within minutes.
- `messages_unacknowledged` stays persistently near the prefetch limit.
- `consumer capacity` is far below 100%.
- Successful ACKs/second do not increase to match the publish rate.
- Downstream database connection pool wait time is rising.

Seeing "20 consumers" and assuming the system has plenty of capacity is a mistake. Consumer count only indicates how many **subscriptions are registered** to receive messages—not how many messages/second each consumer processes, how many are truly active, or whether the database has become a shared bottleneck.

Conversely, a queue with **2 consumers**, 100% capacity, and zero backlog can be completely healthy under low traffic. **High consumer count does not imply high throughput; 100% capacity does not guarantee business latency meets SLO.**

### Learning Objectives

After this lesson, learners will be able to:

1. Explain accurately what `consumer capacity` (formerly `consumer utilisation`) means.
2. Distinguish **registered consumers**, `active` consumers, Spring concurrency, threads, channels, and pods.
3. Read `ready`, `unacked`, arrival/delivery/ACK rates, and processing latency **together**.
4. Analyze prefetch, ACK modes, database/HTTP latency, retries, redeliveries, and Single Active Consumer (SAC).
5. Estimate throughput and consumer scaling needs from measured figures and target headroom.
6. Retrieve metrics via Management UI/API, CLI, the RabbitMQ Prometheus plugin, and Micrometer.
7. Build dashboards and conditional alerts that reduce false positives.
8. Run load tests, validate scaling, and establish a runbook when a queue falls behind.

## 2. What Is a Consumer in RabbitMQ?

A **consumer** is a registration to receive messages from a queue, typically created via `basic.consume` or a framework equivalent. The broker tracks a `consumer tag` per registration. Each registration is tied to a **channel**, and that channel belongs to a **connection**.

```mermaid
flowchart TD
    APP[Spring Boot application pod] --> CONN[AMQP TCP connection]
    CONN --> CH1[Channel 1]
    CONN --> CH2[Channel 2]
    CH1 --> C1[Consumer registration C1]
    CH2 --> C2[Consumer registration C2]
    C1 --> Q[(orders.created.q)]
    C2 --> Q
    Q --> DB[(Downstream database)]
```

| Unit | Meaning | Are They 1:1? |
| --- | --- | --- |
| Pod/VM/process | One deployed application instance | Not necessarily one consumer |
| Connection | One TCP/AMQP connection to the broker | Can host multiple channels |
| Channel | Logical stream multiplexed on a connection | Can host consumer registrations |
| Consumer | Registration to receive deliveries from a queue | Does not necessarily map to one fixed OS thread |
| Consumer thread | Thread executing callbacks/listeners | Managed by client/framework |
| **Active consumer** | Consumer currently eligible to receive deliveries based on mode/queue state | May be fewer than total consumers |
| Business worker | Unit actually executing the side effect | May be a DB/API/worker pool outside the callback |

Hence **20 registered consumers** do not necessarily mean **20 business tasks executing in parallel**, especially if listeners offload to an executor, Single Active Consumer is active, distributed locks serialize work, or downstream only permits a few concurrent calls.

### Definition of Consumer Count

RabbitMQ Management UI/API usually reports `consumers` per queue. This is **registered consumers**, not messages/second. A consumer may be:

- Idle because there are no messages.
- Waiting because prefetch is full.
- Receiving deliveries rapidly while the business side effect is blocked.
- Registered yet **inactive** under Single Active Consumer.
- Undergoing consumer cancellation or connection/channel recovery.

Do not equate consumer count with quorum queue replica count. **Three queue replicas** are a consensus storage mechanism; **three consumers** are client applications subscribed to receive messages. These concepts solve entirely different problems.

## 3. What Is Consumer Capacity?

RabbitMQ Management UI and monitoring endpoints expose a metric called **consumer capacity**, formerly **consumer utilisation**. Per RabbitMQ documentation, it is the **fraction of time a queue is able to immediately deliver messages to consumers**. It serves as a hint as to whether a queue could deliver faster by adding consumers, shortening processing, or tuning prefetch.

```text
consumer capacity ≈
  fraction of observed time that the queue could immediately
  deliver to a consumer when delivery is needed

Management UI typically displays this as 0%..100%.
Prometheus typically exports a 0..1 fraction: 0.75 ≈ 75%.
```

**Do NOT** interpret it as follows:

- "Capacity = 75% means consumer CPU is at 75%" → **false**.
- "Capacity = 75% means the broker can raise throughput by exactly 25%" → **false**.
- "Capacity = 100% means maximum throughput is reached" → **false**.
- "Capacity = 100% means consumers process every message on time" → **false**.

### Commonly Misinterpreted States

| State | Displayed Consumer Capacity | Correct Interpretation |
| --- | --- | --- |
| **0 consumers** | **0%** | Queue has no registered subscribers |
| Consumers present, **no message flow** | **100%** | Consumers are ready, though untested under load |
| Messages present, consumers accept immediately | Near **100%** | Queue is rarely blocked at dispatch; **does not confirm business success** |
| Consumers busy, prefetch full | Below **100%** | Queue frequently waits for delivery slots |
| Consumers accept fast but ACK before business COMMIT | Can be high | Metric looks clean while processing semantics may be unsafe |
| Broker/disk/quorum/routing fault | Varies with state and message path | Capacity alone **does not reveal the cause** |

RabbitMQ treats consumer capacity as an **observability hint**, not a standalone SLA. It does not replace metrics measuring actual application processing.

### Why Look Over a Time Window?

Instantaneous capacity is skewed by traffic bursts and queue state. For example, during a quiet minute capacity can show 100% even if consumers cannot handle the next 10-minute burst. Inspect trends under steady load, apply rolling averages, and cross-check queue depth and ACK rates.

## 4. Consumer Count, Active Consumers, and Single Active Consumer

RabbitMQ exposes an `active` flag per consumer in the Management UI and `rabbitmqctl list_consumers`. With **Single Active Consumer (SAC)**, multiple consumers can register while **only one consumer is active** receiving messages at a time; the others wait on standby.

```mermaid
flowchart LR
    Q[(Queue with SAC enabled)] --> C1[Consumer A: active]
    Q -.-> C2[Consumer B: waiting]
    Q -.-> C3[Consumer C: waiting]
    C1 --> DB[(Business DB)]
```

| Queue Mode | Registered Consumers | Active Consumers | Scaling Implication |
| --- | ---: | ---: | --- |
| Normal competing consumers | 5 | Typically ~5 if healthy | Can increase parallelism |
| SAC | 5 | Typically **1** | Adding 4 consumers adds standby/failover only, not concurrent throughput |
| Consumer priority | 5 | All registered, yet dispatch skews | Higher-priority consumers take most of the load |
| Connection just failed over | 5 in stale snapshot | May change during cancel/recover | Check reconnects and metric freshness |
| Queue paused dispatch due to full prefetch | 5 | May still show `active` flag for all 5 | `active` does not measure free processing slots |

**The `active` flag is not a processing stopwatch.** For quorum queues, active status can also reflect situations where the node hosting a consumer is suspected offline. Check exact semantics for your queue mode and version.

### Business Ordering Constraints

Some workflows require sequential processing per `aggregateId`. When SAC or lock-based serialization is enabled, raising `concurrency` will not speed things up. Higher throughput requires a design change: multiple queues/partitions by aggregate, bounded parallelization, or optimizing per-message consumer work. That is a **business ordering** decision, not mere RabbitMQ tuning.

## 5. Metrics to Inspect Alongside Consumer Capacity

| Metric | Meaning | Questions When Rising/Falling |
| --- | --- | --- |
| `consumers` | Registered consumer count on queue | Did consumers drop or scale up? |
| `active` | Active status of each consumer | Is SAC, priority, or a node fault involved? |
| `consumer capacity` | Queue's ability to immediately dispatch to consumers over time | Lack of delivery slots, low prefetch, or slow consumers? |
| `messages_ready` | Deliverable messages waiting in queue | Backlog growing from under-capacity or traffic spike? |
| `messages_unacknowledged` | Delivered messages awaiting ACK | Workers processing, hung, or ACKs delayed? |
| `messages` | Total ready + unacked | Never assume ready=0 means zero work remaining |
| Publish/arrival rate | Messages entering the queue | Did ingress jump suddenly? |
| Delivery rate | Broker deliveries to consumers | Delivering fast while ACKs fall behind? |
| ACK rate | Deliveries ACKed per second | May not equal business successes |
| Redelivery rate | Messages delivered again | Retry loop or connection churn? |
| Consumer processing duration | Actual execution time inside app | DB/API/CPU bottleneck? |
| Business commit rate | First-time successful logical events | Are duplicates/retries inflating ACK rate? |
| Oldest pending age | Oldest incomplete event | Is SLA being breached? |
| Retry/DLQ depth | Where failed messages sit | Are failures hidden from the main queue? |

**Relying on a single number invites bad decisions.** For example:

- `ready=0` and `unacked=10,000`: the queue is not free of work; workers may be holding all deliveries.
- `consumers=10` and `capacity=100%` with zero traffic: proves nothing about peak capacity.
- `ACK rate=2,000/s` while `business commit rate=500/s`: may indicate duplicate deliveries, premature ACKs, or broken transaction boundaries.
- `capacity=60%` while database CPU is maxed out: adding consumers can worsen DB contention.

## 6. Reading `ready`, `unacked`, ACK, and Backlog Age Across Scenarios

| Ready | Unacked | ACK Rate | Capacity | Likely Causes |
| --- | --- | --- | --- | --- |
| Rising sharply | Low | Low | 0%, consumers = 0 | Consumer deployment dead / not subscribed |
| Rising sharply | Near total prefetch | Low | Low | Slow workers, DB/API blocking, prefetch exhausted |
| High | High | Moderate, below arrival | Low/medium | Throughput trailing input |
| Near 0 | High | Very low | Varies | Workers took everything and then hung |
| Near 0 | Near 0 | Near 0 | 100% if consumers exist | **May simply be healthy idle state** |
| Near 0 | Near 0 | High | Near 100% | System may be healthy; still verify business SLO |
| Rising | Fluctuating | High redelivery rate | Varies | Retry storm, NACK/requeue, client reconnects |
| Flat | Low | Low | Can be 100% | Publisher misrouting or upstream stopped |
| Low | Low | Low | 0%, consumers = 0 | No consumers and no load; alert only if always-on required |

These are **diagnostic patterns**, not rigid decision trees. A quorum queue without majority cannot deliver even with registered consumers. During cluster resource alarms, disk pressure, or network partitions, the root cause may sit at the broker before the consumer application.

### Falling Queue Depth Does Not Guarantee Better Business Health

Messages can leave the primary queue via:

- Consumer ACK after valid processing.
- Consumer **premature ACK** or swallowed exceptions.
- Dead-lettering to a DLQ/retry queue.
- TTL expiration or overflow drop policies.
- Operator purge/delete of the queue.
- Draining into another queue.

Capacity reports must include **business completion** and error/DLQ flows; never treat `ready` returning to 0 as "all work completed."

## 7. Throughput Fundamentals: Arrival Rate vs. Completion Rate

Notation:

- `λ` (*lambda*): arrival rate of **logical events** into the queue, messages/second.
- `μ` (*mu*): throughput achieved by **one consumer** under measured conditions, successful logical events/second.
- `N`: number of consumers actually able to process in parallel.
- `C_actual`: measured end-to-end pipeline throughput, which may be below `N×μ` due to broker, DB, CPU, or API bottlenecks.

Baseline estimates under steady conditions:

```text
capacity_nominal = N × μ  (messages/second)
backlog_growth ≈ max(0, λ - C_actual)

If λ > C_actual for long enough:
  waiting messages accumulate,
  oldest message wait time grows,
  and eventually SLA and retention may breach.
```

**Do not** confuse broker **delivery** throughput with **business commit** throughput. If the same message is received and ACKed 10 times, delivery/ACK rates can look high while only one logical event succeeded.

### Numerical Example

Suppose:

- `λ = 240` events/second.
- Each independent consumer averages `μ = 35` events/second in representative load testing.
- Target operating ceiling is **80%** of useful capacity for headroom.

```text
N_required ≈ ceil( λ / (μ × 0.8) )
           = ceil(240 / 28)
           = 9 active workers

N = 9 => nominal throughput ≈ 9 × 35 = 315/s
Instantaneous headroom ≈ 75/s assuming linear scaling.
```

This is **preliminary capacity planning**; if all 9 workers share a database capped at 200 commits/second, real throughput still cannot reach 315/s. In that case, do not autoscale to 30 consumers just to push `capacity` higher.

### Backlog Drain Calculation

Suppose backlog is 18,000 logical events and the app processes **315/s** while arrivals remain **240/s**:

```text
net_drain_rate = 315 - 240 = 75 messages/s
estimated_drain_time = 18,000 / 75 = 240 seconds = 4 minutes
```

If `λ ≥ C_actual`, backlog will not drain sustainably and the drain-time formula no longer applies. If arrival or completion rates shift, recompute using windowed real rates rather than treating "4 minutes" as a fixed SLO.

## 8. Little's Law and In-Flight Message Counts

Little's Law in a stable system:

```text
L ≈ λ_effective × W

L: average number of items inside the measured subsystem
λ_effective: logical throughput of that subsystem
W: average residence time per item in that subsystem
```

For example, if each consumer takes 0.2 seconds per message, one serial worker processes roughly 5 msg/s without I/O overlap. Increasing concurrent workers with independent work scales throughput until hitting a shared bottleneck.

Do not apply Little's Law to derive consumer count from a single `messages_ready` snapshot: you must specify the boundary (queue wait vs. processing), ensure steady state, and know real completion rates. Redeliveries, retries, and dead-lettering cause "useful throughput" to diverge from "delivery rate."

### Quick Forecast from Backlog Age

If backlog is 10,000 messages and completion throughput is ~100/s, the **minimum time to clear the backlog** (with zero new arrivals) is ~100 seconds, excluding retries and transaction variance.

If arrivals continue at 90/s, net drain is only 10/s and drain time approaches **1,000 seconds**. Same "10,000 messages," completely different SLA impact. That is why measuring **oldest pending event age** matters more than fixed queue-depth thresholds.

## 9. Prefetch Governs How Many Deliveries Are Held

In AMQP 0-9-1 manual acknowledgement mode, `basic.qos(prefetch)` caps the number of **unacknowledged** messages the broker allows in flight. RabbitMQ applies prefetch **per consumer** when `global=false` (a departure from strict per-channel AMQP interpretation).

```mermaid
flowchart LR
    Q[(orders.created.q)] -->|delivery 1..10| C1[Consumer A prefetch=10]
    Q -->|delivery 1..10| C2[Consumer B prefetch=10]
    C1 --> DB[(Database)]
    C2 --> DB
    DB -->|COMMIT| ACK[ACK releases available credit]
    ACK --> Q
```

For instance, `prefetch=10` and `concurrency=5` can allow **roughly 50 unacked deliveries** per container if every consumer subscribes properly and no other limits interfere. That is not a guarantee of always seeing 50 messages: empty queues, SAC, channel/global QoS, or framework settings change the actual count.

| Prefetch | Strengths | Risks |
| --- | --- | --- |
| 1 | High fairness and minimal unacked count; helpful for order-sensitive workloads | RTT/ACK round-trips can limit throughput |
| 10–50 | Enables pipelined processing with moderate buffering | Must watch memory, latency, and redelivery blast radius |
| Very high | Reduces credit stalls in select workloads | Unacked spikes, one consumer hoarding messages, failover redelivery storms |
| 0 (unlimited in AMQP) | Removes client-side limit | Memory risk; certain queue types enforce internal limits |

RabbitMQ quorum queues enforce a consumer prefetch ceiling (current docs state **2,000**); raising prefetch from a few hundred to thousands rarely improves throughput noticeably. **Do not default to unlimited prefetch.**

### Prefetch Is Not Concurrency

- **Prefetch**: how many unACKed deliveries a consumer/channel may hold.
- **Concurrency**: how many listener invocations/tasks execute simultaneously.
- **Threads**: process execution resources; not necessarily equal to consumer count.
- **Max in-flight downstream calls**: still bounded by DB pools, HTTP connection pools, semaphores, and rate limits.

Setting prefetch to 1,000 on a single-threaded synchronous listener **does not create 1,000 business workers**. It simply lets the broker push more messages into client buffers.

### ACKs and Credit Headroom

Once a consumer finishes and ACKs, the broker can dispatch the next message. If the app withholds ACKs until a long transaction completes, prefetch credit remains occupied. That can be the right safety behavior; optimize the transaction or adjust concurrency moderately rather than blindly switching to auto-ack.

## 10. How ACK Mode Affects Capacity Measurements

In the RabbitMQ Java client:

- `autoAck=true`: broker treats a delivery as ACKed immediately upon sending, with no guarantee the worker processed it.
- `autoAck=false`: application sends `basic.ack`/`basic.nack` after processing.

In Spring AMQP:

- `AcknowledgeMode.AUTO`: **Spring container ACKs automatically after a synchronous listener finishes successfully**.
- `AcknowledgeMode.MANUAL`: listener code sends `basicAck`/`basicNack`.
- `AcknowledgeMode.NONE`: broker automatic acknowledgement.

Never confuse **Spring AUTO** with **AMQP `autoAck=true`**. For reliable applications, prefer ACKing after business COMMIT along with idempotency.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Spring Listener
    participant D as Database
    Q->>C: Deliver order event
    C->>D: Transactional business update
    D-->>C: COMMIT
    C-->>Q: Consumer ACK
    Note over Q,C: Prefetch credit becomes available again
```

If an app submits work to an async executor and returns from the listener immediately, `AcknowledgeMode.AUTO` can ACK **before the job finishes**. That makes ready/unacked look "clean" while risking lost side effects if the process crashes.

### Is Slow ACK Always an Error?

Not necessarily. A large message legitimately needing 20 seconds to process may be valid. What matters is whether **that wait breaches SLO**, starves prefetch slots causing backlog growth, or risks consumer acknowledgement timeouts.

In RabbitMQ 4.3, delivery acknowledgement timeout applies only to **quorum queues** per current documentation. In older versions, applicability may differ. Never assume one timeout configuration applies uniformly across all queue types and RabbitMQ versions.

## 11. Distinguishing Consumer, Broker, and Downstream Bottlenecks

```mermaid
flowchart TD
    START[Queue backlog / oldest age rising] --> CONS{Registered consumers > 0?}
    CONS -->|No| DEP[Check deployment / auth / listener startup]
    CONS -->|Yes| U{Unacked near available prefetch slots?}
    U -->|Yes| LAT[Inspect processing latency / DB / HTTP / locks]
    U -->|No| BROKER[Check delivery rate / quorum / CPU / network]
    LAT --> SCALE{Downstream has spare capacity?}
    SCALE -->|Yes| TUNE[Tune concurrency and prefetch carefully]
    SCALE -->|No| FIX[Fix downstream / rate-limit / batch / circuit breaker]
    BROKER --> S[Check queue leader, alarms, routing, consumers active]
    TUNE --> VERIFY[Measure business throughput and backlog age]
    FIX --> VERIFY
    S --> VERIFY
```

Ordered diagnostic checklist:

1. **Did incoming traffic surge?** Compare logical event ingress against baseline.
2. **Are consumers still registered?** Check `consumers`, `active`, pod readiness, logs, and auth errors.
3. **Does the queue still have quorum/leader?** For quorum queues, inspect membership and node health, not just open ports.
4. **Is Unacked near prefetch limits?** If yes, inspect slow/blocked listeners.
5. **How do ACK rate and business commit rate compare?** Large gaps point to retries, duplicates, or premature ACKs.
6. **CPU, memory, GC, thread pools, DB pool, HTTP 429/5xx?** Downstream contention is a frequent culprit.
7. **Are redeliveries/requeues/DLQ rising?** Poison messages may be spinning the system.
8. **Is Single Active Consumer enabled?** If so, adding consumers will not increase parallel processing.
9. **Is a single queue leader CPU-bound?** Sharding may be needed rather than adding endless consumers.
10. **Change one variable at a time and re-measure.** Never raise concurrency, prefetch, and DB pool simultaneously and guess which helped.

## 12. Scenario A — Zero Consumers

Suppose:

```text
queue=orders.created.q
consumers=0
consumer_capacity=0%
messages_ready=12,000 and increasing
messages_unacknowledged=0
publish_rate=80/s
ack_rate=0/s
```

Primary hypotheses:

- Consumer deployment scaled to 0, crash-looping, or unscheduled.
- Spring `@RabbitListener` disabled by profile/feature flag.
- Wrong vhost/queue name or missing `read` permission.
- Expired AMQP/TLS credentials preventing connection/channel re-establishment.
- Queue declaration failed (queue type/arguments mismatch).
- Consumer cancelled due to queue deletion, policy, or timeout.
- App startup blocked on DB/HTTP before listeners started.

Remediation: restore consumers **after confirming root cause**. Never restart the RabbitMQ broker when only a consumer deployment failed. If the app must always keep at least one consumer, alert on **`consumers=0` + `backlog>0`** sustained for a few minutes rather than alerting on `consumers=0` alone.

## 13. Scenario B — Many Consumers Yet Insufficient Throughput

Suppose:

```text
consumers=12
consumer_capacity=0.42
ready=48,000 (growing)
unacked=120
prefetch=10 / consumer
acks=65/s
incoming=190/s
DB connection pool active=100%, pending requests rising
```

`unacked≈consumers×prefetch`, low capacity, and ACK rate below incoming show deliveries frequently wait for consumers to free slots. Yet the **root cause is likely the DB pool**, not too few consumers.

**Scaling 12 → 24 consumers** will queue even more work against the database; business throughput may stay around 65/s while ACK latency, timeouts, and redeliveries worsen.

Remediation order:

1. Measure database query duration, connection pool wait, lock contention, and slow SQL.
2. Optimize transactions, indexes, and I/O volume.
3. Only if the DB has spare capacity, step concurrency up gradually (12 → 16 → 20) and re-measure.
4. Tune prefetch to prevent starvation while keeping unacked memory bounded.
5. Apply rate limiting/traffic smoothing if upstream exceeds sustainable capacity.
6. If a single queue is the broker bottleneck, consider sharding.
7. Validate results against **business commit rate and oldest pending age**, not capacity alone.

## 14. Scenario C — 100% Capacity Yet SLA Still Fails

Example:

```text
consumer_capacity=1.0
consumers=6
ready≈0
unacked≈0
ack_rate≈0
business_success≈0
publisher_returns↑
```

Capacity 100% can occur because **zero messages are being delivered**. If the producer publishes with a bad routing key, the queue gets no traffic and consumers sit idle. A "100% capacity" gauge only means the queue could dispatch immediately **if messages arrived**—it does not verify upstream delivery.

Inspect:

- Producer publisher confirms and mandatory returns.
- Exchanges, bindings, vhosts, and routing keys.
- Upstream event generation rate and outbox backlog.
- RabbitMQ queue message ingress, not just consumer metrics.
- Synthetic end-to-end probes with dedicated event IDs and business completion checks.
- If using Federation/Shovel, link state and cross-boundary flow.

**Lesson:** consumer capacity is a queue-side indicator, not a substitute for end-to-end pipeline verification.

## 15. Scenario D — Retry Storms and Phantom Throughput

A consumer receives a schema-invalid message, fails processing, calls `basic.nack(requeue=true)`, and loops immediately. The broker records very high delivery and redelivery rates, yet zero events succeed.

| Signal | Observed Behavior |
| --- | --- |
| Delivery rate | High |
| Redelivery rate | Very high |
| ACK rate | Low, or falsely high if handler catches errors and ACKs anyway |
| Business commit rate | Low / near 0 |
| Queue ready/unacked | Fluctuating without real progress |
| Consumer CPU | Elevated from deserialization/exceptions/logging |
| DLQ | Can stay 0 under infinite requeue |

Do not "fix" this by adding consumers. Separate **transient** from **permanent** errors, enforce bounded retries, DLX/DLQ, backoff, and dead-letter policies. For quorum queues, delivery limit/poison-message handling depends on version/policy; configure explicitly and test it.

A reliable pipeline measures:

```text
useful_success_rate = unique logical event IDs committed/s
retry_delivery_rate = redelivered attempts/s
failure_ratio = failed attempts / attempted deliveries
```

**High consumer capacity and high delivery rates do not prove high useful throughput.**

## 16. Viewing Metrics via CLI and Management API

In an environment with admin permissions for the target broker/vhost:

```bash
# Queue stats in vhost orders.
rabbitmqctl list_queues -p orders \
  name type state consumers messages_ready \
  messages_unacknowledged messages

# List consumer registrations.
rabbitmqctl list_consumers -p orders \
  queue_name channel_pid consumer_tag ack_required prefetch_count active

# For quorum queues, inspect leader/members:
rabbitmq-queues quorum_status -p orders orders.created.q
```

Some CLI fields and output formats vary across RabbitMQ versions. If a field is unsupported, check `rabbitmqctl help list_queues` or `help list_consumers` and the corresponding Management API. These commands rely on Erlang distribution/CLI cookies; **CLI connectivity failure alone does not prove AMQP clients are broken**.

### Management HTTP API

With `rabbitmq_management` enabled:

```text
GET /api/queues/{vhost}/{name}
GET /api/queues/{vhost}
GET /api/consumers/{vhost}
```

**Illustrative** snippet from a queue detail response:

```json
{
  "name": "orders.created.q",
  "vhost": "orders",
  "consumers": 6,
  "consumer_capacity": 0.64,
  "messages_ready": 5400,
  "messages_unacknowledged": 60,
  "messages": 5460
}
```

Additional fields may be present, and some vary by queue type/version. Vhost and queue names in URLs must be **percent-encoded** per path segment; e.g., vhost `/` cannot appear unencoded in the path.

Example HTTPS API call with credentials stored in an infrastructure-managed curl config file:

```bash
curl --fail --silent --show-error \
  --config /run/secrets/rabbitmq-monitoring.curlrc \
  'https://mq-monitor.example.net:15671/api/queues/orders/orders.created.q'
```

Never put passwords in shell history or disable TLS certificate verification with `-k` for production troubleshooting convenience. API responses may omit fields on inactive queues or when stats collection is off; verify data freshness.

## 17. Prometheus: Collecting Efficiently Without Overloading the Broker

RabbitMQ provides the `rabbitmq_prometheus` plugin, defaulting to port `15692`. Scrape **every node you want to observe**, without necessarily scraping **every metric of every queue/channel** at 1-second resolution.

```bash
# Only on test/authorized nodes.
rabbitmq-plugins enable rabbitmq_prometheus

# Default endpoint, typically restricted to a private network.
curl --fail --silent --show-error \
  http://rmq1.internal:15692/metrics
```

Per RabbitMQ documentation, available endpoints include:

| Endpoint | Usage |
| --- | --- |
| `/metrics` | Aggregated metrics, generally cheaper, suited for baseline monitoring |
| `/metrics/per-object` | Rich per-entity metrics; expensive when queue/channel counts are high |
| `/metrics/detailed` | Select specific metric families and filter vhost/queue; suited for detailed dashboards |

`/metrics/detailed` **returns no metric families unless specified**. For example:

```text
GET /metrics/detailed?vhost=orders&family=queue_coarse_metrics&family=queue_consumer_count
```

This returns `ready`, `unacked`, `messages`, and consumer count. To also collect capacity plus delivery/ACK rates:

```text
GET /metrics/detailed?vhost=orders&queue=^orders[.]created[.]q$&family=queue_metrics&family=queue_delivery_metrics
```

**Performance note:** `queue_metrics` can be heavier than `queue_coarse_metrics` and `queue_consumer_count`. Scrape capacity only for critical queues or at a lower frequency; on clusters with tens of thousands of queues, never enable full `per-object` just to fetch one signal.

### Official Metric Names to Know

| Metric under `/metrics/detailed` | Family | Meaning |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | `queue_coarse_metrics` | Ready messages |
| `rabbitmq_detailed_queue_messages_unacked` | `queue_coarse_metrics` | Unacknowledged messages |
| `rabbitmq_detailed_queue_messages` | `queue_coarse_metrics` | Total ready + unacked |
| `rabbitmq_detailed_queue_consumers` | `queue_consumer_count` or `queue_metrics` | Registered consumers |
| `rabbitmq_detailed_queue_consumer_capacity` | `queue_metrics` | Consumer capacity as a fraction |
| `rabbitmq_detailed_queue_consumer_utilisation` | `queue_metrics` | Legacy equivalent name |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | `queue_delivery_metrics` | Deliveries with manual acknowledgement |
| `rabbitmq_detailed_queue_messages_delivered_total` | `queue_delivery_metrics` | Deliveries with automatic acknowledgement |
| `rabbitmq_detailed_queue_messages_acked_total` | `queue_delivery_metrics` | ACKs from consumers |
| `rabbitmq_detailed_queue_messages_redelivered_total` | `queue_delivery_metrics` | Redeliveries |

Do not sum `delivered_ack_total` and `delivered_total` without understanding manual vs. auto acknowledgement semantics. For Spring `AUTO` listeners, the broker still uses **manual acknowledgement** on the wire, so deliveries belong to `delivered_ack_total`.

These names come from RabbitMQ detailed-metrics documentation; when writing production queries, confirm the **exact metric names and labels emitted by your broker version**. Prometheus may scrape multiple nodes sharing the same vhost/queue names, so add **`cluster`/`environment` labels** to avoid mixing clusters.

## 18. Illustrative Prometheus Scrape Config and Queries

```yaml
scrape_configs:
  - job_name: rabbitmq-queue-coarse
    scrape_interval: 30s
    metrics_path: /metrics/detailed
    params:
      vhost: [orders]
      family: [queue_coarse_metrics, queue_consumer_count]
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod

  - job_name: rabbitmq-consumer-detailed
    scrape_interval: 60s
    metrics_path: /metrics/detailed
    params:
      vhost: [orders]
      queue: ["^orders[.]created[.]q$"]
      family: [queue_metrics, queue_delivery_metrics]
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod
```

Example intended for private networks where RabbitMQ Prometheus listeners are properly secured; **never expose metrics ports publicly**. In Kubernetes, substitute ServiceMonitor/PodMonitor with infrastructure-appropriate TLS/auth.

### PromQL: Consumer Count per Queue

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_consumers{
    cluster="orders-prod",
    vhost="orders",
    queue="orders.created.q"
  }
)
```

### PromQL: Ready/Unacked

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_messages_ready{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }
)
```

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_messages_unacked{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }
)
```

**Why use `max by` in this example?** With per-node queue metrics scraped from multiple RabbitMQ nodes, never blindly sum per-queue gauges across nodes. `max` is used conservatively here to avoid duplicating gauges that may appear multiple times. However, across leader migrations, stale scrapes, or replica reporting differences, understand **where metrics are emitted**; production dashboards should align with queue leader/metric ownership for your version and aggregate only with justification. Do not blindly apply `max` to counters/rates without verifying semantics.

### PromQL: Consumer Capacity

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_consumer_capacity{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }
)
```

In Grafana, display `0.64` as **64%** using the Percent (0.0–1.0) unit. Avoid multiplying by 100 while keeping the 0–1 unit, which would display 6,400%.

### PromQL: ACK Rate (Counting ACKed Deliveries)

```promql
sum by (cluster, vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }[5m])
)
```

**Warning on double-counting and leader migration:** this illustrates computing a rate from a counter. Before using `sum by` on queue metrics scraped across multiple nodes, verify the counter is emitted on only one node/leader per queue at any time and handle resets/leader moves. If the same counter is exported by multiple nodes, summing doubles it; deduplicate via ownership or recording rules.

### Where Should Ingress Rate Come From?

Prefer application instrumentation of **logical publish-confirmed events** keyed by business ID rather than treating every publish attempt as a new event. RabbitMQ offers per-queue/exchange/channel publish counters depending on metric family, yet duplicates, returns, TTL/overflow, and multi-path routing exist. Capacity tests should compare **observed enqueue rate + business commit rate** under consistent counting.

## 19. Alerting: Detecting Under-Capacity Without False Alarms

Alerting solely on `consumer capacity < 80%` is too simplistic: a queue with sporadic traffic and transiently low capacity rarely violates SLA, whereas an idle queue at 100% capacity can still suffer from routing errors.

An actionable alert usually combines:

1. **Existing backlog or rising backlog age.**
2. **Completion rate trailing arrival rate** over a sustained window.
3. **Consumer count/active count/capacity** pointing to the likely bottleneck.
4. **Business SLO** already breached or at risk.
5. Clear ownership/on-call routing and runbook.

### Alert A — Critical Queue Has Backlog But No Consumers

```yaml
groups:
  - name: rabbitmq-consumer-capacity
    rules:
      - alert: RabbitMQQueueHasBacklogButNoConsumers
        expr: |
          (
            max by (cluster,vhost,queue) (
              rabbitmq_detailed_queue_messages_ready{
                cluster="orders-prod",vhost="orders",queue="orders.created.q"
              }
            ) > 0
          )
          and on (cluster,vhost,queue)
          (
            max by (cluster,vhost,queue) (
              rabbitmq_detailed_queue_consumers{
                cluster="orders-prod",vhost="orders",queue="orders.created.q"
              }
            ) == 0
          )
        for: 5m
        labels:
          severity: warning
          team: orders
        annotations:
          summary: "RabbitMQ queue has pending messages but no consumers"
          description: "Inspect listener deployment, permissions and recovery."
```

This alert requires both `queue_coarse_metrics` and `queue_consumer_count`. If metrics are **completely absent** due to a scrape failure or queue deletion, comparing to 0 will not fire; maintain separate target-down and missing-queue alerts.

### Alert B — Low Capacity Alongside Growing Backlog

```promql
(
  avg by (cluster,vhost,queue) (
    avg_over_time(rabbitmq_detailed_queue_consumer_capacity{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }[10m])
  ) < 0.8
)
and on (cluster,vhost,queue)
(
  max by (cluster,vhost,queue) (
    delta(rabbitmq_detailed_queue_messages_ready{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }[10m])
  ) > 0
)
```

This is a **starter expression**: `delta` approximates gauge change over a window rather than an exact event rate, and can be noisy on leader moves or sparse scrapes. Tune windows/thresholds alongside business latency; when duplicate series come from multiple nodes, normalize before averaging or taking deltas.

### Alert C — Age SLO Breached

If the application exposes a custom metric `app_orders_oldest_pending_age_seconds` (strictly defined as the age of the oldest pending event):

```promql
max by (cluster, service) (
  app_orders_oldest_pending_age_seconds{service="orders-consumer"}
) > 300
```

This is a **custom application metric**, not a built-in RabbitMQ metric. The 5-minute SLA threshold is illustrative only. Detailed queue metrics may expose a head message timestamp, though it does not reliably reflect **business enqueue age** or all retry/DLQ flows. For critical workflows, track this via an event/outbox ledger.

### Should You Alert on Capacity Using a Static Threshold?

Only after establishing baseline/peak load behavior. For example, if `capacity=70%` while oldest age stays 0.05 seconds, arrival rate is steady, and the database has headroom, intervention may be unnecessary. Conversely, 95% capacity while backlog age breaches SLA during a burst may still demand scaling or admission control.

## 20. Spring Boot Listener Concurrency: Configuration and Measurement

Example auto-configured `SimpleRabbitListenerContainerFactory`:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_consumer
    password: ${RABBITMQ_CONSUMER_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    listener:
      type: simple
      simple:
        concurrency: 4
        max-concurrency: 12
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

**Explanation:**

- `concurrency=4` sets initial consumers for the Simple listener container, depending on queues/containers.
- `max-concurrency=12` allows the container to scale consumers dynamically up to that cap under **SMLC** scaling conditions.
- `prefetch=20` caps unacked deliveries per consumer under standard RabbitMQ semantics, not 20 threads.
- `acknowledge-mode=auto` means the Spring container ACKs after the listener completes successfully.
- `default-requeue-rejected=false` rejects without requeueing on listener error; requires **provisioned DLX/DLQ** to prevent silent discard.
- AMQPS connections and passwords should be injected via secrets; never store plain passwords in Git.

### Simple vs. Direct Listener Container

| Feature | SimpleMessageListenerContainer | DirectMessageListenerContainer |
| --- | --- | --- |
| Concurrency | `concurrentConsumers` and `maxConcurrentConsumers` | `consumersPerQueue` |
| Execution model | Container manages consumers and executors | Consumer dispatch runs directly on client threads |
| Scaling | Built-in dynamic scaling by activity | Configurable consumers/queue and modifiable |
| Tuning | Watch task executor and batch/ACK settings | Watch client executor, queue counts, and registrations |

With Boot property `spring.rabbitmq.listener.type=direct`, use `spring.rabbitmq.listener.direct.*` rather than assuming `simple.concurrency` still applies. Verify your **Spring Boot version** and effective container type rather than reading YAML in isolation.

### SMLC Max Concurrency Is Not System-Wide Autoscaling

The container can add consumers inside a single pod as load rises, yet it:

- Does not spin up extra Kubernetes pods.
- Does not expand database connection limits indefinitely.
- Does not increase broker queue leader capacity.
- Can compete for CPU/heap within the same app process.
- Scales dynamically according to its own reaction intervals and activity thresholds.

Verify `queue consumers` after deployment to confirm the settings took effect rather than blindly trusting `max-concurrency=12`.

## 21. Spring AMQP: Measuring Processing Time and Business Outcomes

RabbitMQ metrics show queue state, not full business work. Use **Micrometer** in Spring Boot to measure listener duration and outcomes alongside trace/correlation IDs.

Example listener calling a transactional service, counting **business success only after the service finishes**:

```java
package com.example.orders.messaging;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    private static final String QUEUE = "orders.created.q";

    private final OrderEventService service;
    private final MeterRegistry meters;
    private final Timer processingTimer;

    public OrderEventListener(OrderEventService service,
                              MeterRegistry meters) {
        this.service = service;
        this.meters = meters;
        this.processingTimer = Timer.builder(
                "app.rabbitmq.consumer.processing.duration")
                .tag("queue", QUEUE)
                .description("End-to-end synchronous handler processing")
                .register(meters);
    }

    @RabbitListener(queues = QUEUE)
    public void onEvent(OrderCreated event) {
        try {
            // service.processOnce is a public @Transactional method
            // on another bean, committing before returning.
            processingTimer.record(() -> service.processOnce(event));

            meters.counter(
                    "app.rabbitmq.consumer.processed",
                    "queue", QUEUE,
                    "outcome", "success"
            ).increment();

            // Spring AUTO ACKs when the listener returns normally.
        } catch (RuntimeException ex) {
            meters.counter(
                    "app.rabbitmq.consumer.processed",
                    "queue", QUEUE,
                    "outcome", "failure"
            ).increment();

            // Propagate so container applies retry/NACK/DLQ policy.
            throw ex;
        }
    }
}
```

This assumes `OrderCreated` has a compatible converter and `OrderEventService.processOnce` is a synchronous transactional bean. If the business service is async, await completion or adjust ACKs accordingly; never stop the timer upon task submission and call processing done.

### Measuring Idempotency Separately

Inside `processOnce`, require a stable `eventId` and a unique-constrained `processed_events` table or idempotency store. When a duplicate arrives:

- Do not repeat the side effect.
- Still ACK the message properly once confirmed as already processed.
- Record a separate `outcome=duplicate` metric to avoid counting duplicates as **new business successes**.
- Never use `deliveryTag` or the `redelivered` flag as a global deduplication key.

If a workflow performs external HTTP side effects outside the DB transaction, use an idempotency key on the target API or outbox/saga patterns; RabbitMQ does not provide exactly-once business processing.

### Metric Cardinality

Tags must have bounded cardinality: managed `queue` names, `service`, `outcome`, `region`. **Never** tag `eventId`, order ID, customer ID, dynamic routing keys, or raw exception messages onto metrics—they explode Prometheus series. Tracing/logs can carry correlation IDs under separate access and PII controls.

## 22. Pure RabbitMQ Java Client: `basicQos` and Manual ACK

Pure Java client example:

```java
package com.example.orders.consumer;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

public class BasicConsumerExample {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection("orders-consumer");
        Channel channel = connection.createChannel();

        channel.basicQos(10, false); // Per-consumer prefetch in RabbitMQ.

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            try {
                // Process synchronously and persist business state durably.
                processBusinessEvent(delivery.getBody());

                // ACK only after processing succeeds.
                channel.basicAck(tag, false);
            } catch (Exception failure) {
                // Requires DLX/DLQ or proper retry; avoid infinite requeue.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume("orders.created.q", false, callback, tag -> {});

        // Illustrative example; production keeps connection alive,
        // handles graceful shutdown, and closes channels on exit.
    }

    private static void processBusinessEvent(byte[] body) {
        // Implementation with transaction, idempotency, and metrics.
    }
}
```

**Example limitations:** omits production TLS/credentials, storage/idempotency implementations, and full thread lifecycle. A `Channel` must not be shared for uncontrolled concurrent operations across threads. For long-running consumer callbacks, pay attention to Java client callback dispatch and executors. In Spring projects, prefer `@RabbitListener` containers to manage concurrency/ACKs instead of hand-rolling channels.

## 23. Autoscaling: When Is Adding Consumers the Right Move?

There are three ways to raise throughput:

1. **Scale up inside the app:** add consumers/threads per pod/process if CPU, heap, and DB have headroom.
2. **Scale out the app:** add pods/instances, each with explicit consumer/prefetch limits.
3. **Architectural changes:** split a hot queue into multiple queues/shards, batch processing, partition by aggregate ID, optimize the DB, or lower per-message cost.

```mermaid
flowchart TD
    M[Queue backlog and age rising] --> D{Downstream has headroom?}
    D -->|Yes| Q{Single active consumer or ordering limit?}
    Q -->|No| S[Scale consumers/pods gradually]
    Q -->|Yes| P[Partition by key or redesign ordering]
    D -->|No| B[Fix DB/API bottleneck, admission control]
    S --> V[Recheck useful commit rate, age and errors]
    P --> V
    B --> V
```

### A Single Queue Does Not Scale Infinitely

A RabbitMQ queue has parallelism limits at its **queue process/leader**. Once consumers have ample credit and broker CPU/disk/network becomes the bottleneck, adding more consumers will not help. For very high-throughput workloads, RabbitMQ recommends considering **multiple queues/partitioning**, or streams/partitioned streams where suitable, rather than raising prefetch indefinitely.

### Autoscaling on Queue Depth

KEDA/HPA or similar controllers can scale on queue length, provided you configure:

- **Minimum replicas** if latency-sensitive flows cannot tolerate `consumers=0`.
- **Maximum replicas** capped by DB/API capacity to avoid cascading overload.
- **Cooldown/stabilization windows** to prevent oscillation.
- **Backlog age/SLO** rather than raw message counts alone.
- **Per-message cost** variations across payload types.
- **Retry/DLQ traffic** so poison loops are not mistaken for healthy demand.
- **SAC/ordering**: adding pods does not add active consumers.
- **Graceful shutdown**: finish in-flight deliveries and requeue cleanly.

Never trigger autoscaling directly from `consumer_capacity < 0.8` without checking business throughput and downstream limits. Low capacity does not prove more consumers will clear the bottleneck.

## 24. Capacity Planning for Peaks and Fault Tolerance

Do not plan for average traffic alone. Account for:

- Hourly/daily peak `λ` and burst duration.
- Consumer processing p95/p99, not just average.
- Retry ratio and poison-message volume.
- Headroom when losing a pod or availability zone.
- Database connections, CPU/memory limits, and broker queue throughput.
- Acceptable backlog length and **RTO to drain**.
- Oldest message age SLA.
- Quorum queue node loss/leader failover and consumer reconnects.

### Example: Losing One Availability Zone

If a 3-AZ deployment runs 12 active consumers total (4 per AZ), each steadily handling 25 msg/s:

```text
normal capacity ≈ 12 × 25 = 300/s

lose one AZ:
remaining consumers = 8
remaining capacity ≈ 8 × 25 = 200/s

peak arrival = 240/s
backlog growth during incident ≈ 40 msg/s
```

The system handles normal traffic fine yet **falls short during an AZ outage**. Proper capacity planning models outage duration, retention TTL, and post-recovery drain speed. Looking only at healthy-state consumer counts misses this scenario.

### Uneven Workload Cost

If 90% of events take 10 ms while 10% invoke a 5-second API, throughput depends on the latency distribution and fairness. Consumers stuck on "slow events" spike ACK p99 latency. Isolate slow jobs to dedicated queues, use classifiers, lower prefetch for skewed workloads, or use semaphore-guarded worker pools; never size capacity from a single mean latency.

## 25. Dashboard for Observing Consumer Capacity

A practical dashboard groups panels into:

| Area | Panels | Question |
| --- | --- | --- |
| **Business SLO** | Oldest pending age, p95/p99 E2E, unique success rate | Are customers served on time? |
| **Queue backlog** | Ready, unacked, total, DLQ/retry | Where is pending work waiting? |
| **Flow rates** | Publish/enqueue, deliver, ACK, redelivery | Are ingress and egress balanced? |
| **Consumers** | Registered, active count, capacity | Missing consumers or delivery slots? |
| **Application** | Handler p95/p99, transaction failures, DB pool waits, CPU/heap | Is the bottleneck in workers or dependencies? |
| **Broker** | Quorum leader/members, disk/memory alarms, connection churn | Are nodes and the cluster healthy? |
| **Recovery** | Reconnects, consumer cancellations, duplicate hits | Is recovery adding extra load? |

### Three Views That Must Appear Together

```mermaid
flowchart LR
    A[Incoming logical event rate λ] --> DIFF{Compare to business throughput}
    B[Unique successful business rate μ_total] --> DIFF
    DIFF --> G[Backlog growth and oldest age]
    C[Consumer capacity + consumers + prefetch] --> R[Locate delivery bottleneck]
    D[DB pool + p99 latency + errors] --> R
    G --> DEC[Capacity and SLO decision]
    R --> DEC
```

Do not replace other panels with consumer capacity. It is most informative when a queue has both traffic and consumers; during zero message flow, rely on pipeline/producer metrics and synthetic probes.

### Displaying the 0..1 Metric Correctly

If Prometheus returns `rabbitmq_detailed_queue_consumer_capacity=0.42`, the panel must read **42%**. With Grafana unit "Percent (0.0–1.0)", keep 0.42 as-is; multiply by 100 only with unit "Percent (0–100)". Label the panel "Consumer capacity (delivery availability, not CPU)" so on-call engineers do not misread it.

## 26. Runbook When a Queue Cannot Keep Up

### Step 1 — Verify the Alert and Scope

- Which queue, vhost, and cluster?
- When did it start; was there a recent release, scaling event, or cert rotation?
- Are oldest pending age or p99 SLAs already breached?
- How did incoming logical events and successful business commit rates change?
- Are retries/duplicates distorting metrics?

### Step 2 — Cross-Check Consumers and Queue

```bash
rabbitmqctl list_queues -p orders \
  name consumers messages_ready messages_unacknowledged messages

rabbitmqctl list_consumers -p orders \
  queue_name consumer_tag ack_required prefetch_count active

rabbitmq-diagnostics -q alarms
rabbitmq-queues quorum_status -p orders orders.created.q
```

Simultaneously check app deployments, logs, and Actuator/Micrometer. If consumer count is 0, investigate startup/auth/queue first. If consumer count is normal and unacked is high, inspect processing/downstream.

### Step 3 — Identify the Real Limit

- Are CPU/GC/thread pools saturated?
- Are DB pools waiting, locked, or running slow SQL?
- Are downstream HTTP calls timing out or returning `429`/`5xx`?
- Is prefetch letting consumers hoard more messages than they can process?
- Does SAC or business serialization constrain execution to one active worker?
- Is the RabbitMQ queue leader CPU/disk or quorum congested?
- Is a retry loop or DLQ growing?
- Is a stream consumer group's offset lag involved rather than a standard AMQP queue?

### Step 4 — Apply the Lowest-Risk Intervention

1. If consumers died: restore the app; do not restart the broker unnecessarily.
2. If downstream is congested: fix the dependency, throttle admission/parallelism if needed.
3. If headroom exists: step up concurrency/pods gradually.
4. Tune prefetch carefully—never set unlimited.
5. For poison messages: enforce bounded retries/DLQ and fix schema issues.
6. When single-queue throughput maxes out: shard/partition by aggregate key.
7. Monitor backlog drain and verified business-committed IDs.
8. Roll back scaling if latency/timeouts/DB locks worsen.

### Step 5 — Prove Recovery

Do not check only `consumer_capacity=100%`. Verify:

- Arrival and useful business throughput balance under normal traffic.
- Ready/unacked stabilize or drain as expected.
- Oldest event age drops back within SLO.
- Retry/DLQ and duplicate rates return to baseline.
- DB/API errors, GC/CPU, and connection pools return to safe margins.
- Logical event IDs are reconciled if in-doubt/replayed events occurred.

## 27. Designing Load Tests to Reproduce Insufficient Consumer Capacity

**Safety note:** run load/chaos tests only on a RabbitMQ lab or dedicated performance environment. Never inject hundreds of thousands of messages into a production vhost just to "watch capacity hit 100%."

Suggested setup:

- Test broker with `orders.events` exchange and `orders.created.q` of the target queue type.
- Producer recording event IDs and using publisher confirms.
- Synchronous Spring AMQP consumer ACKing after transaction commit.
- Test database with a unique constraint preventing duplicates.
- Micrometer/Prometheus measuring processing p95, success/failure, and backlog age.
- Load script ramping arrival rate in controlled steps.

### Test 1 — Idle Baseline

1. Start 2 consumers and confirm subscriptions.
2. Publish zero messages briefly.
3. Observe `consumers=2` and capacity potentially at **100%**.
4. Record business throughput = 0 because there is no traffic.
5. Explain why 100% capacity here **does not prove** peak readiness.

### Test 2 — Load Exceeding Throughput

1. Publish 100 msg/s while the app handles ~50 msg/s.
2. Measure rising `ready`, unacked, capacity, ACK/s, and business commits/s.
3. Estimate backlog growth (~50 msg/s under steady assumptions).
4. Verify oldest pending age increases.
5. Confirm alerts detect "consumers under required capacity."

### Test 3 — Tuning Prefetch

1. Hold consumer count and traffic constant.
2. Test prefetch values 1, 10, and 50 sequentially.
3. Measure throughput, memory, unacked, p99 processing, and redeliveries on restart.
4. Pick a balanced value without allowing consumers to hoard excessive deliveries.
5. Note that prefetch=50 is not automatically better than 10 when DB is the bottleneck.

### Test 4 — Scaling Concurrency

1. Step active consumers from 2 → 4 → 8.
2. Keep traffic, database, and payload profile steady.
3. Record active consumer count, useful throughput, and CPU/DB pool stats.
4. If throughput plateaus while DB latency rises, document the downstream bottleneck.
5. Confirm idempotency, ACK, and DLQ behavior remain intact.

### Test 5 — Single Active Consumer

1. On a dedicated test queue, enable SAC at declaration time.
2. Register 5 consumers.
3. Verify only one consumer shows active and receives deliveries.
4. Scale replicas/pods and verify throughput does not scale linearly.
5. Fail over the active consumer and observe duplicate/redelivery handling.

### Test 6 — Consumer Crash and Redelivery

1. Let a listener receive messages with a defined prefetch.
2. Kill the test consumer before ACK.
3. Confirm unacked messages return to redeliverable state once the connection closes.
4. Restore the consumer and measure duplicate deliveries and drain time.
5. Verify zero duplicate business side effects.

### Test 7 — Downstream DB Bottleneck

1. Cap the database pool or inject controlled slow queries in the lab.
2. Observe consumer capacity fall as prefetch slots fill and unacked grows.
3. Increase consumers within safe limits and measure DB wait/timeouts.
4. Prove "adding consumers does not increase throughput against a shared bottleneck."
5. Restore the DB and time the backlog drain.

### Test 8 — Alert and Telemetry Failure

1. Stop consumers while leaving backlog in the queue: "no consumers" alert must fire.
2. Stop scraping one RabbitMQ node: target-down alert fires without falsely reporting capacity=0.
3. Inject a brief spike shorter than `for`: pager must not fire.
4. Restore metrics and consumers, confirming alerts auto-resolve cleanly.
5. Cross-check dashboard against the business ledger rather than stale metrics.

## 28. Capstone Exercise: Sizing an Order Processing Service

**Requirements:** a system receives an average of 180 events/s, peaking at 300 events/s for 10 minutes. One consumer achieves 30 unique business commits/s under representative load; the DB caps around 250 commits/s; maximum backlog age SLO is 5 minutes.

### Part A — Preliminary Estimation

1. Calculate consumer count for 180/s average at 80% target load.
2. Calculate consumer count for 300/s peak under the same assumption.
3. Compare `N×μ` against the 250/s DB cap.
4. Explain why adding consumers cannot sustain 300/s when the DB caps at 250/s.
5. Over a 600-second peak against a 250/s DB cap, estimate backlog growth of roughly `(300-250)×600=30,000` events assuming steady input and no backpressure.
6. When arrivals drop back to 180/s afterward, maximum net drain is ~70/s; clearing 30,000 events takes ~429 seconds, risking the 5-minute SLO.
7. Propose downstream capacity upgrades, admission control/peak shaping, or architectural adjustments to meet the age SLO.

### Part B — Live Testing

1. Deploy the test queue, consumer, and instrumented DB.
2. Drive 180/s and record `consumers`, `capacity`, ready/unacked, and p95/p99.
3. Drive a 300/s peak for a bounded lab interval.
4. Measure actual throughput and backlog age and compare with estimates.
5. Adjust consumer concurrency/prefetch **one variable at a time**.
6. Compare business commits vs. ACKs and redelivery/DLQ behavior.
7. Write a conclusion identifying whether the limit lies in consumers, broker, or DB, with safe scaling recommendations and risks.

### Part C — Standard Report

The report must include:

- Cluster/queue type specs and registered/active consumer counts.
- Prefetch, ACK mode, container type, pods, and resource requests/limits.
- Incoming rate, delivery rate, ACK rate, and **unique business success**.
- Consumer capacity trend with exact unit (0..1 or %).
- Ready/unacked/backlog age and drain time.
- CPU, heap, DB pool wait, downstream errors, and retries/DLQ.
- Counts of succeeded/duplicate/failed event IDs and recovery behavior.
- Single pod/AZ loss scenario and headroom estimate.
- SLO pass/fail verdict, evidence-backed proposals, and rollback plan.

### Passing Criteria

Learners must **not** merely say "consumer capacity is under 100%, so add consumers." They must use metrics and business evidence to locate bottlenecks, explain when 100% capacity is still insufficient, recognize SAC/prefetch/downstream limits, and choose SLO-driven remediations.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Consumer count = active worker threads | Misestimates concurrency | Distinguish subscriptions/channels/threads |
| Capacity 80% = consumer CPU 80% | Misdiagnosis | Understand it as immediate queue dispatch availability |
| Capacity 100% = optimal performance | May simply be an empty queue | Check traffic, ACKs, and business success |
| Consumers=0 is always an incident | Queue may be intentionally idle | Combine with backlog/SLO |
| 10 consumers means 10 active workers | SAC allows only 1 active | Inspect `active` flag and queue mode |
| Looking only at `messages_ready` | Misses unacked and DLQ | Track Ready + unacked + business ledger |
| High ACK rate = high business throughput | Duplicates/early ACKs hide bugs | Count unique committed IDs |
| High delivery rate = healthy processing | Requeue storms inflate deliveries | Track redeliveries/failures |
| Raising prefetch to add threads | Creates zero concurrency, inflates unacked | Tune consumers/worker pools separately |
| Setting prefetch=0 for all workloads | Memory/in-flight risk | Use finite prefetch sized to load |
| Scaling consumers when DB is congested | Increases lock/connection contention | Fix downstream or apply backpressure |
| Scaling one queue endlessly | Queue leader/broker hits limits | Shard/partition or use streams |
| Hardcoding consumer count from pod count | One pod can open multiple subscriptions | Observe actual registrations |
| Putting RabbitMQ health into app liveness | Broker outage triggers pod restart storms | Keep app liveness lightweight; monitor separately |
| Alerting on low capacity in 1 scrape | Noisy alerts | Use rolling windows + backlog age |
| Scraping cluster-wide per-object metrics every 1s | Heavy broker overhead | Use filtered `/metrics/detailed` |
| Mixing same queue names from two clusters | Corrupted metrics | Attach `cluster`/`vhost` labels |
| Summing queue gauges across nodes when duplicated | Double-counting | Identify owner and deduplicate |
| Ignoring leader migration/stale metrics | Wrong dashboard rates/alerts | Track freshness and ownership-aware rules |
| Swallowing exceptions in listeners | Spring AUTO ACKs falsely | Propagate exceptions and use DLQs |
| Putting message IDs in Prometheus labels | Cardinality explosion | Keep low-cardinality tags |
| Tuning only average processing time | Slow p99 and tail jobs missed | Track percentiles, histograms, backlog age |
| Retrying infinitely to "keep messages" | Redelivery loops and DB overload | Bounded retries, DLQ, backoff |
| Running stress tests against a shared broker | Impacts other services | Use dedicated lab/perf clusters |
| Adding consumers despite business ordering | Breaks per-key ordering | Use SAC or partition by aggregate ID |

## 30. Self-Check Questions

1. What is consumer capacity, and why is it not CPU utilisation?
2. Does 100% capacity on an empty queue prove peak load readiness?
3. When does capacity equal 0?
4. How do consumer count, active consumers, channels, threads, and pods differ?
5. How does Single Active Consumer alter the relationship between consumer count and throughput?
6. How does `messages_ready` differ from `messages_unacknowledged`?
7. Why can `ready=0` with `unacked=10,000` still be an incident?
8. Why must you compare delivery/ACK rates against unique business commit rate?
9. How does prefetch differ from concurrency?
10. How does RabbitMQ `basicQos(10,false)` apply limits per consumer?
11. Why can an overly large prefetch cause trouble when a consumer crashes?
12. Does Spring `AcknowledgeMode.AUTO` mean AMQP `autoAck=true`?
13. When does adding consumers fail to increase throughput?
14. If the database connection pool is already saturated, what should you adjust first?
15. How is a single queue's parallelism constrained on the broker?
16. Why should you monitor oldest pending event age rather than queue depth alone?
17. What does `N≈ceil(λ/(μ×utilisation_target))` express?
18. With λ=240/s, μ=35/s, and 80% target load, roughly how many workers are needed?
19. Why does `/metrics/detailed` require passing `family`?
20. How do `queue_coarse_metrics` and `queue_metrics` differ in collection cost?
21. Which metrics detect no-consumer faults and capacity bottlenecks?
22. Why must you never arbitrarily sum queue gauges from multiple nodes?
23. Why is a `cluster` label needed in Prometheus when managing multiple RabbitMQ clusters?
24. What makes an "under-capacity consumer" alert useful compared to a bare 80% threshold?
25. When should you use DLQ/poison handling instead of raising consumer count?
26. When scaling consumers, what must you verify about ordering and idempotency?
27. How do stream consumer lag metrics differ from queue consumer capacity?
28. When should you choose sharding or streams rather than adding more consumers?
29. Why does a successful retry not prove business exactly-once?
30. What evidence must a capacity report contain for operations teams to trust it?

## 31. Distinguishing Queue Consumer Capacity from Stream Offset Lag

This lesson applies primarily to **RabbitMQ queues with AMQP consumers**. For RabbitMQ Streams/partitioned streams, consumer position/offset, retention, and **offset lag** are the primary progress signals. For example, the RabbitMQ Prometheus exporter provides `rabbitmq_detailed_stream_consumer_max_offset_lag` in the stream consumer metrics family.

Never use an AMQP queue's `consumer capacity` to conclude that a stream consumer is keeping up with the head offset. Depending on protocol and consumer group/offset tracking, inspect ingest rate, committed offsets, stream age, partitions, and business processing.

Even with streams, event IDs and idempotency remain necessary whenever applications retry or execute side effects. Broker/stream offsets do not automatically make business transactions exactly-once.

## 32. Key Takeaways

**Consumer capacity** shows the fraction of time a RabbitMQ queue can **immediately deliver messages to consumers**—not CPU percentage or successfully processed message counts. Capacity is 0 when there are no consumers; with consumers and zero message flow, capacity can be 100%. Always read this metric **alongside registered/active consumers, ready, unacked, incoming rate, delivery/ACK, redelivery, business commit rate, and oldest pending age**.

Consumer count only reflects subscriptions; throughput depends on prefetch, actual concurrency, queue leader, SAC/ordering, and database/API capacity. When capacity falls short, do not scale consumers blindly: **locate the bottleneck, calculate headroom, apply one change at a time, and re-measure against SLO**. Excessive prefetch holds too many unacked deliveries; premature ACKs produce pretty metrics while breaking semantics; and retry loops can inflate delivery rates while business success sits near zero.

Solid observability pairs **RabbitMQ Management/CLI and Prometheus** for queue/cluster metrics with **Micrometer/Actuator** for Java/Spring AMQP outcomes, conditional alerts, and user-impact-driven runbooks. Every conclusion must be backed by traffic, fault model, retention, and **business evidence**—not a single green gauge.

## Official References

- [RabbitMQ — Consumers (Consumer Capacity Metric)](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ Java Client Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP Reference — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP (RabbitMQ)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
