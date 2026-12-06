# Designing Alerts with Thresholds, Sustained Duration, and Remediation Guidance

> **Chapter:** Observability  
> **Scope:** Single- and multi-node RabbitMQ, classic/quorum queues, Java/Spring AMQP, Prometheus/Grafana/Alertmanager, RabbitMQ Management, and application metrics. Focuses on designing **actionable alerts**: the right signals, justified thresholds, sustained durations, severity levels, ownership, runbooks, and testing. Examples use illustrative values; no single threshold fits every system.

## 1. Scenario: Dashboard Red All Night While Orders Process Normally

An order-intake pipeline runs Spring Boot publisher → RabbitMQ quorum queue → Spring AMQP consumer. Operations sets three alerts:

- `messages_ready > 100`: page on-call immediately.
- `consumer_capacity < 100%`: send an email every minute.
- `node_is_quorum_critical = true`: restart the node.

During a promotion, messages arrive faster for a few seconds before consumers catch up. Queue depth passes 100 and the pager rings nonstop even though SLAs are met. Consumer capacity dips because workers are busy—not necessarily broken. Worst of all, **quorum-critical** means *do not shut down this node because doing so risks breaking quorum*, yet automation restarted the exact critical node.

Having **many alerts does not mean a system is well-operated**. A good alert tells the responder **the impact, likely cause, priority, verification steps, and safe next action**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish metrics, dashboards, events, SLI/SLOs, alert conditions, incidents, and runbooks.
2. Select thresholds and `for` durations from traffic, latency, retention, recovery time, and business SLOs.
3. Combine node/cluster/quorum/queue metrics with publisher confirms, consumer ACKs, and business commits.
4. Write scoped Prometheus rules and configure Alertmanager routing/inhibition cleanly.
5. Separate **missing telemetry** from **genuine system failures**.
6. Classify warning vs. paging alerts, attach owners, runbooks, and clear resolution criteria.
7. Prevent false positives from traffic bursts, leader changes, missing series, counter resets, and duplicated per-node metrics.
8. Test alerts in a lab environment and define remediation plans that never sacrifice quorum or messages.

## 2. What Makes an Alert Actionable?

An alert is actionable when it answers:

- **What is affected?** Which cluster, virtual host, queue, service, or workflow?
- **Are users impacted yet?** For example, orders delayed over 5 minutes without completing.
- **When must someone respond?** Business hours, immediate page, or wait for batch window?
- **What evidence triggered firing?** Metric, evaluation window, threshold, sustained duration.
- **Who owns it?** Application team, RabbitMQ platform team, or infrastructure?
- **Where do you start checking?** Links to dashboards/runbooks, read-only CLI commands, logs, and event ledgers.
- **What actions are safe?** Shed load, restore consumers, fix bindings; **never restart a node solely because one gauge turned red**.
- **When is it resolved?** SLO recovered, backlog draining, event IDs reconciled, alarms cleared.

An alert saying "RabbitMQ is bad" satisfies none of these.

| Component | Role | Example |
| --- | --- | --- |
| **Metric** | Measured data | `messages_ready=18000` |
| **SLI** | Service quality indicator | 99.5% of order events complete within 5 minutes |
| **SLO** | Service objective | ≥99.5% over 30 days |
| **Alert rule** | Condition warranting attention | Oldest pending job age >300 s sustained for 10 min |
| **Severity** | Response urgency | `warning` or `critical` |
| **Label** | Categorization, routing, grouping | `cluster`, `vhost`, `queue`, `team` |
| **Annotation** | Human context | Summary, runbook link, dashboard link |
| **Runbook** | Verification and recovery steps | Check consumers, DB pool, retry/DLQ |
| **Silence/inhibition** | Noise suppression | Suppress queue alerts when cluster telemetry goes down |

**Alert design starts from operational questions, not from a list of available metrics.**

## 3. Layering Signals: From Node Health to Business Outcomes

```mermaid
flowchart TD
    P[Java/Spring AMQP Publisher] --> R[(RabbitMQ cluster)]
    R --> C[Consumer service]
    C --> DB[(Business database)]
    R --> NODE[Node/cluster alarms]
    R --> QUEUE[Queue / quorum state]
    P --> PUB[Confirm / return / in-doubt]
    C --> ACK[Delivery / ACK / retry / DLQ]
    DB --> BIZ[Business commit / latency SLO]
    NODE --> MON[Prometheus + Alertmanager]
    QUEUE --> MON
    PUB --> MON
    ACK --> MON
    BIZ --> MON
```

| Layer | Signals | When Worth Alerting? |
| --- | --- | --- |
| **Collector** | Prometheus `up`, scrape errors, stale series | Lost visibility; monitor separately |
| **Node** | Memory/disk alarms, connection churn, FD pressure | Sustained or threatening publish acceptance |
| **Cluster** | Unreachable nodes, network partitions, leader churn | Threatens quorum, redundancy, or SLO |
| **Queue** | Ready/unacked, consumers, consumer capacity, ACK rate | Growing backlog, slow processing, zero consumers |
| **Publisher** | Confirms/NACKs, mandatory returns, timeouts/in-doubt | Producer cannot reliably deliver events |
| **Consumer** | Business failures, retries/redeliveries, DLQ, processing latency | Messages failing or missing deadlines |
| **Business** | Oldest incomplete event age, on-time completion ratio | Direct user impact |

**Never use a single "RabbitMQ down" alert for every layer.** A queue with zero consumers is an application failure, not necessarily a broker outage. An unreachable exporter does not prove producers and consumers stopped exchanging messages.

## 4. Four Parts of an Alert Condition

A Prometheus alert rule typically looks like:

```yaml
- alert: RabbitMQOrdersBacklogHigh
  expr: app_orders_oldest_pending_age_seconds{service="orders-consumer"} > 300
  for: 10m
  labels:
    severity: warning
    team: orders
  annotations:
    summary: "Order processing backlog exceeds age objective"
    description: "Pending event age exceeds 300 seconds for 10 minutes."
    runbook_url: "https://runbooks.example.net/rabbitmq/orders-backlog"
```

**Four elements to evaluate individually:**

1. **`expr`:** numeric/boolean expression—e.g., pending job age > 5 minutes.
2. **Threshold:** 300 seconds must derive from SLO/retention, not guesswork.
3. **`for`:** expression must stay true continuously for **10 minutes** before firing.
4. **Severity + runbook:** response tier, owner, and remediation steps.

`app_orders_oldest_pending_age_seconds` is an **illustrative app-instrumented metric** backed by a ledger, not a default RabbitMQ metric. `runbooks.example.net` is a placeholder URL; replace it with real runbook links before deploying.

### Two Time Windows Frequently Confused

```promql
rate(app_rabbitmq_publisher_attempts_total[5m]) > 10
```

Here `[5m]` is the **evaluation window for computing the counter rate**. Adding:

```yaml
for: 10m
```

means the 5-minute windowed rate must **remain continuously above the threshold for 10 minutes** before transitioning from pending to firing.

**`rate[5m]` is not `for: 5m`.** They work together; never blindly swap one for the other.

## 5. Alert States: Inactive → Pending → Firing → Resolved

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: Expression true
    Pending --> Firing: Continues for configured "for"
    Pending --> Inactive: Expression false before deadline
    Firing --> Inactive: Condition clears
    Inactive --> [*]
```

Example `for: 10m` with 30-second evaluations:

| Time | Threshold True? | State |
| --- | --- | --- |
| 12:00 | First crossed | Pending |
| 12:05 | Still crossed | Pending |
| 12:07 | Dropped below | Inactive; timer resets |
| 12:10 | Crossed again | Fresh Pending |
| 12:20 | Continuous since 12:10 | Firing |

Actual firing time can lag by at least one evaluation cycle. **`for` does not make metrics more accurate**—it merely filters short blips. For critical issues where even seconds drop transactions, `for: 10m` alerts too late.

### When a Time Series Vanishes

If scraping stops, a direct threshold rule yields **no series**, resetting pending timers or making an active alert look resolved. Always maintain:

- A dedicated alert on `up == 0`.
- Scoped `absent`/`absent_over_time` checks wherever a metric is guaranteed to exist.
- Consistent `cluster`, `job`, `instance`, and scope labels.
- Never treat "missing metric" as `0` or "healthy" unless explicitly contracted.

A deleted vhost or queue makes its metrics vanish; checking `consumer_count==0` will not catch a deleted queue. Add **missing resource** rules or topology-as-code checks.

## 6. Setting Thresholds from SLOs, Not Pretty Numbers

### Absolute Thresholds

Appropriate for hard boundaries: free disk below reserve, job age exceeding SLA, 0 workers while backlog exists, or queue depth nearing retention/capacity limits.

```text
Business example:
  SLA: 99.5% of order events complete within 5 minutes.
  Warning: oldest pending event age > 180 s sustained for 5 minutes.
  Critical: oldest pending event age > 300 s sustained for 2 minutes.

Numbers are illustrative choices that must be validated against workload.
```

### Rate/Trend Thresholds

A queue holding 10,000 messages is not automatically overloaded; at 50,000/s processing speed, it drains in fractions of a second. Conversely, 1,000 messages at 5/s processing speed threatens SLA.

```text
arrival_rate = logical events enqueued per second
useful_completion_rate = unique business commits per second
net_backlog_growth ≈ arrival_rate - useful_completion_rate

If growth > 0 for several minutes:
  backlog grows and expected latency climbs.
```

### Baseline/Seasonality Thresholds

Nightly batch jobs routinely build backlogs from 00:00 to 01:00. If the business SLO allows 2 hours, paging every night is wasteful. Tailor thresholds by service/tier or demand forecast, and **alert on SLA breach risk**.

### Compound Thresholds

Usually the best fit for RabbitMQ:

```text
Alert "insufficient consumers" when:
  critical queue has backlog > 0
  AND registered consumers = 0
  AND sustained for 5 minutes
  AND not inside approved maintenance.
```

If processing is near real-time with a 30-second deadline, `for: 5m` is too slow. Size `for` against your error budget.

## 7. Aligning Thresholds, Sustained Duration, and Severity

| Example Alert | Suggested Condition | Illustrative `for` | Tier | Action |
| --- | --- | --- | --- | --- |
| Critical queue lost quorum | Lacks majority on critical queue | 1–2 min per SLO | Critical | Protect remaining replicas, restore network/member |
| No consumers with backlog | `consumers=0` and `ready>0` | 3–5 min | Warning/Critical | Check app deployment, permissions, listener |
| Oldest pending overdue | `age > business SLA` | 1–5 min | Critical | Find bottleneck, prioritize draining backlog |
| Abnormal backlog growth | Sustained growth threatening SLA | 10–15 min | Warning | Measure consumer capacity and throughput |
| Publisher confirm timeouts | Elevated `IN_DOUBT` ratio | 2–5 min | Critical if user-impacting | Inspect quorum, disk alarms, connections |
| Mandatory returns | Unroutable messages on critical exchange | 1–5 min | Critical for vital events | Verify exchange/binding/routing |
| DLQ growing | Rising failed IDs or DLQ depth | 5–10 min | Warning/Critical | Classify poison vs. transient, stop retry loop |
| Memory/disk alarm | Sustained broker alarm | 1–3 min | Critical depending on severity | Check capacity/flow control; no blind restarts |
| Prometheus target down | `up=0` | 2 min | Warning | Separate exporter, network, and node issues |
| Node missing from cluster | Expected vs. observed membership mismatch | 2–5 min | Warning/Critical | Inspect partitions, quorum, and queue placement |

These values are **starting baselines for calibration**, not RabbitMQ defaults or mandatory standards. Payment queues require far tighter critical windows than marketing emails.

## 8. Alerting from Error Budgets and Burn Rate

When the SLO targets **percentage of events finishing on time**, measure "bad events" rather than raw queue depth.

Suppose the SLO is 99.9% of events completing under 5 minutes over 30 days:

```text
SLO target = 99.9%
Error budget fraction = 1 - 0.999 = 0.001 = 0.1%

Bad event: logical event incomplete past 5 minutes,
           or failed terminally per contract.

Burn rate =
  observed_bad_event_ratio / allowed_bad_event_ratio

If bad_ratio = 1%:
  burn rate = 0.01 / 0.001 = 10x.
```

**SLI definition note:** you cannot divide `rabbitmq_messages_unacknowledged` by `rabbitmq_messages_ready` to get bad-event ratio. You need an event ledger or app metrics tracking whether **each logical event** completed on time.

### Multi-Window Alert

Burn-rate alerts commonly pair a **short window** to catch fresh incidents with a **longer window** to confirm sustained impact—e.g., 5 minutes + 1 hour—often alongside a slower long-horizon rule.

```promql
(
  app_orders:bad_event_ratio_5m > 0.0144
)
and on (service, cluster)
(
  app_orders:bad_event_ratio_1h > 0.0144
)
```

This is an **illustrative expression** for an SLO with 0.001 error budget and 14.4x burn rate (`14.4 × 0.001 = 0.0144`). `app_orders:bad_event_ratio_5m` and `app_orders:bad_event_ratio_1h` are **custom recording rules** over business event counters, not built-in RabbitMQ metrics. Define denominators carefully, guard against low-traffic noise, and align labels before deploying.

**Burn rate** fits services with crisp latency SLOs; for batch queues lacking minute-level deadlines, simpler backlog age and capacity alerts are easier to operate.

## 9. Configuring Metric Collection Before Writing Alerts

RabbitMQ provides `rabbitmq_prometheus`, typically on port `15692`. To control monitoring overhead with many queues, use:

| Endpoint | Behavior | Recommended Use |
| --- | --- | --- |
| `/metrics` | Default aggregated metrics | Node/cluster baseline |
| `/metrics/per-object` | Extensive per-object metrics | Careful with cardinality and overhead |
| `/metrics/detailed` | Selected metric families, vhost/queue filters | Alerting on critical queues |

```bash
# Run only on a lab or managed RabbitMQ node.
rabbitmq-plugins enable rabbitmq_prometheus

# Endpoint check (restricted inside internal network):
curl --fail --silent --show-error \
  http://rmq1.internal:15692/metrics
```

With multiple nodes, scrape each node individually or via Kubernetes ServiceMonitor/PodMonitor. Never assume metrics from the first node cover **all** cluster queue-level data.

Example Prometheus config:

```yaml
scrape_configs:
  - job_name: rabbitmq-node
    scrape_interval: 30s
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod

  - job_name: rabbitmq-critical-queues
    scrape_interval: 30s
    metrics_path: /metrics/detailed
    params:
      vhost: [orders]
      queue: ["^orders[.]created[.]q$"]
      family: [queue_coarse_metrics, queue_consumer_count, queue_metrics, queue_delivery_metrics]
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod
```

In production, protect metrics via network ACLs/TLS/proxies per policy. **Never expose `15692` or the Management API to the public Internet.** Request only needed families; `queue_metrics` and per-object metrics add substantial load at scale.

### Inspect Labels Before Writing Queries

Metrics carry labels like `vhost`, `queue`, and `instance`. Identical queue names can exist across clusters, so include `cluster` and environment/region labels in queries. When scraping multiple nodes where a queue appears on multiple targets, determine **metric ownership/source node**. Never blindly `sum` per-node gauges and double-count.

## 10. RabbitMQ and Application Metrics to Use

| Metric | Source | Interpretation |
| --- | --- | --- |
| `up{job="rabbitmq-node"}` | Prometheus | Scrape succeeded—**not proof the broker data plane is healthy** |
| `rabbitmq_detailed_queue_messages_ready` | RabbitMQ detailed metrics | Messages awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | RabbitMQ detailed metrics | Deliveries awaiting ACK |
| `rabbitmq_detailed_queue_consumers` | RabbitMQ detailed metrics | Registered consumer count |
| `rabbitmq_detailed_queue_consumer_capacity` | RabbitMQ detailed metrics where supported | Fraction of time queue can deliver immediately, not CPU |
| `rabbitmq_detailed_queue_messages_acked_total` | RabbitMQ detailed metrics | ACKed deliveries, not business commits |
| `app_rabbitmq_publisher_attempts_total` | **Custom app metric** | Publish outcomes `confirmed`/`returned`/`nacked`/`in_doubt` |
| `app_orders_oldest_pending_age_seconds` | **Custom app metric** | Age of oldest incomplete logical event |
| `app_orders_committed_total` | **Custom app metric** | Successfully committed logical business events |
| `app_orders_dlq_pending` | **Custom app metric** or DLQ gauge | Events awaiting error handling |
| `app_rabbitmq_quorum_missing_majority` | **Custom metric** from quorum checker | Critical queue lacking majority |
| `app_orders_synthetic_probe_success` | **Custom metric** | End-to-end synthetic probe result |

Exact `rabbitmq_detailed_*` names depend on RabbitMQ version, metric family, and queue-type support; verify directly on the live endpoint before deploying rules. `app_*` names above are **illustrative instrumentation contracts**, not built-in metrics.

### What Can Never Be Inferred from Broker Metrics Alone?

- **Exactly-once business effect:** ACKs and publisher confirms do not replace idempotent transactions.
- **Lost events:** confirm timeouts are **`IN_DOUBT`**, never proof the broker missed the message.
- **Consumer success:** ACKs can fire wrongly if a listener swallows exceptions or returns while async work is unfinished.
- **All messages in a vhost finished:** `ready=0` omits unacked deliveries, retry/DLQ items, and business commit state.

## 11. Rule 1 — Queue Has Backlog But No Consumers

Intentional condition: **`messages_ready > 0`** AND **`consumers = 0`**, sustained for 5 minutes.

```yaml
groups:
  - name: rabbitmq-critical-queues
    interval: 30s
    rules:
      - alert: RabbitMQOrdersNoConsumersWithBacklog
        expr: |
          (
            max by (cluster, vhost, queue) (
              rabbitmq_detailed_queue_messages_ready{
                cluster="orders-prod",
                vhost="orders",
                queue="orders.created.q"
              }
            ) > 0
          )
          and on (cluster, vhost, queue)
          (
            max by (cluster, vhost, queue) (
              rabbitmq_detailed_queue_consumers{
                cluster="orders-prod",
                vhost="orders",
                queue="orders.created.q"
              }
            ) == 0
          )
        for: 5m
        labels:
          severity: warning
          team: orders
          service: orders-consumer
        annotations:
          summary: "Orders queue has backlog and no consumers"
          description: "Check consumer deployment, permissions, queue declarations and recovery."
          runbook_url: "https://runbooks.example.net/rabbitmq/no-consumers"
```

**Why require `ready>0`?** A scheduled batch queue legitimately has zero consumers between runs when empty. Requiring backlog cuts false alarms. If an SLA demands consumers always stay warm, add a separate `consumer_count=0` rule even when empty.

**Why omit `unacked>0` here?** Once all consumers disappear, unacked deliveries normally requeue after connection cleanup, though brief snapshots show transitional states. For sudden listener crashes, inspect both ready/unacked and connection recovery errors.

**Note:** if the queue metric disappears completely because the queue was deleted or scraping failed, this rule stays silent. Maintain separate `up==0`, missing-topology, and missing-series rules.

## 12. Rule 2 — Sustained Backlog Growth, Not Just a Burst

Illustrative thresholds:

- Ready above 2,000.
- Ready increasing over a 10-minute window.
- Both conditions stay true for another 10 minutes.

```yaml
- alert: RabbitMQOrdersBacklogGrowing
  expr: |
    (
      max by (cluster, vhost, queue) (
        rabbitmq_detailed_queue_messages_ready{
          cluster="orders-prod",vhost="orders",queue="orders.created.q"
        }
      ) > 2000
    )
    and on (cluster, vhost, queue)
    (
      max by (cluster, vhost, queue) (
        delta(rabbitmq_detailed_queue_messages_ready{
          cluster="orders-prod",vhost="orders",queue="orders.created.q"
        }[10m])
      ) > 0
    )
  for: 10m
  labels:
    severity: warning
    team: orders
  annotations:
    summary: "Orders backlog grows persistently"
    description: "Queue ready exceeds 2000 and trends upward."
    runbook_url: "https://runbooks.example.net/rabbitmq/backlog"
```

This is a **single alert rule fragment** inside `groups[].rules`, not a standalone rule file. `delta` estimates **gauge** change, not total publishes. When a queue leader moves and metric ownership shifts, series resets/gaps can occur; production detectors must normalize target ownership and freshness.

For workloads with legitimate bursts, lengthen `for` or switch to backlog age/SLO instead of ready counts alone. Never apply the example 2,000 threshold blindly to a 100,000 msg/s queue without measuring.

### Forecasting Time to SLO Breach

Suppose:

```text
Incoming events = 300/s
Useful business completions = 240/s
Net backlog growth = 60/s

After 10 minutes:
  backlog grows by roughly 36,000 logical events
```

If retention is 1 hour while the processing SLA is 5 minutes, alerts must fire long before TTL expires. A rule based on business age tracks the real objective better than queue depth.

## 13. Rule 3 — Low Consumer Capacity **and** Active Backlog

Consumer capacity measures the fraction of time a queue can **immediately deliver messages to consumers**, not CPU utilisation. On an empty queue with consumers, capacity can be 100%; when prefetch fills or consumers lag, it drops.

```promql
(
  max by (cluster, vhost, queue) (
    rabbitmq_detailed_queue_consumer_capacity{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }
  ) < 0.65
)
and on (cluster, vhost, queue)
(
  max by (cluster, vhost, queue) (
    rabbitmq_detailed_queue_messages_ready{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }
  ) > 2000
)
```

For example, add `for: 10m`. To cut noise further, combine with backlog growth, oldest pending age, or **business completion rate trailing arrival rate**.

**Never autoscale consumers solely because `capacity < 65%`.** Check:

- Registered/active consumer counts and Single Active Consumer (SAC).
- Whether `messages_unacknowledged` sits near `consumers × prefetch`.
- Whether database connection pools or downstream HTTP APIs are saturated.
- Whether a queue leader or resource alarm is throttling delivery.
- Whether retries/redeliveries are burning wasted load.

If the DB is the bottleneck, adding consumers makes things worse.

## 14. Rule 4 — High Unacked Alongside Low ACK Rate

A classic failure mode: consumers buffer deliveries up to prefetch while stalling on database calls.

```text
registered_consumers = 12
prefetch = 20 per consumer
messages_unacked ≈ 240
ACK rate ≈ 0..5/s
processing p99 = 15 s (baseline 0.2 s)
```

Strong qualitative condition:

```text
UNACKED_HIGH
AND ACK_RATE_LOW
AND DURATION > 5m
AND business pending age is rising
```

Draft PromQL:

```promql
(
  max by (cluster,vhost,queue) (
    rabbitmq_detailed_queue_messages_unacked{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }
  ) > 200
)
and on (cluster,vhost,queue)
(
  sum by (cluster,vhost,queue) (
    rate(rabbitmq_detailed_queue_messages_acked_total{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }[5m])
  ) < 5
)
```

**Important condition:** `sum` over the ACK counter is accurate only when the metric is emitted **once per queue at any instant**. If multiple nodes duplicate the counter, add owner-aware deduplication before summing. Leader moves cause counter resets and series churn that add noise to `rate`. Thresholds 200 and 5/s are for practice only.

**Never purge queues or restart the broker when Unacked is high.** First inspect thread dumps, database pools, lock waits, listener exceptions, prefetch, and ACK timing. With Spring `AUTO`, ACK waits until synchronous listener return; offloading to an async executor and returning early causes premature ACKs before business commit.

## 15. Rule 5 — Alerting on Publisher Confirms, Returns, and `IN_DOUBT`

A Spring AMQP producer should observe all outcomes:

| Outcome | Meaning | Related Alert |
| --- | --- | --- |
| `CONFIRMED_ROUTED` | Broker ACKed with no mandatory return | Success rate |
| `NACKED` | Broker sent publisher NACK | Alert if exceeding baseline |
| `RETURNED` | Mandatory message unroutable | Alert promptly for critical events |
| `IN_DOUBT` | Timeout/connection drop; unclear if broker received it | Log in ledger; retry with same business ID |

Instrument an application counter such as:

```text
app_rabbitmq_publisher_attempts_total{
  service="order-producer",
  cluster="orders-prod",
  outcome="confirmed_routed|nacked|returned|in_doubt"
}
```

PromQL alerting on 5-minute `in_doubt` attempt ratio:

```promql
(
  sum by (cluster,service) (
    rate(app_rabbitmq_publisher_attempts_total{
      outcome="in_doubt",service="order-producer"
    }[5m])
  )
  /
  clamp_min(
    sum by (cluster,service) (
      rate(app_rabbitmq_publisher_attempts_total{
        service="order-producer"
      }[5m])
    ), 0.001
  )
) > 0.02
```

**This is a custom app metric**, not built into RabbitMQ. Near-zero traffic makes ratios noisy; add a **minimum request volume** or also check absolute counts. `for: 2m` filters brief blips, though critical monetary flows require faster detection paired with business failure signals.

### Why `IN_DOUBT` Does Not Mean "Lost"

The publisher may have sent the message and the broker committed it while the confirm ACK vanished on a network drop. Retrying with a **brand-new event ID** risks double-applying business side effects. The runbook must never be "resend every timeout with a new UUID," but rather **check the outbox/ledger, retry with the same logical ID, and enforce consumer idempotency**.

## 16. Rule 6 — Rising Retry/DLQ and Poison Messages

A main queue may sit near Ready=0 while a DLQ climbs rapidly. Alert on:

- `DLQ depth > 0` sustained over an appropriate window for critical events.
- DLQ **growth rate** and age of oldest failed event.
- Newly failed logical IDs over 5–10 minutes.
- Abnormal attempt/requeue/redelivery counts.
- Post-retry success rate.

Example specific to DLQ `orders.created.dlq`:

```promql
max by (cluster,vhost,queue) (
  rabbitmq_detailed_queue_messages_ready{
    cluster="orders-prod",
    vhost="orders",
    queue="orders.created.dlq"
  }
) > 100
```

This counts **messages waiting in the DLQ**, not necessarily unique failed logical events. If policies apply TTL or auto-drain DLQs, track **DLQ arrival/failure rate** from the app or ledger. Escalate from warning to critical when failed IDs climb rapidly or miss triage deadlines.

### Avoid Triggering a Retry Storm While Handling Alerts

When a DLQ grows from schema incompatibility, infinite auto-requeueing causes:

- Spiking CPU/GC and RabbitMQ traffic.
- Falling consumer capacity, delaying valid messages.
- Log/metric floods burying the root incident.
- Poison messages hogging prefetch slots.

Runbooks must enforce **error classification, isolation, code/schema fix, rate-limited batch replay, and idempotency**—never purge the DLQ to turn dashboards green.

## 17. Node Resource Alarms: Alerts Different from Backlog Counts

RabbitMQ uses memory/disk resource alarms and flow control. Once triggered, the broker blocks or throttles publishing per policy even while TCP ports stay open.

Track:

1. Memory alarm on/off state and duration.
2. Free disk vs. watermark and consumption rate.
3. Blocked connections and channel churn.
4. Publisher confirm latency and in-doubt attempts.
5. Online queue members and quorum availability.
6. Container memory limits, CPU, volume capacity, and I/O latency.
7. DLQ/backlog growth driven by consumer or retention policies.

Diagnostic CLI:

```bash
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q status
rabbitmqctl cluster_status
```

Resource alarm metric names vary across RabbitMQ versions and exporter endpoints; **verify exact metric names, labels, and 0/1 semantics on `/metrics` before deploying production rules**. Never blindly copy a nonexistent metric name from notes. If needed, a least-privilege check script can export a custom gauge `app_rabbitmq_resource_alarm_active{node,kind}`, clearly documented as a **custom monitoring metric**.

### Common Wrong Actions

- Restarting multiple broker nodes simultaneously because of a disk alarm.
- Deleting queues holding critical backlogs to free disk.
- Disabling confirms or switching consumers to auto-ack to "go faster."
- Raising memory watermarks above resource limits without capacity planning.
- Deleting PVCs/quorum members to clear alarms.

Those actions risk message loss or lost quorum majority. Always check **data safety, capacity, retention, and quorum** first.

## 18. Cluster/Quorum Alerts Need Queue-Specific Evidence

Suppose RabbitMQ runs three nodes and a quorum queue has three replicas. Losing one replica leaves a 2/3 majority; losing a second leaves 1/3 and the queue cannot commit normal writes.

```mermaid
flowchart TD
    S[3 queue members] --> ONE{Online members}
    ONE -->|3 of 3| OK[Available with full redundancy]
    ONE -->|2 of 3| DEG[Has majority but reduced redundancy]
    ONE -->|1 of 3| DOWN[No quorum for normal commits]
    DEG --> WARN[Warning: do not stop another member]
    DOWN --> CRIT[Critical: restore majority]
```

**Never infer queue replica counts from cluster node counts.** A five-node cluster does not mean every quorum queue has five members. Always check queue type, membership/leader, and online members for the **exact queue**:

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

`check_if_node_is_quorum_critical` is a **maintenance safety** tool—it warns when shutting down an otherwise healthy node would break quorum. Never wire "quorum critical" into Kubernetes liveness to restart a node.

### Measuring Quorum for Alerting

If a stable native metric is unavailable for your version/queue type, run a **read-only** collector at an appropriate interval exporting custom metrics:

```text
app_rabbitmq_quorum_members{cluster="orders-prod",queue="orders.created.q"} 3
app_rabbitmq_quorum_online_members{cluster="orders-prod",queue="orders.created.q"} 2
app_rabbitmq_quorum_missing_majority{cluster="orders-prod",queue="orders.created.q"} 0
```

These are **organization-defined collector metrics**, not default RabbitMQ exporter metrics. Missing-majority checks must follow actual queue membership via `floor(N/2)+1` rather than hardcoding `N=3`.

### Suggested Thresholds

- **Reduced redundancy:** majority intact yet fewer online members than desired; warning to pause maintenance and restore the node.
- **Missing majority:** critical queue cannot commit; critical/page per SLO.
- **Leader flapping:** repeated leader elections; warning for instability, not necessarily data loss.
- **Node missing:** assess cluster and queue impact; losing one node may not down all queues.

**Never restart a node still holding majority** solely because an exporter or liveness probe failed.

## 19. Missing Metrics: Lost Visibility Does Not Equal a Dead Broker

Three distinct situations:

| Symptom | Interpretation | Response |
| --- | --- | --- |
| `up{job="rabbitmq-node"}=0` | Prometheus failed to scrape the exporter target | Check endpoint/plugin/TLS/network/node |
| Queue metrics lose series | Queue deleted, leader moved, filter changed, or unscraped | Check topology and metric ownership |
| Client publish/consume failing | Data plane failing from app's viewpoint | Check auth/routing/quorum/downstream |

Simple telemetry rule:

```yaml
- alert: RabbitMQMetricsTargetDown
  expr: up{job="rabbitmq-node",cluster="orders-prod"} == 0
  for: 2m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Prometheus cannot scrape a RabbitMQ node exporter"
    description: "Inspect exporter, network, node process and TLS."
    runbook_url: "https://runbooks.example.net/rabbitmq/metrics-target-down"
```

Note that `up` exists only while Prometheus still has the **configured target**. If service discovery drops a target, its series vanishes; monitor **expected target count** or an inventory heartbeat metric.

### Missing Series for Mandatory Queues

When a critical queue must exist and detailed metrics are always scraped:

```promql
absent_over_time(
  rabbitmq_detailed_queue_messages_ready{
    cluster="orders-prod",
    vhost="orders",
    queue="orders.created.q"
  }[10m]
)
```

This flags **zero samples for 10 minutes**, without distinguishing a deleted queue, broken exporter, or wrong filter. Set initial severity to reflect *unknown visibility/topology* and check scrape targets before escalating to a RabbitMQ outage.

## 20. Alertmanager: Routing, Grouping, Inhibition, and Silences

Prometheus decides **when a condition fires**; Alertmanager decides **who gets notified, how alerts group, and how repeat noise is suppressed**.

```mermaid
flowchart LR
    PM[Prometheus rules] --> AM[Alertmanager]
    AM --> ROUTE{Match labels}
    ROUTE -->|team=platform| PLAT[Platform on-call]
    ROUTE -->|team=orders| ORD[Orders on-call]
    AM --> INHIB[Grouping / inhibition / silence]
    INHIB --> NOTIF[Meaningful notifications]
```

**Illustrative** Alertmanager config:

```yaml
route:
  receiver: platform-default
  group_by: [cluster, alertname, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="orders"
        - severity="critical"
      receiver: orders-pager
    - matchers:
        - team="orders"
      receiver: orders-notifications

inhibit_rules:
  - source_matchers:
      - alertname="RabbitMQClusterUnavailable"
      - severity="critical"
    target_matchers:
      - severity="warning"
    equal: [cluster]

receivers:
  - name: platform-default
  - name: orders-pager
  - name: orders-notifications
```

Receivers above **omit email/webhook/PagerDuty secrets**, which come from each environment. `RabbitMQClusterUnavailable` is also an **illustrative alert name requiring a matching Prometheus rule**—RabbitMQ does not emit it automatically.

### `for` vs. `group_wait`

- `for: 10m` in **Prometheus**: condition must stay true for 10 minutes before firing.
- `group_wait: 30s` in **Alertmanager**: waits briefly to batch firing alerts into one notification.
- `group_interval: 5m`: wait before sending updates on an already-notified group.
- `repeat_interval: 4h`: reminder cadence while still firing.

Never set `for: 30m` just to "cut SMS noise" when the SLO requires 2-minute detection; tune notification cadence in Alertmanager instead.

### Silence vs. Inhibition

- **Silence:** deliberate temporary mute matching labels during maintenance, with owner and expiry.
- **Inhibition:** a primary firing root alert suppresses secondary alerts in the same scope.
- **Grouping:** merges multiple related alerts into one notification.

Never leave indefinite silences active just to keep dashboards clean. Verify alerts recover after maintenance and audit silence creation.

## 21. Handling Multiple Alerts from One Root Cause

For example, a quorum queue losing majority causes:

- Publisher confirm timeouts to spike.
- Ready/backlog to climb.
- Consumer ACK rate to drop.
- Queue SLO to breach.
- Cluster node-missing alert to fire.

Sending five separate pages across teams fragments response. Use **root-cause-oriented grouping**:

```text
Primary:
  RabbitMQ critical quorum queue unavailable

Secondary context:
  publisher confirm timeouts
  consumer ACK slowdown
  queue backlog age increasing
  SLO impacted

Page owner:
  platform on-call + orders on-call per escalation policy
```

However, **never blindly inhibit all business SLO alerts**. Business SLO alerts surface user impact and remind app teams to handle idempotency/replays once the broker recovers. Inhibition should cut duplicate pages, not blind teams to customer impact.

### Choosing Grouping Labels

Group only alerts sharing the same blast radius:

- `cluster`.
- `service` or `team`.
- `alertname`.
- `severity`.

Avoid grouping by every `queue` on clusters with thousands of queues (creates notification storms), or grouping all clusters together (loses priority context).

## 22. Required Sections in Every Runbook

A useful runbook is **executable**, not just "check logs."

| Section | Minimum Content |
| --- | --- |
| **Alert name** | Alert name, label scope, severity |
| **Impact** | Which message types/workflows are delayed or at risk |
| **Detection** | Metric, expr, threshold, `for`, expected signals |
| **Dashboards/logs** | Live links to queue, cluster, and app traces |
| **Verification** | Read-only commands and preconditions before acting |
| **Diagnosis** | Hypotheses mapped to observed signals |
| **Safe remediation** | Reversible steps with clear ownership |
| **Actions to avoid** | Purge queues, reset nodes, simultaneous restarts, infinite requeues |
| **Escalation** | When to page platform, DBA, security, or product owner |
| **Recovery criteria** | SLO, quorum, ACK/confirm, backlog age, data reconciliation |
| **Post-incident** | Timeline, evidence, root cause, follow-ups |

Below are sample runbooks for an order queue.

## 23. Runbook A — No Consumers with Backlog

**Alert:** `RabbitMQOrdersNoConsumersWithBacklog`.

**Meaning:** Queue `orders.created.q` holds pending messages with zero registered consumers for several minutes. Under near-real-time SLAs, customers experience delays.

### Step 1: Verify Numbers

```bash
# Run only on authorized vhost, node, and account.
rabbitmqctl list_queues -p orders \
  name consumers messages_ready messages_unacknowledged messages

rabbitmqctl list_consumers -p orders \
  queue_name consumer_tag ack_required prefetch_count active
```

Compare against dashboard timestamps. If the exporter is down, verify via API/CLI; **never treat stale metrics as current state**.

### Step 2: Inspect the Application

- Kubernetes `replicas/ready pods`, deployments, crash loops.
- Was the Spring `@RabbitListener` bean created and its container started?
- Vhost/queue name, TLS certificates, credentials, `ACCESS_REFUSED`.
- Channel `PRECONDITION_FAILED` from mismatched queue declaration arguments.
- Consumer cancellations or reconnect loops.
- Database/downstream outages blocking app startup/readiness.

### Step 3: Safe Recovery

If the bug sits in the application, restore deployment/listeners or scoped permissions. Never restart RabbitMQ just because **consumers are missing**. Never auto-create a different queue type just to let the listener start.

### Step 4: Closing the Alert

`consumers>0` is not enough. Verify ACK rate, business commit rate, and oldest pending event age; confirm backlog is draining rather than merely shifting from ready to unacked.

## 24. Runbook B — Queue Backlog and Processing SLO Breached

**Alert:** `OrdersOldestPendingAgeExceeded` or `RabbitMQOrdersBacklogGrowing`.

### Step 1: Isolate Scope

- Is `ready` rising or `unacked` rising?
- Did consumer count or active count change?
- Is consumer capacity low or still high?
- How does arrival rate compare to **unique business commit rate**?
- Are DLQ/retries rising; is there a poison event?
- Does the quorum queue have leader/majority, and does the broker have alarms?

### Step 2: Diagnose Root Cause

| Signals | Primary Hypothesis |
| --- | --- |
| Consumers=0, high ready | Listener unregistered, app down, wrong permissions |
| Consumers>0, unacked near prefetch, low ACK | Slow processing/DB/API, congested thread pool |
| Low consumer capacity, DB pool 100% | Downstream bottleneck; adding consumers may worsen load |
| Slow publisher confirms, broker alarms | Resource pressure / quorum / network |
| High redeliveries, low business success | Retry loop, poison message |
| Queue ready=0, high business age | Bad routing, messages stuck in unacked/DLQ, publisher stopped |
| SAC enabled, many waiting consumers | Only one active consumer; adding pods will not add parallel throughput |

### Step 3: Controlled Intervention

1. Restore consumers if registered count is zero.
2. Optimize DB/APIs if downstream is the limit.
3. Step up concurrency/pods **gradually** if headroom exists.
4. Tune prefetch to measured ACK latency without creating unbounded buffers.
5. Enforce bounded retry/DLQ with zero requeue loops.
6. If a single queue leader bottlenecks, evaluate sharding/multi-queue design.
7. Observe for 15–30 minutes (or per SLO) and roll back if latency/DB locks worsen.

### Step 4: Closing the Incident

Report drain rate, estimated time to clear, business p95/p99, and reconciled event IDs. Never close merely because queue depth dropped when consumers pulled messages without ACKing.

## 25. Runbook C — Quorum Unavailable or Dangerous Node Maintenance

**Scenario:** three-replica quorum queue with 1/3 online or a network partition.

### Step 1: Verify Topology

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
rabbitmq-diagnostics -q alarms

# Safety check before maintenance—NEVER treat as liveness:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Inspect from all reachable surviving nodes, checking leader/members and partitions. A three-node cluster **does not guarantee** every queue has three replicas.

### Step 2: Priority Actions

- Halt rolling restarts/evictions that could drop remaining online members.
- Restore network links and original nodes/volumes intact first, preserving data.
- For disk/memory shortages, address capacity without arbitrary purges/deletions.
- Follow the recovery runbook matching your RabbitMQ version and queue type.
- Track publisher confirms and `IN_DOUBT` attempts for reconciliation.

### Step 3: Strictly Avoid

**Never** run `rabbitmqctl reset`, `forget_cluster_node`, PVC deletion, or forced recovery just to turn the dashboard green. Those change membership/storage with data-loss risk and require reviewed DR procedures.

### Step 4: Recovery Criteria

Queue has a leader and online majority; publisher confirms succeed; consumers ACK/commit business work; backlog drains; ledger reconciles. Quorum recovery does not mean in-doubt attempts were never sent.

## 26. Runbook D — Publisher Failures and DLQ Growth

### Rising Publisher Confirms/Returns

1. Check connection errors, TLS, vhost permissions, and AMQP channel closures.
2. Inspect target quorum queues, cluster alarms, and disk pressure.
3. Verify exchanges, bindings, routing keys, and mandatory returns.
4. Separate `RETURNED` vs. `NACKED` vs. `IN_DOUBT`.
5. When replaying from outbox, **preserve logical event IDs** with idempotent consumers.
6. Identify broker-confirmed events not yet business-committed.

### Growing DLQ

1. Inspect message schema/content type and consumer errors; never log secrets/PII.
2. Separate transient downstream outages from validation/permanent errors.
3. Verify retry counts, delivery limits, dead-letter policies, and DLX bindings.
4. Halt automated replays if creating a poison loop.
5. Fix root cause, then replay in rate-limited batches with deduplication.
6. Reconcile every logical event against the business ledger post-replay.

**Never purge queues to "resolve alerts" without evaluating data impact.** Changing TTL/overflow/DLX mid-incident also requires a change record because messages may be discarded unexpectedly.

## 27. Kubernetes Liveness/Readiness Is Not an Alertmanager Rule

Kubernetes probes manage process scheduling/traffic; Prometheus alerts summon operators. **Never turn a queue quorum-loss alert into a liveness probe that restarts the node.**

The RabbitMQ Cluster Operator commonly uses a TCP readiness probe on the AMQP port and omits a liveness probe to prevent restart storms and startup deadlocks. That **does not prove cluster health**—measure cluster/queue health separately.

Lightweight readiness example:

```yaml
readinessProbe:
  tcpSocket:
    port: 5672
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

This is a container fragment, not a complete StatefulSet/Operator manifest. When using an operator, stick to release-appropriate defaults instead of customizing probes just for "deeper health."

### Why Exclude Resource Alarms from Liveness?

Memory/disk alarms often stem from traffic spikes or external failure domains. If liveness fails and Kubernetes repeatedly restarts RabbitMQ pods, you can break quorum and prolong the outage. Instead of restarting, use **alerts + capacity/quorum runbooks**.

Likewise, Spring Boot apps should not blindly tie **liveness** to RabbitMQ reachability: a broker outage would trigger mass pod restarts across every application without helping the broker recover.

## 28. Spring AMQP: Instrumenting Alert-Worthy Outcomes

Broker metrics show RabbitMQ state; Java/Spring AMQP apps must instrument logical outcomes.

Publisher example with correlated confirms:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_producer
    password: ${RABBITMQ_PRODUCER_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This is an **illustrative configuration**. Production needs valid TLS/trust CAs, secret injection, topology, ledger/outbox, and compatible Spring AMQP versions.

### Publisher Classification Sample

```java
package com.example.orders.messaging;

import io.micrometer.core.instrument.MeterRegistry;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class InstrumentedOrderPublisher {

    private final RabbitTemplate template;
    private final MeterRegistry metrics;

    public InstrumentedOrderPublisher(RabbitTemplate template,
                                      MeterRegistry metrics) {
        this.template = template;
        this.metrics = metrics;
    }

    public enum Outcome {
        CONFIRMED_ROUTED, RETURNED, NACKED, IN_DOUBT
    }

    public Outcome publish(String eventId, String payload)
            throws InterruptedException {
        CorrelationData attempt = new CorrelationData(
                eventId + ":" + UUID.randomUUID());

        Outcome outcome;
        try {
            template.convertAndSend(
                    "orders.events", "orders.created", payload,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    attempt);

            CorrelationData.Confirm confirm =
                    attempt.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                outcome = Outcome.NACKED;
            } else if (attempt.getReturned() != null) {
                outcome = Outcome.RETURNED;
            } else {
                outcome = Outcome.CONFIRMED_ROUTED;
            }
        } catch (TimeoutException
                 | java.util.concurrent.ExecutionException
                 | org.springframework.amqp.AmqpException failure) {
            // Broker may have committed while confirm did not arrive.
            outcome = Outcome.IN_DOUBT;
        }

        metrics.counter(
                "app.rabbitmq.publisher.attempts",
                "service", "order-producer",
                "outcome", outcome.name().toLowerCase()
        ).increment();

        return outcome;
    }
}
```

**Limitations:** this waits synchronously for confirms to highlight milestones; high-throughput production prefers async confirms, bounded inflight, and an outbox. On `InterruptedException`, callers must preserve **`IN_DOUBT`** in the ledger, restore interrupt status, or clean up properly. The code logs zero secrets and keeps `eventId` out of metric tags.

In Prometheus, Micrometer converts dot-separated names to target conventions—**verify exact exported names** rather than guessing from the Java builder.

### Consumer Business Outcomes

```java
package com.example.orders.messaging;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InstrumentedOrderListener {

    private final OrderService service;
    private final MeterRegistry meters;

    public InstrumentedOrderListener(OrderService service,
                                     MeterRegistry meters) {
        this.service = service;
        this.meters = meters;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(OrderCreatedEvent event) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "failure";

        try {
            // processOnce must commit/idempotently finish before returning.
            service.processOnce(event);
            outcome = "success";
        } finally {
            sample.stop(Timer.builder("app.orders.processing.duration")
                    .tag("outcome", outcome)
                    .register(meters));
            meters.counter("app.orders.processing.attempts",
                    "outcome", outcome).increment();
        }
        // Spring AUTO ACKs when synchronous listener returns cleanly.
    }
}
```

`OrderCreatedEvent`, `OrderService`, and transaction handling are app-defined; this snippet is **not a standalone compilable project**. If `processOnce` skips a duplicate ID, record `outcome=duplicate` separately instead of counting it as a new business success. Listeners must never swallow exceptions and return normally when transactions fail.

### Metric Flow

```mermaid
sequenceDiagram
    participant P as Java Producer
    participant R as RabbitMQ
    participant C as Spring Consumer
    participant D as Business DB
    participant M as Metrics/Prometheus
    P->>R: Publish eventId
    R-->>P: Publisher confirm
    P->>M: attempt outcome
    R->>C: Deliver
    C->>D: Commit business transaction
    D-->>C: COMMIT
    C-->>R: ACK
    C->>M: processing outcome and duration
    R->>M: queue ready/unacked/consumer metrics
```

## 29. Designing Alerts Against Cardinality Explosions and Data Leaks

In Prometheus, labels multiply time series. **Never** attach:

- `messageId`, order ID, customer ID.
- JWT access tokens, passwords, or private endpoint credentials.
- Dynamic error messages/stack traces.
- Huge numbers of dynamic routing keys.
- Correlation IDs or trace IDs onto every counter.

Instead, use bounded labels: `cluster`, `vhost`, approved `queue` names, `service`, `team`, `outcome`, `severity`.

On clusters with many temporary queues, filter `/metrics/detailed` down to critical resources or monitor aggregated metrics at sensible intervals. Never scrape `/metrics/per-object` every second across tens of thousands of queues just to render every object.

### Label Hygiene

| Label | Use? | Reason |
| --- | --- | --- |
| `cluster` | Yes | Separates RabbitMQ clusters |
| `vhost` | Yes, if scoped | Separates tenants/apps |
| `queue` | Yes for critical queues | Direct actionability |
| `service` | Yes | Ownership |
| `team` | Yes | Alert routing |
| `outcome` | Yes with small enum | Separates confirmed/returned/nacked |
| `eventId` | **No** | Cardinality and privacy |
| `user_email` | **No** | PII |
| `error_message` | **No** | High cardinality; can leak secrets |

## 30. Systematic Alert Testing Before Production On-Call

An **untested** alert either stays silent during real outages or pages endlessly under normal traffic.

### Syntax Checks

```bash
# Example on CI with promtool installed; not a command to execute in this lesson.
promtool check rules rabbitmq-alerts.yml

# Verify Alertmanager config if amtool is available:
amtool check-config alertmanager.yml
```

These are reference pipeline commands. The STEP 4 worker only writes Markdown and does not run shell/CI commands in this task.

### Testing Expressions

Prometheus supports `promtool test rules` with unit-test files. Simplified example testing the telemetry alert:

```yaml
rule_files:
  - rabbitmq-alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="rabbitmq-node",cluster="orders-prod",instance="rmq1"}'
        values: '1 0 0 0 0'
    alert_rule_test:
      - eval_time: 1m
        alertname: RabbitMQMetricsTargetDown
        exp_alerts: []
      - eval_time: 4m
        alertname: RabbitMQMetricsTargetDown
        exp_alerts:
          - exp_labels:
              job: rabbitmq-node
              cluster: orders-prod
              instance: rmq1
              severity: warning
              team: platform
            exp_annotations:
              summary: "Prometheus cannot scrape a RabbitMQ node exporter"
              description: "Inspect exporter, network, node process and TLS."
              runbook_url: "https://runbooks.example.net/rabbitmq/metrics-target-down"
```

This **sample test pairs with `RabbitMQMetricsTargetDown` from Section 19**. In real use, match full labels/annotations, `promtool` version, and evaluation timestamps; add tests right before and after `for`.

### Testing Real Failure Scenarios in a Lab

| Fault Injection | Expected Alert | Alert That Must NOT Fire |
| --- | --- | --- |
| Stop consumers with backlog | `NoConsumersWithBacklog` after `for` | Broker quorum unavailable if queue is healthy |
| 30-second burst then clear | Dashboard shows spike | Critical page when rule requires 10 min |
| DB pool congested | Unacked/age rises, consumer slowdown | Auto-restart RabbitMQ node |
| Delete test binding | Publisher mandatory returns | "No consumers" while consumers remain subscribed |
| Stop one quorum follower | Reduced redundancy | "All queues lost" while majority holds |
| Stop second member breaking quorum | Critical quorum unavailable | Auto-purge / force-recovery |
| Lose Prometheus scrape | `MetricsTargetDown` | `ConsumerCapacity=0` without real samples |
| Requeue poison message | Redeliveries/failures/DLQ rise | Fake business success rate |
| Valid DLQ flow test | DLQ growth warning | Infinite auto-replay |
| Consumer crash after DB commit | Duplicate delivery handled idempotently | Double business effect |
| Bounded maintenance silence | Approved notifications muted | Permanently disabling rule or collection |

Never inject faults into production or shared clusters without approval. Labs must use isolated queues, vhosts, credentials, and recovery plans.

## 31. Alert Quality Review Process

A monthly alert review can track:

- How many alerts fired? How many paged on-call?
- **Actionable** ratio vs. noise (no action needed)?
- Mean time to detect (MTTD) and mean time to mitigate (MTTM).
- How many incidents were missed due to missing metrics, bad thresholds, or overly long `for`?
- Post-rollout, which alerts repeated for the same root cause?
- Percentage of alerts with valid owners, live runbook URLs, and working dashboard links?
- Which runbooks still contain unguarded risky commands like purge/reset?
- Are periodic drills and unit tests covering critical rules?
- Do SLO/error budgets guide severity tiers?
- Are RabbitMQ alerts correlated with business outcomes?

### Iterative Improvement Loop

```mermaid
flowchart LR
    I[Incident or drill] --> E[Evidence: metrics and timeline]
    E --> R[Review threshold / for / scope]
    R --> T[Unit test + lab fault test]
    T --> D[Deploy rule + runbook]
    D --> O[Observe noise and missed incidents]
    O --> I
```

Never tune alerts solely to "reduce page counts" at the cost of missed incidents. The goal is **timely detection with low noise**, equipping responders to resolve issues safely.

## 32. Capstone Exercise: Alerting for an Order System

**Context:** Three-node RabbitMQ cluster; quorum queue `orders.created.q` with Spring Boot consumers. SLO: 99.5% of logical order events complete within 5 minutes; losing one node may cause brief disruption without losing confirmed events under the defined fault model.

### Part A — Define Operational Criteria

1. Inventory critical queues, vhosts, consumers, publishers, and owners.
2. Distinguish **node readiness**, **quorum health**, and **business processing SLO**.
3. Pick 5–7 high-value alerts instead of enabling every default threshold.
4. Table each alert: source, expr, threshold, `for`, severity, owner, runbook.
5. Specify which metrics come from the RabbitMQ exporter and which must be instrumented by the app.

### Part B — Implement Telemetry

1. Enable the RabbitMQ Prometheus plugin in the lab cluster.
2. Scrape every node; use the detailed endpoint filtered to the critical queue.
3. Verify `cluster/vhost/queue` labels and exported metric families.
4. Instrument Spring Boot for publisher outcomes, consumer processing duration, business commits, and oldest pending age.
5. Build a dashboard showing ready/unacked, consumers, consumer capacity, confirms/ACKs, retries/DLQ, and SLO.

### Part C — Write Rules and Alertmanager Config

1. Write `NoConsumersWithBacklog` requiring `ready>0` and `consumers=0`, `for: 5m`.
2. Write backlog growth alert conditioned on age or trend.
3. Write publisher in-doubt/returns alert with a minimum-traffic guard.
4. Write reduced-redundancy warning and missing-quorum critical alert for the critical queue.
5. Write a separate telemetry target-down alert.
6. Configure Alertmanager team routing, grouping, and scoped inhibition without suppressing business SLO alerts.
7. Attach real runbook URLs in your exercise environment.

### Part D — Test

1. Run `promtool check rules` and `promtool test rules` unit tests.
2. Stop consumers in the lab: no-consumer rule enters pending before firing after `for`.
3. Inject a brief spike: critical alert must not fire.
4. Inject DB slowdown: unacked/backlog age rise, and runbook points cleanly to the downstream bottleneck.
5. Simulate losing queue majority: critical alert fires without restarting quorum-holding nodes.
6. Break scrape: telemetry target-down alert fires without claiming the broker data plane is dead.
7. Recover: alerts auto-resolve; measure backlog drain, business SLO, and data reconciliation.

### Part E — Report

Include:

| Field | Requirement |
| --- | --- |
| SLO | Target and good/bad event definitions |
| Alert rules | Expr, threshold, `for`, label scope, severity |
| Verification | PromQL/CLI, timestamps, target freshness |
| Runbooks | Live links, owners, safe actions |
| Positive tests | Real faults triggering expected alerts |
| Negative tests | Spikes/idle producing zero false pages |
| Recovery | When alerts resolved, backlog/SLO recovery |
| Data correctness | Confirmed logical IDs, retries, DLQ, idempotency |
| Improvements | Needed tuning, trade-offs, review cadence |

### Passing Criteria

The exercise passes when every alert has **clear meaning, accurate source data, SLO-backed thresholds, appropriate `for` duration, an owner, and a safe runbook**, and testing proves the system **does not over-alert** on idle queues, short traffic bursts, or transient metric gaps.

## 33. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Alerting on `ready>0` immediately | Pager rings on every normal burst | Combine backlog age, trend, and `for` |
| Treating low consumer capacity as high CPU | Misdiagnosis | Inspect delivery slots, prefetch, downstream |
| Assuming `consumers=0` is always an incident | Idle batch queues trigger false pages | Combine with backlog/SLO or always-on contract |
| Using `up==0` to declare all queues lost | Exporter can fail independently | Alert telemetry separately from data plane |
| Treating missing metric as 0 | Real outages go silent | `absent_over_time` and expected inventory |
| Setting `for: 30m` on a 2-minute SLO | Alerts arrive too late | Align deadlines to SLO and impact |
| Confusing `rate[5m]` with `for: 5m` | Broken rule semantics | Separate rate window from persistence window |
| Thresholding raw counters as rates | Threshold shifts with uptime | Use windowed `rate`/`increase` |
| Summing queue gauges across nodes | Double-counting | Identify owner and deduplicate |
| Ignoring leader moves / counter resets | Fake spikes or zeros | Track freshness and ownership-aware rules |
| Not scraping every node | Missing alarms/resource metrics | Scrape each node individually |
| Scraping `per-object` every second at scale | Overhead and cardinality spikes | Use filtered detailed metrics |
| Overly broad Alertmanager grouping | Critical queue buried in noise | Group by scope and blast radius |
| Inhibiting business SLO on cluster alerts | Hides customer impact | Keep SLO visible; deduplicate pages only |
| Indefinite silences | Misses new incidents | Require owner, expiry, and audit |
| Runbook saying only "check logs" | Unactionable | Provide concrete verification/recovery steps |
| Auto-restarting quorum-critical nodes | Risks breaking majority | Use quorum-critical solely for maintenance |
| Purging queues/DLQs to turn graphs green | Loses data/auditability | Controlled replay and idempotency |
| Retrying in-doubt messages with new IDs | Double business effects | Outbox and stable event IDs |
| Equating publisher confirm with consumer completion | Wrong SLO | Track commits and ACKs independently |
| Equating high ACKs with high business success | Premature ACKs/duplicates mask bugs | Count unique committed IDs |
| Putting `eventId` in metric labels | Series explosion and data leak | Keep low-cardinality tags |
| Deploying rules without unit tests | False positives/missed incidents | `promtool test rules` + fault drills |
| One threshold for every queue | Noise plus missed SLAs | Tune by service SLO/traffic/priority |

## 34. Self-Check Questions

1. Which fields does an "actionable" alert require beyond metric and threshold?
2. What is the difference between `rate(metric[5m])` and `for: 5m`?
3. Can `for` suppress detection of a short yet severe incident?
4. Why is `messages_ready>100` insufficient to conclude under-capacity?
5. Which factors distinguish warning from critical alerts?
6. Does 100% consumer capacity on an empty queue prove SLO compliance?
7. Why should a "no consumers" alert check backlog or an always-on service contract?
8. Why can a queue with `ready=0` still leave business work incomplete?
9. Why must rate alerts wrap counters in `rate`?
10. Does losing Prometheus scrape prove the RabbitMQ data plane is down?
11. If a queue is deleted and its series vanishes, will a `consumers==0` rule catch it?
12. Why must you never blindly sum queue gauges scraped across multiple nodes?
13. Is `quorum-critical` a node error or a warning not to shut down the node?
14. What happens when 2 of 3 quorum queue replicas go offline?
15. Does a publisher confirm timeout prove the message was lost?
16. Why do `RETURNED` outcomes need a dedicated alert?
17. How do you avoid confusing DLQ depth with unique failed logical events?
18. Which metrics should combine to detect slow consumer processing?
19. When the database pool is saturated, what happens if you scale up consumers?
20. How does `group_wait` differ from `for`?
21. How do inhibition and silence differ?
22. Why shouldn't you inhibit all business SLO alerts during cluster faults?
23. Which risky actions must a runbook explicitly forbid?
24. When should you measure burn rate instead of static backlog thresholds?
25. Why do error budgets need a business ledger rather than `ready/unacked` alone?
26. If `app_orders_oldest_pending_age_seconds` does not exist yet, what should you do?
27. Which metric labels risk cardinality explosions or PII leaks?
28. Why must alert testing include both positive and negative cases?
29. Can an alert be marked resolved simply because `TCP:5672` is open?
30. Before closing an incident, which data and business checks must pass?

## 35. Key Takeaways

**RabbitMQ alerts create value when they drive the right action.** Every alert needs a concrete operational question, reliable source metrics, thresholds grounded in SLO/capacity, `for` windows filtering blips without delaying real incidents, clear severity, an owner, and an executable runbook. **`for` is condition persistence; `rate[5m]` is the measurement window; `group_wait` is notification batching.**

Observe RabbitMQ across layers: **node/cluster/quorum, queue ready/unacked/consumers/ACK, publisher confirms/returns/in-doubt, consumer processing, and business SLOs**. An open TCP port, an `up` exporter, an empty queue, or 100% consumer capacity does not prove workflows completed. Missing metrics do not equal zero; never wire liveness restarts to "cure" quorum-critical states or resource alarms.

With Java/Spring AMQP, measure outcomes via Micrometer, preserve stable event IDs, apply publisher confirms and consumer ACKs after business COMMIT, enforce retries/DLQ and idempotency, test alerts continuously with rule unit tests and fault drills, and **reconcile business outcomes** before declaring recovery.

## Official References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management and HTTP API](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — Consumer Capacity and Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Memory Alarms](https://www.rabbitmq.com/docs/memory)
- [RabbitMQ — Disk Alarms](https://www.rabbitmq.com/docs/disk-alarms)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Unit Testing for Rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Query Functions (rate, delta, absent)](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
