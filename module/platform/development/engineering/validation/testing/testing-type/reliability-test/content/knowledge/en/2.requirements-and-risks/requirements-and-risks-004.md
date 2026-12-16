# Classifying Impact on Service Outage, Slow Processing, or Data Errors

## Lesson Objectives

In reliability testing, a system may still return HTTP 200 while no longer being reliable: requests process too slowly, data state is wrong, or dependent services have partially failed. Therefore, reliability evaluation cannot rely solely on whether a process is still running or a server still responds.

After this lesson, you can:

- Distinguish impacts caused by loss of availability, processing speed degradation, and data corruption/discrepancy.
- Evaluate scope, duration, severity, and recoverability of a fault.
- Link each impact category to appropriate SLIs/SLOs and test evidence.
- Build scenarios for dependency failures, overload, long-running tests, failover, and data recovery.
- Verify recovery time objective (RTO) and recovery point objective (RPO) with measured results.

## 1. Why Classify Impact?

A technical fault only has operational meaning when we understand how it affects users, data, and business flows. The same root cause, such as a slow database response, can produce multiple consequences:

1. APIs time out and users cannot complete operations.
2. Request queues grow, processing times stretch, and subsequent operations are delayed.
3. The application retries requests without duplicate protection, causing one operation to be recorded multiple times.
4. Data is written in one service but not yet propagated to another, causing screens to display inconsistent states.

If the test team only records “service was slow,” it will miss risks of duplicate data or wrong states. If it only measures successful response rate, the system might achieve availability metrics while returning incorrect results. Impact classification guides the selection of the right metrics, fault injection methods, stop criteria, and evidence to collect.

## 2. Three Primary Impact Categories

### 2.1. Loss of Availability

An availability failure occurs when users or calling systems cannot complete a required function under committed conditions. Common symptoms:

- Connections refused, DNS fails to resolve, or service ports do not respond.
- APIs continuously return 5xx errors, close connections, or time out.
- A critical component such as authentication, database, or payment service is unreachable.
- Only one region, user group, or function is disrupted while the rest still operates.

Not every HTTP 200 response means the service is available. For instance, if an endpoint returns a maintenance notice page with code 200 yet cannot execute the business operation, that function is still unavailable from the user's perspective.

When evaluating, document clearly which function is unusable, which user group is affected, the failed request rate, outage duration, and whether an alternative path exists.

### 2.2. Performance Degradation or Slow Processing

Performance degradation occurs when the system still processes requests, yet response times, throughput, or job completion delays exceed acceptable levels.

Symptoms include:

- p95 or p99 latency climbs sharply even while average latency looks normal.
- Throughput drops, queues grow, or in-flight tasks accumulate continuously.
- Some requests time out on the caller side while continuing to execute on the server side.
- Retries, timeouts, and waiting connections increase load, creating an overload amplification loop.
- Background jobs complete late, causing data or notifications to arrive after the business needs them.

Average latency can hide a small group of very slow requests. Therefore, measure percentiles (such as p50, p95, p99), throughput, queue depth, and end-to-end completion time. For asynchronous tasks, measure both queue wait time and execution time.

### 2.3. Data Errors or Consistency Violations

A data correctness/integrity failure occurs when stored, read, transmitted, or aggregated data does not accurately reflect accepted operations.

Examples:

- Losing a record after the API already confirmed success.
- Processing one request twice and creating two transactions or two orders.
- Newer updates overwritten by a late-arriving stale update.
- Data in the primary service changed while replicas, search indexes, or reports hold stale state for too long.
- Events lost, replayed out of order, or processed repeatedly without deduplication.
- After failover, some confirmed transactions vanish or state across components cannot be reconciled.

Data errors may not halt the service. The system keeps replying quickly with expected status codes while business outcomes are wrong. Consequently, tests must verify postconditions, uniqueness, referential integrity, update ordering, and post-recovery data reconciliation.

### 2.4. Partial Failures and Cascading Failures

In distributed systems, faults rarely appear uniformly everywhere. A dependency might fail only in one region, one connection pool, or a fraction of requests. This is a *partial failure*. If the caller keeps retrying without bounds, holds connections too long, or leaves queues unbounded, a local fault can escalate into a *cascading failure*.

When classifying, describe separately:

- The fault-originating component and affected components.
- The proportion of requests impacted and the remaining functional parts.
- Fault-isolation mechanisms: timeouts, circuit breakers, bulkheads, retry limits, or bounded queues.
- Residual effects after the dependency recovers, such as backlog, unsynchronized data, or requests needing reprocessing.

## 3. Assess Impact Severity and Risk

Do not assign severity based solely on the error name or number of failed hosts. Evaluate at least the following dimensions:

| Dimension | Question to answer | Example evidence |
|---|---|---|
| Scope | How many users, tenants, regions, or functions are affected? | Error rate by region and by function |
| Business criticality | Can users continue critical workflows? | Rate of incomplete transactions, blocked business steps |
| Duration | How long does the fault last and does it recur? | Start time, recovery time, recurrence count |
| Performance | How slow do requests get, and how does backlog grow? | p95/p99, throughput, queue depth, timeout rate |
| Data correctness | Is data lost, duplicated, out of order, or wrong in state? | Pre/post reconciliation, missing or duplicate records, checksums |
| Detectability | Does alerting detect the fault promptly? | Time to detect, missed alerts, logs and traces |
| Recoverability | Can the system self-heal, fail over, or restore data? | RTO, RPO, backlog drain time, consistency check results |

### 3.1. Severity Tiering

You can use the tiering scale below as a starting example. Each organization should tailor definitions, thresholds, and response procedures to the criticality of the service.

| Level | Impact characteristics | Example |
|---|---|---|
| SEV1 – Critical | Wide outage of critical functions, severe data loss or corruption, no safe workaround. | Unable to persist transactions; confirmed data lost after region switchover. |
| SEV2 – High | An important function or large user group affected; performance or consistency misses commitments; intervention needed to recover. | High timeout rate; prolonged transaction state mismatch between two services. |
| SEV3 – Medium | Limited impact with a workaround; system retains most functionality. | One read region is slow; users can route to another region. |
| SEV4 – Low | Minor, short-lived impact or mainly affects non-critical tasks. | Background reporting updates late without affecting live transactions. |

When assigning a tier, cite supporting facts and confidence level. Do not downgrade severity just because no complaints arrived if telemetry shows failures are occurring. Conversely, do not inflate severity merely because one technical metric spiked before real impact is established.

### 3.2. Pre-Test Risk Assessment

Risk can be estimated from likelihood and impact. A simple scoring formula is:

\[
\text{Risk Score} = \text{Likelihood} \times \text{Impact}
\]

Each factor can be scored from 1 to 5 by team convention. Scores only support prioritization; record assumptions, scope, and rationale alongside them. For data errors, evaluate detectability and recoverability separately because consequences can surface late and be hard to reverse.

For example, losing connection to a lookup service might have medium likelihood and low impact if a valid cache exists. Losing connection to a transaction-persistence store can carry much higher impact. The same network error carries different risk depending on the service's role, retry policy, idempotency, and reconciliation capability.

## 4. Translate Impacts into SLIs and SLOs

A *Service Level Indicator (SLI)* measures service experience or outcome. A *Service Level Objective (SLO)* is the target set for that metric over a defined time window. Select SLIs covering all three impact categories.

| Impact category | SLIs to track | Illustrative target example |
|---|---|---|
| Availability | Proportion of valid business requests completing successfully | At least 99.9% over a 30-day window |
| Latency | End-to-end latency percentiles of key requests | p95 not exceeding 500 ms under defined load |
| Throughput | Completed requests or tasks per second/minute | Sustain expected load without accumulating backlog |
| Correctness | Proportion of operations with accurate, non-duplicate outcomes | Zero lost or duplicate transactions in the test suite |
| Consistency | Convergence time across replicas or services | Data converges within agreed limits |
| Recoverability | Function recovery time and acceptable data loss | RTO and RPO stay within approved targets |

Numbers in the table are purely illustrative. Real targets must come from business requirements, load characteristics, architecture, and service commitments. Never use a single SLI to represent total reliability. In particular, an availability SLI must define “success” by business outcome; a fast response with wrong data must not count as success.

A test target specification can be recorded like this:

```yaml
service: order-api
window: 30d
slos:
  availability:
    indicator: successful_valid_business_requests / eligible_requests
    target: 99.9%
  latency:
    indicator: end_to_end_request_latency
    percentile: p95
    target: <= 500ms
  correctness:
    indicator: lost_or_duplicate_committed_operations
    target: 0
recovery:
  rto: 15m
  rpo: 1m
```

This is an illustrative configuration, not a default for all systems. Before using it, agree on exclusions for invalid requests, denominator calculation, measurement window, data sources, and commit confirmation criteria.

## 5. Design Tests to Expose Impacts

Each scenario should start from a risk hypothesis and end with verifiable evidence. At minimum, a scenario needs: initial state, background load, injected fault, duration, impact scope, observed metrics, stop conditions, and recovery criteria.

### 5.1. Dependency Failure Testing

The purpose is to verify behavior when an external service or internal component is slow, disconnected, or returning errors.

Testable variants:

- Dependency refuses connections or returns controlled errors.
- Dependency responds slower than the caller's timeout.
- Flaky connectivity where only a percentage of requests fail.
- One region or replica becomes unreachable.
- Dependency recovers yet still has backlog or incomplete work.

Pass criteria include: bounded timeouts, retries with backoff and attempt limits, circuit breaker working properly, resources not held indefinitely, clear error reporting, and no duplicate or lost writes. After the dependency returns, verify the backlog drains completely and business state reconciles.

### 5.2. Overload Testing

Increase load in steps to locate where the system starts degrading and how it protects critical functions. Monitor simultaneously:

- Success rate, timeouts, and errors by request type.
- p50, p95, p99, and end-to-end processing time.
- CPU, memory, connections, thread/worker pools, and I/O.
- Queue depth, oldest task age, and backlog drain rate.
- Retry rate, intentionally rejected requests, and recovery after load drops.

The system passes when it exhibits controlled degradation: load limiting, early rejection, or prioritizing critical functions; no cascading failures; no data corruption; and return to stable state once load drops. Seeing low CPU alone is not enough to conclude spare capacity exists, as bottlenecks can sit in connections, locks, dependencies, or queues.

### 5.3. Long-Running Testing (Soak Test)

A soak test sustains representative load over an extended duration to uncover cumulative defects hard to surface in short runs, such as memory leaks, connection exhaustion, growing queue sizes, performance degradation, or overlapping periodic jobs.

The scenario must specify steady load, duration, background job cadence, ramp-up/down cycles, and safe stop thresholds. Record resource and latency trends over time rather than storing only run-wide averages. Afterward, check received vs. completed tasks, created record counts, duplicate/missing errors, and queue state.

### 5.4. Fault Injection and Failover

Fault injection introduces an intentional fault in a controlled test environment to observe detection, isolation, and recovery. You can simulate network disconnection, stopping a replica, adding latency, interrupting a dependency, or making a region unavailable.

Failover tests shifting load to a standby component. Verify:

1. The system detects the fault within expected time.
2. The standby component takes traffic and critical functions continue operating.
3. No two sides simultaneously accept unauthorized writes (*split brain*).
4. In-flight transactions reach a deterministic outcome: completed, safely retried, or routed to reconciliation.
5. When the old component returns, synchronization and failback do not lose or duplicate data.

Do not measure switchover time alone. Run data verification queries before, during, and after failover, and reconcile confirmed transaction counts against actual records.

## 6. Verify RTO, RPO, and Recovery Evidence

Two recovery objectives answer different questions:

- **RTO (Recovery Time Objective):** the maximum outage duration acceptable to the business before the service must be restored.
- **RPO (Recovery Point Objective):** the maximum time window of data that may be lost, measured against the recoverable data point.

For example, a 15-minute RTO means functions must be restored within 15 minutes from the agreed measurement start point. A 1-minute RPO means the recovered data point cannot fall more than 1 minute behind the incident mark under the specified measurement method. Both objectives must be derived from business requirements; do not infer them from backup speed or infrastructure configuration.

To verify, record at least:

| Evidence | Verification method |
|---|---|
| Incident start mark | Timestamp of fault action and moment the system stops serving the function |
| Recovery mark | Timestamp when end-to-end test transactions succeed steadily, not merely when processes start |
| Actual RTO | Elapsed time from agreed start mark to agreed recovery mark |
| Recovered data point | Latest timestamp or sequence number restored completely and validly |
| Actual RPO | Gap from reference data mark to recovered data point |
| Integrity | Reconcile counts, unique keys, referential relations, checksums, or transaction logs |
| Post-recovery stability | Monitor errors, latency, backlog, and consistency over a predefined stability window |

Do not conclude recovery succeeded just because health checks return green. A service may already accept requests while still having unprocessed backlog, unsynchronized replicas, or corrupted data. Recovery evidence must include end-to-end business transactions and data checks.

## 7. Combined Example: Order-Intake Service

Suppose a system has an order-intake API, a primary database, and a queue sending events to the inventory service. During testing, the team may encounter these situations:

| Situation | Impact to classify | Metrics and evidence | Test criteria |
|---|---|---|---|
| Database disconnected | Loss of order-write capability; may affect entire ordering flow | Write success rate, outage duration, connection errors | No false success confirmation; recover within RTO |
| Database responds slowly | Latency rises, timeouts and backlog grow; retries may amplify load | p95/p99, timeouts, connection pool, queue depth | Load is bounded; no infinite retry loops; backlog drains after recovery |
| Client resends request after timeout | Risk of duplicate orders | Processing count per idempotency key, unique order count | One business operation creates one order even when resent |
| Queue disrupted | Order-intake service keeps working while inventory gets status late | Oldest event age, queued event count, convergence time | Events not lost; state converges within defined limit |
| Failover to replica | Brief disruption or loss of unreplicated transactions possible | RTO, RPO, transaction sequences, data reconciliation | Within RTO/RPO; no confirmed records lost or duplicated |

This example shows a single incident can belong to multiple categories simultaneously. Record primary impact and secondary impact separately. For example, dependency error is the cause; inability to write orders is the direct impact; retries causing duplicate orders is the secondary data impact.

## 8. Classification and Scenario Design Workflow

You can apply this workflow to each risk:

1. **Identify functions and commitments:** which functions are critical, which SLIs/SLOs apply, and what RTO/RPO are agreed?
2. **Describe failure mode:** service down, slow response, wrong result, partial failure, or cascading failure?
3. **Define scope:** which users, tenants, regions, data, and business flows are affected?
4. **Estimate consequences:** operations blocked, delayed, lost, duplicated, or inconsistent; is there a workaround?
5. **Choose measurements:** availability, latency, throughput, correctness, consistency, backlog, RTO, and RPO.
6. **Design fault stimulus:** dependency failure, overload, long-running test, fault injection, or failover; state safe stop conditions.
7. **Define pass criteria:** measurement thresholds, expected behavior, recovery limits, and data check methods.
8. **Collect evidence:** logs, metrics, traces, timestamps, pre/post data, reconciliation results, and incident reports.
9. **Classify outcome:** severity tier, residual risk, root cause, and needed remediation actions.

Concise recording template:

```text
Risk:
Affected function:
Failure mode: availability | latency | correctness | consistency | partial failure
Scope and affected users:
Business consequence:
Related SLI/SLO:
Target RTO/RPO:
Fault scenario:
Safe stop conditions:
Pass criteria:
Evidence to save:
Severity level and rationale:
Residual risk:
```

## 9. Common Mistakes

- **Measuring only uptime:** misses slow responses, wrong data, or unfinished background tasks.
- **Measuring only average latency:** hides the very slow p95/p99 request group.
- **Treating HTTP 200 as business success:** misses wrong results or uncommitted states.
- **Checking only whether failover switched regions:** fails to verify split brain, lost data, duplicate transactions, and post-switchover stability.
- **Measuring RTO from server startup:** omits synchronization time, backlog processing, and business verification.
- **Skipping post-recovery state checks:** services may resume operating while data stays inconsistent.
- **Injecting faults without safety bounds:** can impact environments or data outside test scope.

## 10. Completion Checklist

- [ ] Clearly distinguished loss of availability, performance degradation, and data errors.
- [ ] Identified scope, duration, business consequences, and severity level.
- [ ] Each impact group has appropriate SLIs/SLOs or measurements.
- [ ] Scenarios cover dependency failures, overload, or long-running tests as appropriate.
- [ ] Failover is verified for both serving capability and data integrity.
- [ ] RTO/RPO are measured from agreed milestones with evidence.
- [ ] Checked backlog, consistency, and end-to-end transactions after recovery.
- [ ] Results include logs, metrics, traces, timestamps, and reconciliation data for independent verification.

A reliability test is valuable when it reveals which functions a fault impacts, how severely, how the system detects and recovers, and whether post-recovery data remains correct. Classifying impact across availability, performance, and data correctness is the foundation for building demonstrable measurements and test scenarios.
