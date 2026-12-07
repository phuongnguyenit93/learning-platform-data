# When Prometheus Fits and Its Limits for Event or Payment Data

## Lesson Objectives

Prometheus is a monitoring system based on **time-series metrics**: collecting numeric samples over time, storing them in a TSDB, querying them with PromQL, and triggering rule-based alerts. For payment systems, Prometheus is very useful for knowing *whether the system is operating normally*, but it is not the data source for verifying *whether a specific transaction was accounted for accurately*.

After this lesson, you will be able to:

- Distinguish metrics, business events, and transaction ledgers, and choose the right store for each requirement.
- Identify suitable Prometheus signals for APIs, queues, payment gateways, error rates, and latency.
- Design labels, PromQL queries, and alerts that avoid distortion under low traffic or missing data.
- Explain the limitations of scraping, TSDB retention, monetary precision, and cardinality.
- Propose an architecture combining Prometheus, Grafana, tracing/logging, and event stores or transactional databases.

## 1. Choosing the Right Data Type for the Question

Consider a service handling payment requests: a customer initiates a request, the system calls a payment provider, receives a response, updates order state, and emits an event for reconciliation. The three data groups below serve distinct purposes:

| Data Type | Typical Question | Data Unit and Characteristics | Appropriate Storage |
|---|---|---|---|
| **Metrics** | What is the error rate over the last 5 minutes? Has p95 latency climbed? How many instances lost connectivity? | Counters, gauges, histograms; aggregated by labels and time, typically losing individual request details | Prometheus/TSDB for monitoring and alerting |
| **Business Events** | Which states did payment request `pay_123` transition through? Which attempt failed? | Individual records per event with identifier, timestamp, ordering, or causal links | Event store, durable log/event stream, audit system |
| **Transactions & Ledgers** | Was the customer debited exactly once? Are balances and reconciliation totals exact? | Data with integrity constraints, identifiers, business semantics, transactional guarantees, auditability | Transactional database, ledger, reconciliation system |

**Principle:** metrics only show *trends and operational health*. A graph showing "10 successful transactions/second" cannot prove which exact 10 transactions succeeded, who paid, or whether monetary totals were posted accurately.

Prometheus is a strong choice when aggregations and alerts work cleanly under **sampling** semantics. Whenever the requirement is looking up, reconstructing, or reconciling **every individual event**, you need a business data source with matching durability and consistency guarantees.

## 2. When Should You Use Prometheus?

### 2.1. Service and Infrastructure Monitoring

These signals fit the scrape and PromQL model very well:

- **Availability:** whether instances are scrapeable (`up`), number of available replicas, HTTP 5xx ratio.
- **Traffic:** API calls/sec, payment requests/sec, message ingress/egress rates on queues.
- **Errors:** partner errors, timeouts, rate limits, retry failures; clearly define whether an error refers to an *attempt* or a *final state*.
- **Latency:** processing time distributions via histograms, proportion of requests exceeding thresholds, estimated p90/p95/p99.
- **Saturation:** CPU, memory, open connections, busy workers, queue backlog/lag, in-flight requests.

Prometheus makes it easy to compare those signals across services, environments, deployment regions, and payment providers; Grafana presents dashboards and aligns charts on a shared timeline.

### 2.2. Tracking Payment Flow Health

Example: Bank A starts returning timeouts. The service increments a counter on each payment attempt, records response times in a histogram, and tracks in-flight requests with a gauge. Prometheus periodically scrapes `/metrics`, and PromQL computes the error rate. An alerting rule notifies operations before users start reporting failures.

Distinguish these measurements:

- `payment_attempts_total`: **number of attempts** calling the payment partner; retries add another increment.
- `payment_finalized_total`: **number of payments reaching a terminal state**, incremented once per business rule. Idempotency and deduplication are enforced by the business system, not by the counter.
- `payment_processing_duration_seconds`: processing duration for one attempt or an entire flow, with clearly named and documented start/end boundaries.
- `payment_inflight`: number of requests currently in progress, which can go up and down, using a gauge.

You cannot use an attempt counter to derive transaction counts or revenue: a single payment may retry multiple times, some attempts end in an unknown state, and refunds or cancellations can happen afterward.

### 2.3. Reference Data Flow

~~~mermaid
flowchart TD
    U["User / API caller"] --> S["Payment service"]
    S --> P["Payment provider"]
    S --> DB["Transactional DB / ledger"]
    S --> E["Outbox / event stream / audit"]
    S --> M["/metrics endpoint"]
    M -->|"Periodic scrape"| PROM["Prometheus TSDB"]
    PROM --> Q["PromQL / recording rules"]
    Q --> G["Grafana"]
    Q --> A["Alerting rules / Alertmanager"]
    S --> T["Access-controlled logs / traces"]
~~~

The **business branch** (DB, ledger, outbox) serves transaction lookup, event publishing, and reconciliation. The **observability branch** serves incident detection, trend analysis, and investigation. Alerts or charts can point on-call engineers toward appropriately access-controlled logs and traces, but Prometheus never replaces business data stores.

## 3. Designing Metrics and Labels for Payment Systems

### 3.1. Choosing Metric Types by Semantics

| Need | Metric Type | Examples and Notes |
|---|---|---|
| Count attempts, errors, timeouts | **Counter** | `payment_attempts_total{result="failed"}`; monotonically increases over process lifetime, can reset on restart |
| In-flight requests, queue depth | **Gauge** | `payment_inflight`; value can go up or down |
| Latency, payload size | **Histogram** | `payment_processing_duration_seconds`; represents distribution using buckets, `_sum`, and `_count` for classic histograms |
| Time since last sync | **Gauge** | `payment_reconciliation_last_success_timestamp_seconds`; alert based on difference from `time()` |

For payments, use counters for **counts** and histograms for **durations**; never use floating-point time series as the source of truth for **monetary amounts**, especially when exact precision down to the smallest currency unit is required.

### 3.2. Labels with Bounded Value Sets

A starting label set might include:

- `environment`: `prod`, `staging`.
- `region`: standardized deployment regions.
- `provider`: configured payment providers, e.g., `bank_a`, `bank_b`.
- `method`: `card`, `transfer`, `wallet`.
- `result`: `succeeded`, `failed`, `timeout` — clearly and consistently defined.

Never put values that vary **per transaction or per user** into labels: `transaction_id`, `payment_id`, `order_id`, `user_id`, email, phone number, tokens, raw error messages, or URLs containing identifier parameters. These fields create massive numbers of time series, risk exposing sensitive information, and overload the TSDB, queries, and remote write.

Example exposition output emitted by the application:

~~~text
# HELP payment_attempts_total Total provider payment attempts by outcome.
# TYPE payment_attempts_total counter
payment_attempts_total{provider="bank_a",method="card",result="succeeded"} 9410
payment_attempts_total{provider="bank_a",method="card",result="failed"} 280

# HELP payment_processing_duration_seconds Time spent on provider requests.
# TYPE payment_processing_duration_seconds histogram
payment_processing_duration_seconds_bucket{provider="bank_a",le="0.1"} 400
payment_processing_duration_seconds_bucket{provider="bank_a",le="0.5"} 900
payment_processing_duration_seconds_bucket{provider="bank_a",le="1"} 980
payment_processing_duration_seconds_bucket{provider="bank_a",le="+Inf"} 1000
payment_processing_duration_seconds_sum{provider="bank_a"} 260.5
payment_processing_duration_seconds_count{provider="bank_a"} 1000
~~~

This is a **sample snapshot** at one moment in time, not an event log. Cumulative counters and buckets reflect only what the process had recorded up to scrape time. Metric names, units, measurement boundaries, and labels must be consistent across instances.

### 3.3. Estimating Cardinality Before Deployment

The number of series is roughly the **product of label value counts** per metric, multiplied by the sub-series of any histogram:

- 4 methods × 5 providers × 3 results × 3 regions × 2 environments = **360 series** for a single counter if all combinations occur.
- If a histogram has those same 360 combinations and **10 finite buckets**, a classic histogram emits **11 `_bucket` series** (including `+Inf`) plus `_sum` and `_count`: up to **4,680 series** for that histogram alone.
- Adding `transaction_id` with millions of values causes the series count to explode, even if each individual series is short-lived.

A histogram's actual label set may differ from a counter's; the calculation above is a deliberate worst-case estimate. Monitor active series, series churn, scrape duration, and query cost; drop unnecessary labels right at the instrumentation layer.

## 4. PromQL: Querying What You Actually Measure

Suppose all instances expose `payment_attempts_total`. Prometheus attaches target labels such as `job` and `instance` during scraping.

**Payment attempt throughput by provider** (estimated attempts/sec over a 5-minute window):

~~~promql
sum by (provider) (
  rate(payment_attempts_total[5m])
)
~~~

**Failed attempt ratio by provider:**

~~~promql
sum by (provider) (
  rate(payment_attempts_total{result="failed"}[5m])
)
/
clamp_min(
  sum by (provider) (rate(payment_attempts_total[5m])),
  1e-9
)
~~~

This is the **failed attempt** ratio, not the final transaction failure ratio. If `result="timeout"` exists, decide whether timeouts count as failures, unknown outcomes, or a separate category. Alert thresholds should pair with a minimum traffic condition; a zero value when data is absent does not mean "the system is healthy." Also monitor scrape health with `up` and alert if a critical metric disappears.

**p95 latency by provider from a classic histogram:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le, provider) (
    rate(payment_processing_duration_seconds_bucket[5m])
  )
)
~~~

The result is an **estimate** based on bucket boundaries, not an exact per-transaction percentile. Align buckets with SLOs (for example, 0.1 s, 0.3 s, 0.5 s, 1 s, 2 s), keep buckets consistent across instances, and recognize that overly coarse buckets make p95 inaccurate. Native histograms use different PromQL syntax and computation; do not mix both types without checking metric emission.

**Scrape failures and missing targets:**

~~~promql
up{job="payment-api"} == 0
~~~

~~~promql
absent(up{job="payment-api"})
~~~

The first query detects a target **present in discovery whose scrape failed**; the second detects **no `up` series** matching the selector. `up == 1` only proves the scrape succeeded, not that payments are succeeding.

**For counters,** apply `rate()` or `increase()` to individual series **before** `sum()` so counter resets are handled properly. Query windows must be wide enough relative to the scrape interval and actual traffic; when events are sparse, observe attempt counts over a longer window rather than interpreting a wildly fluctuating "rate per second."

## 5. Scraping, Discovery, and Rules for Operations

An illustrative configuration for a small internal environment:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - payment-rules.yml

scrape_configs:
  - job_name: payment-api
    metrics_path: /metrics
    static_configs:
      - targets: ["payment-api.internal:9100"]
    relabel_configs:
      - target_label: service
        replacement: payment-api
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "payment_debug_.*"
        action: drop
~~~

Port `9100` is just an example: use the actual address of your application's exporter/endpoint. In Kubernetes or dynamic environments, replace `static_configs` with appropriate service discovery, then use `relabel_configs` to select targets or normalize target labels. `metric_relabel_configs` applies after scraping to decide which samples enter the TSDB; it **does not** replace controlling what `/metrics` exposes in the first place. Protect metrics endpoints via internal networking and proper access controls.

Example `payment-rules.yml` with a minimum traffic condition:

~~~yaml
groups:
  - name: payments-observability
    interval: 30s
    rules:
      - record: job:payment_attempts:rate5m
        expr: sum by (job) (rate(payment_attempts_total[5m]))

      - alert: PaymentAttemptFailureRateHigh
        expr: |
          (
            (
              sum by (job) (
                increase(payment_attempts_total{result="failed"}[10m])
              )
              /
              clamp_min(
                sum by (job) (increase(payment_attempts_total[10m])),
                1
              )
            ) > 0.05
          )
          and on (job)
          (
            sum by (job) (increase(payment_attempts_total[10m])) > 100
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Payment attempt failure rate exceeded 5%"
          description: "Check provider, timeouts, retries, and related logs/traces."
~~~

This rule is only a starting point: calibrate thresholds, windows, `result` semantics, and traffic gates against real SLOs. `for: 5m` requires the condition to persist long enough before the alert fires. If analyzing providers separately, group by **the same label set** in the numerator, denominator, and traffic condition; avoid mixing traffic from healthy providers with a failing one.

Recording rules reduce repeated computation when Grafana hosts many dashboards. Alerting rules signal Alertmanager to send, group, and deduplicate notifications; **never use an alert signal as a trigger to automatically charge, refund, or update a ledger**.

## 6. Limitations to Understand Before Choosing Prometheus

### 6.1. Scraping Does Not Guarantee Storing Every Event

Prometheus normally **pulls** endpoint state periodically, such as every 15 seconds. If 100 requests happen between two scrapes, a counter increases by 100 and Prometheus still observes the aggregated delta. However, it does not retain 100 individual events, does not know their order, and cannot query individual request IDs.

If a process emits events and crashes before the counter is scraped, increments held only in process memory may never be recorded. `rate()` can handle observed counter resets, but cannot reconstruct data that was never scraped. Scrape timeouts, targets dropping from discovery, instance restarts, or network partitions also create observation gaps.

Consequence: **never compute official payment counts by summing Prometheus counter deltas**. Accounted transaction totals must come from consistent business data with deduplication rules and reconciliation mechanisms.

### 6.2. TSDB Has Retention Policies, Not an Immutable Ledger

Prometheus TSDB is optimized for time-series samples, compression, time-range queries, and configured retention. The WAL assists write recovery in appropriate cases, but does not turn the TSDB into a transactional store with atomicity, business constraints, and an immutable audit trail.

You can add remote write or long-term metric storage to extend retention and scale, yet those mechanisms still carry **metrics semantics** and do not provide exactly-once guarantees for individual payment events. HA Prometheus pairs can produce duplicate series across replicas; queries, aggregations, and deduplication must match the storage architecture.

### 6.3. Metrics Lack Enough Dimensions to Resolve Disputes

Resolving a dispute requires knowing who initiated the request, the provider reference, every state transition, callback evidence, deduplication results, ledger entries, amounts, and currencies. Do not cram those identifiers or sensitive values into labels just to try to "look up transactions in PromQL."

Logs and traces assist technical investigation, yet they do not replace a ledger either. The business data source needs its own write, update, audit-trail, access-control, and retention policies meeting compliance and security requirements.

### 6.4. Monetary Amounts and Counts Have Different Semantics

A `payment_attempts_total` counter makes sense because each attempt increments the count by one. Monetary amounts introduce complications:

- Different currencies have different minimum units and exchange rates; adding USD and VND together is meaningless.
- Cancellations, refunds, and adjustments can carry negative signs, which breaks monotonically increasing counter assumptions.
- Floating-point numbers and metric aggregations are unsuitable for exact accounting totals.
- A "successful payment" at the gateway is not guaranteed to be "settled" in the ledger.

You can display an **indicative reference metric** for aggregated transaction value if policy permits and units, calculation source, and lag are clearly documented. Compute official monetary figures from the ledger/DB using exact numeric types (such as decimal or integer minor units) with entry-by-entry reconciliation.

### 6.5. Performance, Cardinality, and Lost Data

Common operational risks:

| Symptom | Common Cause | Mitigation |
|---|---|---|
| TSDB RAM, CPU, or disk grows rapidly | Too many active series, continuously changing labels, overly frequent scrapes | Bound labels at source, drop unnecessary dimensions, measure cardinality and series churn |
| Scrape timeouts or missing samples | Slow endpoint handler, overloaded target, bad discovery, network issues | Monitor `up` and scrape duration; optimize exporter, target, timeout, and network path |
| Expensive dashboards, slow queries | PromQL scanning too many series or overly long time ranges | Recording rules for frequently used indicators, tighter query filters, tuned retention |
| Noisy alerts during low traffic | Small sample size, low traffic, short window | Minimum request-count gate, longer windows, error-budget and true-ratio tracking |
| Missing data for a service | Target dropped from discovery or metric renamed | `absent()`/`up` alerts, monitor deployments and metric contracts |
| Hard to trace a single payment | Identifiers aggregated away in metrics | Query database/event store; use traces/logs via access-controlled correlation keys |

## 7. Hybrid Architecture for Systems Handling Events or Money

A common sound design looks like this:

1. **API and domain services** validate requests, enforce idempotency keys, update transactions/ledgers inside database transactions, and manage result states.
2. **An outbox or durable event stream** forwards validly committed events to downstream services with retries, deduplication, and reconciliation. Ordering or exactly-once behavior depends on explicit design, not merely the presence of a message broker.
3. **Logs and distributed traces** support tracing individual request execution, carrying sufficient correlation metadata while masking sensitive fields and enforcing access control.
4. **Prometheus** scrapes aggregated counters, gauges, and histograms to detect degradation in availability, traffic, errors, latency, and saturation; **Grafana** displays charts and links out to investigation tools.
5. **Business reconciliation** recomputes totals from authoritative transaction sources and partner statements, logging auditable mismatches; summary outcomes like `reconciliation_mismatch_count` can be exposed as gauges for alerting.

Example: Prometheus alerts that the timeout rate for `bank_a` has spiked. Engineers inspect dashboards and traces to isolate the failing API. The payments team queries business data to identify which specific requests need status checks or bank reconciliation—never pulling that list by filtering Prometheus labels.

### Quick Decision Matrix

| Requirement | Is Prometheus Suitable? | Primary Source / Solution |
|---|---|---|
| Alert on rising 5xx, timeouts, CPU, and p95 latency | **Yes** | Metrics + PromQL + Alertmanager |
| Track payment attempt rate/sec by provider | **Yes** | Counter with bounded labels, `rate()` |
| Monitor queue depth or sync lag | **Yes** | Gauge/histogram, freshness alerts |
| Know the step-by-step state of transaction `pay_123` | **No** | Transaction DB, event log, traces |
| Compute exact settlement amounts down to the cent | **No** | Ledger, SQL/reconciliation with exact numeric types |
| Recover every event during an hour-long network outage | **No** | Event store or durable queue with appropriate guarantees |
| Diagnose why transactions are slow | **Combined** | Prometheus detects; logs, traces, DB find root cause |
| Retain long-term monitoring dashboards for capacity planning | **Yes, with storage design** | Suitable retention/remote write, never treated as an audit log |

## 8. Scenario Analysis Practice

**Scenario A — errors rise while total revenue looks normal.** Prometheus shows `payment_attempts_total{result="failed"}` climbing on provider A alongside higher p95. Some requests succeed on retry, so failed attempts increase without a proportional jump in final failed transactions. Action: check the per-*attempt* ratio, inspect the *finalized* signal, cross-check logs/traces, and verify business outcomes in the DB.

**Scenario B — metrics report fewer events than reality.** An instance processes payments and restarts before being scraped. Prometheus misses part of the counter growth. Action: verify process restarts and scrape intervals; compute official transaction counts from the DB/ledger, then fix instrumentation and tighten `up` monitoring. Never "reconcile money" from metric estimates.

**Scenario C — adding an `order_id` label to debug faster.** After release, active series and TSDB disk usage surge. Action: remove the dynamic label from instrumentation, use access-controlled logs/traces for per-ID lookups, and keep metrics scoped to provider, outcome type, method, and necessary regions. When you need to inspect a single request, jump from the dashboard via an investigation link rather than creating one series per order.

**Scenario D — alerting on stuck payments.** Counting `payment_inflight` alone is insufficient: process restarts reset the in-memory gauge to 0 even while business transactions remain pending. Action: have a periodic query or job read state from the DB and export **the count of transactions pending beyond threshold** as a gauge; the business system still decides how to handle each transaction.

## 9. Production Readiness Checklist

- [ ] Every metric has an owner, unit, documented recording point, and clearly separates **attempts** from **finalized transactions**.
- [ ] Labels have bounded value sets with no transaction IDs, PII, tokens, or raw error strings; cardinality estimates and series budgets are documented.
- [ ] Metrics endpoints have access control; service discovery, relabeling, scrape intervals, and `up` checks are verified.
- [ ] Histograms have buckets aligned with SLOs; dashboards note that p95 values are estimates.
- [ ] Alerts include traffic gates, appropriate windows, `for` clauses, and **no-data** handling, avoiding treating a successful scrape as healthy business logic.
- [ ] TSDB retention, disk capacity, backup/remote write (if used), HA, and query costs align with defined monitoring goals.
- [ ] All decisions on charging, refunding, settlement, deduplication, lookup, and auditing read from business systems with appropriate guarantees.
- [ ] Clear drill-down paths exist from Grafana/alerts to logs, traces, and transaction systems under controlled access.

**Selection criterion:** if losing a few samples or working with aggregated numbers still lets you **observe and alert** effectively, Prometheus is usually a great fit. If missing a single record could cause **miscounted transactions, incorrect money calculations, or broken audits**, persist that record in a durable event/transaction system before emitting metrics.
