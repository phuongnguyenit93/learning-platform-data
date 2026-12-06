# Rising Redeliveries and Infinite Requeue Loops

## Learning Objectives

After completing this lesson, you will be able to:

1. Accurately explain `delivery`, `redelivery`, `ACK`, `NACK`, `reject`, `requeue`, and `dead-letter`, and distinguish **repeated deliveries** from **repeated business effects**.
2. Recognize a redelivery loop from its symptoms: high `redeliver_rate`, oscillating `messages_ready`, rapidly shifting `messages_unacknowledged`, high processing attempts paired with near-zero business commits.
3. Distinguish **permanent poison messages**, **transient dependency outages**, **consumer crashes/connection losses**, **consumer acknowledgement timeouts**, **Spring default requeuing**, and broken retry/DLX topologies.
4. Understand the exact scope and limits of the `redeliver` flag, `x-delivery-count`, `x-acquired-count`, and `x-death`—especially **how RabbitMQ 4.3 differs from earlier releases** when requeuing via `basic.nack` vs. `basic.reject`.
5. Execute the incident runbook **detect → isolate → protect data → fix root cause → drain backlog → reconcile** without purging or destroying business messages.
6. Implement Java Client and Spring AMQP consumers with **manual/post-commit ACK**, error classification, bounded retries, backoff, and DLQ/parking—without creating infinite loops.
7. Design monitoring using RabbitMQ CLI and Prometheus, along with a test matrix covering poison pills, DB outages, failovers, and idempotency verification.

This lesson belongs to the **Troubleshooting** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module: building asynchronous messaging systems with RabbitMQ, exchanges/queues/bindings/routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, DLX, quorum queues, security, and cluster operations. It focuses on **rising redeliveries and infinite requeue loops**; any resource-mutating commands are strictly for lab environments or approved production change-control.

> **Principle:** Redelivery is normal **at-least-once** behavior, but **ceaselessly climbing redeliveries with near-zero completed business events is an incident**. Never "fix" it by disabling ACKs, setting `autoAck=true`, deleting queues, or flipping `requeue=false` across the board before verifying DLXs—those actions turn a loop into **silent data loss**.

## 1. Anatomy of a Requeue Loop

In AMQP 0-9-1, the broker sends a message to a consumer with a channel-scoped `deliveryTag`. Under manual acknowledgement, the broker holds the delivery in **unacked** until it receives a settlement:

| Consumer Action | Broker Behavior | Can Increase Redeliveries? |
| --- | --- | --- |
| `basicAck(tag,false)` | Settles delivery and removes it from work queue | Not directly |
| `basicNack(tag,false,true)` | Returns delivery to queue; may redeliver immediately | **Yes** |
| `basicReject(tag,true)` | Rejects and **requeues** delivery | **Yes** |
| `basicNack(tag,false,false)` | Does not requeue; dead-letters if DLX exists, otherwise drops | No loop on same queue; verify destination |
| `basicReject(tag,false)` | Rejects without requeue; DLX or drop | No loop on same queue; may enter retry topology |
| Consumer channel/connection closes with unacked | Broker automatically requeues unACKed deliveries | **Yes**, even without calling `nack` |
| `autoAck=true` | Broker treats delivery as done upon sending | Zero redelivery for that delivery, **but risks business loss** |

**Mental trap:** requeuing does not mean the message calmly goes to the tail of a long queue. RabbitMQ can place it right back near the head; if all consumers hit the same failure, the message can be redelivered **immediately**, causing:

~~~mermaid
flowchart LR
    P["Publisher"] --> Q[("orders.work.q")]
    Q --> C["Consumer A"]
    C -->|"DB unavailable"| N["basicNack(requeue=true)"]
    N --> Q
    Q --> C2["Consumer B"]
    C2 -->|"DB still unavailable"| N2["basicReject(requeue=true)"]
    N2 --> Q
~~~

Every receive → fail → requeue → redeliver cycle wastes:

- **Network bandwidth** between broker and consumers.
- **CPU/RAM** for delivery, exception handling, logging, and requeuing.
- **I/O, WAL, and replication** on quorum queues depending on version and requeue path.
- **DB/API capacity** as consumers hammer a failing dependency.
- **Connections/channels** and latency for healthy messages waiting behind the loop.

A queue showing `messages_ready ≈ 0` does not mean work is finished. With high prefetch, messages cycle in `unacked` or bounce rapidly between ready and unacked. Always correlate **ACK rate**, **redelivery rate**, and **business completion rate**.

### 1.1. Numerical Illustration

Suppose a queue holds **100 poison messages**, each received, NACKed, and requeued 50 times per minute:

~~~text
Unique outstanding events        = 100
Redeliveries/min                 ≈ 100 × 50 = 5,000
Redelivery rate                  ≈ 83.3 messages/s
Durable business completions/min = 0
Queue depth                      ≈ 100 (fluctuating ready/unacked)
~~~

A dashboard looking only at queue depth thinks the queue looks tiny, while heavy redelivery traffic burns resources and risks starving healthy events.

### 1.2. Rising Redeliveries Do Not Imply Duplicate Business Commits

A reliable flow looks like this:

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Business DB
    Q->>C: Deliver eventId=evt-42
    C->>DB: Commit idempotent transaction
    DB-->>C: COMMITTED
    Note over C: Connection dies before ACK
    Q->>C: Redelivery evt-42
    C->>DB: Lookup idempotency key
    DB-->>C: Already applied
    C-->>Q: ACK
~~~

The second delivery is **normal when an ACK gets lost**. The system remains safe as long as the consumer detects `eventId` already committed and **skips repeating the side effect**.

## 2. Symptoms and Root Cause Categories

| Category | Common Evidence | Loop Mechanism | What to Inspect |
| --- | --- | --- | --- |
| **Poison/schema** | Same `eventId` fails parsing/validation every delivery | Consumer infinitely requeues permanent errors | Exceptions, `eventId`, `schemaVersion`, `contentType` |
| **Transient dependency failure** | DB/API 5xx, pool timeouts across many events | All consumers immediately requeue while dependency stays down | DB health, HTTP latency, circuit breakers |
| **Consumer crash** | Pod restarts/`OOMKill`, AMQP disconnects | Broker requeues unacked whenever channels close | Restart counts, heap, logs, consumer count |
| **ACK timeout** | `PRECONDITION_FAILED` or timeout logs, closed channels | Unacked requeued when broker closes channel/cancels | Handler duration, `consumer_timeout` |
| **ACK wrong tag/channel** | `unknown delivery tag`, channel exceptions | Channel shuts down, requeuing its unacked batch | ACK call sites, thread/channel ownership |
| **Spring listener error** | Repeated exceptions, `defaultRequeueRejected=true` | Container rejects/nacks with requeue | Listener factory, error handler, advice chain |
| **Retry/DLX cycle** | Growing `x-death`, hopping through retry queues | TTL → DLX loops back into main queue endlessly | DLX topology, TTLs, routing, retry counts |
| **Quorum delivery policy** | Messages hit DLQ at limit, or NACK loop stays unstopped | Limit/`delivery-count` depends on version | RabbitMQ version, `delivery-limit`, reject vs. nack |
| **DB committed, ACK lost** | Redeliveries for events already present in DB | Commit finished before ACK was lost | Durable idempotency ledger |
| **Under-provisioned consumer** | High unacked, growing lag, slow responses | Prefetch/batch/DB saturation causing timeouts | Processing P95/P99, prefetch/concurrency |

**First classification rule:** **Permanent** errors (malformed payload, unsupported schema) cannot be fixed by immediately redelivering the same bytes. **Transient** errors (DB down, rate limits) justify retrying **after a delay**. **Unknown outcomes** (interrupted DB commit or publisher confirm) require **reconciliation**, never blind retries under a new `eventId`.

## 3. Ordered Investigation: From Client to Broker

~~~mermaid
flowchart TD
    START["Alert: rising redeliver rate"] --> Q{"Which queue / vhost?"}
    Q --> R{"Does ACK success rise with deliveries?"}
    R -->|No| E["Capture exceptions, eventId,<br/>consumer restarts, DB status"]
    R -->|Yes| D{"Normal duplicate/requeue<br/>after failover?"}
    D -->|Yes| OBS["Verify idempotency and SLOs"]
    D -->|No| E
    E --> T{"Permanent or transient?"}
    T -->|Permanent| PARK["Quarantine/parking via DLX<br/>stop requeuing"]
    T -->|Transient| DELAY["Backoff/bounded retry;<br/>no infinite immediate requeue"]
    E --> CH{"Channel/ACK timeout?<br/>Restart/OOM?"}
    CH -->|Yes| FIX["Fix ACK lifecycle, prefetch,<br/>resources/processing time"]
    PARK --> AUDIT["Reconcile eventId and business outcomes"]
    DELAY --> AUDIT
    FIX --> AUDIT
~~~

### 3.1. Read-Only Queue Inspection

~~~bash
# Example vhost /orders; read-only commands.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_local_alarms

rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_consumers -p /orders
rabbitmqctl list_connections name state channels
rabbitmqctl list_policies -p /orders
~~~

If the queue is quorum:

~~~bash
rabbitmq-queues quorum_status -p /orders orders.work.q
~~~

Verify type, leader/members, and majority: missing quorum members or disk alarms can disconnect consumers and spark redelivery chains. Still, **never jump to blaming Raft** when app logs show DB timeouts.

In Kubernetes/container clusters, gather **time-aligned** evidence: RabbitMQ node logs, app logs, pod restarts, disconnect reasons, and broker/consumer metrics. Include UTC timestamps and `eventId` so you don't conflate two unrelated errors hours apart.

### 3.2. Client-Side Checklist

1. How many `@RabbitListener` or Java consumer instances listen to this queue?
2. Is it `autoAck` or manual ACK? Could Spring `AcknowledgeMode.AUTO` be confused with protocol no-ack?
3. Does the consumer catch every exception and issue `basicNack(requeue=true)`?
4. Does throwing from the handler trigger default container requeue or `ImmediateRequeueAmqpException`?
5. Does the consumer **commit DB before ACKing** and handle duplicate deliveries idempotently?
6. Are handlers exceeding `consumer_timeout` (slow loads, GC, DB locks) or ACKing on the wrong channel?
7. What are the real prefetch and concurrency values? One crashing consumer can requeue a **large batch** of unacked work.
8. Are bounded retries, DLX/parking, alerts, and controlled replay mechanisms configured?

### 3.3. Recommended Structured Log Record

~~~json
{
  "eventId": "evt-43",
  "queue": "orders.work.q",
  "outcome": "RETRY_SCHEDULED",
  "errorClass": "DOWNSTREAM_TIMEOUT",
  "redelivered": true,
  "deliveryCount": 3,
  "consumerInstance": "orders-worker-2",
  "retryPath": "quorum-native-delayed",
  "occurredAtUtc": "2026-11-28T07:20:00Z"
}
~~~

`deliveryCount` above reflects **broker/header values when present** or a well-defined external ledger—never a local variable reset per callback. Never log full bodies containing PII or secrets, and never attach `eventId` as a Prometheus label; rely on logs/traces and a durable audit ledger.

## 4. Separating `redeliver`, `x-delivery-count`, `x-acquired-count`, and `x-death`

This is the most frequent source of misdiagnosis: **all four signals mean different things**, and counting rules changed across RabbitMQ versions.

### 4.1. The `redeliver` Flag Is Not an Attempt Counter

Java Client:

~~~java
boolean redelivered =
    delivery.getEnvelope().isRedeliver();
~~~

`redeliver=true` only tells you the broker knows this message **was previously delivered**; it reveals nothing about attempt count, cause, or whether business state committed. Likewise, `redeliver=false` does not prove `eventId` never caused side effects: an app could **publish a fresh message** carrying the same `eventId`, or another queue may already have processed it.

### 4.2. Quorum Queue Delivery Limit: Two Eras

| RabbitMQ Version | Quorum `delivery-limit` | `basic.reject(tag,true)` | `basic.nack(tag,false,true)` |
| --- | --- | --- | --- |
| 3.x | Usually unlimited by default | Requeues; loop risk | Requeues; loop risk |
| 4.0–4.2 | Default **20** | Can increment tracked unsuccessful deliveries | Could count toward limit under earlier semantics |
| **4.3+** | Default **20**, governed by `delivery-count` | **Increments** failed delivery count on requeue | **Does not increment** failed delivery count; only increments acquired count |

**Major consequence on RabbitMQ 4.3+:**

~~~text
Repeated basic.nack(tag, false, true):
  x-acquired-count increases
  x-delivery-count does NOT increase from this NACK
  => delivery-limit = 20 WILL NOT break a NACK-only loop

Repeated basic.reject(tag, true) on failures:
  x-acquired-count increases
  x-delivery-count increases
  => delivery-limit can move message to DLX or drop it
~~~

When a client crashes or drops its connection while holding **unacked** messages, RabbitMQ 4.3 treats it as a failed delivery and increments `delivery-count`. Conversely, returns like `basic.nack` or consumer acknowledgement timeouts may not increment the failed count in 4.3. **Never rely on "default 20 stops every loop."**

See RabbitMQ 4.3 docs for exact tables: [Quorum Queues – Repeatedly Requeued Deliveries](https://www.rabbitmq.com/docs/4.3/quorum-queues), [Negative Acknowledgements](https://www.rabbitmq.com/docs/nack), [Limits and Timeouts](https://www.rabbitmq.com/docs/limits).

### 4.3. Meanings of `x-delivery-count` and `x-acquired-count`

| Header | Scope | What to Use It For | What Not to Use It For |
| --- | --- | --- | --- |
| `x-delivery-count` | Quorum queue redeliveries | Counting unsuccessful deliveries per version rules; basis of 4.3+ delivery limit | Never replaces an app retry budget across every topology |
| `x-acquired-count` | Quorum queues 4.3+ | Total times consumer acquired the message, including returns not marked failed | Does not equal business error count |
| `x-death` | Broker dead-lettering across queues | Queue/reason/count history when message **traversed a DLX** | Does not count `basicNack(requeue=true)` cycles inside one queue |
| `redeliver` flag | Current AMQP delivery | Whether the broker previously delivered this message | Gives no count, reason, or business commit status |

A message sitting in a DLQ may carry history like:

~~~text
x-first-death-queue       = orders.work.q
x-first-death-reason      = rejected
x-last-death-queue        = orders.retry.q
x-last-death-reason       = expired
x-death entries           = grouped by queue/reason with count
~~~

`x-first-death-*`/`x-last-death-*` are helpful hints rather than a universal retry counter; if an app **republishes** a new message or bounces across queues, history can reset or shift. RabbitMQ also aggregates `x-death` entries sharing the same queue and reason. Never treat `x-death[0].count` as an immutable business attempt counter across all topologies.

### 4.4. Reading Headers Safely in Java

~~~java
import com.rabbitmq.client.Delivery;
import java.util.Map;

public final class DeliveryDiagnostics {
    public static String describe(Delivery delivery) {
        Map<String, Object> headers =
            delivery.getProperties().getHeaders();
        Object failed = headers == null ? null
            : headers.get("x-delivery-count");
        Object acquired = headers == null ? null
            : headers.get("x-acquired-count");
        Object dead = headers == null ? null
            : headers.get("x-death");

        return "redeliver="
            + delivery.getEnvelope().isRedeliver()
            + ", failedCount=" + safeNumber(failed)
            + ", acquiredCount=" + safeNumber(acquired)
            + ", hasXDeath=" + (dead != null);
    }

    private static String safeNumber(Object value) {
        return value instanceof Number n
            ? Long.toString(n.longValue()) : "unknown";
    }
}
~~~

Never dump raw `x-death` structures or message bodies directly into production logs; they can be large or sensitive. A missing header means **no reliable count is available** (or the queue type/version doesn't emit it)—never fill in `0` and use it to decide whether to drop a message.

### 4.5. Never Disable `delivery-limit` to Hide Symptoms

On RabbitMQ 4.x, `delivery-limit=-1` can be configured on quorum queues, but doing so **never fixes consumer bugs**—it merely tears down the final guardrail against poison messages. Conversely, keeping a limit **without a properly configured DLX/parking queue** lets RabbitMQ drop messages once the limit hits.

**Recommendation:** keep a business-aligned limit with a verified DLX routing to durable parking, plus delayed retries and bounded application budgets—especially on 4.3+ clients calling `basic.nack`.

## 5. Measuring Loops Accurately in Prometheus

The `rabbitmq_prometheus` plugin exposes broker metrics. The most useful counters live in the `queue_delivery_metrics` family under `/metrics/detailed`; not every setup exposes them on aggregate `/metrics`.

~~~bash
# Only on managed/authorized clusters:
rabbitmq-plugins enable rabbitmq_prometheus
~~~

Key series:

| Metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Cumulative redeliveries on the queue |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Cumulative deliveries sent in manual-ACK mode |
| `rabbitmq_detailed_queue_messages_acked_total` | Cumulative deliveries ACKed by consumers |
| `rabbitmq_detailed_queue_messages_ready` | Messages awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Delivered messages awaiting ACK |
| `rabbitmq_detailed_queue_messages` | Ready + unacked |

**Caution:** Metrics carry `vhost`, `queue`, and scrape-pipeline labels. Check your actual exporter output before alerting; scraping the same queue from multiple nodes or clusters without proper filtering causes double-counting.

### 5.1. PromQL: Redelivery Rate

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

Matching ACK rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

### 5.2. Plotting Ready and Unacked Together

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="orders.work.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="orders.work.q"
}
~~~

**Joint interpretation:**

| Redeliveries | ACKs | Ready / Unacked | Primary Interpretation |
| --- | --- | --- | --- |
| High | Near 0 | Fluctuates in same range | Poison pill or dependency-failure loop |
| High | High | Queue draining | Consumers retrying yet progressing; watch duplicate load |
| Moderate | Near 0 | High Unacked then channel restart | Consumer crashes / ACK timeouts |
| Low | Low | Ready climbing steadily | Absent consumers, rising ingress, or blocked queue |
| Low | High | Queue draining steadily | Normal drain (still verify business correctness) |

### 5.3. Defining a Loop Alert Window

Sample alert logic in a template environment:

~~~text
5m Redelivery rate      > 100/s
5m ACK success rate     < 10/s
Condition sustained     >= 5 minutes
AND active consumers present

=> Alert: possible requeue loop
~~~

Thresholds above are **illustrative** and depend on baselines and SLAs; no single redelivery/s threshold fits every RabbitMQ cluster. During rolling restarts or failovers, redelivery rates briefly rise while **event IDs still complete**. Also monitor:

- Consumer error/restart rates, timeouts, OOMs/GC pauses.
- Retry/DLQ depth and oldest outstanding message age.
- Application durable completion rate per unique `eventId`.
- Quorum queue leadership, disk/memory alarms, and node load.
- Business DB/API latency and circuit breaker states.

**Never treat consumer `deliver rate` as business throughput.** One poison message redelivered 10,000 times generates high deliver rates with zero business completions.

## 6. Incident Runbook When Redeliveries Spike

The goal of incident response is to **stop burning resources and protect data**, then cure the root cause—never to flatten the redelivery chart by deleting failing messages.

### Phase R0 — Confirm the Incident

1. Record start time, cluster, vhost, queue, node, consumer service, and broker version.
2. Measure 1m and 5m redelivery/ACK rates vs. pre-deploy baseline.
3. Inspect ready, unacked, consumer counts, and **business completion rate**—not queue depth alone.
4. Check recent deploys (new schemas, retry/error-handler edits), DB outages, or pod restarts.
5. Scope impact: cluster-wide traffic, a single queue, or a single `eventId`.

### Phase R1 — Protect Broker and Data

- **Stop wasteful immediate retries:** pause or scale down **only the failing consumer group** per runbook and authorization; throttle upstream intake if an approved backpressure path exists.
- Accept that closing consumer channels triggers **one requeue** of in-flight unacked deliveries, briefly raising Ready. Never run `purge` to wipe it out.
- If downstream DB/API is down, trip circuit breakers / stop hammering the dependency instead of generating 500 pointless errors/s.
- Keep publishers using **confirms/outbox**; when throttling, persist events durably at the source rather than dropping publishes silently.
- Watch disk/memory alarms, remaining disk headroom, and DLQ/parking growth; **never lower `disk_free_limit` near 0** just to keep running.
- Capture affected **`eventId`s**, sample traces, and DLX status for post-fix reconciliation.

**Define circuit-break criteria:** for instance, if 5m redeliveries stay above threshold with ACKs/completions near 0 for 5 minutes, pause those consumers rather than letting a retry loop drive the cluster unhealthy. Pausing is temporary containment, **never a root-cause fix**.

### Phase R2 — Identify Root Cause Branch

| Evidence | Investigation Branch | Priority Action |
| --- | --- | --- |
| Same `eventId` repeatedly throws `JSON/validation` | Permanent poison | Reject without requeue **once DLX/parking is verified**; audit it |
| Many `eventId`s hit identical DB timeouts | Transient shared dependency | Fix DB/pool, add circuit breaker, retry **with delay** |
| Rising OOM / restart counts | Consumer crashes | Lower prefetch/batch size; fix memory leaks/heap, ensure idempotency |
| `unknown delivery tag` | Wrong channel/tag ACK or double ACK | Fix settlement ownership, eliminate duplicate ACKs |
| Channel closes on ACK timeout | Handler blocked too long | Slim processing/batching, adjust policies, ensure safe async |
| Rising `x-death` via retry queue | DLX/TTL cycle | Enforce per-`eventId` retry cap, fix routing |
| `x-delivery-count` nearing limit | Quorum poison handling | Verify `delivery-limit` + destination DLX |
| RabbitMQ 4.3, repeated `basic.nack(requeue=true)` | Limit doesn't auto-increment | Use `reject` for failures or delayed retry / app retry budget |

### Phase R3 — Roll Out Safe Fixes

1. Verify the **target DLX exists**, bindings match, and destination queues are durable/HA with disk headroom.
2. Perform a **controlled rollout** of the fixed consumer: accurate exception classification, post-commit ACKs, bounded retry/backoff.
3. Send canary synthetic messages to verify happy path, transient retry, and poison parking; never inject tests onto shared business queues unless synthetic mode is supported.
4. Once consumers handle exceptions properly, gradually restore consumer instances and intake.
5. Watch redeliveries drop, ACKs/business completions climb, and DLQ depth stay expected.

### Phase R4 — Drain Backlog and Reconcile

Let:

- `B_0`: backlog of incomplete business events at recovery start.
- `λ`: rate of new events entering the queue.
- `μ_success`: rate of **successful business completions per unique `eventId`**.

Theoretical drain time assuming roughly steady rates:

\[
T_{\text{drain}} \approx
\frac{B_0}{\mu_{\text{success}}-\lambda}
\quad \text{when } \mu_{\text{success}}>\lambda
\]

Example: 80,000-event backlog, producers sending 400/s, consumers completing 900/s:

~~~text
Net successful drain rate = 900 - 400 = 500 unique events/s
Drain estimate            = 80,000 / 500 = 160 seconds
~~~

This is an **estimate** omitting poison retries, DB saturation, DLQs, and ACK overhead. If `μ_success ≤ λ`, current capacity cannot drain the backlog; expand headroom or throttle ingress.

Reconciliation:

~~~text
S = set of eventIds confirmed by broker at producer
C = set of eventIds durably COMMITTED in business DB
P = set of eventIds safely pending/retrying/parked
F = set of eventIds in approved terminal failures

At a declared cutoff:
S must be a subset of (C ∪ P ∪ F)
~~~

**Never check only `messages_ready`:** messages may sit in retry/DLQ queues, have expired/overflowed, have been ACKed before commit, or been processed twice. Critical workflows require outbox/inbox reconciliation and a report of missing/unknown event IDs.

### Phase R5 — Post-Incident

- Document root cause: permanent poison pill, downstream outage, requeue policy, or crash/ACK timeout.
- Update default policies and anti-loop tests for new queues/consumers.
- Alert on redelivery ratios, ACK/completion rates, oldest outstanding age, DLQ depth, and pod restarts.
- Test failovers, DB outages, and poison messages in staging—never fault-inject production to re-trigger incidents.
- Maintain a **parking replay runbook** enforcing schema versions, idempotency, and approval; never dump an entire DLQ back onto the main queue during peak hours.

## 7. Choosing the Right Error Strategy: Not Every Error Should Requeue

| Error Type | Worth Immediate Retry? | Appropriate Action | Reason |
| --- | --- | --- | --- |
| Unparseable JSON, missing mandatory field | **No** | Parking / DLQ via reject `requeue=false` | Payload will not heal itself |
| Unsupported event schema version | Usually no | Park and alert compatible consumer deploy needed | Immediate retry just repeats parse errors |
| Brief DB connection timeout | Yes, **after delay** | Circuit breaker + bounded/backoff retry | Eases pressure while dependency recovers |
| External API 429 / rate limit | Not immediately | Delay via `Retry-After`/backoff, bounded attempts | Avoids retry storms |
| Consumer pod OOM / channel close | Not always message's fault | Fix memory/prefetch, restart, rely on idempotency | Automatic unacked requeue is a side effect |
| DB committed, ACK lost | Needs **dedup** on redelivery | ACK after checking durable ledger | Prevents duplicate side effects |
| Disk alarm / lost quorum majority | No | Restore broker health/majority | Consumer retries worsen cluster stress |
| Producer missed confirm | Unknown | Outbox + retry with same `eventId`, mandatory/confirm | Never mint a new business ID |
| Retry queue target missing | No | Fix DLX/binding before rejecting messages | Reject without requeue risks dropping data |

### 7.1. Three Retry Tiers with Distinct Purposes

~~~mermaid
flowchart LR
    IN["Delivery"] --> APP{"App processing"}
    APP -->|Success| ACK["ACK after commit"]
    APP -->|"Short transient"| LOCAL["Bounded in-process retry<br/>e.g. 2–3 tries"]
    LOCAL -->|Success| ACK
    LOCAL -->|Still failing| BROKER["Broker delayed retry<br/>or parking"]
    APP -->|Permanent| PARK["Parking/DLQ"]
    BROKER -->|Due for retry| APP
    BROKER -->|Attempts exhausted| PARK
~~~

- **In-process retry:** keeps the delivery unacked inside the handler; suited only for ultra-brief glitches with **bounded attempts/duration**. Long sleeps pin channels unacked and risk consumer ACK timeouts.
- **Broker retry:** frees consumers from sleeping for minutes while tracking clear delays/budgets. RabbitMQ 4.3+ offers **native delayed retries for quorum queues**; older versions use TTL+DLX or confirmed app republishes.
- **Parking/DLQ:** stores unprocessable events with an owner, reason, alert, retention, and manual replay path. It is never a trash can to purge every deployment.

### 7.2. Never Use `Thread.sleep` + `requeue=true` as "Backoff"

~~~java
// ANTI-PATTERN: do not use in production.
try {
    process(message);
    channel.basicAck(tag, false);
} catch (Exception e) {
    Thread.sleep(1000); // pins unacked and occupies consumer thread
    channel.basicNack(tag, false, true);
}
~~~

If 1,000 consumers sleep and requeue simultaneously, backlogs freeze, large Unacked pools build up, and everything requeues in lockstep every second. Long sleeps also trip consumer acknowledgement timeouts, closing channels and requeuing **every unacked delivery** on them. Use brief bounded local retries or broker-side delayed retries.

### 7.3. Exponential Backoff with Jitter and Retry Budgets

A retry policy can use:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1}) + J_n
\]

where `J_n` is bounded random jitter preventing thundering herds while honoring SLO/retention limits—for example 1s, 2s, 4s, 8s (max), stopping after **4 retry attempts** before parking.

**Never reset attempt counts** when republishing across exchanges/queues. With TTL+DLX topologies, `x-death` records broker dead-lettering history, though applications still need **a durable retry ledger/header** for business budgets; when republishing, establish clear ownership of attempt tracking and a single source of truth.

### 7.4. Stopping Endless TTL + DLX Cycles

~~~mermaid
flowchart LR
    MAIN[("orders.work.q")] -->|NACK requeue=false| DLX{"orders.retry.x"}
    DLX --> RETRY[("orders.retry.5s.q<br/>TTL 5s")]
    RETRY -->|expired via DLX| BACK{"orders.main.x"}
    BACK --> MAIN
    MAIN -->|permanent/max budget| PARK[("orders.parking.q")]
~~~

This works well on older RabbitMQ versions, **yet without a consumer-enforced retry ceiling**, this exact diagram becomes an **infinite loop**. RabbitMQ's built-in dead-letter cycle detection drops certain **non-rejected** automatic loops; never mistake it for a business retry budget. Whenever rejection → TTL loops occur, enforce explicit attempt counters and a reliable parking branch.

**Caution:** default dead-lettering can be at-most-once depending on destination confirmations; a broken DLX route can lose messages. On quorum queues, evaluate `dead-letter-strategy=at-least-once` and version prerequisites if stricter guarantees are needed—and pair it with quotas, disk reserves, and destination idempotency since at-least-once can emit duplicates.

## 8. Quorum Queues 4.3+: Native Delayed Retry and Delivery Limits

Starting in RabbitMQ **4.3**, quorum queues provide **native delayed retry**, letting consumers return deliveries while the broker holds them delayed until the next attempt—eliminating extra TTL queues in many retry flows. It is **disabled by default**.

### 8.1. Explicit Lab Policy Configuration

Assuming the topology below is **pre-provisioned** by an account with `configure` permissions in vhost `/orders-lab`:

~~~mermaid
flowchart LR
    P["Persistent publisher"] --> X{"orders.work.x"}
    X --> Q[("orders.work.q<br/>quorum + delayed retry")]
    Q --> C["Manual ACK consumer"]
    C -->|"basicReject(requeue=true), transient"| Q
    C -->|"basicReject(requeue=false), permanent"| DLX{"orders.parking.x"}
    Q -->|"delivery-limit exceeded"| DLX
    DLX --> PARK[("orders.parking.q<br/>durable")]
~~~

Applying the policy in the lab:

~~~bash
# Strictly on authorized LAB vhost; do not mutate production unapproved.
# This regex matches one exact queue name.
rabbitmqctl set_policy -p /orders-lab \
  orders-loop-guard '^orders\.work\.q$' \
  '{"delivery-limit":5,"delayed-retry-type":"all","delayed-retry-min":2000,"delayed-retry-max":30000,"dead-letter-exchange":"orders.parking.x","dead-letter-routing-key":"orders.parking"}' \
  --priority 20 --apply-to quorum_queues

# Inspect policy and target queue; never assume success silently:
rabbitmqctl list_policies -p /orders-lab
rabbitmqctl list_queues -p /orders-lab \
  name type messages_ready messages_unacknowledged
rabbitmq-queues quorum_status -p /orders-lab orders.work.q
~~~

**Mandatory prerequisite:** exchange `orders.parking.x`, queue `orders.parking.q`, and the binding for routing key `orders.parking` must already exist. Policies do not create them; without a valid DLX route, rejected messages **will not reach parking**.

Settings breakdown:

| Policy Key | Lab Value | Effect |
| --- | --- | --- |
| `delivery-limit` | 5 | Caps **failed deliveries** on quorum queues per 4.3+ semantics |
| `delayed-retry-type` | `all` | Delays both returned/nacked and failed/rejected requeues |
| `delayed-retry-min` | 2000 ms | Minimum retry delay |
| `delayed-retry-max` | 30000 ms | Maximum retry delay |
| `dead-letter-exchange` | `orders.parking.x` | Target exchange for parked messages |
| `dead-letter-routing-key` | `orders.parking` | Routing key for parking queue |

Native delay grows **linearly** with delivery count (clamped by min/max), **not exponential backoff with jitter**. Because `basic.nack` on 4.3+ does not raise failed delivery count, delays may remain stuck at the minimum repeatedly; **call `basic.reject(requeue=true)` when recording failures** or maintain an application retry ledger/budget.

Never set `delivery-limit=-1` to bypass loops. Never widen `--apply-to quorum_queues` with a catch-all regex in production without impact review, as it affects unrelated queues.

### 8.2. Broker-Delayed Retry Does Not Guarantee End-to-End Retry Semantics

You still need:

1. **Retryable error classification**—return deliveries only when dependencies can recover.
2. Stable `messageId`/`eventId` and persistent delivery mode when reliability matters.
3. Consumer **post-commit ACKs** and duplicate-safe idempotency.
4. Monitored **DLX/parking** queues with retention when `delivery-limit` trips.
5. Alerts when parking grows or oldest event age breaches SLAs.
6. Testing on your exact RabbitMQ minor release: 4.2 vs. 4.3 handle NACK delivery-counting differently.

### 8.3. Extra Conditions for At-Least-Once Dead-Lettering

When parking must survive temporary DLX target outages, source quorum queues can enable `dead-letter-strategy=at-least-once` (version permitting). That requires:

- Using `overflow=reject-publish` instead of `drop-head`.
- Active `dead-letter-exchange` and verified target queues.
- Verifying required cluster feature flags for your version.
- Disk/memory headroom for **pending dead-letter messages retained on the source** while targets fail to confirm.
- Destination idempotency because target queues may **receive duplicates**.
- **Never switching back to `at-most-once`/`drop-head` while pending messages remain** without assessing data loss.

Policy extension illustration **showing configuration keys only** (do not merge blindly without review):

~~~json
{
  "delivery-limit": 5,
  "dead-letter-strategy": "at-least-once",
  "overflow": "reject-publish",
  "dead-letter-exchange": "orders.parking.x",
  "dead-letter-routing-key": "orders.parking",
  "delayed-retry-type": "all",
  "delayed-retry-min": 2000,
  "delayed-retry-max": 30000
}
~~~

With `reject-publish` on a full queue, publishers must handle **publish NACKs/returns**, not assume sends succeeded—a separate failure path from consumer `basic.reject`.

## 9. Pre-4.3 RabbitMQ and Classic Queues: System-Designed Stop Conditions

RabbitMQ 3.13 and classic queues lack QQ 4.3+'s native delayed retry and delivery-limit semantics. Without explicit design, NACK/requeue loops run forever. Three common patterns:

| Approach | Strengths | Pitfalls to Guard Against |
| --- | --- | --- |
| Bounded Spring Retry **inside listener** → reject `requeue=false` → DLX | Relatively simple; message stays in queue until decided | In-process sleeps hold unacked, risking latency/timeouts |
| TTL + DLX retry **with attempt budget** | Frees consumer threads across long delays; works across versions | Infinite cycle if source/return lacks a hard stop condition |
| Republish to retry exchange with **publisher confirms**, then ACK source | Full control over exponential backoff, jitter, and caps | Must **confirm destination before ACKing source**, handling `UNKNOWN`/duplicates |

### 9.1. Bounded Retry Topology

Example progression:

~~~text
attempt 1: main queue -> transient error -> retry.1s queue
attempt 2: main queue -> transient error -> retry.5s queue
attempt 3: main queue -> transient error -> retry.30s queue
attempt 4: still failing -> parking queue
~~~

With delayed TTL queues, each tier uses TTL + DLX pointing back to main; the app must track the current attempt so failures route to the **next retry tier** or parking. Never point main's `x-dead-letter-exchange` blindly into a self-looping TTL queue without counting attempts.

Model retry budgets as a **state machine**:

~~~mermaid
stateDiagram-v2
    [*] --> FIRST
    FIRST --> DONE: commit OK
    FIRST --> RETRY1: transient failure
    RETRY1 --> DONE: commit OK
    RETRY1 --> RETRY2: transient failure
    RETRY2 --> DONE: commit OK
    RETRY2 --> RETRY3: transient failure
    RETRY3 --> DONE: commit OK
    RETRY3 --> PARKED: exhausted
    FIRST --> PARKED: permanent
    RETRY1 --> PARKED: permanent
    RETRY2 --> PARKED: permanent
    DONE --> [*]
    PARKED --> [*]
~~~

### 9.2. Never Track Attempts in a Local Java Variable

~~~java
// WRONG: counter resets on every redelivery.
public void onDelivery(byte[] body) {
    int attempts = 0;
    attempts++;
    // Next delivery resets attempts back to 1.
}
~~~

Reliable alternatives:

- **Broker delivery metadata** once semantics and reset behavior are verified for your queue type/version.
- **Durable DB ledger** keyed by `eventId` with concurrency-safe upserts enforced against business retry budgets.
- **Propagated attempt headers** across republishes only when every worker honors the contract with confirms; never trust mutable client headers alone to authorize dropping critical events.

For stateful Spring Retry, a stable `messageId` is essential to correlate messages across redeliveries; omitting IDs causes special fallback handling or consumer errors.

### 9.3. Never ACK Source Before Confirming Retry Republish

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant SRC as Source queue
    participant DST as Retry queue
    SRC->>C: Deliver evt-9
    C->>DST: Republish with same eventId
    DST-->>C: Confirm ACK
    C-->>SRC: ACK old delivery
    Note over C,DST: Lost source ACK risks duplicates; requires dedup
~~~

ACKing source *before* republishing risks **losing work** on mid-flight crashes. Republishing with confirm *before* ACKing source risks **duplicates** on crash—the safer choice in at-least-once systems when paired with **idempotent business effects**. Spring AMQP provides `RepublishMessageRecovererWithConfirms` to wait for confirms on republish; still handle mandatory returns and proper routing.

**Beware accidental DLX loops**: auto-dead-lettering every failure without a budget lets messages cycle endlessly across queues even while per-queue `redeliver` rates look small.

## 10. Java Client 5.x: Bounded Error Handling on Quorum Queues 4.3+

Example targeting **RabbitMQ 4.3+** with Section 8's pre-provisioned topology and policy. The consumer uses manual ACK: permanent errors reject **without requeue** straight to parking, while transient errors call `basicReject(requeue=true)` to engage **native delayed retry and increment failed delivery count**. This pattern is **specific to quorum queues 4.3+**—never copy it onto classic queues expecting delivery limits.

### 10.1. Java Class for Canary / Diagnostics

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class BoundedQuorumConsumer {
    private static final String QUEUE = "orders.work.q";

    static class PermanentPayloadException
            extends RuntimeException {
        PermanentPayloadException(String message) {
            super(message);
        }
    }

    static class TransientDownstreamException
            extends RuntimeException {
        TransientDownstreamException(String message) {
            super(message);
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    // DEMO: replace with a durable idempotent DB transaction in production.
    static void applyOnce(String eventId, byte[] bytes) {
        String body = new String(bytes, StandardCharsets.UTF_8);
        if ("POISON".equals(body)) {
            throw new PermanentPayloadException(
                "Cannot parse/validate event");
        }
        if ("DB_DOWN".equals(body)) {
            throw new TransientDownstreamException(
                "Database temporarily unavailable");
        }

        // Simulated success; NO real DB COMMIT occurs in this lab.
        System.out.println("DEMO processed eventId=" + eventId);
    }

    static String diagnostic(Delivery delivery) {
        Map<String, Object> h =
            delivery.getProperties().getHeaders();
        Object failures =
            h == null ? null : h.get("x-delivery-count");
        Object acquired =
            h == null ? null : h.get("x-acquired-count");
        return "redeliver=" + delivery.getEnvelope().isRedeliver()
            + " failedCount=" + failures
            + " acquiredCount=" + acquired;
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_LAB_AMQP_URI");
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        f.setConnectionTimeout(5_000);
        f.setAutomaticRecoveryEnabled(false);
        if (uri.startsWith("amqps://")) {
            f.enableHostnameVerification();
        }

        try (Connection connection =
                 f.newConnection("bounded-quorum-consumer");
             Channel ch = connection.createChannel()) {

            ch.queueDeclarePassive(QUEUE);
            ch.basicQos(20);

            DeliverCallback callback = (tag, delivery) -> {
                long deliveryTag =
                    delivery.getEnvelope().getDeliveryTag();
                String eventId =
                    delivery.getProperties().getMessageId();

                try {
                    if (eventId == null || eventId.isBlank()) {
                        throw new PermanentPayloadException(
                            "Missing eventId");
                    }
                    applyOnce(eventId, delivery.getBody());
                    // Production: applyOnce COMMITs before ACK.
                    ch.basicAck(deliveryTag, false);
                } catch (PermanentPayloadException e) {
                    // DLX/parking verified during preflight.
                    System.err.println(
                        "PARK eventId=" + eventId + " "
                            + diagnostic(delivery));
                    ch.basicReject(deliveryTag, false);
                } catch (TransientDownstreamException e) {
                    // QQ 4.3+ with native delayed retry policy:
                    // reject(requeue=true) INCREMENTS failed count.
                    // NEVER replace with nack(requeue=true) if
                    // relying on delivery-limit to stop poison loops.
                    System.err.println(
                        "RETRY eventId=" + eventId + " "
                            + diagnostic(delivery));
                    ch.basicReject(deliveryTag, true);
                } catch (RuntimeException e) {
                    // Unclassified error: safely route to parking.
                    // Never swallow errors and ACK as "success".
                    System.err.println(
                        "UNEXPECTED -> PARK eventId=" + eventId);
                    ch.basicReject(deliveryTag, false);
                }
            };

            ch.basicConsume(
                QUEUE, false, callback, tag -> {});

            // Keep lab consumer running for 60 seconds only.
            TimeUnit.SECONDS.sleep(60);
        }
    }
}
~~~

**Explanation:**

- `basicConsume(..., false, ...)` enables **manual acknowledgement**.
- `basicQos(20)` caps unacked in-flight messages so a crash doesn't requeue thousands.
- `basicAck` executes strictly after `applyOnce` succeeds; replace the stub with a real transaction in production.
- `basicReject(tag, true)` increments failed count in quorum 4.3+, pairing with delayed retry to prevent immediate tight loops.
- `basicReject(tag, false)` is safe **only after verifying DLX/parking**; without a DLX, messages can vanish from the main queue.
- Never ACK/reject the same tag twice or ACK across channels.
- `setAutomaticRecoveryEnabled(false)` keeps the lab run deterministic; production requires deliberate reconnect, idempotency, and lifecycle management.

**Never infer retry count solely from `redeliver=true`.** `x-delivery-count` and `x-acquired-count` may be absent depending on queue type, delivery phase, and broker version. Treat them as debug telemetry while enforcing stop rules via **verified broker policies and business state**.

### 10.2. Producer Generating Three Test Cases

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class RequeueLoopLabPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RMQ_LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing lab AMQP URI");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        if (uri.startsWith("amqps://")) {
            f.enableHostnameVerification();
        }
        try (Connection connection =
                 f.newConnection("requeue-loop-lab-producer");
             Channel ch = connection.createChannel()) {
            AtomicInteger returns = new AtomicInteger();
            ch.confirmSelect();
            ch.addReturnListener(message -> returns.incrementAndGet());

            for (String body : new String[]{
                    "OK", "DB_DOWN", "POISON"}) {
                String eventId = UUID.randomUUID().toString();
                AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .correlationId(eventId)
                        .contentType("text/plain")
                        .deliveryMode(2)
                        .build();

                ch.basicPublish(
                    "orders.work.x",
                    "orders.work",
                    true, properties,
                    body.getBytes(StandardCharsets.UTF_8));
                System.out.printf(
                    "published %s eventId=%s%n", body, eventId);
            }

            ch.waitForConfirmsOrDie(10_000);
            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable test messages: " + returns.get());
            }
        }
    }
}
~~~

Lab prerequisites: direct exchange `orders.work.x` bound to `orders.work.q` via key `orders.work`. Adjust preflight checks for topic/fanout setups—**never bypass real routing with the default exchange and call the test valid**. `mandatory=true` + return listeners catch unroutable messages even when confirmed ACK.

### 10.3. Expected Test Results

| Body | Consumer Handling | Message Outcome |
| --- | --- | --- |
| `OK` | Stub succeeds, ACK | Leaves work queue |
| `DB_DOWN` | Transient error; reject+requeue native delay | Moves to **parking** after exceeding limit if DLX is intact |
| `POISON` | Permanent error | Reject `requeue=false`, **parks immediately** if DLX is intact |

Never configure `delivery-limit=5` and blindly assert **exactly 6 deliveries** across all broker versions/edge cases. Observe actual failed counts and queue destinations since limits interact with requeue evaluation and channel failures. Use unique lab `messageId`s for traceability.

### 10.4. Inspecting the Parking Queue Without Destroying Data

~~~bash
rabbitmqctl list_queues -p /orders-lab \
  name type messages_ready messages_unacknowledged consumers
~~~

**Never use `rabbitmqctl purge_queue` or Management UI Get Messages with default auto-ACK** on a parking queue holding investigative events. Use dashboards, a **dedicated diagnostic consumer** with manual ACK/requeue control, or controlled metadata exports. When replaying, keep original `eventId`s, record retry reasons, and verify downstream idempotency.

## 11. Spring AMQP: Stopping Default Requeue Without Dropping Messages

Spring AMQP catches listener exceptions and decides ACK/reject/requeue via container factories, advice chains, and error handlers. When **`defaultRequeueRejected=true`**, failing listeners endlessly trigger broker redeliveries.

### 11.1. Baseline Configuration with a Pre-Provisioned DLX

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
~~~

Meaning:

- Spring `AUTO`: container ACKs upon clean listener return—distinct from AMQP protocol auto-ack.
- On unhandled listener exceptions, `default-requeue-rejected=false` triggers **reject without requeue**, routing to parking when a DLX exists.
- **Without a DLX**, rejecting without requeue **drops messages**: provision and test parking before deploying this setting.
- For transient errors needing retries, attach a **bounded `RetryOperationsInterceptor`** or broker-native delayed retries per version; otherwise every brief DB blip lands directly in parking.
- Size prefetch and concurrency carefully; overly large limits cause massive Unacked requeues if a pod crashes.

### 11.2. Separating Exceptions in Application Code

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

@Component
public final class OrdersWorkListener {
    private final OrdersWorkService service;

    public OrdersWorkListener(OrdersWorkService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work.q")
    public void handle(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid event: missing eventId");
        }
        // service is a SEPARATE Spring bean; DB transaction must
        // commit before service.applyOnce returns.
        service.applyOnce(eventId, message.getBody());
        // Spring AUTO ACKs after listener returns cleanly.
    }
}
~~~

~~~java
public interface OrdersWorkService {
    /**
     * Commit a durable, idempotent transaction:
     * unique eventId + business side effect; never an in-memory Set.
     * Throw on transient errors; never ACK before COMMIT.
     */
    void applyOnce(String eventId, byte[] body);
}
~~~

If `service.applyOnce` throws a transient DB error, the Spring container applies retry advice (if wired) or rejects/DLXs per `default-requeue-rejected`. Conversely, catching `Exception` and **returning normally** tricks Spring AUTO into **ACKing a broken message**—a **data-loss bug** masquerading as a clean redelivery chart. Never swallow exceptions without an approved durable terminal outcome.

### 11.3. Deserialization Errors Can Strike Before the Listener Runs

JSON/message converter failures occur **before `@RabbitListener` is ever invoked**. Spring AMQP defaults to `ConditionalRejectingErrorHandler`, rejecting fatal conversion/argument errors without requeue. When messages hit the DLQ with zero business handler logs:

1. Inspect container error-handler logs, not just service logs.
2. Verify `content-type`, `content-encoding`, JSON mappers, and type headers.
3. Audit the parked messages rather than "fixing" via `defaultRequeueRejected=true`, which sparks poison loops.
4. Confirm `x-death`/fatal-handling behavior on your Spring AMQP version.

**Never purge the DLQ before diagnosing schema mismatches**, and never classify JSON syntax errors as retryable.

### 11.4. Bounded Spring Retry with Non-Requeuing Recoverer

On classic queues / pre-4.3 RabbitMQ, or when brief in-process retries make sense, wire **bounded retry advice** into a custom listener container factory:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BoundedConsumerConfiguration {
    @Bean
    public SimpleRabbitListenerContainerFactory boundedOrdersFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(50);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setDefaultRequeueRejected(false);

        // Two retries after initial try: strictly bounded, never infinite.
        // Suitable only for brief retries; never pin unacked for minutes.
        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                .maxRetries(2)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(
                    new RejectAndDontRequeueRecoverer())
                .build());
        return factory;
    }
}
~~~

Attach the factory to your listener:

~~~java
@RabbitListener(
    queues = "orders.work.q",
    containerFactory = "boundedOrdersFactory")
public void consume(Message message) {
    orderService.applyOnce(
        message.getMessageProperties().getMessageId(),
        message.getBody());
}
~~~

**Spring versions/dependencies note:** Retry interceptors require a compatible **Spring Retry** dependency declared via your project BOM. Notice `stateless` retry assumes **transactions open inside the separate service bean**; if an outer transaction spans the listener and must roll back cleanly before retries, evaluate **stateful retry** with a stable `messageId` instead of copying stateless config.

**Crucial:** `RetryInterceptorBuilder.stateless()` uses a broad default retryable exception policy, meaning permanent failures may still waste local retries before hitting the recoverer. In production, configure a **retryable exception classifier** to retry only transient errors and park permanent errors immediately per your Spring Retry version. This example bounds retries so it never loops infinitely, even if classification isn't yet specialized.

**Never plug in an arbitrary recoverer blindly:** a `MessageRecoverer` that absorbs exceptions without rethrowing causes the container to **ACK** exhausted messages. To hand off to a broker DLX, `RejectAndDontRequeueRecoverer` throws `AmqpRejectAndDontRequeueException` to reject without requeuing. If using `RepublishMessageRecoverer`, ensure destination publisher confirms succeed before ACKing source so messages aren't dropped between queues.

### 11.5. `AmqpRejectAndDontRequeueException` vs. `ImmediateRequeueAmqpException`

| Spring Exception | Application Meaning | Never Infer |
| --- | --- | --- |
| `AmqpRejectAndDontRequeueException` | Forces container to reject without requeue regardless of default policy | Message definitely saved in DLQ |
| `ImmediateRequeueAmqpException` | Forces immediate requeue regardless of default policy | Broker will delay or stop retrying automatically |
| Standard listener exception | Container follows `defaultRequeueRejected`, retry advice, and error handler | Throwing an exception tells the broker whether it's permanent or transient |

Never throw `ImmediateRequeueAmqpException` on malformed JSON to "give it another shot"—all consumers will spin endlessly on that poison pill. Even during a DB outage, spinning thousands of immediate requeues/s won't heal the database faster.

### 11.6. Preventing Wrong-Channel / Wrong-Tag ACKs

In AMQP 0-9-1:

- `deliveryTag` is valid **only on the channel** that received the message.
- Never ACK the same tag **twice**, nor ACK across **channels**.
- When offloading work asynchronously, never let Spring AUTO ACK just because a task entered a thread pool before the DB committed.
- Under manual ACK with multithreading, enforce strict channel ACK ownership/serialization; never share one channel carelessly across threads.
- When `PRECONDITION_FAILED` closes a channel, unacked messages redeliver; fixing double ACKs matters far more than bumping delivery limits.

Broken example:

~~~java
// WRONG: listener returns right after submitting async task;
// Spring AUTO ACKs even though DB work hasn't committed.
@RabbitListener(queues = "orders.work.q")
public void wrongListener(Message message) {
    executor.submit(() -> orderService.applyOnce(
        message.getMessageProperties().getMessageId(),
        message.getBody()));
}
~~~

In principle, synchronous listeners should call a `@Transactional` service on a **separate bean** and wait for commit before returning to let the container ACK. True async execution requires explicit **manual/async ACK lifecycles** with sound channel ownership, timeouts, idempotency, and graceful shutdown—never merely slapping on `@Async`.

## 12. Handling Consumer Timeouts, Prefetch, and "Bulk Requeues"

### 12.1. Consumer ACK Timeout

RabbitMQ enforces a **delivery acknowledgement timeout** to catch deliveries held unacked too long. On expiry:

1. Depending on version/client, the broker cancels the consumer or closes the channel with `PRECONDITION_FAILED` and timeout details.
2. Unacked deliveries on that channel are requeued.
3. Restarting/re-subscribing consumers receive them again.
4. If handlers consistently outlast the timeout or hang on DB locks, the loop repeats.

Never "fix" hung handlers by setting infinite timeouts. Check:

- P95/P99 processing latency, DB lock/transaction duration, GC pauses, and network health.
- Consumer prefetch and unacked count.
- Batch sizes and final ACK timing in batch listeners.
- Effective broker/queue `consumer_timeout` for your version—never infer it from client socket timeouts.
- Graceful shutdown draining so in-flight work completes cleanly without chopping channels right around ACKs.

### 12.2. Oversized Prefetch Inflates Redelivery Blast Radius

Suppose 5 consumers use prefetch 500, run slowly, and restart together:

~~~text
Max in-flight unacked (before other caps)
  ≈ 5 × 500 = 2,500 deliveries

When connections/channels close:
  Up to ~2,500 deliveries may requeue
  and flood restarting consumers simultaneously.
~~~

On quorum queues with delivery limits, bulk crash-induced requeues can push large batches toward the limit simultaneously. Pairing **durable DLX/parking** with modest prefetch limits that blast radius before pod restarts.

Note that 2,500 is an **illustrative upper bound**—broker caps, Ready depth, consumer types, and QoS semantics affect actual counts.

### 12.3. Where to Apply Fixes

| Scenario | Fix |
| --- | --- |
| DB handler takes 10 min, ACK timeout 30 min | Works today, risks SLAs; consider optimizing or async job handoff |
| Handler hangs past timeout | Fix transactions, timeouts, and circuit breakers—not merely broker caps |
| Prefetch 1,000 triggers pod OOM | Lower prefetch, bound concurrency and payload size |
| Pod crashes right after DB commit | Durable idempotency + post-commit ACK |
| Rolling pod deployments restart workers | Graceful stop, in-flight drain deadline, idempotency |
| Unclear who holds unacked messages | Track `correlationId`/`eventId`, queue+channel metrics, app traces |

### 12.4. Don't Confuse Consumer Timeouts with Connection Heartbeats

| Timeout | Purpose | Failure Effect |
| --- | --- | --- |
| TCP/AMQP heartbeat timeout | Detect unresponsive connections | Channel/connection closed, unacked requeued |
| Consumer acknowledgement timeout | Catch deliveries held unacked too long | Consumer cancelled or channel closed per policy |
| DB transaction/query timeout | Bound individual DB operations | App exception → retry/reject |
| Publisher confirm timeout | Broker acceptance unconfirmed yet | **UNKNOWN outcome**; retry risks duplicates |

Never tweak an arbitrary timeout assuming it stops a loop. Read the exact close reason and metrics to see which boundary tripped.

## 13. Idempotency: Stopping Redeliveries While Protecting Data Uniqueness

Under at-least-once delivery, **a single `eventId` can be delivered repeatedly** even with textbook retry policies. Prevent duplicate orders, charges, or emails using durable idempotency.

### 13.1. Simple PostgreSQL Transaction Pattern

~~~sql
CREATE TABLE processed_order_events (
    event_id VARCHAR(128) PRIMARY KEY,
    order_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Transaction pseudocode:

~~~text
BEGIN TRANSACTION
  INSERT INTO processed_order_events(event_id, order_id)
  VALUES (?, ?)
  ON CONFLICT (event_id) DO NOTHING

  IF insert_count == 1:
      apply_business_effect_atomically()
  ELSE:
      return_ALREADY_PROCESSED_without_side_effect()
COMMIT

// ACK consumer ONLY after commit succeeds.
~~~

For non-DB side effects (HTTP APIs, emails), a local unique constraint cannot undo an external call if transactions span boundaries. Use **outbox/inbox tables** or external idempotency keys, consistent retry contracts, and reconciliation—never claim end-to-end exactly-once solely from one unique index.

### 13.2. Track Status by `eventId`, Never Delivery Count

~~~text
published_confirmed:
  evt-1, evt-2, evt-3

broker_deliveries:
  evt-1 (1 time), evt-2 (5 times), evt-3 (12 times)

business_committed:
  evt-1, evt-2

parking:
  evt-3 (schema incompatible)
~~~

Deliveries = 18, yet unique `eventId`s = 3 and business completions = 2. Accurate reporting states "2 succeeded, 1 parked"—**never** "18 events processed."

### 13.3. When May Parked DLQ Messages Be Replayed?

Safe replay runbook:

1. Owner verifies the **root cause is fixed** (schema converter, DB health, permissions).
2. Snapshot parked `eventId`s, errors, and ages, filtering out events already committed in DB.
3. Run a **small canary replay** in staging or authorized synthetic production mode.
4. Replay in rate-limited batches, preserving original `eventId`s and schema versions—never blast millions of messages back into main at once.
5. Enable publisher confirms and mandatory returns on republish; ACK/remove from source DLQ only after confirming destination delivery under at-least-once rules.
6. Monitor business completions, zero duplicate effects, and DLQ re-entry; halt immediately if failures recur.
7. Audit the replay decision, timestamp, and any unrecoverable terminal failures.

## 14. Test Matrix to Prove the Loop Is Eliminated

Never validate solely with one `OK` test message. A pipeline that "fixed" a loop may still silently drop poison messages or retry transient errors forever during long outages.

| ID | Scenario | Lab / Staging Execution | Passing Outcome |
| --- | --- | --- | --- |
| R01 | Happy path | Publish valid `eventId` | Single durable commit, ACK after commit |
| R02 | Malformed JSON | Publish unparseable body | Parked with `eventId`/reason, no hot requeue |
| R03 | Missing `messageId` | Publish without stable ID | Rejected `requeue=false` to parking; clear log |
| R04 | New schema version | Older consumer reads unsupported event | Parked with schema compatibility alert |
| R05 | 2-second DB timeout | Inject brief transient failure | Bounded retry, eventual commit, no hot loop |
| R06 | 30-minute DB outage | Inject prolonged outage in lab | Backoff/circuit breaker, zero overload, durable backlog |
| R07 | HTTP 429 | Downstream rate limiting | Delayed retry, no millisecond spamming |
| R08 | RabbitMQ 4.3 QQ NACK requeue | Explicitly call `basicNack(..., true)` | `x-acquired-count` climbs; does not assume limit stops loop |
| R09 | RabbitMQ 4.3 QQ reject requeue | Explicitly call `basicReject(tag, true)` | `x-delivery-count` climbs; hits limit → parking |
| R10 | RabbitMQ 4.2 QQ NACK requeue | Run on separate matching cluster/version | Confirms pre-4.3 vs. 4.3 delivery-count differences |
| R11 | QQ without DLX | Negative lab only, reject `requeue=false` | Detects silent drop risk; production gate FAILS |
| R12 | Quorum delayed retry | `all` policy with active min/max delays | Retries spaced apart, no tight loop |
| R13 | TTL+DLX retry loop | Inject poison on legacy retry topology | Attempt budget stops in parking, no infinite loop |
| R14 | Broken DLX route | Remove binding **strictly in lab** | Detects missing target failure, never claims safe |
| R15 | At-least-once DLX target down | Pause target in staging | Source retains pending per guarantee, triggers disk/flow alerts |
| R16 | Consumer crash before ACK | Kill worker post-delivery | Broker redelivers, zero lost events |
| R17 | Crash after DB commit before ACK | Fault-inject right before ACK | Duplicate redelivery produces **zero** duplicate side effects |
| R18 | Unknown delivery tag | Wrong-channel/double ACK in lab | Emits clear channel error log, no mysterious loop |
| R19 | Consumer ACK timeout | Force handler past timeout | Channel closes/requeues clearly; runbook handles it |
| R20 | Prefetch 500 + pod restart | Build unacked pool then restart lab pod | Observable bulk redelivery with zero silent loss |
| R21 | Spring default requeue true | Listener throws endlessly in lab | Test catches hot loop; doesn't pass just because Ready is low |
| R22 | Spring bounded retry | Advice retries N times then recoverer rejects | Execution count capped; DLQ gets exhausted events |
| R23 | Spring pre-listener deserialization error | Broken `content-type`/schema | Error handler isolates poison without hot requeue |
| R24 | Multiple consumers, same queue | Mix 1 poison event with healthy events | Poison never starves healthy events long-term |
| R25 | Drain post-outage | Keep producing while consumers recover | `μ_success > λ`, drains within deadline by `eventId` |
| R26 | Safe DLQ replay | Replay 10 events from parking | Confirms + idempotency + audit, zero duplicate effects |
| R27 | Broker disk alarm | Isolated staging threshold test | Publisher blocks/alerts clearly; never lower threshold to hide |
| R28 | Quorum loses one member | Failover in 3-node staging cluster | Redelivery/ACK resumes with zero lost confirmed IDs |

**Overall acceptance criteria:**

1. Requeue loops **never run infinitely** on poison messages.
2. Transient failures use **delay and budgets**, never thousands of attempts/s.
3. Unprocessable events persist cleanly in **durable parking/DLQ** with `eventId`/reason.
4. Zero messages drop from missing DLXs, overflow/TTL, or unmonitored delivery limits.
5. Duplicate redeliveries may happen, yet **each `eventId` applies at most one business effect**.
6. RabbitMQ resources stay healthy with no abnormal disk/memory alarms.
7. Queue drains within deadline post-recovery even under ongoing ingress.

### 14.1. Never Simulate Quorum HA with Independent Containers

Three standalone RabbitMQ containers **do not form a cluster**. Testing quorum replication or leader failover requires joining a true cluster with dedicated per-node volumes and checking `cluster_status` and `quorum_status` beforehand.

Never run fault injections, queue purges, or DLX binding edits in production. Use dedicated **lab vhosts, exchanges, and queues**, synthetic IDs, and message/time caps so shared brokers stay protected.

## 15. Self-Verified Hands-On Labs

### Lab A — Spotting a Hot Loop in Seconds

1. Create `orders.work.q` **strictly in the lab** with a consumer calling `basicNack(tag, false, true)` on `POISON` payloads.
2. Publish persistent events with fixed `eventId`s and publisher confirms.
3. Observe `redeliver_rate`, `messages_ready`, `unacked`, CPU/logs, and business commits.
4. Confirm **queue depth stays small** even as redelivery rate spikes.
5. Stop on a time/count budget; never let tight loops burn indefinitely.

**Pass:** Explains why high delivery rate **does not equal** business throughput and why error classification + stop conditions matter.

### Lab B — Comparing `basic.nack` and `basic.reject` in RabbitMQ 4.3

1. Provision a 3-member quorum queue, parking DLX, `delivery-limit=5`, and native delayed retry policy.
2. Send message A and trigger bounded `basicNack(tag, false, true)` retries while logging headers.
3. Send message B and trigger `basicReject(tag, true)`, recording `x-delivery-count`/`x-acquired-count`.
4. Compare: in 4.3+, NACK does not bump failed count, whereas `reject` does.
5. Verify B moves to parking past limit while A still needs an app budget if only NACKing.
6. Repeat on a separate **4.2 staging cluster** during upgrades to observe version differences.

**Pass:** Never treats `delivery-limit` as "automatically stops every requeue type"; interprets semantics per release.

### Lab C — Spring AMQP Exception Classification

1. Write a JSON event listener with post-commit manual/`AUTO` container ACK.
2. Publish invalid `POISON` payload to verify `AmqpRejectAndDontRequeueException` and DLQ arrival.
3. Inject a 5-second DB outage with bounded retry advice; verify attempt count and backoff delays.
4. Inject a prolonged outage exceeding the retry budget; confirm parking retains the event with zero fake ACKs.
5. Inspect `ConditionalRejectingErrorHandler` logs for pre-listener conversion errors.
6. Run a canary replay from parking post-fix, confirming single business execution.

**Pass:** Proves loops **both** terminate **and** lose zero messages.

### Lab D — Consumer Restarts and ACK Timeouts

1. Set prefetch 100 and consume 100 `eventId`-tagged messages in the lab.
2. Kill the consumer while holding unacked deliveries; watch redelivery post-reconnect.
3. Inject a crash between DB commit and ACK, verifying idempotency blocks duplicate effects on redelivery.
4. Block a handler past `consumer_timeout` (lab only) and inspect broker channel errors/cancellations and redeliveries.
5. Lower prefetch, fix timeouts/transactions, and re-test.

**Pass:** Correctly identifies **consumer crash/timeout** requeues without falsely blaming poison pills or exchange routing.

### Lab E — Bounded DLX Cycle Retries

1. Build source, retry-TTL, and parking queues **in the lab**.
2. Publish a transient-failure event traversing `main → retry TTL → main`.
3. Track attempts by `eventId`/ledger and halt at the configured threshold.
4. Once exhausted, verify the event lands strictly in parking with no endless DLX cycle.
5. Intentionally break the DLX binding in a separate negative test to spot silent drops.

**Pass:** Provides **terminal outcome evidence** and safe replay procedures rather than merely celebrating `Ready = 0`.

### Lab F — Recovery SLOs and Reconciliation

1. Pause consumers and accumulate 80,000 synthetic outbox-backed events in the queue.
2. Restore consumers capable of 900 `eventId`/s commits under 400/s new ingress.
3. Compute `T_drain ≈ 160s`; measure actual Ready/Unacked, DB commit rate, and oldest age.
4. Diagnose any drift (retries, DB saturation, DLX) and tune real `μ_success`.
5. Past cutoff, reconcile all confirmed `eventId`s against completed, pending, and terminal sets.

**Pass:** Hits both time deadline and data integrity with zero added duplicate effects.

## 16. Common Misdiagnoses

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "`messages_ready=0` means queue finished" | Messages may sit unacked or in DLX | Monitor ready + unacked + business outcomes |
| "Rising redeliveries mean broker bug" | Consumer bugs, restarts, or ACK timeouts usually cause it | Correlate client logs, broker metrics, DB traces |
| "Immediate retries fix DB outages" | Floods down dependencies nonstop | Use circuit breakers + delayed bounded retries |
| "RabbitMQ 4.x default limit 20 stops all loops" | 4.3 NACK requeue omits failed-count increments | Separate `nack` vs. `reject` and version policies |
| "`x-death` counts consumer attempts" | Tracks cross-queue dead-lettering only | Use retry ledgers or `x-delivery-count` appropriately |
| "`redeliver=false` means brand-new event" | App republishes generate fresh deliveries with old IDs | Enforce idempotency by `eventId` |
| "Flipping `requeue=false` is always safe" | Missing DLX drops messages silently | Provision and test DLX + parking first |
| "Catching exceptions in `@RabbitListener` suffices" | Spring defaults may requeue, or converters fail earlier | Verify factory, advice, and error handlers |
| "Spring `AUTO` equals protocol auto ACK" | Spring AUTO ACKs post-listener success | Contrast with `AcknowledgeMode.NONE` |
| "Set `delivery-limit` infinite" | Hides poison loops and burns resources | Keep limit + DLX + bounded retries |
| "Add consumers to end retry loops" | All new consumers just requeue the poison faster | Classify errors, trip circuit breakers, isolate |
| "Lower prefetch automatically fixes bad data" | Only shrinks in-flight blast radius | Fix schema/DB and use parking |
| "Having a DB table makes idempotency unnecessary" | Redeliveries can replay external side effects | Use durable unique keys + transactional apply |
| "Auto-ACKing a DLQ message via UI inspect is harmless" | Can destroy evidence permanently | Use manual ACK and audited replay flows |
| "Growing DLQ means the error is resolved" | Events remain unfulfilled in business terms | Assign owners, remediate, replay/close formally |
| "Restarting RabbitMQ stops redeliveries" | Client bugs and DB outages remain intact | Fix root cause; avoid needless broker restarts |

## 17. Short Checklist for Recurrence-Free Operations

- [ ] On-call team knows exact broker **version** and failing queue **type**.
- [ ] Queues have clear owners, producer/consumer names, retry/DLX maps, and runbooks.
- [ ] Producers publish persistent messages and check confirms/mandatory returns for critical data.
- [ ] Consumers ACK **post-commit**, idempotently by `eventId`; never hide bugs with `noAck`.
- [ ] Permanent errors route to parking immediately without hot retries.
- [ ] Transient errors use backoff, bounded attempts, circuit breakers, and clear stop rules.
- [ ] On QQ 4.3+, separate tests verify `basic.reject` vs. `basic.nack` under `delivery-limit`.
- [ ] `delivery-limit` stays enabled; DLX targets are provisioned, bound, and sized.
- [ ] When using at-least-once DLX, `dead-letter-strategy`/`overflow` match version with headroom for pending items.
- [ ] Zero unbounded TTL/DLX retry loops; every `eventId` reaches a terminal outcome.
- [ ] Prefetch and `consumer_timeout` match processing duration to limit restart bulk requeues.
- [ ] Dashboards chart redeliveries, ACKs, ready/unacked, business commits, DLQs, and disk/memory alarms.
- [ ] Runbooks document consumer pause/restore and rate-limited parking replays.
- [ ] Staging suite tests poison pills, DB outages, lost ACKs, failovers, and `eventId` reconciliation.

## 18. Self-Assessment Questions

1. Does RabbitMQ requeue always send messages to the back of the queue with a delay?
2. How can a queue of just 100 messages generate 5,000 redeliveries/minute with zero business commits?
3. What does `redeliver=true` prove, and what does it fail to prove?
4. When a consumer channel closes with 100 unacked deliveries, what does the broker do?
5. How do `basicAck`, `basicNack(requeue=true)`, and `basicReject(requeue=false)` differ?
6. Why can `basicReject(requeue=false)` lose messages if DLX/parking is misconfigured?
7. In RabbitMQ 4.3+, how do `basic.nack(requeue=true)` and `basic.reject(requeue=true)` differ regarding `x-delivery-count`?
8. Why doesn't `delivery-limit=20` guarantee every requeue loop terminates?
9. Does `x-death` count individual NACK requeues inside the same queue?
10. When is `x-acquired-count` diagnostically useful?
11. Why must RabbitMQ 4.2 and 4.3 be tested differently when consumers use NACK requeues?
12. If malformed JSON fails parsing every time, should you delayed-retry it or park immediately?
13. During a 30-minute database outage, does requeuing thousands of times/s aid recovery?
14. What must you watch regarding `overflow` and pending dead-letter disk space under `dead-letter-strategy=at-least-once`?
15. How do you build TTL+DLX retries without creating an infinite loop?
16. Why can't a local Java counter track attempts across redeliveries?
17. If DB commits cleanly yet ACK drops, what must the consumer do upon receiving that `eventId` again?
18. Why aren't `messages_ready=0` and falling redeliveries enough to prove business success?
19. How does Spring `AcknowledgeMode.AUTO` differ from protocol `autoAck`?
20. How can a Spring listener error handler process a message before `@RabbitListener` code runs?
21. Why can a `MessageRecoverer` swallowing exceptions cause messages to be ACKed instead of sent to the DLX?
22. When `unknown delivery tag` appears, which two programming bugs should you inspect?
23. If prefetch=500 and 5 consumers crash simultaneously, why can roughly 2,500 deliveries requeue?
24. What formula estimates drain time while new producer traffic continues?
25. When replaying from a DLQ, why preserve `eventId` and wait for destination publisher confirms?

## 19. Official References

Because behaviors vary by version, always verify documentation matching your **exact deployed** RabbitMQ and Spring AMQP releases rather than outdated blog posts:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/reject, requeue, redelivery flag, channel ownership, redelivery loops, and prefetch.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, differences from `basic.reject`, and quorum failed-delivery counting.
- [RabbitMQ 4.3 — Quorum Queues](https://www.rabbitmq.com/docs/4.3/quorum-queues): `x-delivery-count`, `x-acquired-count`, `delivery-limit`, native delayed retry, nack/reject semantics, and poison message handling.
- [RabbitMQ — Quorum Queues (current)](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, failure behavior, dead-letter strategies, delayed retries, and policies.
- [RabbitMQ 4.2 — Quorum Queues](https://www.rabbitmq.com/docs/4.2/quorum-queues): contrasting pre-4.3 delivery-limit behavior.
- [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): native delayed retries, failed delivery classification, and unlimited explicit returns.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject `requeue=false`, TTL/overflow/delivery-limit, `x-death`, and dead-letter cycles.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): TTL semantics and pitfalls of TTL retry queues.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): delivery limits and resource caps.
- [RabbitMQ — Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers#delivery-acknowledgement-timeout): consumer acknowledgement timeouts and channel/unacked impacts.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycles, pending ACKs, protocol errors, and redeliveries.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `queue_delivery_metrics`, `rabbitmq_detailed_queue_messages_redelivered_total`, ACK/ready/unacked counters.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue/node telemetry, ready/unacked, app health.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms, publisher blocks, broker protection.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk watermarks and headroom.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): idempotency, unconfirmed outcomes, consumer reconnects, at-least-once delivery.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, confirms, `basicAck`/`basicReject`, connection recovery.
- [Spring AMQP — Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, Spring Retry stateful/stateless, recoverers.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, conversion failures, fatal exceptions.
- [Spring AMQP — Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, ACK modes, prefetch, concurrency, transactions.
- [Spring Retry — Reference](https://docs.spring.io/spring-retry/reference/): retry budgets, backoff, classifiers, and recovery.

> **Takeaway:** When redeliveries climb, look at **consumer exceptions/ACK lifecycles + RabbitMQ queue type/version + retry/DLX topology**, rather than simply raising delivery limits. On **RabbitMQ 4.3+**, `basic.nack(requeue=true)` does not increment `x-delivery-count`, enabling infinite loops despite `delivery-limit=20`, whereas `basic.reject(requeue=true)` counts as a failed delivery. The durable solution combines **permanent vs. transient classification, delayed/bounded retries, safe parking, post-commit ACKs, idempotency, and `eventId` reconciliation**. Throughout any incident, preserve data and verify both broker and business outcomes before declaring victory.
