# Distinguishing Reliability Testing from Load, Security, and Chaos Engineering

Reliability testing evaluates whether a system continues delivering service at its committed level under normal operating conditions, fluctuating load, component failures, and recovery processes. The goal is to verify the attributes users actually depend on: whether the service is available, responds fast enough, processes data accurately, withstands incidents, and recovers within allowed limits.

Load testing, security testing, and chaos engineering can all provide evidence for reliability. However, each activity answers a different question. Distinguishing them properly helps teams choose appropriate scenarios, metrics, and pass criteria, rather than using one load test or one service interruption to conclude the entire system is reliable.

## 1. What Does Reliability Testing Verify?

Reliability is a system's ability to perform its required function consistently over a specified period of time and under defined conditions. In practice, a reliable system needs to satisfy several related attributes:

- **Availability:** users can use the functionality when needed.
- **Correctness:** the system returns accurate results, applies business rules properly, and does not corrupt data.
- **Performance under conditions:** latency and throughput remain within acceptable bounds.
- **Resilience:** the system can continue operating or degrade in a controlled way when part of it fails.
- **Recoverability:** the service and data can be restored within RTO/RPO targets.
- **Durability and consistency:** confirmed data is preserved and related replicas or components converge per designed rules.

Not every system needs the same level for each attribute. Start from user journeys and service commitments, then identify which attributes matter for that function. For example, for payments, returning HTTP 200 while creating two transactions for one request remains a critical defect. For a public lookup page, some auxiliary features may be permitted to degrade temporarily if the core function remains usable.

Reliability testing is the activity of verifying reliability objectives using observable conditions and evidence. It may include long-running tests, overload testing, dependency failure simulation, failover, backup restoration, and data consistency verification.

## 2. SLIs and SLOs Turn Expectations into Test Criteria

To conclude whether a scenario passes, the team must define how to measure before running.

- **SLI (Service Level Indicator):** a metric measuring an aspect of a service, such as request success rate, p95 latency, error rate, data freshness, or recovery duration.
- **SLO (Service Level Objective):** a quantitative target for an SLI over a specific time window.
- **SLA (Service Level Agreement):** an agreed service commitment with customers or consumers. An SLO is typically an internal operational target to manage meeting that commitment; an SLA may stipulate consequences when missed.

Illustrative example for an ordering API:

| SLI | Measurement | Illustrative SLO |
|---|---|---|
| Valid request success rate | Valid requests completing accurately / total valid requests | At least 99.9% over a 30-day window |
| Latency | p95 percentile of response time | p95 no higher than 300 ms during peak hours |
| Order correctness | Number of orders created exactly once with exact total | No duplicate orders or wrong totals in the test set |
| Recovery time | Duration from incident start until business function recovers | No more than 15 minutes |
| Data loss | Time interval of confirmed data that cannot be recovered | No more than 5 minutes |

The figures above merely illustrate how to write targets. Projects must substitute actual business requirements, architecture, risk levels, and commitments. For ratio-based SLIs, clearly define the denominator: are user-canceled requests, malformed requests, or client-side errors included? For latency, specify percentiles, endpoint scope, measurement window, and how timed-out requests are handled.

An SLO must also tie to critical journeys. Measuring only process health or server response counts can miss cases where the service is "up" yet users cannot complete checkout. Therefore, measure from the user's perspective or via synthetic transactions, while cross-referencing internal metrics, logs, and traces.

When an SLO is defined over a time window, the allowable error rate or outage budget remaining is often called the **error budget**. Reliability testing can use these targets and budgets to assess risk of changes, though a short test run does not by itself prove a long-term SLO is met in production.

## 3. How Does Reliability Testing Differ from Related Activities?

| Activity | Primary Question | Common Measurement Focus | Relationship to Reliability |
|---|---|---|---|
| Reliability testing | Does the service maintain proper behavior and recover to targets under defined conditions? | SLIs/SLOs, errors, correctness, failover, RTO/RPO, stability over time | Evaluates reliability outcomes across multiple conditions |
| Load testing | With what performance does the system handle expected or elevated load? | Throughput, latency, CPU, memory, queue depth, saturation | Reveals capacity and degradation points; serves as one source of reliability evidence |
| Security testing | Can the system resist unauthorized access, exploitation, or actions? | Vulnerabilities, access controls, confidentiality, integrity, and attack resistance | Protects attributes that can affect reliability; overlaps in parts but has distinct goals |
| Chaos engineering | Do hypotheses about behavior under disruption hold true under experimental conditions? | Behavior under fault injection, blast radius, detection, containment, recovery | A controlled experimental method to uncover reliability weaknesses |

### 3.1. Compared to Load Testing

Load testing focuses on how the system responds under a specified load level. Common variants include:

- **Load test:** running at expected or peak load to verify performance.
- **Stress test:** pushing load beyond expected thresholds to find limits and how the system degrades.
- **Spike test:** changing load abruptly to test adaptability.
- **Soak test (endurance test):** maintaining load over a long period to uncover cumulative issues such as memory leaks, connection pool exhaustion, or steadily growing queue depth.

A load test may show an API responds at 2,000 requests/second, yet does not prove the system handles a disconnected database, a stopped node, or data restoration properly. Conversely, reliability testing may use that same load level to test whether the service still meets SLOs when a dependency slows down or an instance fails over.

Soak testing is an example of overlap: it is often categorized under performance testing, yet its results also provide evidence of long-term stability. The test category name matters less than the objectives, conditions, and pass criteria documented in the plan.

### 3.2. Compared to Security Testing

Security testing evaluates a system against threats and unauthorized behavior. It may examine authentication, authorization, secrets management, input vulnerabilities, encryption, tenant isolation, and resistance to denial-of-service attacks.

Reliability and security intersect on several attributes:

- Denial-of-service attacks can degrade availability.
- Improper access permissions can allow data modification or deletion, affecting integrity and recoverability.
- Authentication or certificate management errors can prevent legitimate services from reaching dependencies.
- Overload protection mechanisms can reject legitimate users if misconfigured.

However, a system that handles heavy load well is not necessarily safe against unauthorized access. Likewise, security testing does not replace failover or data recovery testing. Reliability plans should coordinate with security plans on scenarios affecting availability, integrity, and recoverability, while maintaining separate security criteria.

### 3.3. Compared to Chaos Engineering

Chaos engineering is a way of testing hypotheses about system behavior by proactively inducing controlled disruptions. An experiment typically contains:

1. Defining a steady state to observe, such as order completion rate and p95 latency.
2. Formulating a testable hypothesis, e.g.: "If one instance of the inventory service stops, users can still place orders within SLO."
3. Bounding blast radius and stop conditions.
4. Injecting a controlled fault.
5. Observing metrics, logs, traces, and business behavior.
6. Restoring the environment, analyzing results, and turning findings into improvements.

**Fault injection** is the technique of creating faults such as timeouts, disconnects, error responses, latency, or stopping processes. A single fault injection test is not necessarily full chaos engineering. Chaos engineering adds hypotheses, steady state, scope controls, observation, and learning from outcomes.

Reliability testing may use fault injection or a chaos experiment to verify reliability goals. Yet the two concepts are not synonymous: reliability testing is the broader evaluation scope, while chaos engineering is a specific experimental methodology. Reliability can be tested using backup recovery checks, soak tests, or consistency checks without running a chaos experiment.

## 4. Scenario Categories Commonly Used in Reliability Testing

A good test suite covers before, during, and after incidents. The categories below should be selected based on actual architecture and risks.

### 4.1. Dependency and External Service Failures

Examples: payment service, database, cache, message broker, or vendor API timing out, returning errors, or disconnecting.

Things to verify:

- Are timeouts clearly bounded and aligned with the end-to-end latency budget?
- Are retries bounded in count, with backoff and jitter, avoiding retry storms?
- Does a circuit breaker stop calls during sustained dependency failure and allow controlled probing?
- Can functionality degrade safely? For example, displaying an in-progress state instead of confirming payment success without an outcome.
- Do requests carry idempotency keys or equivalent mechanisms so retries do not create duplicate transactions?
- When the dependency recovers, do queues and backlogged requests drain without causing another overload?

Pass criteria must tie to business behavior. For example, when the payment gateway times out, the system may return an "indeterminate" status and allow querying the result again. The system must not infer payment failed and create a new transaction, nor report success without confirmation.

### 4.2. Overload and Controlled Degradation

Overload occurs when demand exceeds the processing capacity of one or more components. Increasing request volume is only one way to generate load; teams should also monitor CPU, memory, connection pools, thread pools, file descriptor limits, queue depth, and queue consumption rate.

Things to verify:

- Does the system detect saturation before the entire service loses responsiveness?
- Do backpressure, rate limiting, or load shedding protect core components?
- Do high-priority functions keep operating when auxiliary functions are throttled?
- Do rejected requests return clear errors and allow safe retries?
- When load drops, does the system return to steady state or remain stuck with a lingering backlog?
- Do retries from clients and workers create a secondary load spike once the system begins recovering?

Do not evaluate solely by whether the server stayed up. A system that rejects a portion of requests in a controlled way can be more reliable than one that accepts every request and then loses data or hangs all functions.

### 4.3. Long-Running Tests (Soak/Endurance)

Long-running scenarios maintain load and environmental conditions long enough to reveal cumulative issues. Duration should depend on operational cycles, resource growth rates, and risk levels; running for a few minutes is rarely enough to draw conclusions about behavior after many hours or days.

Track trends rather than checking only end-point values:

- Do memory, heap, and object counts grow continuously?
- Are connections or threads leaked or failing to be released?
- Does queue depth grow even when input and output throughput appear nearly balanced?
- Do error rates and latency worsen gradually over time?
- Do expiring tokens, sessions, certificates, cache entries, or leases trigger periodic errors?
- Do logs, temporary files, or telemetry data fill up storage?

Save baseline, time-series metrics, input load, configuration, and events occurring throughout the run. Capturing only a single metric snapshot at the end makes it hard to determine when issues started and whether they correlate with load changes.

### 4.4. Failover and Standby Switchover

Failover verifies whether the system transitions from a failing component to a standby component as designed. Targets may include an application instance, node, availability zone, database primary, or network path.

Scenarios must define beforehand:

- Which fault triggers failover and how long detection takes?
- Is there an outage during election or ownership transfer?
- Do clients reconnect and continue requests safely?
- Is there a risk of split-brain, two primaries writing simultaneously, or losing processing order?
- How much replication lag exists between primary and replica at switchover time?
- After failover, does the system meet SLIs/SLOs and can it fail back safely?

Successful failover does not simply mean a new node is running. In-flight transactions, confirmed data, post-switchover consistency, and critical user journeys must all be verified.

### 4.5. Data Consistency and Integrity

Distributed incidents can produce duplicate writes, missing writes, out-of-order updates, partial updates, or temporary divergence across replicas. Scenarios must inspect both immediate data and converged post-recovery state.

Examples in an ordering flow:

- A request is sent multiple times because the client did not receive a response.
- A worker receives the same message multiple times after a timeout or restart.
- Messages arrive out of order or are processed after a newer update message.
- A transaction succeeds in the database, but the message publishing step fails.
- A replica lags behind sync during failover.
- A recovery process reruns a partially processed batch.

Define **invariants** for reconciliation, such as: one idempotency key creates at most one order; order total equals sum of line items and tax; balances stay non-negative; every confirmed transaction has a reconciliation trail. For eventual consistency, specify allowed convergence time and required final state. "Data will sync eventually" is not a pass criterion without a time limit or proof method.

### 4.6. Post-Incident Recovery and Backup/Restore

Recovery testing verifies an organization can return functionality and data to an acceptable state after an incident. Restores should run in a suitable environment, verifying backups are readable and usable, checking permissions, configs, encryption keys, dependency restoration order, and reconciliation steps.

Actual duration and actual data loss must be measured to compare against RTO/RPO. A backup created successfully does not prove recovery from that backup is possible. You must perform the restore and verify post-recovery data using both technical and business checks.

## 5. Understanding and Measuring RTO/RPO

**RTO (Recovery Time Objective)** is the maximum outage duration acceptable to the business before the service needs to be restored. In testing, teams must agree on the measurement start point, such as when the incident begins causing impact, and the end point, such as when critical business journeys are operating stably again.

**RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as the time interval between the incident timestamp and the newest recoverable data point. A 5-minute RPO means the business accepts losing at most roughly 5 minutes of pre-incident data per agreed definition. An RPO of 0 requires zero loss of data within committed scope.

| Attribute | Question to Answer | Test Evidence |
|---|---|---|
| RTO | How long does it take for business functionality to work again? | Timestamps of incident, detection, recovery start, failover/restore completion, and first verified successful transaction |
| RPO | How much recorded pre-incident data may be lost? | Last transaction timestamp before incident, recovery log/offset/LSN or checkpoint, and reconciliation of missing transactions |

Example: a service has a target RTO of 15 minutes and target RPO of 5 minutes. During a recovery test, the team records when the fault starts, when the on-call engineer receives the alert, when the database is restored, and when the API and ordering journey operate stably. The team then compares transactions confirmed prior to the incident with post-recovery data to identify missing intervals. If the service works again after 10 minutes yet lost 12 minutes of data, RTO passes while RPO fails.

Do not confuse RTO with server boot time, nor RPO with backup job runtime. RTO/RPO must reflect recovery of business capability and data. If the service answers health checks yet users cannot read orders or complete payments, business functionality is not considered recovered.

## 6. Designing a Verifiable Reliability Test Scenario

Each scenario should describe objective, hypothesis, preconditions, fault creation method, blast radius, observed metrics, pass criteria, and stop/recovery procedures. The following sequence can be used:

1. **Select a critical journey:** e.g., create order, payment, balance lookup, or processing a message.
2. **Attach targets:** define relevant SLIs/SLOs and data invariants.
3. **Establish baseline:** run normal flows, recording load, latency, success rate, and data state.
4. **Select one fault condition:** e.g., dependency timeout, an instance stopping, rapidly growing queue, or database failover.
5. **Bound scope and set stop conditions:** specify environment, tenant, traffic percentage, duration, error thresholds, and who holds stop authority.
6. **Induce fault and observe:** capture metrics, logs, traces, alerts, client behavior, and business outcomes.
7. **Recover and verify:** remove fault, drain backlogs, verify failback if applicable, reconcile data, and measure RTO/RPO.
8. **Archive evidence and follow-up actions:** record configs, versions, timestamps, results, discrepancies, and remediation steps.

The example below illustrates a scenario structure. Values must be replaced to match the environment and approved SLOs.

```yaml
scenario: payment-dependency-timeout
objective: Verify order flow remains safe when payment provider is slow
hypothesis: >
  When the payment provider times out, the order service does not
  create duplicate charges and reports an explicit pending state.
preconditions:
  - Test environment uses a payment-provider simulator
  - Baseline order success rate and latency are recorded
injection:
  fault: latency-and-timeout
  target: payment-provider
  duration: 5m
  affected_traffic: 10%
observations:
  - order_success_rate
  - payment_timeout_rate
  - request_latency_p95
  - retry_count
  - pending_payment_count
  - duplicate_charge_count
acceptance:
  - No duplicate charge is created for the same idempotency key
  - Unconfirmed payments are not reported as successful
  - Pending orders can be reconciled after the provider recovers
  - User-facing behavior remains within the approved degraded-mode objective
stop_conditions:
  - Error rate exceeds the agreed safety threshold
  - Duplicate charge is detected
  - Test traffic affects unrelated tenants
recovery:
  - Remove injected latency and timeout
  - Reconcile pending payment attempts
  - Verify order and payment records
evidence:
  - Metrics, logs, traces, timestamps, and reconciliation output
```

A good scenario must have observable outcomes. "The system tolerates faults" is too vague. "When the payment provider times out for 5 minutes, the same idempotency key creates at most one charge; unconfirmed orders remain pending; after the provider recovers, reconciliation completes within defined limits" is a testable hypothesis.

## 7. Interpreting Results and Bounding Conclusions

At the end of a run, evaluate results against each objective:

- **SLIs/SLOs:** did metrics stay within thresholds throughout the required measurement interval? Should both degradation time and recovery time be evaluated?
- **Business behavior:** are transactions accurate, non-duplicated, non-lost, and reconcilable?
- **Guardrails:** did timeouts, retries, circuit breakers, rate limits, backpressure, and failover operate as designed?
- **Incident detection:** did alerts fire, route to the right people, and provide enough information to act?
- **Recoverability:** did actual duration and data loss fall within RTO/RPO?
- **Repeatability:** are results stable across multiple runs and with representative configs/load?

Evidence should combine multiple sources: metric dashboards, logs with correlation IDs, distributed traces, platform events, reconciliation query outputs, and timestamps of operational actions. Dashboard screenshots or a "test passed" line alone are rarely sufficient to prove no data was lost or no duplicate transactions occurred.

Conclusions must be bounded to the tested scope. For instance, stopping a single instance in staging at 10% traffic does not prove fault tolerance for an entire deployment region or behavior at peak load. Document version, topology, test data, load level, fault type, duration, and environmental constraints so readers understand how far the results apply.

## 8. Common Confusions

- **Measuring only uptime:** a live process does not mean users complete workflows or data is accurate.
- **Substituting load tests for reliability tests:** meeting target throughput does not prove failover, recovery, or dependency fault handling.
- **Calling all fault injection chaos engineering:** fault injection needs hypotheses, blast-radius controls, observation, and exit criteria to form a meaningful chaos experiment.
- **Checking only that failover triggered:** you must verify in-flight requests, data, consistency, outage time, and ability to return to steady state.
- **Treating successful backup as successful recovery:** only restoring and verifying data proves recovery works.
- **Failing to define RTO/RPO timestamps:** teams may report different figures despite observing the same incident.
- **Not checking after the fault ends:** backlogs, retry storms, replica lag, or unreconciled data can keep causing errors after a dependency resumes.
- **Drawing conclusions beyond test scope:** a passing scenario proves only the conditions tested, not that every kind of incident is handled.

## 9. Checklist Before Concluding a Test Cycle

- [ ] Business journeys and components in scope have been identified.
- [ ] SLIs, SLOs, measurement windows, and formulas are clear.
- [ ] Baseline, load, versions, and environment configurations have been recorded.
- [ ] Scenarios have hypotheses, fault conditions, blast radius, and pass criteria.
- [ ] Safe stop thresholds and environment recovery procedures exist.
- [ ] Latency, error rates, saturation, queues, and appropriate business signals were observed.
- [ ] Retries, timeouts, failover, or degraded modes were tested per scenario.
- [ ] Invariants and data reconciliation were verified after faults ended.
- [ ] RTO/RPO were measured when scenarios required recovery.
- [ ] Evidence has timestamps and links across metrics, logs, traces, and data.
- [ ] Conclusions explicitly state tested conditions, limitations, and issues to address.

## 10. Key Takeaways

Reliability testing evaluates a system's ability to maintain business behavior and recover against defined targets. Load testing focuses on load-handling capacity; security testing focuses on preventing unauthorized access and actions; chaos engineering uses controlled experiments to verify hypotheses about behavior under faults. They can complement one another, but the goals and criteria of each activity must remain distinct.

A valuable reliability testing program starts from SLIs/SLOs and user journeys, covers both normal and fault conditions, checks data post-incident, measures RTO/RPO when needed, and retains sufficient evidence for others to reproduce and verify conclusions.
