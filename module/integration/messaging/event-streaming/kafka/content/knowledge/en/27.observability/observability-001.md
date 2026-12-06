# Designing SLIs and SLOs by Event Flow and Business Objectives

A Kafka system can have healthy brokers, producers successfully sending records, and low consumer lag, yet users still do not receive results on time. For example, the order creation API has already received an ACK from Kafka, but the payment service has not processed the event yet, or notifications are stuck on a partition. Therefore, observability for an event streaming system must start from the business journey and measure whether events arrive at the right place, at the right time, and are processed successfully.

**SLI (Service Level Indicator)** is a metric that measures service quality; **SLO (Service Level Objective)** is the target set for an SLI over a time window; **SLA (Service Level Agreement)** is a commitment to customers, which may include terms and consequences when violated. Operational SLOs are usually internal reliability management tools and do not automatically become SLAs.

## 1. Start from the Business Journey

Do not set SLOs based solely on infrastructure metrics such as broker CPU, request latency, or consumer lag. Those metrics explain how the system is operating, but they need to be connected to business outcomes.

Example order placement journey:

~~~mermaid
flowchart LR
    A["Order API accepts request"] --> B["orders topic"]
    B --> C["Payment consumer"]
    C --> D["payments topic"]
    D --> E["Order projection / database"]
    E --> F["Notification service"]
    F --> G["Customer sees confirmation"]
~~~

Business questions to answer:

- What percentage of valid orders are processed to completion?
- How long does it take from order acceptance until the payment status is updated?
- How many events are lost, processed redundantly, or sent to the DLQ?
- When downstream stops working, is the backlog reprocessed within the committed time?
- Is a single customer or tenant individually affected due to a hot partition?

Map the producer, topic, consumer group, stateful processor, sink, and target system for each critical business flow. Identify a start point and an end point that are meaningful to the user before selecting metrics.

## 2. Distinguishing SLI, SLO, and SLA

| Concept | Meaning | Example |
|---|---|---|
| SLI | Measurable value with a clear formula and data source | 99.95% of orders are paid or reach a final state within 2 minutes |
| SLO | Target for an SLI within a time window | The above SLI achieves at least 99.9% in every 30-day window |
| SLA | Formal commitment to customers/partners | If availability falls below the committed level, apply service credits per the contract |

A good SLI must have:

1. **Measurement subject:** request, event, transaction, tenant, or business flow.
2. **Pass condition:** clear definition of success, on time, and valid.
3. **Numerator/denominator:** unambiguous ratio calculation.
4. **Data source:** metric, event timestamp, trace, audit log, or reconciliation table.
5. **Scope and window:** topic, consumer group, tenant, region, and time period.

Do not use terms like "available" or "processed successfully" without defining what counts as a success. A producer receiving `acks=all` is a durability signal in Kafka according to the replication/ISR configuration; it does not mean downstream has completed the business logic.

## 3. Key SLI Categories for Event Streaming

An SLI suite usually covers multiple dimensions. You do not need to turn every metric into an SLO; select only the indicators that directly represent user experience or business risk.

| SLI Category | Question to Answer | Example Indicators |
|---|---|---|
| Availability | Can the producer/consumer perform its required function? | Successful publish request ratio; ratio of active consumer tasks |
| Freshness / latency | Do events reach the destination on time? | Time from event accepted to business completion |
| Processing success | Are valid events processed properly? | Ratio of events ending in a success state |
| Durability / completeness | Are events lost or omitted? | Ratio of input events with a final outcome; number of unreconciled events |
| Throughput / capacity | Can the system handle sufficient load? | Events/s, bytes/s, and backlog processing capacity |
| Ordering / correctness | Are states in the right order and compliant with business rules? | Number of sequence/version violations per aggregate |
| Recovery | After an incident, how quickly is the backlog reprocessed? | Backlog drain time after dependency recovery |

CPU, heap, disk usage, network, under-replicated partitions, request latency, and broker health are usually **diagnostic metrics**. They are essential for finding root causes, but should not replace business SLIs if users do not directly perceive them.

## 4. Designing Availability SLIs

Availability of an event publish API can be measured by the ratio of valid requests accepted successfully:

\[
SLI_{publish} =
\frac{\text{Number of valid publish requests succeeded}}
{\text{Total valid publish requests}}
\times 100\%
\]

The definition of "succeeded" must include the condition that the producer receives a result matching the contract, such as a broker ACK per the selected `acks` setting. Exclude malformed-schema requests or validation rejections only when the contract explicitly states they do not belong to the valid request set; do not exclude system errors by labeling them as invalid.

Clearly choose the counting unit as either an API call or a logical business request. If a client retries the same request due to a timeout, a request-level SLI may count each attempt, whereas an event-level SLI should count once per idempotency key/event ID. Document this choice explicitly so retries do not accidentally inflate the denominator or create multiple success events for the same business operation.

For consumers, you can measure the ratio of eligible events processed successfully:

\[
SLI_{processing} =
\frac{\text{Valid events reaching terminal success state}}
{\text{Total valid events due for processing}}
\times 100\%
\]

Do not use the number of records successfully polled by the consumer as the denominator if records can be polled multiple times due to retries/rebalances. Count by event ID or business transaction ID, while defining terminal success, retrying, rejected, and quarantined states.

### Stage-by-Stage Availability

A journey spanning multiple services can have separate SLIs:

- Producer API accepted.
- Record durably written to Kafka according to the durability policy.
- Consumer completes processing.
- Result is written to the database or target system.
- User receives the final outcome.

Measuring each stage separately helps pinpoint where errors occur. An end-to-end SLO should also be measured at the business endpoint so errors between stages are not missed.

## 5. Designing Latency and Freshness SLIs

For event streaming, the important latency is usually the time from when an event is accepted until the business outcome is ready. Let:

- t0: time the application accepts the business request or creates the event per the contract.
- t1: time the producer receives the ACK from Kafka.
- t2: time the consumer starts processing.
- t3: time the side effect in the target system is committed.
- t4: time the user/partner can observe the result.

Measurement intervals:

| Interval | Meaning |
|---|---|
| t1 - t0 | Publish latency |
| t2 - t1 | Approximate queueing/consumption delay |
| t3 - t2 | Processing duration |
| t4 - t0 | End-to-end business latency |

`CreateTime`, `LogAppendTime`, and application-recorded timestamps have different semantics. When using event timestamps to measure freshness, you must identify the clock source, timezone, clock skew, and exact moment the timestamp represents. Clock skew between producer and consumer can make timestamp subtraction inaccurate or negative.

### Threshold-Based Latency SLIs

Instead of relying only on average latency, set a business threshold:

\[
SLI_{latency} =
\frac{\text{Events completed within threshold } T}
{\text{Total eligible events}}
\times 100\%
\]

For example: 99% of orders have their payment status updated within 120 seconds. This metric directly measures the ratio of on-time events; p95/p99 latency remains useful for diagnosing tail latency.

Measure both histograms/percentiles and threshold compliance ratio. An average can hide a small group of events delayed by tens of minutes while users in that group are heavily impacted.

### Freshness Differs from Consumer Lag

Consumer lag typically represents the offset distance between the log end and the position the consumer has processed/committed, or an equivalent record-count conversion. It does not directly tell you how long the oldest event has been waiting:

- A lag of 10,000 records might only take a few seconds if throughput is high.
- A lag of 100 records might have been waiting for hours if a partition has no active consumer.
- One partition can lag severely while total group lag remains low.
- Offset lag does not reflect processing duration or when the result reaches the target system.

Therefore, combine consumer lag with record age/freshness, processing latency, and end-to-end latency.

## 6. Designing Completeness, Durability, and Correctness SLIs

For critical events such as payment, inventory, or ledger, measuring only availability and latency is not enough. The system needs to know whether events are processed completely and with the right semantics.

### Completeness

Define the set of accepted events and the set of events that have reached a terminal state:

\[
Completeness =
\frac{\text{Events reaching a valid terminal state}}
{\text{Input events due for processing}}
\times 100\%
\]

Terminal states can include success and certain valid business-reject states. Do not count a lost event or an unprocessed event sitting in a DLQ as a success just to raise the completeness ratio.

Only include an event in the denominator after the specified processing deadline has passed. Newly arrived events that are still within their processing window must remain pending and not be counted as failures prematurely.

### Durability

Durability depends on replication factor, `min.insync.replicas`, producer `acks`, ISR health, and broker configuration. For example, `acks=all` requires the leader to wait for replicas currently in the ISR to acknowledge per the protocol; actual protection still depends on `min.insync.replicas` and ISR state. It does not prove that the record has been processed by consumers.

Measure durability via:

- Ratio of publish requests ACKed according to the durability policy.
- Count of `NotEnoughReplicas`/`NotEnoughReplicasAfterAppend` errors.
- Under-replicated partitions and offline partitions.
- Event ID reconciliation between the business source and the topic/target.

Do not infer "zero event loss" solely from the broker reporting no errors. For financial events, maintain independent reconciliation by business ID or sequence.

### Correctness and Ordering

Correctness often needs domain-level verification:

- Do post-processing totals, balances, or inventory match invariants?
- Do event versions increment sequentially per aggregate?
- Are there invalid transitions such as `PAID` before `CREATED`?
- Are there duplicate event IDs or repeated side effects?

Kafka guarantees log ordering within a single partition, not business ordering across multiple partitions or side-effect ordering in parallel-processing applications. If the business requires entity-level ordering, use a stable key, verify sequence/version, and design consumers not to complete out of order.

## 7. Choosing SLOs Appropriate to Flow Criticality

Not every topic needs the same SLO. Classify by the impact when events are delayed or lost:

| Tier | Examples | Priority Objectives |
|---|---|---|
| Critical | Payment, ledger, inventory reservation | Completeness, correctness, durability, bounded latency, and recovery |
| High | Order status, shipment, customer notification trigger | End-to-end freshness, success rate, and backlog recovery |
| Standard | Search indexing, analytics enrichment | Eventual freshness, throughput, and operational cost |
| Batch / best effort | Secondary telemetry, non-realtime reporting | Completion within batch window and replayability |

Set targets based on user needs and measured technical capability. Do not pick 99.999% just because the number looks good; overly high targets can incur heavy cost without corresponding UX improvement.

## 8. Example SLIs/SLOs for an Order-to-Payment Flow

Suppose the business contract is: valid orders are accepted, events are published to Kafka, and the payment service processes and updates status in the order system.

An illustrative set of targets:

| SLI | Calculation | Example SLO / 30 days |
|---|---|---|
| Publish availability | Valid publish requests receiving ACK / total valid requests | ≥ 99.95% |
| Payment completion | Valid orders reaching terminal payment state / orders due for processing | ≥ 99.9% |
| End-to-end freshness | Orders with payment status within 120 seconds / eligible orders | ≥ 99% |
| Data correctness | Events with valid state transition / processed events | ≥ 99.99% |
| Backlog recovery | Post-incident backlog drained within target time | ≤ 20 minutes under defined backlog and load |

These numbers are examples illustrating how to write SLOs, not defaults for every system. Before applying them, measure baselines, agree on business deadlines, and identify peak hours, peak load, and downstream capacity.

A latency SLO must specify which events belong in the denominator. For example, events legitimately canceled before payment is needed may be excluded from payment completion; events timing out because the payment system is unavailable must be counted as missed. Exclusion rules must be explicitly documented and auditable.

## 9. Error Budgets and Operational Decisions

An error budget is the allowed amount of failure/missed target within an SLO window:

\[
ErrorBudget = 1 - SLO
\]

If the availability SLO is 99.9% over 30 days, the error budget is 0.1% of valid requests in that window.

With 1,000,000 valid requests in the period:

\[
AllowedFailures = 1,000,000 \times 0.001 = 1,000
\]

Error budgets help teams balance release velocity and reliability:

- Plenty of budget remaining: releases can continue under controlled processes.
- Budget burning fast: reduce change risk, prioritize reliability work.
- Budget exhausted: apply a release freeze or allow only recovery changes, per agreed policy.

Error budgets must be tied to SLIs/SLOs backed by reliable data. If metrics drop data or instrumentation fails, do not assume every request succeeded.

## 10. SLO Windows and Burn-Rate Alerting

A 30-day rolling window can be used for SLO reporting. Operational alerting should detect how fast the error budget is being consumed, not just a fixed metric threshold.

Burn rate is the budget consumption speed relative to the allowed rate:

\[
BurnRate =
\frac{\text{Observed error rate in window}}
{\text{Allowed error rate per SLO}}
\]

For example, a 99.9% SLO has a 0.1% error allowance. If in a short window the error rate is 1%, the burn rate equals 10 times the allowed rate.

In practice, long and short windows are combined:

- Short window detects incidents currently causing heavy impact.
- Long window avoids alerting on a very brief, insignificant spike.
- Alert critically when both windows indicate the budget is burning quickly.

Do not alert only when consumer lag exceeds a fixed record count. Choose thresholds based on event generation rate, business deadlines, recovery time, and topic tier.

## 11. Instrumentation: Measuring Events Across the Pipeline

To measure end-to-end, you need a correlation ID or event ID across services. An event envelope can carry:

~~~json
{
  "eventId": "evt-01J...",
  "correlationId": "order-8472",
  "eventType": "PaymentRequested",
  "aggregateId": "order-8472",
  "aggregateVersion": 4,
  "occurredAt": "2026-11-20T10:15:30.125Z",
  "schemaVersion": 2,
  "payload": {
    "orderId": "order-8472",
    "amountMinor": 259900
  }
}
~~~

Event ID supports deduplication and reconciliation. Correlation ID links events belonging to the same journey. Aggregate version supports checking ordering/state transitions. `occurredAt` is when the business event occurred; store publish, broker append, and processing completion timestamps separately if per-stage measurement is needed.

Do not put customer email, tokens, or sensitive data into metric labels. Payloads may contain PII; traces/logs need appropriate masking, access control, and retention.

### Example Metric Instrumentation

The metric names below are application-defined examples, not built-in Kafka metrics:

~~~text
event_publish_total{topic,result}
event_publish_duration_seconds{topic}
event_processing_total{consumer_group,event_type,result}
event_processing_duration_seconds{consumer_group,event_type}
event_end_to_end_duration_seconds{flow}
event_oldest_unprocessed_age_seconds{topic,consumer_group}
event_dlq_total{topic,reason}
event_duplicate_total{consumer_group,event_type}
event_business_completion_total{flow,result}
~~~

Use counters for cumulative counts, histograms for latencies, and gauges for current state such as oldest unprocessed age or in-flight count. For histograms, choose buckets around business deadlines (e.g., 1s, 5s, 30s, 120s) to calculate threshold compliance ratios more accurately.

Avoid high-cardinality labels such as event ID, order ID, customer ID, offset, or exception message. Those values belong in traces/logs with proper sampling and retention. Labels should be limited to finite sets like topic/group/service/region/result or tier.

If per-tenant analysis is required, prefer grouping tenants by tier or using a bounded allowlist. Do not attach every tenant ID as a metric label, as series count can grow with customer count and overload the monitoring system itself.

## 12. Kafka Metrics That Explain SLIs

Kafka broker/client metrics are diagnostic signals to find the cause when an SLO is impacted.

| Component | Metrics / Metric Groups to Track | Relation to SLO |
|---|---|---|
| Producer | record send rate, request latency, record error rate, retry rate, buffer availability | Publish availability and latency |
| Broker | request handler idle, request queue, network processor idle, request latency, disk I/O | Capacity to serve publish/fetch |
| Replication | under-replicated partitions, ISR shrink/expand, offline partitions, produce errors | Durability and availability |
| Consumer | records consumed rate, fetch latency, commit latency, per-partition lag | Freshness and processing capacity |
| Kafka Streams | process latency, punctuate latency, task/thread state, restore rate, rebalance | End-to-end processing and recovery |
| Kafka Connect | connector/task state, source/sink record rate, task errors, sink lag, DLQ rate | Integration freshness and completeness |

Exact metric names depend on the Kafka version, client, JMX reporter, and framework. Check the metric catalog of the deployed version; do not copy dashboards from another release without confirming the metrics exist and keep the same semantics.

Consumer lag must be broken down by partition and group. Total lag can hide a hot partition or a stalled task. For critical topics, track oldest record age and max lag per partition alongside p95/p99 processing latency.

## 13. Question-Driven Dashboards

A good dashboard should answer questions, not merely list dozens of metrics:

| Dashboard | Question | Core Content |
|---|---|---|
| Business SLO | Are users receiving results on time? | Success ratio, end-to-end latency, completeness, error budget |
| Pipeline health | At which stage are events getting stuck? | Publish rate, consumer lag, oldest age, processing rate, DLQ |
| Kafka cluster | Are brokers/replication limiting throughput? | Request latency, ISR, disk, network, controller/metadata health |
| Consumer capacity | Are consumers keeping up with load? | Per-partition lag, process latency, rebalance, task/thread utilization |
| Data quality | Do events comply with the contract? | Schema errors, invalid transitions, duplicates, missing events |

Always display the time window, unit, aggregation, and data partitioning. Do not compare average latency with p99 or offset lag across two consumer groups with different workloads.

## 14. Alerting and Runbooks

Alerts should be based on SLO impact or imminent risk of impact:

- End-to-end success ratio drops and burn rate is high.
- Ratio of events exceeding deadline increases.
- Oldest unprocessed age approaches the business deadline.
- One partition's lag grows continuously while other partitions remain normal.
- DLQ spikes or poison records repeat.
- Under-replicated/offline partitions impact durability.
- Consumer group/Streams application rebalances repeatedly or tasks enter `FAILED`.
- Connector is `FAILED` or sink lag exceeds recovery capacity.

Each alert needs an owner, severity, linked dashboard, runbook, and closing criteria. An alert based solely on 80% CPU can be noisy if SLIs are unaffected; conversely, business freshness may already be violated even when CPU is low.

### Example Runbook When Freshness Drops

1. Identify the affected flow, topic, consumer group, and tenant.
2. Check oldest record age, per-partition lag, and publish/consume rates.
3. Identify the bottleneck: broker, consumer processing, external database/API, or rebalance.
4. Check DLQ, retry rate, exceptions, and schema errors.
5. If downstream is slow, apply rate limiting/backpressure to avoid overloading the target system.
6. Recover the consumer/task or dependency per the runbook; do not reset offsets arbitrarily.
7. Monitor backlog draining and confirm events reach terminal states.
8. Reconcile event IDs/business IDs to confirm completeness and duplicates.
9. Record the impact duration and update the error budget.

Do not scale consumers indefinitely when the target database is already saturated. Increasing concurrency can worsen the downstream outage and prolong recovery time.

## 15. Setting Backlog Recovery Targets

Backlog recovery is an important SLI/SLO when a downstream outage occurs. Suppose:

- New event arrival rate: λ events/second.
- Steady processing rate after recovery: μ events/second.
- Backlog at recovery time: B events.

If μ > λ, the backlog drain time is approximately:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

For example, with a backlog of 120,000 events, the system continues receiving 200 events/s, and after recovery processes 1,000 events/s:

\[
T_{drain} \approx \frac{120,000}{1,000 - 200} = 150\text{ seconds}
\]

This is an ideal estimate; in practice, account for partition skew, retries, batch size, rate limits, processing time variance, and downstream capacity. If μ ≤ λ, the backlog cannot shrink under current conditions; you must increase capacity, reduce ingress, or apply backpressure.

Set recovery SLOs by tier and specific backlog size, for example: "after an outage of at most 10 minutes, oldest unprocessed age returns below 60 seconds with backlog no greater than 100,000 events and ingress not exceeding 500 events/s." Do not state a recovery objective without load conditions.

## 16. SLO Ownership and Review

Every SLO needs an accountable owner:

- Product/business owner confirms deadlines and user impact.
- Service owner defines SLIs, instrumentation, and runbooks.
- Platform/Kafka owner provides broker, replication, capacity, and reliability metrics.
- Data owner validates completeness, schema, and correctness.
- On-call owner responds when burn rates/alerts cross thresholds.

Review SLOs periodically and after major changes:

1. Check whether SLIs reflect actual user experience.
2. Review baselines, error budgets, and incidents in the period.
3. Evaluate instrumentation false positives/false negatives.
4. Check changes in workload, retention, partition count, and downstream capacity.
5. Adjust targets or architecture based on data, not merely wishful thinking.

SLOs must remain stable long enough to compare trends; do not change thresholds mid-incident just to turn red status green. If the business contract changes, record the version and effective date of the new SLO.

## 17. Common Misconceptions

- **"Healthy brokers mean a healthy event pipeline."** Consumers, connectors, target databases, or business logic can still fail.
- **"Producer receiving ACK means the business operation is complete."** ACK only confirms publish conditions per configuration; downstream may not have processed it yet.
- **"Low consumer lag means events are fresh."** Offset lag does not reflect record age or end-to-end freshness.
- **"Average latency is enough for an SLO."** Tail latency and deadline-breach ratios can be hidden.
- **"99.9% availability is an SLA."** Internal SLOs and contractual SLAs have different purposes, scopes, and consequences.
- **"Adding consumers always reduces lag."** Downstream bottlenecks, partition skew, or rebalances can prevent throughput from increasing.
- **"DLQ means the event is finished processing."** DLQ is a state that requires monitoring and a replay/quarantine workflow.
- **"One SLO applies to every topic."** Critical payments and batch analytics have different criticality levels.
- **"CPU/disk are business SLIs."** These are typically diagnostic metrics; they need to be linked to success, freshness, or completeness.
- **"No alerts means no errors."** Missing instrumentation or events lost before metrics are recorded can create observability blind spots.

## 18. Production SLI/SLO Design Checklist

- [ ] Map the business journey from producer to the point where users/partners observe the outcome.
- [ ] Define event ID, correlation ID, aggregate key/version, and timestamp semantics.
- [ ] Classify topics/flows by tier and business impact.
- [ ] Define SLIs with numerator, denominator, validity conditions, and terminal states.
- [ ] Measure both publish ACK and end-to-end business completion.
- [ ] Have freshness/latency thresholds and histograms for tail latency.
- [ ] Combine consumer lag with oldest record age and per-partition processing latency.
- [ ] Have completeness/reconciliation for critical events.
- [ ] Set durability policy via `acks`, replication factor, `min.insync.replicas`, and monitor ISR.
- [ ] Define SLO window, target, exclusions, and error budget.
- [ ] Have burn-rate alerts with short/long windows plus owner/runbook.
- [ ] Keep instrumentation cardinality bounded; do not use unique IDs as metric labels.
- [ ] Connect business SLIs on dashboards to producer, broker, consumer, Streams/Connect, and downstream metrics.
- [ ] Have a backlog recovery objective with load conditions and backlog size.
- [ ] Test broker loss, consumer loss, downstream outage, retry storm, poison records, and partition skew.
- [ ] Have an owner and SLO review schedule; target changes must include version/effective date.

Designing SLIs/SLOs for Kafka requires measuring the outcomes of business flows, not stopping at broker health. Combine publish availability, end-to-end freshness, processing success, completeness, correctness, and backlog recovery; use consumer lag, ISR, request latency, and task state to explain root causes. When every indicator has a clear definition, data source, owner, and runbook, SLOs become a tool for prioritizing reliability rather than just numbers on a dashboard.
