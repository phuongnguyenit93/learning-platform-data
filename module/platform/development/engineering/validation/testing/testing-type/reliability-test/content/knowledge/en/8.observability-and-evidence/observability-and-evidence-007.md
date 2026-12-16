# Observing Components and the Whole System to Detect Cascading Effects

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), system observability answers two questions: what issue is a component experiencing, and how severely does it affect user journeys? Monitoring individual service health alone misses incidents where every component reports operational while end-to-end transactions crawl, data never completes, or queues grow continuously.

This lesson explains how to combine metrics, logs, traces, and events to observe both component-level and system-wide behavior. The focus is detecting **cascading failures**, where an initial fault or overload degrades dependent components sequentially, expanding incident scope and severity. These techniques support long-running tests, fault injection, failover, and recovery verification against RTO/RPO.

After this lesson, you can:

- Select appropriate observability signals for individual services and end-to-end journeys.
- Trace causal links across latency, errors, overload, and work accumulation.
- Correlate metrics, logs, traces, and events using correlation identifiers.
- Recognize signs of retry amplification, queue backlogs, resource exhaustion, and dependency propagation.
- Design controlled experiments and gather evidence before, during, and after incidents.
- Evaluate failover, recovery, and SLOs using business outcomes alongside observability data.

## 1. Observing at Two Levels

Reliability observability requires two complementary perspectives.

**Component level** shows how a service or resource behaves—for instance, order API error rate, database query latency trends, messages processed per minute by workers, or free slots in connection pools.

**System-wide level** shows whether users achieve their goals—for instance, ratio of orders created and queryable, time from cart confirmation to order ID receipt, missing or duplicate transaction counts, and delay from event emission until data becomes usable.

These two levels must connect. An API may return success codes while background work stalls; component dashboards stay green while user journeys remain incomplete. Conversely, a supporting service may report errors while the system protects core functions through graceful degradation.

| Perspective | Core Question | Example Signals |
|---|---|---|
| Component | Is the component handling load accurately and on time? | API error rate, p95 latency, CPU, memory, connections, busy workers |
| Dependency | Which downstream service is the component waiting on or impacted by? | Per-target timeouts, connection errors, wait times, circuit breaker states |
| Data flow | Does work and data reach its destination completely? | Queue lag, oldest message age, retry counts, mismatched records |
| System-wide | Do users accomplish their objective? | Journey completion rate, end-to-end duration, missing or duplicate transactions |
| Recovery | Have services and data returned to acceptable state? | Restoration time, replica lag, lost data, remaining backlog |

When designing dashboards, place journey metrics prominently and provide drill-down paths to related services. This helps operators detect user impact first, then trace root causes without manually stitching disconnected metric tables.

## 2. Selecting Signals: Metrics, Logs, Traces, and Events

No single observability data type answers every question. Combine the following.

### 2.1 Metrics — Trends and Magnitude

Metrics are time-series measurements suited to tracking trends, comparing against thresholds, and spotting anomalies. For each component, start with four signal groups:

- **Traffic:** requests, transactions, or messages per unit time.
- **Errors:** counts and ratios of failed requests, timeouts, retries, or invalid outcomes.
- **Duration:** median latency and percentiles such as p95 and p99.
- **Saturation:** utilization or remaining capacity of CPU, memory, threads, connection pools, disk space, and queues.

For infrastructure resources, USE is helpful: Utilization, Saturation, and Errors. For APIs, RED works well: Rate, Errors, and Duration. These are guiding frameworks so signals aren't missed; select metrics matching each component's nature.

| Component | Metrics to Watch | Warning Signs |
|---|---|---|
| API or gateway | Request rate, error rate, p95/p99, in-flight requests | Latency climbs at constant traffic; errors cluster on one route |
| Database | Query latency, connection usage, lock waits, replication lag, disk I/O | Pools near exhaustion, rising lock waits, lagging replicas |
| Worker | Active workers, processing duration, retries, completed tasks | Workers maximally busy while throughput drops |
| Message broker | Queue depth, oldest message age, publish/consume rate, redelivery | Queue grows continuously or old messages stall |
| External service | Latency, timeouts, per-provider error codes | Prolonged single-provider slowdown or regional errors |
| Overall system | Journey completion rate, end-to-end latency, unreconciled transactions | Individual components look healthy while user outcomes degrade |

Never look solely at averages. Averages hide slow request cohorts. Use percentiles to understand tail latency, and check sample counts to avoid drawing conclusions from tiny datasets.

### 2.2 Logs — Events and Context

Logs record what occurred at a moment in time. They explain why a request was rejected, which retry attempt ran, or how a worker transitioned states.

Operational logs should follow a consistent structure containing at minimum:

- Timestamp and severity level.
- Service name, environment, and version.
- Operation name or event type.
- Trace ID, span ID, or request ID to link related records.
- Outcome, error type, duration, and retry attempt count.
- Related dependency info when errors occur.

Example structured log with sensitive data stripped:

```json
{
  "timestamp": "2026-12-10T02:15:30Z",
  "level": "error",
  "service": "order-api",
  "operation": "authorize-payment",
  "trace_id": "trace-example-81",
  "request_id": "request-example-24",
  "dependency": "payment-provider",
  "duration_ms": 2400,
  "error_type": "timeout",
  "retry_attempt": 2
}
```

Never log passwords, tokens, full payment info, or unnecessary personal data. Use synthetic or masked identifiers when generating test data. Logs need enough context to investigate without creating security risks or runaway storage costs.

### 2.3 Traces — Path of a Transaction

Traces show which components a request traversed and how long each step took. Each span can represent an API call, database query, queue operation, or external service call.

For example, an order placement trace might show:

1. Gateway receives request in 20 ms.
2. Order API processes in 80 ms.
3. Inventory service returns in 40 ms.
4. Payment gateway call takes 2,300 ms and times out.
5. Order API retries, pushing total journey duration over threshold.

Traces reveal where time is spent and whether slow calls share a common dependency. When investigating cascading failures, inspect both wait time and active processing time; a service can exhaust resources merely holding requests awaiting responses.

### 2.4 Events — State Transitions and Recovery Milestones

Events mark significant transitions: failover initiated, replica promoted to primary, circuit breaker opened, worker restarted, or recovery completed. Record timestamps and correlation IDs to align with metrics, logs, and traces.

Events separate cause from effect. For example, database latency rising before failover points to the initial fault; latency rising after failover may reflect traffic shifting or data synchronization.

## 3. Correlating Signals to Follow a Journey

To stitch observability data across services, propagate correlation IDs throughout every step. Trace IDs identify an execution across components; request IDs or business transaction IDs tie back to business records. In asynchronous flows, place correlation IDs in message metadata so workers continue logging and tracing under the same journey.

Illustrative ordering flow:

```mermaid
flowchart LR
    U[User] --> G[Gateway]
    G --> O[Order API]
    O --> I[Inventory]
    O --> P[Payment provider]
    O --> D[(Order database)]
    D --> Q[Message queue]
    Q --> W[Background worker]
    W --> N[Notification service]
    O --> R[Order status]
```

On every edge, identify signals to collect: call duration, outcome, timeouts, retries, and pending calls. At every node, capture resource metrics and processing state. At the start and end of the journey, capture business outcomes to confirm whether the request truly completed.

Standardize metric names and semantics. For example, “request success” in one service might mean request accepted, whereas at the business layer it means the transaction is persisted and queryable. Sharing names or formulas across distinct concepts leads dashboards to false conclusions.

When adding metric labels, use bounded value sets like service, route, region, result, or dependency. Avoid user IDs, request IDs, emails, or free-text values as labels since every new value spawns a separate time series, spiking storage and query load. Detailed correlation IDs belong in traces or logs.

## 4. Recognizing Cascading Effects

Cascading effects occur when a single point of failure degrades dependent components in sequence. The initial fault may be small, yet waiting, retries, and shared resource contention spread impact across multiple services.

A common chain:

```mermaid
flowchart TD
    A[Provider responds slowly] --> B[Requests hold connections longer]
    B --> C[Thread or connection pool exhausted]
    C --> D[New requests wait or time out]
    D --> E[Client retries amplify traffic]
    E --> F[Queues and database load surge]
    F --> G[Other services degrade]
    G --> H[User journeys fail]
```

Look for chronological signs:

- A dependency's latency climbs before the calling service's latency climbs.
- In-flight requests or waiting connections rise while throughput stagnates.
- Retries, timeouts, or redeliveries rise, pushing actual internal traffic above original user traffic.
- Queues grow in both message count and oldest message age.
- CPU, memory, threads, connection pools, or I/O approach limits.
- A supporting service starts consuming resources needed by critical flows.
- Journey completion drops after component signals degrade.

Never infer causality simply because two metrics rise together. Use timestamps, traces, and events to confirm which signal appeared first, who calls whom, and whether config changes or load shifts coincided.

### 4.1 Mechanisms That Spread Failures

**Retry amplification:** multiple clients retry a slow or failing call simultaneously, sending extra load to a dependency right as its capacity drops. Monitor retry rate, average attempts per transaction, and total dependency calls vs. original requests.

**Mismatched timeouts:** outer-layer timeouts exceed what resources can sustain, holding requests and connections too long. Compare per-layer timeouts, actual processing duration, and waiting requests.

**Queue backlogs:** intake exceeds processing rate over sustained periods. Track both queue depth and oldest message age; queues with modest counts can still hold messages waiting far too long.

**Resource contention:** supporting features share CPU, threads, connection pools, or I/O with critical paths. Inspect resource consumption by workload and check whether throttling or disabling supporting features restores the main journey.

**Data contention and locks:** transactions compete for identical records or resources, inflating lock waits and reducing throughput. Watch lock wait time, slow queries, deadlocks, and rollback rates.

**Zone or node failure:** shedding load onto surviving nodes pushes them past spare capacity. Track per-node utilization before and after failover, connection distribution, and sync lag.

### 4.2 Signs of Graceful Degradation

Not every component failure should halt the entire system. Reliable designs isolate faulty features, cap retries, apply backpressure, shed load cleanly, or enter degraded modes.

During tests, verify whether:

- Critical features continue responding within defined bounds.
- Supporting features are throttled or paused per policy.
- Users receive clear statuses and can retry safely.
- The system avoids piling extra load onto failing dependencies.
- Data is buffered or marked for compensation without duplication.

## 5. Establishing a Baseline Before Injecting Faults

To measure how an experiment degrades a system, establish a baseline under normal conditions. The baseline should reflect realistic traffic and behavior, including peak cycles where applicable.

Before fault injection or failover, capture:

- Incoming traffic and per-journey distribution.
- Completion rates, error rates, and end-to-end latency percentiles.
- Metrics of core components and dependencies.
- Resource utilization, connection pools, and queues.
- Data sync lag, replica lag, and pending reconciliation transactions.
- Active alerts and ongoing operational events.

Use identical time windows and formulas when comparing baseline to test runs. If test load differs substantially from background load, document it so load effects are not misattributed to injected faults.

Baselines also anchor meaningful alert thresholds. Never set thresholds arbitrarily; combine SLOs, resource capacity, historical trends, and lead time before journeys break.

## 6. Using Observability to Design Reliability Tests

Every test should specify a hypothesis, scope, signals to watch, expected outcomes, and stop criteria. Change one factor at a time so impact can be attributed clearly.

| Test Type | Condition Created | Signals to Observe | Expected Outcome |
|---|---|---|---|
| Dependency failure | Timeouts, disconnects, or errors from an external service | Per-dependency latency and error rate, retries, pool usage, journey SLI | Fault isolated; journey reaches deterministic state; retries bounded |
| Latency increase | Inject controlled delay into a call | In-flight requests, threads, connections, p95/p99, timeouts | No unbounded queues; graceful degradation per policy |
| Overload | Step up traffic or hold sustained high load | Traffic, saturation, queue age, error rate, throughput | Saturation threshold identified; controlled load shedding |
| Queue backlog | Throttle consumers or pause workers | Queue depth, oldest age, consume rate, retries/redelivery | Early backlog detection; catch-up processing after worker recovery |
| Data fault | Duplicate/out-of-order events or mid-write interruption | Trace IDs, business transaction IDs, record states, reconciliation | Zero uncontracted data loss or duplication |
| Failover | Disable primary node under controlled conditions | Role transition events, connection errors, replica lag, journey SLI | Switchover within RTO; data within RPO limits |
| Soak test | Sustain representative load long term | Trends in memory, CPU, connections, queue age, latency, error rate | Zero cumulative degradation beyond acceptable bounds |

### 6.1 Small-Blast-Radius Fault Injection

Start with one dependency or defined failure mode. Specify target component, affected request percentage, duration, background load, and stop conditions. Expand scope only after gathering evidence of behavior.

Before starting, confirm how to halt fault injection and restore normal state. Monitor guardrail signals such as journey error rate, queue depth, resources, and unreconciled transactions. If any safety bound is breached, halt the test and execute prepared recovery steps.

### 6.2 Soak Tests and Cumulative Degradation

Soak tests hold steady or cyclic load long enough to expose defects invisible in short runs. Watch trends rather than endpoints alone:

- Does memory return to steady levels after each cycle?
- Do open connections creep upward?
- Do queues drain completely after peak periods?
- Does latency drift upward at constant traffic?
- Do error logs, retries, or failed jobs accumulate?
- Do disk usage and log write rates stay within limits?

If a metric climbs steadily, compare against processed request or task counts. For example, memory climbing temporarily then dropping after periodic cleanup differs fundamentally from memory rising continuously across load cycles.

## 7. Observing Failover and Recovery

Failover only proves switching to a standby component; it does not prove full system recovery. Observe three phases separately: pre-failover, during failover, and post-failover.

**Pre-failover:** capture primary/replica states, replication lag, per-node load, in-flight transactions, and journey baseline.

**During failover:** record trigger events, failure detection time, standby promotion time, connection errors, disrupted requests, and retry behavior. Verify clients reconnect properly rather than hammering the dead node.

**Post-failover:** verify journeys work again, in-flight transactions resolve deterministically, data reconciles, and backlogs clear. Track replication lag, missing/duplicate records, write errors, and latency until steady state returns.

Measure RTO from the agreed outage start milestone until the service meets acceptable serving criteria—not merely process startup. Verify RPO by comparing recovered data against pre-incident confirmed transactions to pinpoint the latest fully recovered data point.

| Milestone | Evidence to Archive |
|---|---|
| Incident detected | Alerts, threshold-breaching metrics, logs, or health check events |
| Recovery initiated | Failover/restore trigger event and executing actor or system |
| New role assumed | Primary/replica state, timestamp accepting connections |
| Journeys functional | Successful probe transactions and end-to-end SLIs back in bounds |
| Data verified | Reconciliation report, latest data point, and discrepancies |
| Recovery complete | Backlogs within limits, stable errors, SLO and RTO/RPO evaluated |

A failover dashboard should show component status alongside journey outcomes. If the standby took over yet users still cannot complete transactions, the test fails.

## 8. Evaluating SLIs/SLOs and Alerts

Journey-level SLIs must reflect outcomes users care about. Examples:

- **Completion rate:** valid journeys reaching final outcome divided by valid journeys started.
- **End-to-end latency:** duration from start until final result is usable; track p95/p99 or ratio within threshold.
- **Data freshness:** delay from event creation until data is ready at consumption point.
- **Integrity:** counts of missing, duplicate, or mis-stated transactions after reconciliation.

Illustrative SLO: over a 30-day window, at least 99.9% of valid ordering journeys must produce a queryable order; 95% of journeys must complete within 3 seconds. These numbers are illustrative only. Product and operations owners must agree on targets based on real needs and capacity.

The error budget is the allowable failure margin within the SLO window. For a success-rate SLO, error budget is roughly the allowable failure ratio multiplied by total eligible opportunities. When burn rate rises rapidly, investigate before failures exhaust the SLO.

Alerts should prioritize user impact and degradation velocity. Combine:

- Alerts on journey SLIs crossing thresholds.
- Alerts on rapid error budget burn rates.
- Alerts on component signals likely to cause breaches, such as climbing queue age or nearly exhausted connection pools.
- Alerts on data inconsistency or transactions stuck unreconciled past deadline.

An alert is useful only with a clear next action. Attach dashboards, sample traces, runbooks, and scoping guides to alerts. Avoid excessive alerting on brief metric noise; consider evaluation windows and impact scope.

## 9. Practical Example: Tracing a Slow Ordering Incident

Suppose during a load test, order completion drops and journey p95 rises. Initial dashboards show Order API still receives normal request volume while processing times lengthen. The test team investigates:

1. **Confirm impact:** compare started journeys against queryable orders. Check completion rates and end-to-end latency to verify user impact vs. internal warning.
2. **Locate slow step:** open traces of several slow transactions. Spans show payment gateway calls consume most of the duration.
3. **Inspect dependency:** payment gateway metrics show rising latency and timeouts. Order API holds many waiting requests; active connections and busy threads climb.
4. **Spot cascading effects:** retry rates climb, pushing calls to the payment gateway above original transaction volume. Order workers and database connection pools also begin queuing.
5. **Verify protections:** inspect circuit breakers, retry caps, and load shedding. If working properly, new load should be throttled and ambiguous transactions held for reconciliation.
6. **Monitor recovery:** once the dependency recovers, verify retries drop, queue age falls, workers clear backlogs, and orders become queryable with accurate payment states.

Required evidence includes representative traces, time-series metrics, retry logs, circuit breaker events, queue depth/oldest age, and transaction reconciliation results. Looking solely at an Order API latency chart neither explains the cause nor proves recovery.

## 10. Evidence Record per Test Run

A test run is evaluable and reproducible when its record captures both test conditions and observed outcomes. Archive:

| Group | Contents |
|---|---|
| Run identification | Test ID, application version, configuration, environment, timestamps |
| Scope | Journeys, components, dependencies, and regions included |
| Conditions | Background load, test data, fault injection type, rate, and duration |
| Baseline | Pre-test SLIs/SLOs, latency, error rate, saturation, queues, and data state |
| Execution | Event timeline, metrics, logs, trace IDs, and configuration changes |
| Impact | Failed/slow journeys, incomplete transactions, missing or duplicate data |
| Recovery | Detection time, failover/restore, journey restoration, RTO/RPO |
| Conclusion | Pass/fail criteria, test limitations, remaining defects, and follow-up actions |

When selecting traces and logs as evidence, save representative samples for successes, failures, and high latency. If tracing uses sampling, configure it to retain error or slow traces during testing. Ensure clocks across components are synchronized well enough to build timelines.

## 11. Common Observability Mistakes

- **Having only per-service dashboards:** misses failed journeys or incomplete data. Place end-to-end SLIs next to component metrics.
- **Looking only at averages:** hides slow tail requests. Use p95/p99 and inspect sample counts.
- **Missing correlation IDs:** logs and traces of the same transaction cannot be joined. Propagate trace IDs or transaction IDs across both synchronous and asynchronous paths.
- **Confusing correlation with causation:** two metrics rising together does not prove one caused the other. Build timelines and inspect dependency call paths.
- **Ignoring queue age:** queue depth can stay flat while old messages remain stuck. Track oldest message age and consumption rate.
- **Observing only during failures:** lacking a baseline obscures where degradation started. Collect signals before, during, and after tests.
- **Treating failover as complete recovery:** a running standby does not prove data and transactions are accurate. Check journey SLIs, reconciliation, and backlogs.
- **Labeling metrics with high-cardinality data:** unbounded time series overload observability backends. Keep correlation IDs in traces/logs and use bounded label domains.
- **Failing to define stop conditions:** fault injection can exceed expected blast radius. Set safety bounds and prepare stop/recovery procedures beforehand.

## 12. Completion Checklist

Before concluding a reliability test, confirm:

- [ ] Component-level metrics and journey-level SLIs exist.
- [ ] Metrics cover traffic, errors, duration, and saturation suited to each component.
- [ ] Logs, traces, and events carry correlation IDs to reconstruct journeys.
- [ ] A pre-test baseline exists using identical formulas for post-test comparison.
- [ ] The originating dependency fault and subsequent affected steps can be identified.
- [ ] Retries, timeouts, queue age, connection pools, lock waits, and shared resources were observed as appropriate.
- [ ] Fault injection and soak tests have explicit scope, hypotheses, signals, and stop criteria.
- [ ] Failover is verified by journey outcomes, data integrity, and RTO/RPO.
- [ ] Evidence suffices for others to audit conclusions and reproduce test conditions.
- [ ] Limitations, discrepancies, and remediation actions are documented.

## Conclusion

Component-level observability locates where faults originate; system-wide observability reveals whether those faults prevent users from completing goals. When metrics, logs, traces, and events are correlated by journey and timeline, test teams can trace cascading effects, catch overload and retry amplification early, and evaluate failover and recovery accurately. Sound evidence must demonstrate both technical causes and business outcomes, including data integrity and compliance with SLI/SLO and RTO/RPO targets.
