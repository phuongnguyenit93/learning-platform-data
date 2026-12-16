# Documenting Assumptions, Test Scope, and Residual Risks

## Objectives

A reliability test plan is only valuable when readers understand the exact conditions under which the system was tested, what was assumed, what fell inside scope, and what remains unverified. If this information goes unrecorded, a “pass” result can be interpreted far more broadly than actual evidence supports. A test succeeding in a simplified environment does not automatically prove the system withstands production load, region outages, large datasets, or an untested dependency.

This lesson belongs to the **Requirements and Risks** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It focuses on three tasks:

- Recording assumptions that underpin test design and interpretation.
- Defining the scope, boundaries, and limits of each test run.
- Identifying, evaluating, tracking, and communicating residual risks after results arrive.

These practices help teams turn requirements for SLIs/SLOs, long-running tests, dependency failures, overload, fault injection, failover, and RTO/RPO recovery into an executable, repeatable, and evaluable plan.

## 1. Why Document Assumptions and Test Boundaries?

Every test rests on conditions not guaranteed to hold across every environment. For example, a team might assume that:

- Generated traffic represents peak hours.
- Test data distribution resembles production data.
- A mocked payment service matches the latency and error rates of the real provider.
- Autoscaling configuration in the test environment matches the intended deployment setup.
- A replica can assume serving duties within target time.
- Clock skew across components stays within acceptable bounds.

If an assumption is wrong, results can mislead even when test execution itself was flawless. For instance, a load test using small payloads and a high read ratio may yield strong throughput yet fail to represent peak hours when heavy writes and data reconciliation run concurrently.

Distinguish three concepts:

- **Assumption:** a condition temporarily accepted to design or execute a test, yet not fully verified.
- **Constraint:** a practical or policy limit the test must obey, such as forbidding data-destructive faults in a shared environment.
- **Risk:** an uncertain event or condition that could affect objectives, results, or decisions drawn from the test.

An assumption can become a risk if false. A constraint can shrink coverage. Therefore, record explicit links among them rather than keeping scattered notes.

### Example

Assumption: “The test environment has CPU and memory capacity equivalent to the production cluster.”

Evidence: VM specs and container limits compared against target deployment configuration.

Risk if false: the test may overestimate or underestimate throughput capacity and autoscaling speed.

Action: document differences in hardware, instance count, resource limits, and their impact on conclusions.

Without verification evidence, an assumption must stay marked unverified. Never promote it into a fact just because the test ran cleanly.

## 2. Build an Assumption Register

An assumption register lets the team see what is currently taken as true, who owns verifying it, and how conclusions change if the assumption fails.

Each assumption should include:

1. **Identifier:** to link with requirements, risks, and test cases.
2. **Statement:** a clear expression of the assumed condition.
3. **Rationale:** why the assumption is needed.
4. **Impact scope:** relevant environment, workload, components, or SLIs.
5. **Verification status:** unverified, in progress, confirmed, or refuted.
6. **Evidence:** config files, operational metrics, drill outcomes, or owner confirmation.
7. **Owner and due date:** who must supply evidence and by when.
8. **Action if false:** adjust load model, expand testing, narrow conclusions, or create new test cases.

### Assumption Register Template

| ID | Assumption | Verification method | Status | Impact if false |
|---|---|---|---|---|
| ASM-01 | Representative workload has read/write ratio close to peak hours | Compare against aggregated access metrics | Unverified | Throughput and latency results may be unrepresentative |
| ASM-02 | Test environment uses the same CPU and memory limits as target config | Compare manifests and runtime configs | In progress | Capacity conclusions may be wrong |
| ASM-03 | Mocked payment service preserves required timeout behavior | Inspect fault config and mock-side logs | Confirmed | If false, retry and timeout behaviors go unverified |
| ASM-04 | Replica can serve reads after failover within target time | Drill role switchover and query data | Unverified | RTO conclusions may be unreliable |

No need to log every obvious detail. Prioritize assumptions capable of shifting outcomes, evidence confidence, or release decisions. Critical assumptions should be verified before execution; remaining ones must appear in conclusion limitations.

### Criticality Classification

A simple tiering scheme works well:

- **High:** if false, the test loses validity or could lead to a high-risk decision.
- **Medium:** if false, results stay useful yet require narrowing interpretation or running supplemental tests.
- **Low:** minor impact, acceptable within current scope.

Never use tier labels in place of substance. A “high” assumption still needs details on what could go wrong, resulting impact, and required evidence.

## 3. Define Test Scope from Requirements

Test scope answers the question: what exactly is being tested, and what lies outside the conclusions of this run?

Start from business requirements and SLIs/SLOs, then specify components, data flows, load, fault conditions, and behaviors to observe.

### Scope Dimensions to Define

| Scope dimension | Question | Example |
|---|---|---|
| Functionality | Which journeys or functions are tested? | Order creation, order lookup, payment confirmation |
| Components | Which services sit on the execution path? | Gateway, order service, database, queue, worker |
| Users | Which user groups or tenants are represented? | Retail buyers, enterprise accounts |
| Data | What data types, sizes, and distributions? | Single-item orders, multi-line orders, large historical datasets |
| Load | What are normal, peak, burst, and concurrency levels? | Requests/second, concurrent sessions, read/write ratio |
| Duration | How long does the test run and which cycles does it span? | 30-minute steady load, 8-hour soak test |
| Environment | Which infrastructure and configuration are used? | Staging, instance count, CPU/memory limits |
| Faults | Which faults are induced? | Timeouts, dropped connections, stopped instances, stale data |
| Geography | Which regions or zones participate? | Single zone, multi-zone, cross-region failover |
| Observability | Which evidence sources are collected? | Metrics, logs, traces, audit events, reconciliation data |

Scope should be concrete enough for another person to judge whether the test covers the requirement. “Test service reliability” is too broad; “test Order Creation API at 400 valid requests/second for 30 minutes, with database and queue in the specified staging topology” is straightforward to evaluate.

### Distinguish System Scope from Test Scope

A module may contain many features and dependencies, yet a single test case covers only a slice of the system. Specify clearly:

- Components placed directly under test.
- Components simulated or stubbed.
- Components left running yet not fully observed.
- Components excluded from scope.
- Data flows entering and leaving the test boundary.

When mocking an external service, conclusions apply solely to behaviors the mock simulated. They do not prove the real provider exhibits identical latency, error rates, rate limits, or indeterminate-transaction behavior.

## 4. Record Input Conditions and Test Configuration

A test is repeatable only when input conditions are saved. At minimum, record:

- Versions of applications, workers, schemas, and key dependencies.
- Deployment configuration, instance counts, autoscaling, resource requests/limits.
- Network topology, zones/regions, and request paths.
- Database, replica, connection pool, and cache configurations.
- Queue configuration, consumer counts, partitions, and redelivery policies.
- Workload parameters: arrival rate, concurrency, read/write ratio, payloads, and data distribution.
- Test data seed or generation method, record counts, and data warmness/coldness.
- Warm-up time, measurement window, and fault-trigger timestamps.
- Timeout, retry, circuit breaker, and deadline settings.
- Load generator tools, tool versions, and telemetry collection config.

Do not include secrets or personal data in reports. Store only configuration identifiers or safe references to config management sources. If configuration changes between two runs, document the change and assess whether results remain comparable.

### Baseline and Reference Conditions

Before injecting faults, capture a baseline under normal conditions:

- Success ratio and error ratio.
- p50, p95, p99 latency.
- Throughput and concurrency.
- CPU, memory, connections, and threads.
- Queue depth, backlog age, and drain rate.
- Replication lag and relevant data metrics.
- Health check status and alerts.

The baseline shows how the system behaves prior to faults. If the baseline already fails requirements, do not interpret post-fault metrics as if the fault were the sole cause. Record initial state and fix deviations before proceeding if they prevent valid evaluation.

## 5. Define Scope by Reliability Test Type

Different test types carry different goals, so scope and evidence differ as well.

### Load and Overload Testing

Scope should specify:

- Target load and peak load levels.
- Ramp steps, bursts, and sustained durations.
- Concurrent sessions and behavior distribution.
- Read/write request mix and business transaction types.
- Resource limits and how autoscaling behaves.
- Stop conditions when error rate or latency exceeds thresholds.

Specify load end time and the recovery phase clearly. Measuring only while load climbs can miss backlog lingering after traffic drops.

### Long-Running Testing

Scope must state:

- Run duration and warm-up period.
- Periodic cycles to cover.
- Data generation rate and log volume.
- Backup, cleanup, or background job frequencies.
- Resources to monitor over time.
- How cumulative degradation is identified.

A 30-minute run cannot represent daily rotation processes or weekly jobs. If running long enough is infeasible, document uncovered cycles and build targeted tests when needed.

### Dependency Failure and Fault Injection Testing

Specify clearly:

- Which dependency is targeted and why it was selected.
- Fault type: timeout, latency injection, connection reset, process stop, error responses, or stale data.
- Percentage of affected requests, tenant scope, and fault duration.
- Fault timing relative to transaction lifecycle.
- Signals to observe and expected behavior.
- Stop conditions and how to clear the fault.

A fault applied to an entire service can produce different effects than one hitting a single partition or subset of requests. Scope must match the hypothesis under test.

### Failover and Recovery Testing

Scope should describe:

- Which primary component or region loses availability.
- Standby components and role-switchover mechanism.
- Scope of replicated data.
- How RTO start and end points are measured.
- How acceptable data loss under RPO is measured.
- Business journeys used to verify recovery.
- Failback conditions and post-switchover data reconciliation.

If failback is not tested, explicitly list it out of scope. A successful failover does not automatically prove returning to the primary region is safe.

## 6. Identify Out-of-Scope Items and Exclusion Rationale

Out of scope refers to components, situations, or attributes excluded from evaluation in the current run. Exclusions can be justified by environment limits, access permissions, cost, or test focus, yet must be stated transparently.

Examples:

- Not testing the live payment provider; using a mock to control timeouts and responses.
- Not inducing a production region outage; simulating failover only in staging.
- Not running penetration security testing, as this is a reliability test.
- Not spanning a full weekly backup cycle within a one-day soak test.
- Not testing maximum data volume because staging lacks production storage capacity.
- Not testing every tenant; selecting a representative subset per test-data policy.

Each out-of-scope item needs:

1. Excluded component or situation.
2. Reason.
3. Potentially impacted requirements or risks.
4. Alternative evidence, if any.
5. Follow-up work needed to verify later.

Do not write “not applicable” when the truth is “conditions to test are not yet available.” The two carry different meanings. Skipping a test due to missing environment is an evidence gap and can become a residual risk.

### Scope Table Template

| Item | Status | Reason or condition | Impact on conclusions |
|---|---|---|---|
| Order Creation API | In scope | Critical journey | Can conclude against defined SLIs |
| Primary database | In scope | Exercised directly in test | Can assess behavior under tested load and faults |
| Live payment gateway | Out of scope | Using configurable mock | Real provider behavior not yet proven |
| Cross-region failback | Untested | Lacks equivalent second environment | Risk remains when returning to primary region |
| Production data | Out of scope | Data protection policy | Test data distribution may differ from live traffic |

## 7. Link Assumptions and Scope to SLIs/SLOs

An SLI holds meaning only within the scope it measures. When documenting scope, define the unit of measurement and denominator.

Example for a request SLI:

\[
\text{Success ratio} =
\frac{\text{Good requests}}{\text{Eligible requests}} \times 100\%
\]

Scope must clarify which requests are eligible, which errors count as bad, how long the measurement window runs, and where measurement happens. If gateway, application, and client classify differently, figures will not match.

For background tasks, define the cohort, deadline, and handling of incomplete tasks. For user journeys, define start point, final outcome, and exclusions. Never use request counts as the denominator for a journey-level SLO.

### Traceability Table

| Requirement/SLI | Related assumption | Test scope | Evidence | Limitations |
|---|---|---|---|---|
| REL-01: request success rate | Representative workload | Order Creation API, target load | Success/error metrics, traces | Does not cover every endpoint |
| REL-02: tasks finish on time | Workers and queues match target config | Order processing pipeline | Task states, queue age, completion times | One external dependency mocked |
| REL-03: no duplicate orders | Idempotency store available | Retries and redelivery | Order IDs, payment references, audit logs | Simultaneous data loss in store untested |
| REL-04: recovery within RTO/RPO | Replica lag within assumed threshold | Test region failover | Timeline, reconciled transactions | Failback not yet checked |

This table helps reviewers see links across conditions, tests, and limits. If an SLI lacks evidence or rests on an unverified critical assumption, state that in the conclusions.

## 8. Assess Residual Risks After Testing

Residual risk is the risk remaining after controls and testing activities have been executed. A passing test case does not mean risk is zero. It only supplies evidence that behavior met criteria within specific scope, conditions, and duration.

For example, a staging failover test might achieve a 10-minute RTO, yet risks remain if:

- Production holds far larger data volume.
- Peak-hour replication lag is higher.
- Network providers or DNS were not exercised.
- Failback has not been rehearsed.
- A standby region uses different configuration.
- The test ran only once and missed in-flight transaction edge states.

### Sources of Residual Risk

- **Scope gaps:** untested components, regions, tenants, or business flows.
- **Environment gaps:** staging differs from production in resources, topology, data, or configuration.
- **Duration gaps:** runs too short to expose cumulative faults or periodic cycles.
- **Fault gaps:** untested fault combinations, rare faults, or transaction-boundary faults.
- **Data gaps:** unverified size, distribution, freshness, or consistency of representative data.
- **Observability gaps:** missing metrics, logs, traces, or reconciliation capability.
- **Operational gaps:** untested alerts, runbooks, role assignments, or recovery procedures.
- **Dependency gaps:** unevaluated vendors, external services, or shared infrastructure.

### Likelihood and Impact Assessment

A qualitative matrix can guide prioritization. Ratings must rest on evidence, incident history, architectural traits, and business criticality.

| Likelihood | Impact | Review priority |
|---|---|---|
| Low | Low | Monitor periodically |
| Low | High | Evaluate mitigations or run supplemental drills |
| High | Low | Automate detection and handling |
| High | High | Prioritize resolution before accepting risk |

Do not simply multiply two scores and treat the product as objective truth. Record rating rationale, supporting data, and assessment confidence. A low-likelihood risk capable of unrecoverable data loss may still demand high priority.

## 9. Risk Register and Treatment Plan

Every risk needs an owner, status, and next action. Avoid vague items such as “database might fail.” Write using this structure:

> Due to **[cause or condition]**, **[undesired event]** may occur, leading to **[business consequence]**. Current evidence is **[result or gap]**. Next action is **[mitigate, verify, or accept]**.

### Risk Register Template

| ID | Residual risk | Evidence / gap | Priority | Owner | Action |
|---|---|---|---|---|---|
| RSK-01 | Failback may disrupt new transactions | Only one-way failover tested | High | SRE | Plan failback drill with reconciliation |
| RSK-02 | Production load may exceed test workload | Lacks latest peak-hour data | Medium | Performance team | Update workload from aggregated telemetry |
| RSK-03 | Replica lag may exceed RPO during peak load | Measured only at normal load | High | Database owner | Measure replication lag under peak write load |
| RSK-04 | Backlog alerts may fire late | Thresholds and alert delivery untested | Medium | Operations | Simulate queue buildup and verify alerts |

Treatment options commonly include:

- **Mitigate:** change architecture, configuration, capacity, or process to reduce likelihood/impact.
- **Avoid:** eliminate the activity or design creating the risk.
- **Transfer/share:** use appropriate contracts, vendors, or insurance; technical operational responsibilities must still be defined.
- **Accept:** an authorized owner formally accepts the residual risk with rationale, scope, and review deadline.

Risk acceptance must be an accountable decision. A test report author should not unilaterally accept a major business risk simply because test execution finished.

### When Are Supplemental Runs Required?

Consider expanding tests if:

- A critical assumption is refuted.
- A criterion passed only thanks to unrepresentative favorable conditions.
- Results vary widely across runs.
- Unexplained data discrepancies appear.
- A critical dependency went untested or was only mocked.
- Evidence is insufficient to evaluate SLIs/SLOs.
- RTO/RPO were not measured using real business journeys.
- A fault was detected yet recovery behavior was not verified.

If supplemental runs cannot happen immediately, record the risk, impact severity, owner, and prerequisites to complete before the next decision gate.

## 10. Test Conclusions Must Reflect Actual Evidence

A strong report does not merely print PASS/FAIL. It explains which scope the result applies to, what assumptions it rests on, and which gaps remain.

A conclusion structure can include:

1. **Objective:** requirements and SLIs/SLOs tested.
2. **Scope:** components, journeys, data, load, environment, and faults.
3. **Assumptions:** verified and unverified conditions.
4. **Method:** tools, configuration, duration, and execution steps.
5. **Results:** metrics, thresholds, observed errors, and pass/fail status.
6. **Out of scope:** what was not tested and why.
7. **Residual risks:** priority, impact, owner, and actions.
8. **Conclusion limits:** what cannot yet be claimed from existing evidence.

### Example of a Scoped Conclusion

“In the staging environment with two application instances, one primary database, and one replica, the test generated 300 requests/second for 30 minutes and terminated one instance. Request success rate and p95 latency met defined thresholds; traffic shifted to the remaining instance. The test did not evaluate database failover, cross-region failback, or maximum write load. The workload used synthetic data shaped close to provided samples, yet data volume did not reach production scale. Therefore, results confirm instance-switchover behavior under tested conditions; evidence is not yet sufficient to conclude the overall system meets all recovery objectives.”

This phrasing lets readers grasp the result's value without overextending claims beyond tested boundaries.

## 11. Manage Changes to Assumptions and Scope

Assumptions, configurations, and scope can change during execution. Every change can break comparability with earlier results.

Examples:

- Increasing workload from 300 to 500 requests/second.
- Replacing the payment mock with the provider sandbox.
- Adding workers or changing retry policy.
- Adding a standby region.
- Changing database schema or version.
- Extending soak test duration to cover periodic jobs.

When changes occur, record:

- What changed and why.
- Timestamp and approver.
- Affected requirements, SLIs, and test cases.
- Which scope older results remain valid for.
- Whether baselines or full tests must rerun.

Never silently alter workload or thresholds after seeing a failing result. If thresholds are adjusted, document business justification, approval, and criteria versioning so reviewers know which target the test was measured against.

## 12. Checklist Before Concluding and Handing Off

- [ ] Business objectives and SLIs/SLOs to verify are stated.
- [ ] Assumptions carry identifiers, verification status, and evidence.
- [ ] Test constraints and safety conditions are clearly documented.
- [ ] Functional, component, data, load, duration, and environment scopes are defined.
- [ ] Simulated components, out-of-scope items, and exclusion rationale are disclosed.
- [ ] Baseline and run configuration are traceable.
- [ ] Fault injection, failover, and recovery conditions are documented.
- [ ] Pass/fail criteria and evidence sources were defined prior to execution.
- [ ] Residual risks are described by cause, event, and impact.
- [ ] Every risk has a priority, owner, and follow-up action.
- [ ] Impact of refuted or altered assumptions has been assessed.
- [ ] Conclusions claim only what evidence genuinely supports.
- [ ] Gaps requiring supplemental tests carry deadlines or decision gates.

Documenting assumptions, scope, and residual risks is an integral part of reliability test engineering. It helps teams understand what results actually prove, what remains unproven, and who owns closing the next gap. When maintained alongside test cases and evidence, decisions on SLOs, failover, recovery, and releases stand on firmer ground.
