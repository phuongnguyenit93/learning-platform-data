# Turning Business Needs into Verifiable Reliability Requirements

## Objectives

A requirement such as “the service must be stable,” “data must not be lost,” or “recover quickly after an incident” is not sufficient to design tests. Those statements do not specify who is affected, which conditions must be met, which data is used to measure them, or which threshold counts as a pass.

In reliability testing, the first task is to turn business expectations into requirements that are measurable, have defined operating conditions, and have clear pass or fail criteria. Those requirements guide the selection of SLIs/SLOs, long-running load execution, dependency failure simulation, overload testing, fault injection, failover, and recovery verification against RTO/RPO.

This lesson belongs to the **Requirements and Risks** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The focus is on identifying what must be protected, which risks can break that commitment, and what evidence proves the system meets the commitment.

## 1. Start from Business Outcomes

Reliability only has meaning when tied to a function that users or business operations need. The same technical fault can have very different severity depending on the business flow.

For example, in an e-commerce system:

- Buyers need to complete payment and receive order confirmation.
- The inventory team needs stock quantities not to be deducted twice when a request is retried.
- Operations needs to know whether an order has been recorded after a service region experiences an incident.
- Customer support needs to look up order status while an auxiliary service is degraded.

Describe each critical journey using the following questions:

1. **Who uses it?** Buyers, operations staff, an integrating system, or an internal service?
2. **Which outcome must be preserved?** Is a transaction accepted, data persisted, a notification emitted, or a report updated?
3. **What level of disruption is acceptable?** A delay of a few seconds might be acceptable, whereas losing transaction confirmation or recording an incorrect monetary amount may be unacceptable.
4. **What happens if the function does not work?** Do users retry, are transactions queued, does the process fall back to manual handling, or do business operations halt?
5. **Which scope is considered critical?** The entire service, a region, a customer segment, an API, or a transaction type?

From the answers, classify impact by business consequence, such as revenue loss, data discrepancy, operational disruption, breach of customer commitments, or increased manual processing workload. This classification helps prioritize requirements and test scenarios. Do not assign the same threshold to every endpoint if their impacts differ.

A well-written statement describes both the journey and the outcome. For example:

- Vague: “Checkout must always work.”
- Verifiable: “During sales hours, buyers can submit a valid order request; the system returns a final outcome within the agreed time limit and does not create duplicate orders when the same request is resent.”

The second statement still needs concrete numbers and conditions, but it already identifies the behavior to test.

## 2. Define Operating Conditions and Requirement Boundaries

A metric is only meaningful when you know the conditions under which it was measured. Before setting thresholds, define the expected operating environment:

| Aspect | Questions to answer | Example inputs |
|---|---|---|
| Traffic | What are normal load, peak load, and spikes? | Requests/second, concurrent sessions, read/write ratio |
| Duration | How long must the system sustain that behavior? | 30 minutes of steady load, many hours of continuous run, one business cycle |
| Data | What are the size, growth rate, and criticality of the data? | Number of orders, table size, event generation rate |
| Scope | Which users, regions, or tenants are covered? | Single region, multi-region, specific customer segment |
| Dependencies | Which services lie on the transaction path? | Database, cache, message broker, payment gateway |
| Deployment | Which version and configuration are being evaluated? | Application version, autoscaling configuration, deployment topology |
| Expected faults | Which failures must the system withstand? | Timeouts, connection loss, one instance stopping, service region unavailable |

Distinguish three types of conditions:

- **Normal conditions:** load and dependency states remain within the expected range.
- **Boundary conditions:** peak load, bursts, large data volume, connection counts near limits, or long-running duration.
- **Fault conditions:** one or more components are degraded, disconnected, or stopped.

You cannot conclude that a service meets reliability requirements from a single short load run under ideal conditions. Conversely, you should not require the system to preserve every function when all dependencies fail if the business only requires a controlled degraded mode. State clearly which functions must continue, which functions may be paused, and which data must be preserved.

## 3. Choose Appropriate SLIs and Set Meaningful SLOs

An **SLI (Service Level Indicator)** is a metric that measures an actual aspect of the service. An **SLO (Service Level Objective)** is the target set for that metric over a defined time window or scope. An **SLA (Service Level Agreement)** is a service commitment structured as an agreement with customers or partners; these three terms should not be used interchangeably.

Choose SLIs from business outcomes, not merely because an existing dashboard happens to expose a chart.

| Aspect | Candidate SLI | What needs to be defined |
|---|---|---|
| Availability | Proportion of valid requests that complete successfully | Set of requests counted, which errors count as failures, how timeouts are handled |
| Latency | p95 or p99 of journey completion time | Measurement start/end points, region, transaction type, wait time |
| Processing capacity | Successful throughput at a defined load level | Requests/second, concurrency, accompanying error rate and latency |
| Correctness | Proportion of transactions preserving business invariants | Conditions making a transaction correct, data reconciliation method |
| Data durability | Proportion of confirmed records still intact after an incident | Confirmation point, data scope, post-recovery verification method |
| Data freshness | Synchronization delay or replication lag | Source and target, acceptable threshold, behavior when threshold is exceeded |
| Recoverability | Recovery time and maximum acceptable data loss | Measurement start/end milestones, minimum functions required, data comparison method |

### Defining SLIs to Avoid Misleading Measurements

For request-based SLIs, define the denominator clearly. For example:

- Numerator: number of valid business requests that complete with the correct outcome.
- Denominator: total number of valid business requests accepted by the system within the same measurement scope.
- Success rate: numerator divided by denominator.

Invalid requests sent by users may be excluded from the denominator if that matches the service definition. However, do not exclude timeouts, internal errors, or dependency failures actually experienced by users just to make the metric look better. Specify how canceled requests, duplicate requests, retries, and gateway errors are treated so all teams measure the same way.

For latency, an average can hide a small group of very slow requests. p95 indicates that 95% of observations do not exceed the corresponding threshold; p99 makes the slower tail visible. Split measurements by journey, region, or transaction type when groups have different characteristics. A system-wide p95 can mask a region experiencing errors.

An SLO must contain at least four components:

1. The metric being measured.
2. The quantitative target.
3. The scope and measurement window.
4. Calculation rules and exclusions.

Illustrative example: “Over a 30-day window, at least 99.9% of valid order-creation requests complete successfully, measured over requests accepted by the API in the customer-serving region.” This is only an illustrative figure; the actual target must be confirmed based on business impact, technical capability, and operational cost.

For a time-based 99.9% SLO, the portion of time not meeting the target corresponds to 0.1% of the measurement window. For a request-ratio SLO, the error budget is calculated over the number of requests in the measurement scope. These two calculations are not identical. For instance, 0.1% of 30 days is about 43.2 minutes, but that figure is only meaningful when the SLO genuinely measures time-based availability; it cannot be automatically applied to a request-based SLO.

An error budget helps decide the acceptable risk level for changes and operations. When the error budget burns down quickly, the team may need to slow release velocity, prioritize fixing root causes of failures, or add capacity. A short test run can verify behavior in one scenario, but it does not by itself prove a monthly SLO; testing must be combined with continuous operational observability.

## 4. Write Reliability Requirements with Pass/Fail Criteria

A good requirement can be translated into a test scenario without requiring the author to further explain what words like “fast,” “stable,” or “no data loss” mean.

You can use this template:

> Under **[conditions and scope]**, when **[actor or event]**, the system must **[measurable behavior/outcome]** within **[threshold and time window]**, while preserving **[business/data invariants]**. The result is verified using **[SLI and evidence source]**.

Each requirement should state:

- **Trigger condition:** load, timing, dependency state, or incident.
- **Expected behavior:** continue processing, reject in a controlled way, queue, switch region, or recover.
- **Thresholds:** latency, error rate, recovery time, maximum data loss, or backlog limit.
- **Scope:** service, journey, region, data, and user group.
- **Evidence:** metrics, logs, traces, failover events, reconciliation results, or timestamps.

### Example Requirements for the Order-Placement Journey

The numbers below only illustrate how to write requirements and must be approved by business owners and operations before serving as real criteria.

| ID | Verifiable requirement | Verification method |
|---|---|---|
| REL-01 | At a load of 400 valid order-creation requests/second for 30 minutes, p95 response time does not exceed 1.5 seconds, p99 does not exceed 3 seconds, and request success rate reaches at least 99.9%. | Generate controlled load; collect latency histograms, request counts, and business outcomes. |
| REL-02 | When the payment gateway times out, the system does not mark an order as paid without a verified result; the request moves to a state that can be queried or safely retried. | Simulate timeouts and late responses; inspect order status, payment status, and correlation logs. |
| REL-03 | Resending the same order-creation request with the same idempotency key does not create additional orders or duplicate charges. | Replay requests sequentially and concurrently; reconcile order counts and payment transactions. |
| REL-04 | After an incident renders the primary region unable to serve, minimum order lookup and intake functions are restored within 15 minutes; confirmed transaction data loss does not exceed 1 minute of data. | Run a failover drill; measure RTO/RPO and reconcile data before and after recovery. |
| REL-05 | During an 8-hour continuous run at representative load, latency and error rate do not degrade beyond set thresholds; memory, connections, and backlog do not grow uncontrollably. | Compare measurement windows over time; inspect resource and queue trends. |

Not every requirement needs the same type of measurement. REL-01 requires load and latency data; REL-03 requires data reconciliation; REL-04 requires timestamps and recovery checks. Select evidence according to what must be proven.

## 5. Derive Risks and Test Scenarios from Requirements

A risk describes how a condition can cause a requirement to fail, together with the consequence for the business. Do not stop at a technical fault name like “database down”; state the impact and observable behavior.

| Risk | Situation to examine | Behavior to observe |
|---|---|---|
| Dependency unavailable | Payment API, database, or message broker times out, returns errors, or drops connections | Bounded timeouts, controlled retries, circuit breaker, clear error reporting, no incorrect transactions created |
| Retry load amplification | Multiple layers retry simultaneously when a dependency is slow | Finite retry count, backoff with jitter, no retry storm |
| Overload | Traffic burst, concurrency spike, connection pool exhaustion, or rapid queue growth | System limits load, sheds/rejects in a controlled way, preserves critical functions, and recovers as load drops |
| Degradation over time | Memory leak, connection leak, piling background jobs, or logs filling disk | Resources stay stable or bounded; alerts fire before the service loses availability |
| Faulty failover | Lagging replica, failed leader election, or two nodes both accepting writes | Only one node holds valid write authority; data is not overwritten or diverged outside rules |
| Data loss or corruption | Committed transactions not yet replicated; event replay after recovery | Records reconcile cleanly, loss does not exceed RPO, business effects are not duplicated |
| Incomplete recovery | API reopens while queues, background jobs, or reference data are not yet synchronized | End-to-end business journey actually completes; backlog drains and data returns to consistency |

Create traceability links among requirements, risks, and tests. One critical requirement may need multiple scenarios; one scenario may also provide evidence for multiple requirements. However, each pass/fail criterion must specify which requirement it proves.

## 6. Choose Test Types Based on Risk

### Dependency Failure Testing

List dependencies per journey, then identify possible failures and expected responses. For each dependency, consider:

- Timeouts or slow responses.
- Recoverable and non-recoverable error responses.
- Connection drops mid-processing.
- Responses arriving after the application has timed out.
- Service recovery while a backlog still remains.
- A dependency behaving intermittently rather than failing completely.

Check timeouts at each layer and total end-to-end timeout of the journey. If the application, gateway, and client library all retry independently, actual call volume can exceed expectations. Retries need bounded attempt counts, appropriate backoff, and protection against synchronized bursts. For write operations, idempotency or an equivalent rule is needed so retries do not duplicate side effects.

If the business permits a degraded mode, define clearly which functions continue. For example, when the product recommendation service is unavailable, buyers can still browse and place orders; when the payment gateway has not confirmed a result, the system can keep the order in a pending-verification state rather than reporting it as paid.

### Load, Overload, and Stress Testing

Do not check only whether the system handles target load. Determine behavior as load approaches or exceeds capacity.

- **Load test:** verify behavior at expected load and peak load.
- **Stress test:** increase load beyond expected levels to find the degradation point or capacity limit.
- **Spike test:** create sudden load changes to evaluate burst absorption and resource scaling.
- **Soak/endurance test:** sustain representative load over a long period to uncover cumulative degradation.

During tests, monitor simultaneously throughput, error rate, p95/p99, CPU, memory, connection count, queue depth, backlog drain rate, and autoscaling time. Under overload, the system should exhibit bounded behavior: backpressure, rate limiting, admission control, or controlled rejection. A system that answers every request with prolonged timeouts can be worse than one that rejects early with a handleable error.

Set post-load recovery criteria: when traffic returns to normal, latency, error rate, and backlog must return to acceptable thresholds within a defined time window. If backlog continues growing after load drops, background processing capacity may be insufficient.

### Long-Running Testing

Long-running tests aim to uncover cumulative defects that short tests commonly miss. Choose duration based on risk and operating cycles rather than an arbitrary number. If the system has hourly jobs, daily jobs, or key/certificate rotation processes, tests should cover the relevant cycles or verify them with dedicated scenarios.

Track trends rather than looking only at end-of-run values:

- Memory after the application has stabilized and passed multiple garbage collection cycles.
- Open connections, idle connections, and connection pools.
- File descriptors, threads, workers, and operating system resources.
- Queue size, backlog, and age of the oldest message.
- Log write rate, disk usage, and cleanup jobs.
- Latency, error rate, and throughput across successive time windows.
- Scheduled tasks, backup schedules, and expiring tokens or certificates if in scope.

Include a warm-up phase and steady load to separate startup fluctuations from degradation trends. Record configuration, input data, build version, and start/end timestamps so the test is repeatable.

### Controlled Fault Injection

Fault injection intentionally introduces faults to verify the system responds according to requirements. You can start with a single fault, such as stopping an instance, adding latency to a dependency, interrupting connectivity for a bounded duration, or simulating error responses from an external service.

An experiment should define in advance:

1. Hypothesis: what behavior is expected when the fault occurs?
2. Scope: which components, regions, request groups, and data are affected?
3. Signals: which metrics, logs, traces, and alerts will demonstrate the behavior?
4. Stop criteria: which error rate, latency, or impact threshold forces aborting the experiment?
5. Recovery: how to remove the fault, confirm system stability, and reconcile data.

Execute in a test environment suited to the risk level. If testing in an environment serving live users, enforce a bounded blast radius, live monitoring, a kill switch, and an approved operational procedure. Do not inject data-destructive faults or cause wide outages without a verified recovery plan.

### Failover and Recovery Testing

Failover tests shifting operations to a standby component or region when the primary component fails. You must test the entire journey after switchover, not just confirm that the standby node is up.

Points to verify:

- Do failure detection and switchover decision mechanisms work properly?
- Does the new node or region have complete configuration, access permissions, secrets, and serving capacity?
- Is split-brain (two nodes simultaneously accepting writes) prevented?
- Are connections, sessions, caches, and consumers re-established properly?
- By what rules are in-flight requests completed, rejected, or replayed?
- When the primary region recovers, does failback cause data loss or another disruption?

Distinguish incident detection time, failover decision time, traffic rerouting time, and business-function recovery time. Total duration during which users cannot complete the journey is a more important measure than merely timing how fast a component starts.

### Data Consistency and Durability Testing

Translate business expectations into reconcilable invariants. For example:

- One idempotency key produces at most one business side effect.
- An order confirmed as paid must have a corresponding transaction reference.
- Total inventory quantity must not be decremented twice because of a replayed event.
- An event acknowledged as processed must have a traceable final state.
- Records acknowledged as saved must not vanish after failover, except within the agreed RPO.

If the system uses eventual consistency, state clearly the acceptable convergence delay and user behavior while data is not yet synchronized. Properties such as read-your-writes, event ordering, or monotonic reads should only be required when the business needs them. A statement like “data must be consistent” cannot substitute for specific definitions of records, ordering, and convergence deadlines.

Generate identifiable test data, record pre-incident state, perform concurrent operations or event replays, and then reconcile state across relevant sources. Test late success responses, client retries, and consumer message reprocessing as well.

## 7. Set RTO/RPO and Verify Recovery Evidence

**RTO (Recovery Time Objective)** is the target time window to restore a defined service or function after an incident. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, usually expressed as a time interval of data prior to the incident.

These two objectives answer different questions:

- RTO: how long does it take to restore the required functionality?
- RPO: to what point in time might data have to be restored, and what is the maximum amount of data generated after that point that can be lost?

For example, an RTO of 15 minutes and an RPO of 1 minute mean the in-scope functions must operate again within 15 minutes, while data lost due to recovery does not exceed a 1-minute data interval under the agreed measurement method. These are illustrative targets, not default values for every system.

### Defining Measurement Milestones

Before a drill, agree on how timestamps are marked:

- **Start milestone:** the moment the incident actually prevents the function from meeting serving conditions, or the incident detection milestone as agreed.
- **RTO end milestone:** the moment minimum functionality has successfully served a verification transaction, required data is accessible, and relevant health checks pass.
- **Recovered data point:** the latest point in time for which data has been restored and fully verified.
- **RPO scope:** the types of data and transactions counted, such as transactions already confirmed to users.

Do not declare RTO met merely because servers booted or health checks returned success. Execute a real business journey with test data to confirm functionality is back.

### Measuring RPO via Reconciliation

Before injecting a fault, record the identifiers and timestamps of confirmed test transactions. After recovery:

1. Read back transactions confirmed before the incident.
2. Identify the latest transaction that remains intact and consistent.
3. Reconcile missing transactions, duplicate transactions, and transactions in an unknown state.
4. Calculate the lost data interval according to the agreed RPO rule.
5. Verify whether dependent events or jobs can be replayed safely.

If the system responds to users that a transaction was accepted, the requirement must clearly define whether that data falls under the RPO commitment. Without clarifying the confirmation point, RPO measurement can look good while failing to reflect real risk to users.

### Post-Recovery Verification

Infrastructure recovery is not synonymous with business recovery. After failover or restore, verify:

- Critical APIs and business flows execute test transactions successfully.
- Data across databases, queues, and auxiliary services reconciles cleanly.
- Backlog drains fast enough not to prolong the degraded state.
- No duplicate transactions occur due to replay.
- Alerts and dashboards accurately reflect the recovered state.
- Failback, if executed, preserves data created while running in the standby environment.

RTO/RPO evidence should include the incident timeline, failover/restore events, recovery metrics, reconciled transaction lists, business check results, and any remaining discrepancies.

## 8. Organize a Traceability Matrix and Acceptance Criteria

Use a traceability matrix to ensure every critical expectation has measurements and evidence. A row can represent a requirement or a test condition.

| Requirement | Risk | Scenario | SLI/criteria | Evidence |
|---|---|---|---|---|
| REL-01: latency and success rate at target load | Overload or pool exhaustion | Ramp load to target level and hold steady | p95, p99, error rate, throughput | Load report, metrics, and traces |
| REL-02: safe handling when payment times out | Ambiguous response, retries causing duplicate transactions | Make dependency time out then return late result | Valid order status, no duplicate charge | Correlation logs and transaction reconciliation |
| REL-04: recovery after region loss | Slow failover or lagging replica data | Induce primary region loss and switch to standby region | RTO, RPO, and minimum journeys working | Timeline, region switchover events, and reconciliation data |
| REL-05: stability on long runs | Resource leaks or accumulating backlog | Run representative load across required cycles | Resource, latency, error rate, and backlog trends | Time-series dashboards and run configuration |

Each test case should be structured thoroughly enough for someone else to rerun:

- Requirement ID and associated risk.
- Objective and hypothesis to verify.
- Preconditions, version, configuration, and data.
- Load profile or fault injection method.
- Execution steps and duration.
- SLIs, pass/fail thresholds, and evaluation window.
- Evidence collection method.
- Post-test cleanup, recovery, and reconciliation procedure.

Evidence should enable tracing results back to a specific run. At minimum, store timestamp, application version, environment configuration, load profile, scenario ID, fault injection events, and links to metrics/logs/traces. For data testing, store pre/post record counts and identifiers in accordance with the project's data protection policy.

### Acceptance Criteria

A set of requirements can be considered verified when:

- Test conditions match the requirement scope.
- SLIs are calculated accurately with sufficiently reliable data.
- Quantitative thresholds are met within the stated evaluation window.
- Behavior under dependency failure, overload, or failover matches the requirements.
- Data invariants are preserved or discrepancies stay within approved limits.
- RTO/RPO are measured from agreed milestones with reconciliation evidence.
- Remaining defects are recorded together with impact severity and handling decisions.

One passing run does not prove all situations are safe. The report must state clearly the tested scope, untested conditions, and limits of conclusions. Risks lacking tests or evidence must continue to be tracked as verification gaps.

## 9. Common Mistakes When Writing Requirements

**Using qualitative words without thresholds.** “Fast,” “stable,” and “highly available” do not produce pass/fail criteria. Bind them to SLIs, thresholds, and measurement windows.

**Measuring only infrastructure.** Low CPU or running pods do not prove users can complete transactions. Measure business journeys and data outcomes alongside infrastructure metrics.

**Using averages to represent all users.** Averages can hide very high latency in a small subset of requests. Choose appropriate percentiles and segmentation.

**Leaving the success-rate denominator undefined.** Two dashboards can report different rates if timeouts, retries, invalid requests, or gateway errors are counted differently. State rules before running tests.

**Setting RTO/RPO without defining data and functions.** “The system recovers in 15 minutes” does not tell you which functions work or which data must survive. Define minimum scope, measurement milestones, and reconciliation methods.

**Checking failover only at the process level.** If the standby node is running while transactions still fail, queues are stuck, or data is wrong, the service has not recovered to business requirements.

**Running soak tests without monitoring trends.** An end-of-run snapshot is insufficient to detect leaks or gradually growing backlogs. Compare time windows and track resource rates of change.

**Omitting failure behavior.** If a requirement only says “the dependency must always be available,” the team does not know whether fallbacks, queuing, or pending states are permitted. Describe expected behavior clearly when dependencies degrade.

## 10. Checklist Before Moving Requirements to Test Design

- [ ] Business journeys and failure impacts have been identified.
- [ ] User scope, region, data, load, and duration have been stated.
- [ ] Each critical requirement has an appropriate SLI, target, and calculation rule.
- [ ] Normal, boundary, and fault conditions are distinguished.
- [ ] Risks of dependency failure, overload, long-term degradation, failover, and data discrepancy have been reviewed.
- [ ] Retry, timeout, idempotency, and degraded-mode behaviors are described where relevant.
- [ ] RTO/RPO have clear scope, measurement milestones, and reconciliation methods.
- [ ] Each requirement has test scenarios, pass/fail criteria, and expected evidence.
- [ ] Assumptions, limitations, and unverified risks are documented.

Once these items are clear, the team can move from business expectations to a suite of repeatable, evaluable reliability test scenarios. Test results then show under which conditions the system meets requirements, which risks remain unaddressed, and what evidence supports release decisions or operational improvements.
