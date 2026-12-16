# What an Error-Free Test Run Can and Cannot Prove

A test run that records no errors is a good outcome, yet its meaning has limits. That result tells you how the system behaved under a specific configuration, load, time interval, and set of conditions. It does not automatically prove the system will always remain stable, withstand every incident, or meet SLOs under all circumstances.

In reliability testing, it is essential to state conclusions proportional to the evidence. We need to know what was observed, which conditions were tested, which measurements could detect faults, and which scenarios remain untested. This lesson helps distinguish a single run where "no errors were seen" from strong evidence of a service's operational, fault-tolerance, and recovery capabilities.

## 1. An "Error-Free" Result Is Always Bound to Test Scope

A test result is meaningful only when placed in the context of the run. At minimum, record:

- **Version:** source code, configuration, data schema, and dependent components used.
- **Environment:** infrastructure, deployment region, instance count, network config, and test data.
- **Load:** traffic volume, request distribution, data size, concurrency level, and how load ramped up or down.
- **Duration:** start time, end time, and operational cycles traversed.
- **Fault conditions:** which dependencies were healthy, which were slowed or severed, and which incidents were proactively induced.
- **Measurements and criteria:** which SLIs, alert thresholds, assertions, logs, traces, and data checks were used to detect errors.

Therefore, the conclusion "the system has no bugs" is overly broad on its own. A more verifiable statement is:

> With the recorded version and configuration, the system handled 500 requests/second for 60 minutes in the test environment. No failed requests were recorded by the test harness; p99 latency and success rate remained within set thresholds. The run induced no database or network incidents, so it does not yet provide evidence on failover or recovery.

This statement tells the reader exactly what was observed and what remains open.

## 2. What Can an Error-Free Run Prove?

If measurements and the test harness work properly, an error-free result can support several limited conclusions:

1. **Executed flows worked under the tested conditions.** Requests, background jobs, or data operations included in the scenario completed according to defined assertions.
2. **Measured SLIs met thresholds during that interval.** For example, request success rate, p95 or p99 latency, throughput, queue depth, and resource utilization all stayed within bounds.
3. **The system withstood the generated load.** If load is sufficiently representative and properly measured, you have evidence of behavior at that load, request profile, and duration.
4. **Observability mechanisms can detect errors within the test scope.** This holds only when it has been verified that metrics, logs, traces, and assertions actually catch sample fault cases.
5. **A fault-tolerance mechanism operated in the scenario that was triggered.** For instance, if you proactively stopped an instance, confirmed traffic shifted to remaining instances, and checked SLIs during switchover, results can support conclusions about that failover scenario.

The last point needs clear distinction: observing a system running normally does not prove failover mechanisms work. To draw conclusions about a mechanism, the test must actually trigger that mechanism and verify its outcome.

## 3. What Can an Error-Free Run Not Yet Prove?

### 3.1. Does Not Prove the System Will Never Fail

It is impossible to test every combination of load, data, event ordering, configuration, and potential incidents. A rare fault may appear only when multiple conditions converge, such as a request arriving just as a node changes roles, a queue is nearly full, and a dependency responds slowly.

A scenario that does not pass through a fault's triggering condition cannot be used to rule out that fault.

### 3.2. Does Not Automatically Prove SLOs Over the Entire Measurement Period

An SLI measures service behavior, such as request success rate or latency. An SLO is the target set for an SLI over a defined time window. An experiment lasting a few hours can check capacity and operational assumptions, yet does not automatically prove a monthly SLO if scope, traffic, and observation duration are not equivalent.

For example, an SLO may require 99.9% successful requests over a 30-day window. A 30-minute run with zero failed requests only shows no errors were observed during those 30 minutes. It does not replace continuous SLI measurement over the 30-day window. When evaluating, examine error rates, total eligible events, traffic exclusions, measurement window, and error budget.

### 3.3. Does Not Prove Fault Tolerance If No Faults Were Injected

If databases, caches, message brokers, and external services all remained healthy throughout the run, results do not show how the system reacts when a dependency disconnects, increases latency, returns errors, or rate-limits.

Similarly, running multiple instances is insufficient to prove failover. You must proactively make an instance or zone unavailable, then verify traffic reroutes, how in-flight requests resolve, and whether the system returns to a steady state.

### 3.4. Does Not Prove Data Consistency or Durability If Only Responses Are Checked

An API can return HTTP 200 yet write incomplete data, duplicate records, or update out of order. A request confirmed as successful can also be lost after an incident if data was not durably persisted per commitment.

To draw conclusions about data, inspect state after writes and after recovery: record counts, identifier keys, relationships across tables, event ordering, idempotency, duplicate records, missing records, and confirmed successful transactions. For asynchronous systems, clearly define when data must converge and what conditions count as consistent.

### 3.5. Does Not Prove Long-Running Stability If Duration Is Too Short

A short test can miss time-accumulating issues such as memory leaks, unreleased file descriptors, steadily growing queues, exhausted connection pools, logs or temp data filling storage, malfunctioning periodic tasks, and performance degradation after many cycles.

Suitable duration depends on system characteristics. Cover important cycles such as hourly jobs, daily batches, token lifecycles, log rotation, or load ramp periods. Running longer without tracking cumulative metrics can still miss issues.

### 3.6. Does Not Prove RTO/RPO If Recovery Was Not Executed

RTO (Recovery Time Objective) is the target time to restore a service after disruption. RPO (Recovery Point Objective) is the maximum acceptable data loss, typically expressed as a time interval of data.

If tests neither induce incidents nor execute recovery procedures, you have no actual measurements for these two objectives. Process restart time is not necessarily service recovery time either: a system should be considered recovered only when it meets agreed serving criteria and required data checks have completed.

## 4. Why Observing Zero Errors Still Does Not Mean Zero Failure Probability

A simple statistical model helps illustrate the limits of trial counts. Suppose each opportunity for failure is independent, has the same failure probability, and the test harness detects every failure of the kind examined. If you run n trials with zero errors observed, a common rule-of-thumb 95% upper bound for the failure probability is roughly 3/n.

Example:

| Independent Trials | Zero Errors Recorded | Approximate 95% Upper Bound |
|---:|---:|---:|
| 100 | 0 | 3% |
| 1,000 | 0 | 0.3% |
| 100,000 | 0 | 0.003% |

This is a statistical interpretation for one event type under stated assumptions, not a direct forecast of the entire service's error rate. Real requests are often correlated: many requests share a node, database connection, configuration version, or the same traffic surge. In that case, 100,000 requests do not necessarily equal 100,000 independent trials.

Results also depend on fault-detection capability. If assertions check only HTTP status codes without checking post-write data, data-loss errors can occur while the run still reports success. Large sample counts cannot compensate for a flawed measurement or an unobserved failure type.

Therefore, when using zero-error metrics, specify the counting unit, independence assumptions, sampling method, and scope of faults the measurement can detect.

## 5. Each Test Type Produces One Kind of Evidence

| Test Type | Evidence Obtainable | What Remains Unproven Without Additional Steps |
|---|---|---|
| Load and performance testing | Throughput, latency, error rate, and resource usage at tested load levels | Capacity beyond thresholds, behavior under prolonged overload, or when dependencies degrade |
| Long-running testing | Resource trends, stability, and cumulative issues across observed cycles | Stability across all seasons, all cycles, or all configurations |
| Fault injection | Response to proactively induced faults, such as timeouts, disconnects, or stopping instances | Response to uninjected faults, combined faults, or larger blast radii |
| Failover testing | Ability to shift traffic or roles in a specific failover scenario | Data recovery, correctness of all in-flight transactions, or failover in other regions |
| Data consistency testing | Completeness, uniqueness, ordering, and reconcilability of checked data | Durability across all incident types or with data outside the test set |
| Recovery drills | Measured recovery time and recovered data point in the executed scenario | RTO/RPO for all disasters, deployment regions, or other recovery procedures |

Test types complement one another. A load test does not replace fault injection; a failover test does not replace data reconciliation; and one successful recovery does not automatically prove SLOs in daily operations.

## 6. Designing Tests for Valid Conclusions

### Step 1: Write Testable Questions and Hypotheses

Avoid vague goals like "confirm system stability." Describe the behavior to verify, triggering conditions, and expected outcomes.

Examples:

- When an application instance stops abruptly, traffic shifts to healthy instances within 60 seconds.
- When database latency increases, failed request rate does not exceed the test threshold and queues do not grow continuously.
- After restoring from backup, confirmed successful transactions can be reconciled and data loss stays within the set RPO.

### Step 2: Select SLIs, SLOs, and Run Thresholds

Select metrics reflecting user experience and internal state. A measurement set may include:

- Request success rate and error rate by category.
- p50, p95, p99 latency, along with timeout durations.
- Throughput, concurrent requests, and queue depth.
- CPU, memory, disk I/O, network, connection count, and connection pool state.
- Retry rate, circuit breaker open counts, and dependency unavailability duration.
- Counts of records created, updated, confirmed, reconciled, and duplicates or omissions detected.

Define measurement windows and thresholds before running. An average SLI can mask severe latency spikes; therefore inspect percentiles and time-series charts rather than relying on one aggregate number at the end.

### Step 3: Generate Load Close to Real Behavior

Describe request distribution, read/write ratio, payload size, concurrent users, ramp-up timing, and hold duration. Include both baseline load and peak bursts if meaningful for the service.

Overload scenarios should ramp load under control to find saturation points. Observe how the system rejects or queues work, bounds retries, protects dependencies, and recovers after load drops. A system reporting no errors briefly at low load provides no evidence about overload behavior.

### Step 4: Select Faults to Inject Proactively

List dependencies and fault types that could affect the service. Depending on architecture, test timeouts, disconnects, increased latency, error responses, rate limits, process termination, node loss, or region switchover.

For each fault, specify:

- Affected component and blast radius.
- How to induce the fault and how to confirm the fault actually occurred.
- Expected application behavior: retries, timeouts, circuit breakers, fallbacks, or failover.
- SLIs to monitor while the fault is active.
- Test stop conditions and how to return the system to normal state.

If you inject a fault without confirming its effect actually reached the component under test, results may be invalid. For example, slowing a proxy does not prove the application handled database timeouts properly if requests never reached the database.

### Step 5: Verify Data Before, During, and After Incidents

For write operations, save a set of transactions with identifiers for reconciliation. Check cases such as:

- Whether a transaction resent due to client timeout creates duplicate records.
- Whether confirmed transactions survive after failover or recovery.
- Whether events are lost, replayed, or processed out of order.
- Whether final data converges according to designed consistency rules.
- Whether related records preserve constraints and relationships post-recovery.

Clearly distinguish transactions confirmed, in-flight, and unconfirmed at the time of the incident. Handling policies for these three groups may differ and must be reflected in test criteria.

### Step 6: Measure Recovery Against Service Criteria

Record disruption start time, detection time, recovery start time, traffic return time, and time when the service fully meets criteria. RTO should be measured until the service genuinely reaches agreed serving levels again.

To evaluate RPO, identify the newest recoverable data point and compare it against confirmed pre-incident transactions. Explicitly record what data was lost, what was replayed, and reconciliation outcomes. Do not infer RPO solely from when a restore operation finishes.

### Step 7: Retain Sufficient Evidence for Others to Re-Verify

A reproducible report should contain application version and configuration, environment description, load characteristics, duration, list of induced faults, timestamps of key milestones, SLIs over time, relevant logs/traces, and data reconciliation results. Note unexecuted steps, missing measurements, or environmental deviations.

## 7. Example: Payment API with Zero Errors in a Normal Run

Suppose a payment API runs for 30 minutes at 40% of peak load. All requests in the report succeed and p99 latency stays below threshold. Database, cache, and external payment gateway all operate normally. The test harness verifies only response codes and response times.

This result supports the claim that the API handled the generated load pattern for 30 minutes under current measurements. However, it does not answer:

- What happens when the payment gateway times out and clients resend requests?
- Does the system avoid creating duplicate transactions or charging twice?
- Does traffic shift to other instances when one node stops?
- Do queues grow unboundedly when the database is slow?
- Do confirmed transactions remain intact after recovery?
- Does the service return to required serving levels within RTO and keep data within RPO?

To gain broader evidence, expand the plan into separate runs: run baseline and peak load; hold load long enough to observe resource trends and periodic tasks; induce timeouts or rate limits on dependencies; stop an instance to verify failover; resend transactions with the same idempotency key; and execute the recovery procedure and data reconciliation.

Suppose the recovery scenario targets RTO under 5 minutes and RPO under 1 minute. The report must record disruption timestamp, timestamp when service meets criteria again, recovered data point, and reconciled transaction list. If the service works again after 3 minutes yet lost 4 minutes of pre-incident data, RTO met its target while RPO failed. The two outcomes cannot be merged into a single claim of "recovery succeeded."

## 8. Writing Test Conclusions

A good conclusion should separate three parts: **observed**, **can conclude**, and **no evidence yet**.

| Section | Question to Answer |
|---|---|
| Observed | What were the version, environment, load, duration, induced faults, SLIs, and data check results? |
| Can conclude | Which behaviors were verified under those exact conditions? |
| No evidence yet | Which dependencies, load levels, fault types, time windows, data, or recovery procedures remain untested? |

The following template can be used in reports:

**Scope:** [version, environment, configuration, load, and duration].

**Measurements:** [SLIs, thresholds, sample size, detected errors, and data check results].

**Supported conclusions:** [behaviors verified within the test scope].

**Limitations:** [untested conditions, missing measurements, or remaining assumptions].

**Next verification steps:** [scenarios to run to gather missing evidence].

Avoid absolute statements like "the system has zero bugs," "reliability is guaranteed," or "safe recovery proven" if evidence comes only from a normal run. Use scoped phrasing such as "no errors recorded under defined assertions at the tested load and duration" or "failover met criteria in the single-instance termination scenario."

## 9. Key Takeaways

An error-free test proves that errors were not detected within the observation scope of that run. The value of the result depends on load representativeness, condition coverage, measurement quality, and data verification capability.

To evaluate reliability, combine load testing, long-running tests, fault injection, failover, data consistency checks, and recovery drills. Each test contributes one piece of evidence. The final conclusion must indicate which evidence supports SLIs/SLOs, which confirms fault tolerance, and in which scenarios RTO/RPO were measured.
