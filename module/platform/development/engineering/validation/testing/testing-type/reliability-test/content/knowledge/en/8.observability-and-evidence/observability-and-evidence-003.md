# Tracking Error Rates, Latency, Queues, and Resource Utilization

Reliability testing must reveal where the system is under pressure, how users are impacted, and what happens after a fault is removed. Four signal groups commonly tracked are error rates, latency, queues, and resource utilization. Each answers a different question: how many operations fail, how long operations take, how work is accumulating, and which resources are nearing limits.

A dashboard showing only CPU, RAM, and request count is insufficient to conclude a service is reliable. Low CPU can still coincide with dependency timeouts; a small queue depth can still hold a message waiting too long; a low overall error rate can mask a critical transaction cohort failing; average latency can hide very slow tail requests. Therefore, define measurements at proper business boundaries, read signals together, and link them with logs, traces, and data state.

This lesson covers how to define, collect, and analyze these four metric groups; how to design dashboards and alerts; and how to use them in baselines, sustained load, fault injection, failover, and recovery verification. The goal is to produce explainable and reproducible evidence for reliability conclusions.

## 1. Four Signal Groups and Operational Questions

| Group | Core Question | Example Metrics | Risk if Viewed in Isolation |
|---|---|---|---|
| Error rate | How many operations fail to meet expected outcomes? | Error rate, failed transaction count, timeout rate | Does not show failure severity or duration |
| Latency | How long must users wait? | p50, p95, p99, per-step latency | Averages can hide tail latency and stalled requests |
| Queues | How much work is waiting and for how long? | Queue depth, oldest age, consumer lag, drain rate | A short queue does not mean messages finish on time |
| Resources | Which component is saturated or nearing limits? | CPU, memory, disk, network, pool usage, throttling | High utilization does not automatically mean user errors |

Signal groups should map to defined SLIs/SLOs. For example, a checkout SLI may measure the ratio of valid transactions completing accurately within deadline. Gateway error rate is a signal near the request boundary; order and payment states provide business evidence; per-dependency latency and connection pools help locate root causes.

Track two layers:

- **Outcome signals:** transaction success rate, end-to-end latency, data freshness, and completion deadlines.
- **Diagnostic signals:** CPU, memory, pools, queues, retries, dependency latency, replica lag, and per-component errors.

Outcome signals show whether users receive committed quality. Diagnostic signals explain causes and guide mitigation choices.

## 2. Defining Error Rates Properly

For a ratio-based SLI, error rate is typically the share of bad events out of total eligible events:

\[
\text{Error rate} =
\frac{\text{number of bad events}}
{\text{total eligible events}}
\times 100\%
\]

If a window has 20,000 valid requests and 100 are classified as bad, the error rate is 0.5%. The denominator must match the commitment unit. If the SLO covers checkout transactions, do not substitute HTTP call counts when one transaction can trigger multiple requests or retries.

### 2.1. Defining Errors by Outcome

Before counting errors, determine:

- Which requests or transactions qualify for the denominator.
- Which states count as contract-compliant success.
- How timeouts, server errors, incorrect results, and latency threshold breaches are classified.
- Whether rejected invalid inputs fall within SLI scope.
- How undetermined states are handled.
- Whether dependency errors still count toward end-to-end SLIs.

HTTP 200 is not necessarily business success. A response might report accepted while the order never committed; a client request might time out even though the server persisted a side effect. Pair responses with transaction IDs, business states, and SLI rules.

Do not exclude dependency errors from end-to-end SLIs simply because the cause lies outside the service. If users cannot complete the committed operation, experience is still impacted. Separate metrics by cause can be added for diagnostics.

### 2.2. Error Classification

Maintain error categories clear enough for investigation:

| Category | Examples | Usage |
|---|---|---|
| Client/input | Contract-violating request, missing required fields | Often separated from valid-request success SLIs if rules are published |
| Server | Unhandled exceptions, HTTP 5xx, internal processing errors | Tracked as service errors |
| Timeout | Client or dependency deadline exceeded | Tracked separately because it holds resources and hides commit state |
| Dependency | Database, broker, or provider unresponsive | Categorized by cause while still counting end-to-end impact |
| Business outcome | Incorrect order state, duplicate transaction, wrong result | Must be measured at business layer, even when HTTP succeeds |
| Unknown | Insufficient evidence to determine outcome | Never silently treat as success; requires reconciliation |

### 2.3. Counting Logical Requests vs. Retries

One logical request can generate multiple attempts. For end-to-end SLIs, typically count one logical transaction and evaluate its final outcome. For dependency diagnostic metrics, count each attempt to understand retry behavior and load pressure.

For example, a client sends an order creation request. The first attempt times out after the server commits; the second attempt uses the same idempotency key and receives the created result. The transaction SLI may count as success with long end-to-end latency, while the attempt metric still records one timeout. These two measures complement each other and should not mix denominators.

## 3. Measuring Latency via Distributions, Not Only Averages

Latency is the time from a defined start milestone to a defined end milestone. Specify whether measurement occurs at the client, gateway, service, or full transaction. For end-to-end requests, dependency waits, retries, and asynchronous processing affect latency differently depending on the contract.

Common percentiles:

- **p50:** half of requests finish in at most this duration.
- **p90:** 90% of requests finish in at most this duration.
- **p95:** 95% of requests finish in at most this duration.
- **p99:** 99% of requests finish in at most this duration.

For example, p50 is 80 ms while p99 is 2,400 ms. Most requests are fast, yet a small subset waits much longer. For interactive flows, tail latency can trigger timeouts, retries, and pool exhaustion even when the median looks healthy.

### 3.1. Histograms and Aggregation

Histograms record observation counts across time buckets. They allow aggregating distributions across multiple instances before computing service-wide percentiles. Do not average per-pod p95 values to produce a system-wide p95; percentiles are not linearly additive.

Illustrative Prometheus query for request p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Metric names and labels must match actual instrumentation. Avoid putting user IDs, request IDs, or arbitrary values into labels because time-series cardinality can grow unbounded.

### 3.2. Measuring Latency Across Multiple Boundaries

For multi-dependency flows, capture:

- End-to-end latency at client or gateway.
- Internal service processing latency.
- Individual dependency call latency.
- Pool or queue wait time before processing.
- Business completion time, if asynchronous steps exist.

Do not mechanically sum component latencies when calls run in parallel, retry, or have unrecorded wait intervals. Traces identify which parts lie on the critical path and which overlap.

### 3.3. Timeouts and Incomplete Requests

Measuring latency only for completed successful requests can artificially flatter numbers when the slowest requests time out or hang. Record timeouts, cancellations, in-flight requests, and deadline-exceeded events separately. For ratio-based latency SLIs (percentage within threshold), timed-out or incomplete requests must be classified under bad-event rules.

For asynchronous operations, distinguish API acceptance time from actual job completion time. A fast producer response does not prove users received the final outcome on time.

## 4. Tracking Queues and Processing Lag

Queues absorb load spikes and decouple producers from consumers. When consumers slow down or stop, work piles up. Monitoring queues requires more than queue length.

Key metrics:

- **Queue depth:** number of waiting messages.
- **Oldest message age:** age of the oldest incomplete message.
- **Ingress rate:** rate of messages entering.
- **Completion/egress rate:** rate of messages processed and committed.
- **Consumer lag:** distance between producer write position and consumer processed position.
- **In-flight messages:** messages received but not yet acked/committed.
- **Retry rate:** rate of messages retried.
- **Dead-letter count:** messages moved to a separate error-handling area.
- **Drain rate:** net backlog reduction rate when consumer throughput exceeds ingress.

### 4.1. Queue Depth vs. Message Age

Queue depth shows how much work is waiting, not how long it has waited. A queue with 10 messages can still violate an SLO if the oldest message has waited 30 minutes against a 2-minute processing target.

Oldest message age is often closer to the actual background-job experience. For partitioned queues, track lag and age per partition or key group to detect a stuck partition while aggregate totals still progress.

### 4.2. Estimating Backlog Drain Time

If producers send 100 messages/sec and consumers process 160 messages/sec, net drain capacity is 60 messages/sec. With a backlog of 18,000 messages, theoretical drain time is:

\[
\text{Drain time} =
\frac{\text{Backlog}}
{\text{Completion rate} - \text{Ingress rate}}
= \frac{18.000}{160-100}=300\text{ seconds}
\]

This calculation holds only when rates are relatively steady and completion exceeds ingress. Actual time may be longer due to retries, partition skew, poison messages, dependency limits, or consumer warm-up. Testing must measure actual drain duration and oldest age rather than relying only on estimates.

### 4.3. Retries and Dead-Letter Queues

Retries amplify load and lengthen completion time. Track average attempt counts, retry rates, backoff behavior, messages exceeding retry limits, and dead-letter age. A poison message can stall a partition or loop indefinitely if retry policies lack bounds.

Dead-letter queues need an owner, alerts, and a remediation workflow. Never treat messages moved to dead-letter as successfully completed. If critical events enter dead-letter, business state may remain un-updated.

## 5. Tracking Resource Utilization and Saturation

Utilization describes how much of a resource is in use. Saturation describes contention or work queuing because capacity is insufficient. Track both.

| Resource | Utilization Metrics | Saturation or Exhaustion Signs |
|---|---|---|
| CPU | CPU usage per process/container/node | CPU throttling, growing run queue, higher processing latency |
| Memory | Working set, heap, RSS | OOM kills, long GC pauses, allocation failures |
| Disk | Capacity, IOPS, throughput | Disk full, I/O wait, rising write latency |
| Network | Throughput, packet rate | Packet loss, retransmits, connection resets, bandwidth saturation |
| Thread pool | Active workers vs. max slots | Growing wait queue, rejected or timed-out tasks |
| Connection pool | Active connections / total pool | Rising wait time, pool exhausted |
| File descriptors | Open descriptor count | Limit reached, socket/file open errors |
| Runtime/GC | Heap, pause time, allocation rate | Extended pauses, continuous GC, memory pressure |
| Database | Active connections, lock waits, I/O | Lock contention, slow queries, replication lag |

80% CPU is not automatically an error. A system can run stably at that level if latency and throughput remain on target. Conversely, 30% CPU with an exhausted connection pool can still cause request timeouts. Read resources alongside user outcomes and wait times.

### 5.1. CPU and Throttling

In containerized environments, CPU limits can throttle processes even when the host node has spare CPU overall. Track usage alongside throttled time or throttled periods. If latency climbs alongside CPU throttling, container limits or concurrency levels warrant investigation.

### 5.2. Memory and Garbage Collection

Track memory via heap, RSS, working set, and container limits. A process might stay below its memory limit while long GC pauses or high allocation rates still spike latency. Record OOM events, restart counts, GC pauses, and memory trends during soak tests.

### 5.3. Pools, Locks, and Waiting Resources

Pool saturation often surfaces as rising connection/thread wait times before CPU hits limits. Track pool size, active, idle, pending waiters, acquisition timeouts, and hold times. For databases, add lock waits, transaction durations, and query latencies to spot contention.

## 6. Using RED and USE to Avoid Missing Signals

Two helpful metric grouping frameworks:

**RED** focuses on request-handling services:

- **Rate:** requests or transactions per second.
- **Errors:** count or ratio of failed requests.
- **Duration:** processing time, typically as histograms and percentiles.

**USE** focuses on resources:

- **Utilization:** percentage of resource in use.
- **Saturation:** queuing or contention due to insufficient capacity.
- **Errors:** resource-level errors, such as disk errors or network drops.

RED captures service quality. USE captures infrastructure health. For queues, add metrics for depth, age, ingress, completion, and lag to monitor asynchronous work.

Do not force every system onto a single dashboard. Create an overview RED dashboard, a USE resource dashboard, and a dedicated queue dashboard, linked by service, route, dependency, partition, and experiment ID.

## 7. Choosing Metric Labels and Granularity

Metrics need enough granularity to investigate without causing excessive cardinality. Useful labels include:

- Service or component.
- Normalized route template or operation name.
- Outcome classification such as success, timeout, server_error.
- Dependency name.
- Region or availability zone when meaningful.
- Queue or consumer group.
- Application version or release.

Avoid per-request values such as user ID, email, order ID, raw URLs with dynamic IDs, or exception messages as labels. Those belong in controlled logs or traces. High cardinality inflates metric memory usage, slows queries, and can overload the observability pipeline itself.

Standardize metric names and units. For instance, use seconds or milliseconds consistently for latency; counters only increase; gauges represent point-in-time values; histograms represent distributions. Name metrics so readers understand scope and units without guessing.

## 8. Combining Metrics, Logs, and Traces

Metrics reveal trends and broad impact. Logs describe specific events. Traces link processing steps within a request or transaction. No single signal replaces the other two.

An investigation workflow:

1. Use metrics to spot an anomalous service, route, or queue.
2. Slice by time window, region, release, or dependency.
3. Find representative traces with high latency or errors.
4. Follow the trace to identify slow spans, retries, or failed dependencies.
5. Use correlation IDs to locate matching logs and business states.
6. Reconcile transaction IDs, event IDs, or versions to verify data outcomes.

For example, checkout p99 rises. Traces show payment provider wait time and retries climbing. Logs show timeouts sharing the same correlation ID. Order records show some transactions stuck in pending. Thus, the team concludes the latency spike relates to the payment dependency and needs transaction reconciliation, rather than simply adding CPU to checkout.

If supported, attach trace IDs to selected histogram observations via exemplars to jump from metrics to representative traces. Do not make trace IDs a high-cardinality metric label.

## 9. Building Question-Driven Dashboards

Dashboards should quickly answer: are users impacted, what is the scope, where might the cause lie, and has the system recovered?

A reference layout:

| Dashboard Section | Contents | Purpose |
|---|---|---|
| SLI Overview | Success rate, error rate, end-to-end p95/p99 | Recognize user impact |
| Traffic | Request rate, transaction rate, throughput | Understand denominators and load shifts |
| Dependencies | Per-dependency latency, timeouts, errors | Isolate degrading components |
| Queues | Depth, oldest age, ingress/completion, lag, dead-letter | Assess backlogged work |
| Resources | CPU, throttling, memory, GC, disk, network, pools | Detect saturation and limits |
| Recovery | Fault timeline, SLI recovery, backlog drain, data reconciliation | Confirm actual recovery |

Every chart needs:

- Clear title and unit of measurement.
- Time range and resolution.
- Active filters.
- Metric source and aggregation method.
- SLO or diagnostic threshold lines if applicable.
- Links to logs/traces or investigation runbooks.

Avoid crowding charts without specific questions. Place outcome signals at the top of the dashboard and diagnostic signals below so operators move from impact to cause.

## 10. Designing Meaningful Alerts

Alerts should reflect actionable conditions. Not every fluctuating metric requires an alert. A useful alert includes:

- Clear trigger condition.
- Scope and impact level.
- Pending duration to filter noise.
- Urgency/severity level.
- Initial investigation steps.
- Owning team or recipient.

### 10.1. SLO and Burn-Rate Alerts

When SLOs use error budgets, burn rate measures how fast the budget is consumed relative to the sustainable rate. A high burn rate over a short window signals an acute incident; a lower sustained burn rate gradually exhausts the budget.

Combine short and long windows to detect both sudden spikes and persistent degradation. Specific thresholds must derive from the SLO, criticality, and alerting cost. Do not copy one threshold across all services.

### 10.2. Queue Alerts

Queue alerts should consider oldest message age, lag, completion vs. ingress rate, and dead-letters. Alerting solely on queue depth causes noise when backlogs grow during valid bursts yet finish on time.

A useful condition is oldest message age exceeding the business deadline for a sustained window, or completion rate staying below ingress while backlog grows. Segment by critical queues or consumer groups.

### 10.3. Resource Alerts

High CPU or memory can serve as early warnings, but pair them with saturation and service impact. For example, a nearly full connection pool plus rising acquisition wait and higher p99 is far more meaningful than a standalone CPU threshold.

Avoid alerting on every internal metric to prevent alert fatigue. Diagnostic alerts need clear thresholds and owners; paging alerts should tie directly to symptoms or concrete risks.

## 11. Measuring in Baselines and Load Tests

Before injecting faults, capture a baseline at representative load:

1. Record request rate and transaction rate.
2. Record error rate per SLI definition.
3. Record latency histograms and p50/p95/p99.
4. Record queue depth, oldest age, ingress, completion, and lag.
5. Record CPU, memory, GC, disk, network, and pool usage.
6. Record application version, configuration, instance count, and topology.
7. Verify telemetry completeness and accurate metric units.

In load tests, step up load across chosen levels and track RED, USE, and queue changes concurrently. Identify the point where throughput stops scaling with load, latency climbs sharply, error rate crosses thresholds, or queues cease draining.

Never draw capacity conclusions from a single run. Keep version, configuration, dataset, and environment consistent for comparison. If a shared environment has shifting background load, note it as a confounding factor.

## 12. Measuring in Soak and Overload Tests

Soak tests must monitor long-term trends, not just instantaneous snapshots. Retain time series long enough to detect:

- Gradual memory or heap growth.
- Unreleased file descriptors or connections.
- Slow backlog growth across multiple cycles.
- Rising latency over time despite steady request rates.
- Creeping retries or dead-letters.
- Disk usage and log volume approaching limits.
- Abnormal shifts in cache hit ratio or freshness.

In overload tests, observe how the system sheds or throttles load. Good behavior includes explicit rate limiting, load shedding, or backpressure. A system that never returns errors but leaves all requests waiting indefinitely is not stable.

After load subsides, keep monitoring until queues and resources return to steady state. If new requests succeed while old backlogs still grow or old messages are past deadline, recovery is incomplete.

## 13. Measuring in Fault Injection and Failover

For fault injection, record timestamps and track each phase:

- Pre-fault baseline.
- Fault applied.
- First SLI impact.
- Detection and mitigation.
- Fault removed or failover triggered.
- Functional recovery.
- Backlog and data reconciled.

Priority signals by fault type:

| Fault | Priority Signals |
|---|---|
| Slow dependency | Dependency latency, timeouts, retries, in-flight requests, pool waits, and end-to-end SLI |
| Dependency connection refusal | Error rate, circuit breakers, retries, and fallback behavior |
| Consumer stopped | Queue depth, oldest age, consumer lag, in-flight, and dead-letter |
| Database failover | Connection errors, transaction outcomes, replication lag, write latency, and data reconciliation |
| Cache loss | Cache misses, primary source QPS, DB pools, latency, and freshness |
| CPU/memory pressure | Saturation, throttling, GC, OOM, latency, and error rate |

During failover, do not declare success solely because a standby node assumed the role. Verify end-to-end requests, committed data, replication lag, absence of split-brain, and post-failover load capacity.

## 14. End-to-End Example: Checkout Dashboard When Payment Provider Slows Down

Suppose checkout calls a payment provider synchronously, writes orders to a database, and emits events via an outbox for a notification worker.

### 14.1. Metrics to Collect

| Group | Metric or Evidence | Rationale |
|---|---|---|
| Error rate | Ratio of valid checkouts completing accurately; payment timeouts; pending transactions | Measure business impact and undetermined states |
| Latency | p50/p95/p99 for checkout and payment spans | Identify tail latency and slow dependency |
| Queues | Outbox age, queue depth, oldest message age, consumer completion rate | Verify post-processing work |
| Resources | Checkout thread/connection pools, CPU, memory, DB active connections | Detect queuing and saturation |
| Data | Transaction IDs, idempotency keys, order/payment states | Reconcile side effects and duplicates |

### 14.2. Interpreting Results

If payment latency rises first, followed by checkout p99 and timeout rate, traces confirm the dependency lies on the critical path. If connection pool wait rises next, waiting calls are holding checkout resources. If retry rate rises concurrently, check whether retries amplify load onto the provider.

If checkout properly returns a pending status while users lack final payment confirmation, do not count that as complete if the SLI requires finalized transactions. Track reconciliation time and pending transaction counts.

After the provider recovers, checkout p99 may normalize before all pending transactions settle. The dashboard should separately show service restored, pending transaction count, and reconciliation completion time.

### 14.3. Illustrative Pass Criteria

- Error rate of valid transactions stays within defined target.
- p95/p99 returns to target zone across consecutive stable windows.
- Retries do not grow unbounded and circuit breakers respond properly.
- Pool waits and in-flight requests return to steady levels.
- Zero duplicate payments or invalid order states.
- Pending transactions are reconciled.
- Outbox and queues drain within message age limits.

## 15. Observability Data Quality

Metrics, logs, and traces can also be missing, delayed, or inaccurate. Before using them as evidence, verify:

- Are all expected instances and services reporting data?
- Do counters reset on process restarts and aggregate properly?
- Do histogram buckets provide enough resolution around SLO thresholds?
- Are timestamps and timezones consistent?
- Is label cardinality growing abnormally?
- Does trace sampling drop rare failing requests?
- Do logs include correlation IDs while avoiding secrets or sensitive data?
- Do queue metrics measure committed messages or merely received ones?
- Are resource metrics scoped to container, node, or cluster?

Absence of telemetry does not mean the system is healthy. If an instance stops emitting metrics, total error counts can artificially drop. Monitor scrape target counts, telemetry freshness, dropped samples, or missing spans where supported. When data is insufficient, mark the report unknown and bound conclusions.

## 16. Observation Report Template for a Test Run

A report can follow this structure:

| Field | Contents |
|---|---|
| Experiment ID | Unique identifier of the run |
| Service/version | Service, release, configuration, and instance count |
| Scenario | Background load, soak, overload, fault injection, or failover |
| SLI/SLO | Definitions, thresholds, and measurement windows |
| Traffic | Request rate, transaction rate, and denominator |
| Errors | Total bad events, error rate, and breakdown |
| Latency | End-to-end and per-dependency p50/p95/p99 |
| Queues | Depth, oldest age, ingress/completion, lag, retries, dead-letter |
| Resources | CPU, memory, throttling, disk, network, pools, and saturation |
| Timeline | Fault, impact, detection, mitigation, service restored, recovery complete |
| Data checks | Missing/duplicate records, pending states, and reconciliation outcomes |
| Evidence | Dashboards, metric queries, traces, logs, and artifacts |
| Conclusion | Pass/fail/inconclusive against defined criteria |

Save dashboard queries or panel definitions alongside version info, not just screenshots. For aggregated metrics, record range, step, filters, and formulas so others can reproduce results.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Watching only HTTP 5xx | Misses timeouts and business errors | Measure end-to-end outcomes and classify errors |
| Watching only average latency | Hides tail latency | Use histograms and p95/p99 |
| Watching only queue depth | Misses stuck old messages | Track oldest age, lag, and completion |
| Watching only CPU | Misses pool exhaustion, locks, and I/O wait | Combine USE with RED |
| Averaging p95 across pods | Computes invalid global percentiles | Aggregate histograms before calculating |
| Counting retries as new transactions | Distorts SLI denominator | Separate logical requests from attempts |
| Putting per-user IDs in labels | Cardinality explodes | Use labels with bounded value sets |
| Alerting on every high metric | Alert fatigue | Alert on impact, SLOs, and actionable conditions |
| Stopping observation when fault ends | Misses backlogs and unconverged data | Monitor until recovery complete |
| Treating missing telemetry as zero errors | Artificially clean SLIs | Monitor telemetry completeness and unknown state |

## 18. Pre-Conclusion Checklist

- [ ] Error rates have clear denominators, units, and classification rules.
- [ ] Logical requests are separated from retry attempts.
- [ ] Latency is measured at appropriate boundaries with p50/p95/p99 distributions.
- [ ] Histograms are aggregated properly before computing percentiles.
- [ ] Timeouts and incomplete requests are not silently excluded.
- [ ] Queues track depth, oldest age, ingress, completion, lag, and dead-letter.
- [ ] Drain time is measured empirically, not merely estimated.
- [ ] CPU, memory, disk, network, pools, and saturation are tracked alongside SLIs.
- [ ] Dashboards separate outcome signals from diagnostic signals.
- [ ] Alerts have clear thresholds, pending durations, scope, and actions.
- [ ] Metrics, logs, and traces correlate via correlation IDs.
- [ ] Cardinality, timestamps, sampling, and telemetry completeness have been verified.
- [ ] Baseline, fault, mitigation, and recovery phases are analyzed separately.
- [ ] Backlogs, pending transactions, and data are reconciled after recovery.
- [ ] Report archives queries, configurations, and reproducible evidence.

Tracking error rates, latency, queues, and resource utilization helps teams trace from user outcomes to technical causes. Error rates require accurate denominators; latency must reflect the tail; queues must show both count and work age; resources must expose saturation and wait times. When signals correlate with SLIs/SLOs, logs, traces, and business data, teams can quantify impact, isolate causes, and prove recovery rather than relying on a single chart or health check.
