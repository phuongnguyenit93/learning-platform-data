# Translating Quality Objectives into Verifiable Acceptance Criteria

A service is considered operationally ready when the team can prove it meets critical user and organizational expectations under defined operating conditions. Statements like "must be fast," "always available," "handle peak hours," or "recover quickly" point in the right direction, yet are insufficient to decide whether a release passes requirements. To use them in an Operational Readiness Review (ORR), teams must translate them into acceptance criteria with explicit scope, measurement methods, thresholds, verification approaches, and evidence.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, quality objectives connect user expectations to SLIs/SLOs, system capacity, recoverability, observability, alerting, and operational procedures. This lesson covers how to formulate quality objectives, write testable acceptance criteria, pick appropriate measurements and tests, handle exceptions, and feed outcomes into pre-production readiness decisions.

## 1. From Quality Desires to Acceptance Criteria

A quality objective states the outcome a service needs to achieve. An acceptance criterion specifies how to determine whether that outcome is met within a defined scope and condition. Both must align: if an objective addresses user experience while the criterion checks only process status, the check fails to prove what actually needs protection.

For example, saying "the checkout page must be fast" does not specify which user action is performed, where duration is measured, under what load, or what percentage of requests must meet it. It can be translated into a criterion such as: "During a load test representing agreed peak hours, at least 95% of valid checkout requests complete in no more than 800 ms at the measured API layer; technical error rates remain below the approved threshold; and queues do not grow continuously once load stabilizes." Values in this example illustrate phrasing only. Actual thresholds must come from user requirements, baseline data, and service capacity.

A verifiable criterion generally answers:

- **Subject:** which service, component, journey, or user segment is evaluated?
- **Quality outcome:** what must users receive, or which attribute must the system sustain?
- **Indicator or observation:** which SLI, test, configuration check, or operational artifact measures it?
- **Measurement conditions:** which environment, version, load, region, duration, and assumptions apply?
- **Acceptance threshold:** what value or state counts as passing?
- **Verification method:** who runs the check, which data source is used, and where are results stored?
- **Accountability:** who owns the objective, who verifies it, and who decides when it fails?

```mermaid
flowchart TD
    A[User needs and business requirements] --> B[Quality attributes to protect]
    B --> C[Quality objectives]
    C --> D[SLIs, thresholds, and measurement conditions]
    D --> E[Acceptance criteria]
    E --> F[Select test or observation method]
    F --> G[Collect results and evidence]
    G --> H{Meets criteria?}
    H -->|Yes| I[Record pass within tested scope]
    H -->|No| J[Finding, remediation, or risk assessment]
    J --> F
    I --> K[Include in ORR record and readiness decision]
```

Acceptance criteria hold meaning only within their documented scope. Passing a low-load staging test does not automatically prove production handles peak load. Measuring for one hour does not automatically prove a 30-day SLO. Conclusions must reflect only the data actually gathered.

## 2. Distinguishing Related Concepts

Teams must use consistent terminology to avoid confusing expectations, measurements, objectives, and acceptance decisions.

| Concept | Role | Example |
|---|---|---|
| **Quality attribute** | A quality characteristic the system needs to exhibit. | Availability, latency, security, durability, recoverability, operability. |
| **Quality objective** | Desired outcome for a quality attribute in a defined context. | Users can complete checkout quickly and reliably during peak hours. |
| **Metric** | Value recorded from a system or test. | Response time, error rate, throughput, queue depth. |
| **SLI (Service Level Indicator)** | Metric reflecting an aspect of service quality users care about. | Proportion of valid checkout requests completing successfully. |
| **SLO (Service Level Objective)** | Quantitative target for an SLI over a measurement window. | 99.9% of valid checkout requests succeed over a 30-day window. |
| **SLA (Service Level Agreement)** | Service agreement with customers or stakeholders, potentially with breach remedies. | Availability commitment and remedies when missed. |
| **Acceptance criterion** | Specific condition used to conclude whether a requirement or change is accepted. | Test at defined load must achieve p95 latency and error rates below thresholds. |
| **Guardrail** | Threshold or rule preventing changes that cause unacceptable impact. | Block releases if error budget is exhausted per approved policy. |
| **Baseline** | Measured state or configuration used as a comparison reference. | Current p95 latency under documented load and version. |

A quality objective may encompass multiple SLIs and multiple acceptance criteria. For example, "reliable checkout during peak hours" may require checking success rate, latency, throughput, saturation, and behavior when payment dependencies slow down. A single metric rarely captures an entire journey's quality.

SLOs typically govern operational reliability over a measurement window. Pre-release acceptance criteria can validate SLO feasibility through representative testing, yet a brief test must never be presented as proving an entire long-term SLO window. SLAs are customer or stakeholder agreements; internal acceptance criteria must account for them without automatically substituting for SLAs.

## 3. Starting from User Journeys and Business Impact

Quality objectives should start from what users need to finish. In an online store, users care about finding products, placing orders, paying, and receiving confirmations. CPU or running pod counts assist diagnosis, yet do not directly prove users completed orders.

To define objectives, a team can follow these steps:

1. List critical user journeys and business operations.
2. Define what users perceive as success, failure, or delay.
3. Assess impact if outcomes degrade: affected user count, revenue, data, obligations, or downstream work.
4. Identify time periods, regions, user groups, and load conditions to protect.
5. Choose quality attributes directly reflecting that impact.
6. Align on priorities when objectives conflict—such as latency, cost, and consistency.

| Journey | Expected User Outcome | Related Quality Attributes | Example Indicators |
|---|---|---|---|
| Sign in | Access valid account securely and quickly. | Availability, latency, security. | Login success rate, p95 latency, anomalous auth failure rate. |
| Search | Receive relevant results within acceptable time. | Latency, correctness, capacity. | p95 search duration, failed query rate, queries/sec. |
| Checkout | Order created and state confirmed accurately. | Availability, correctness, durability, latency. | Checkout completion rate, duplicate order rate, p95 latency. |
| Payment processing | Transaction has unambiguous state without misrecording. | Correctness, consistency, recoverability. | Rate of undetermined transactions, reconciliation mismatch count. |
| Order lookup | Users view latest state per commitment. | Availability, freshness, latency. | Query success rate, status update lag. |

Not every attribute needs its own SLO. Prioritize outcomes with substantial impact that can be measured or verified. Internal technical metrics remain valuable diagnostic signals, provided they tie back to user outcomes or operational risks.

## 4. Writing Clear Quality Objectives

A strong objective states subject, outcome, scope, and expectation clearly enough for the team to choose how to measure it. A useful pattern is:

> For **[service/journey]**, under **[conditions and scope]**, the system must maintain **[quality attribute/outcome]** at **[target or limit]**, evaluated via **[indicator/method]** over **[window or milestone]**.

Examples:

- For valid checkout journeys, during expected peak hours, the service must sustain business-defined transaction completion rates at the approved target, measured via production telemetry over a 30-day window.
- For the order lookup API, during a representative load test of 1,500 requests/sec, p95 latency must not exceed the agreed threshold and technical error rates must stay within limits.
- For the order database, the team must restore service within the approved RTO and bound data loss within the approved RPO, verified by a restore test.

### Be Specific Without Creating False Precision

Never pick numbers simply because they are memorable or common in an article elsewhere. Objectives must be grounded in user expectations, baseline data, architecture, costs, and risk levels. When data is insufficient to lock in thresholds, label them explicitly as assumptions or temporary targets, assign someone to verify them, and set a calibration date.

An objective can be quantitative or qualitative with observable criteria. For example, "do not store access tokens in logs" can be verified via logging config inspection and data tests; it does not need to be forced into a percentage. For qualitative requirements, specify verification steps and pass/fail criteria.

### Specify Units, Denominators, and Measurement Windows

Every percentage needs a defined numerator and denominator. "99.9% success" must clarify: success of which requests, whether invalid requests are excluded, how retries count, how external timeouts are treated, and over what duration. Without alignment, teams can derive conflicting figures from the exact same system.

For latency indicators, specify start and end points. Latency from gateway to response differs from browser-observed latency. For data indicators, specify creation time, durable commit time, and user-visibility time.

## 5. Choosing Appropriate Metrics and Thresholds

Indicators must reflect outcomes, collect reliably, and drive decisions. Teams should pair user-facing indicators with system indicators both to check target attainment and to diagnose misses.

| Attribute | Example SLI or Measurement | Conditions to Define |
|---|---|---|
| Availability | Ratio of valid requests completing successfully. | Definitions of valid, successful, failed, and measurement window. |
| Latency | p50, p95, or p99 response time. | Measurement points, request types, percentiles, load, and timeframe. |
| Throughput | Requests or transactions completed per second. | Units, job types, load levels, and dependency limits. |
| Correctness | Ratio of accurate business outcomes or discrepancy count. | Correctness rules, reconciliation source, and unknown-state handling. |
| Durability | Ratio of data written and read back intact as required. | Data scope, durable write confirmation, and loss scenarios. |
| Freshness | Lag from data creation until usability. | Timestamps, allowed lag, and late-data handling. |
| Capacity / saturation | CPU, memory, connection pools, queue depth, limit utilization. | Resources, limits, load, sustained duration, and headroom. |
| Recoverability | Recovery time and tolerable data loss. | RTO, RPO, recovery scope, and drill outcomes. |
| Operability | Ability to detect, diagnose, and operate safely. | Alert tests, access permissions, runbooks, and execution time. |
| Security | Outcomes of relevant security control checks. | Threats, check scope, severity, and exception conditions. |

### Target, Alert, and Acceptance Thresholds

Three types of thresholds are related, yet need not be identical:

- **Target threshold:** quality level the service aims to achieve under defined operating conditions, e.g., an SLO.
- **Alert threshold:** condition triggering notification or action when quality degrades or risks breaching an objective.
- **Acceptance threshold:** condition used to accept a change or test outcome before advancing stages.

For example, an SLO may evaluate success rate over 30 days; an alert may catch high burn rate over a short window; a release test may require error rates below a limit over a specific load and duration. Never use a short test to claim a long-term SLO is proven.

### Using Percentiles for Latency

Latency distributions are typically skewed: most requests finish fast while a small subset is very slow. Averages hide that slow subset's experience. p95 is the value 95% of observations do not exceed; p99 captures the slower tail. When setting criteria, pick percentiles suited to the journey, sample size, and tail importance.

For example, "p95 under 700 ms" must specify request type, measurement point, timeframe, and load. With only a few dozen samples, p99 becomes unstable. Include sample counts in results so reviewers can judge confidence.

### Considering Sample Size and Representativeness

High percentages over very few requests mislead. When reporting success rates, include both successful counts and total counted requests. Tests must run long enough with enough samples to observe warmup, steady-state load, and ramp-down behavior where relevant.

## 6. Translating Objectives into Acceptance Criteria

A good acceptance criterion can be verified independently by someone else to reach a consistent conclusion. State inputs, applied actions or loads, observed outcomes, passing thresholds, and evidence storage clearly.

General template:

> **In [scope/environment/version]**, when **[load condition or scenario]**, **[SLI/attribute]** must achieve **[threshold]** over **[duration/window]**. Results are collected from **[source]**, executed by **[owner]**, and verified by reviewers via **[evidence]**. On failure, **[action or status]** applies.

| Element | Question | Example |
|---|---|---|
| Scope | Which version and environment are tested? | Release candidate 2 of checkout on staging with production-equivalent configuration. |
| Condition | What situation is the system subjected to? | Steady load of 1,000 valid checkout requests/sec for 30 minutes. |
| Metric | What is measured and where? | p95 latency at API gateway; transaction completion rate per business outcome. |
| Threshold | What passes? | p95 at or below 700 ms; technical error rate below approved limit. |
| Evidence | What is saved for inspection? | Load test report, metric queries, version config, and error logs with sensitive data masked. |
| Accountability | Who runs and who confirms? | Performance test owner executes; service owner and reviewer confirm. |
| Exceptions | When must testing halt or open a finding? | Exceeding threshold, missing data, dependency errors, or unrepresentative environment. |

### Given–When–Then Acceptance Criteria

For scenario-driven behaviors, use this structure:

- **Given:** initial state, configuration, version, and test data.
- **When:** action, load, or event applied.
- **Then:** observed outcome and required passing thresholds.

Example:

> **Given:** checkout runs the RC build in a test environment whose dependency configurations match production across documented attributes.  
> **When:** the load generator produces traffic representing agreed peak hours for 30 steady minutes.  
> **Then:** p95 latency does not exceed the acceptance threshold, valid transaction completion meets the test target, queues do not grow continuously, and zero duplicate transactions are recorded.

Scenarios must describe test data and how duplicates are identified. The phrase "production-equivalent" must be substantiated with concrete configurations or documented differences—never asserted as an unproven assumption.

## 7. Verification Methods by Objective Type

No single test verifies every quality attribute. Choose methods matching the question while stating clearly what each test proves and what limitations remain.

| Objective | Verification Method | Output Evidence |
|---|---|---|
| Availability | End-to-end journey tests, controlled fault tests, operational data analysis. | Success rates, failure timestamps, blast radius, and recovery outcomes. |
| Latency | Load tests, journey testing, percentile and trace analysis. | Latency distributions, sample sizes, load levels, configs, and representative traces. |
| Throughput/capacity | Load tests, stress tests, soak tests, dependency limit checks. | Achieved throughput, saturation point, errors, headroom, and stability duration. |
| Correctness | Business logic tests, data reconciliation, invariant and idempotency checks. | Comparison results, discrepancy counts, error/retry handling outcomes. |
| Durability | Write/read tests, failover, restore, and integrity verification. | Test records, reconciliation results, and data scope. |
| Recoverability | Restore tests, failover drills, recovery procedure validation. | Actual RTO/RPO, execution steps, findings uncovered, and data checks. |
| Observability | Controlled degradation injection, trace inspection, dashboard checks. | Alert delivery, metrics/logs/traces, and responder diagnostic effectiveness. |
| Operability | Runbook drills, access permission checks, escalation testing. | Drill logs, execution timings, doc defects, and owner sign-off. |
| Security | Control testing, configuration reviews, detection checks within approved scope. | Reports, severity ratings, exceptions, and remediation evidence. |

### Load and Capacity Testing

Load tests validate behavior at expected or target load. Stress tests find breaking points and degradation modes beyond capacity. Soak tests sustain load long-term to uncover cumulative issues such as memory leaks or growing queues. Tests must record load profiles, request distributions, test data, durations, user counts or request rates, resource configs, and dependency states.

Results cover more than peak throughput. Inspect latency, error rates, saturation, queue depth, connection pools, resources, and recovery time after load subsides. A system hitting target throughput while latency spirals out of control or queues never drain has not met operational objectives.

### Verifying Recoverability

RTO (Recovery Time Objective) is the recovery duration target; RPO (Recovery Point Objective) is the maximum tolerable data loss, typically expressed as a time span. Acceptance criteria must define start and end milestones for measuring RTO, how the latest recoverable data point is determined, fault types tested, and data scope.

For instance, "recover within 60 minutes" must specify when the clock starts: on fault detection, on recovery activation decision, or on functional outage onset. Define when service is deemed recovered: processes running, health checks passing, or user journeys working with verified data. Without definitions, RTO results cannot be compared.

### Verifying Operability

Runbooks and alerts can be accepted through drills. Induce a controlled condition, confirm alerts reach the right person, verify responders open dashboards, locate runbooks, possess permissions for required steps, and verify outcomes. Record timings, blockers, missing permissions, and runbook corrections needed.

## 8. End-to-End Example: Turning Checkout Objectives into Acceptance Criteria

Suppose an e-commerce service prepares to ship a new checkout release into production. Business goals require users to place orders during peak hours with accurate order states and zero duplicate charges when payment providers respond slowly.

### Step 1: Identify Objectives

The team aligns on three critical outcomes:

- Valid users can complete checkout.
- The vast majority of requests respond acceptably at peak load.
- When the payment provider slows down or times out, the system preserves consistent transaction states without creating duplicate orders or charges.

### Step 2: Select Metrics and Measurement Conditions

| Objective | SLI / Measurement | Conditions to Record |
|---|---|---|
| Complete checkout | Ratio of valid checkout requests yielding successfully recorded orders. | Definitions of valid, successful, retries, timeouts, and window. |
| Fast response | Checkout API p95 latency and end-to-end journey completion time. | Start/end points, request types, load, and sample size. |
| No duplicate transactions | Duplicate order/transaction count across retry and timeout scenarios. | Idempotency keys, test data, reconciliation method, and duplicate criteria. |
| Sustain peak hours | Throughput, error rate, saturation, and queue depth. | Load pattern, duration, configs, dependencies, and headroom. |
| Handle degradation | Detection time, alert routing, and runbook execution capability. | Failure scenario, on-call schedule, permissions, and drill results. |

### Step 3: Draft Sample Acceptance Criteria

| ID | Acceptance Criterion | Method and Evidence |
|---|---|---|
| AC-CHK-01 | In tests under approved load and configuration, valid checkout completion meets the agreed test acceptance threshold. | Load test report, SLI definition, request data, and business outcomes. |
| AC-CHK-02 | p95 latency at the specified measurement point does not exceed the threshold during steady-state load. | Latency distribution, sample size, config, and metrics/traces. |
| AC-CHK-03 | Resending the identical request with the same idempotency key after a timeout creates zero second orders or transactions. | Retry/timeout test suite, reconciliation data, and masked logs. |
| AC-CHK-04 | Under slow payment dependency, queue depth and retry rate stay bounded; the system returns intelligible status with clear follow-up handling. | Controlled fault injection, dashboards, test results, and documented limits. |
| AC-CHK-05 | Checkout degradation alerts reach the right on-call rotation; responders follow the runbook through transaction status verification. | Alert test logs, on-call schedule, runbooks, and drill minutes. |

Criteria above must be finalized with numeric thresholds approved by owners and reviewers. If thresholds lack baselines, determine baseline data and decision owners before enforcing criteria as acceptance gates. Do not copy sample figures into production as default standards.

### Step 4: Evaluate Results and Limits

Suppose load tests meet throughput targets and p95 latency thresholds, yet timeout tests leave several transactions in an undetermined state. The team cannot declare all checkout objectives passed based solely on load test results. Clarify transaction state handling, reconciliation mechanisms, and follow-up actions when provider callbacks never arrive. Without proof that retries are safe, this remains a business-correctness gap requiring tracking as a finding or authorized risk acceptance.

## 9. Handling Unmet or Unmeasurable Criteria

Acceptance outcomes fall into one of these states:

- **Pass:** appropriate verification executed, complete evidence collected, and thresholds met within defined scope.
- **Fail:** results breach thresholds or required behavior; log a finding and remediation action.
- **Inconclusive:** insufficient samples, data, permissions, test conditions, or consistent outcomes to reach a conclusion.
- **Not applicable:** criterion does not apply to the service within agreed scope, backed by rationale and reviewer confirmation.
- **Accepted risk / exception:** residual risk or exception approved by authorized owners with specific scope, expiration, and mitigations.

`Inconclusive` never equals `Pass`. When tests lack representativeness or data is missing, state explicitly what remains unproven and how to close the gap. `Not applicable` also requires justification—never use it to dismiss inconvenient criteria.

### Recording Unmet Outcomes

A finding should document:

1. Criterion ID and related quality objective.
2. Actual result, required threshold, and source evidence.
3. Scope, environment, version, load, and test limitations.
4. Potential user or operational impact.
5. Priority level and assessment rationale.
6. Remediation action, owner, and due date.
7. Retest or evidence needed to close.
8. Risk-acceptance decision if proceeding while the finding remains open.

If a quality objective cannot be measured due to missing telemetry, that is an observability issue requiring remediation. If direct measurement is impossible yet verification can happen via tests or manual checks, document the method and cadence. If an objective lacks basis for setting thresholds, flag it as an assumption needing verification rather than inventing arbitrary numbers.

### Changing Objectives or Thresholds

Thresholds may be adjusted when new data emerges, architectures change, or business needs evolve. Every change must record rationale, approver, effective date, and impacts on SLIs/SLOs, alerts, tests, and customer commitments. Never loosen thresholds immediately after a failed test just to flip results to Pass without analysis and formal approval.

## 10. Integrating Acceptance Criteria into ORR

Prior to ORR, the service owner and facilitator should compile objectives, acceptance criteria, verification methods, and outcomes into a traceability matrix. Reviewers must be able to trace from objective to indicator, from indicator to evidence, and from outcome to findings or decisions.

| Quality Objective ID | Acceptance Criterion ID | SLI / Method | Evidence | Outcome | Owner / Finding |
|---|---|---|---|---|---|
| QO-AV-01 | AC-AV-01 | Valid request success rate | Dashboards and queries | Pass / Fail / Inconclusive | SLO owner; finding ID if any |
| QO-LAT-01 | AC-LAT-01 | p95 latency in load test | Reports and metrics | Pass / Fail / Inconclusive | Performance owner |
| QO-REC-01 | AC-REC-01 | Restore test vs. RTO/RPO | Exercise minutes | Pass / Fail / Inconclusive | Recovery owner |
| QO-OPS-01 | AC-OPS-01 | Alert routing and runbook exercise | Alert test and minutes | Pass / Fail / Inconclusive | Operations owner |

The matrix must link to concrete evidence sources rather than writing merely "dashboard" or "test report." Reviewers need to know which dashboard, which query, which time span, which version's report, and who verified it. Where exceptions apply, list the approver and re-evaluation conditions.

### Decision Gates

Organizations may define their own readiness states. A reference classification:

- **Ready:** critical criteria pass with trustworthy evidence; operational accountability is clear.
- **Ready with actions:** bounded open actions remain with owners, deadlines, mitigations, and appropriate acceptance.
- **Not ready:** critical criteria fail or remain inconclusive, posing unacceptable risk.

Final authority rests with the designated decision-maker per organizational process. Passing test objectives alone does not guarantee safe release if critical security, data, dependency, or incident-response findings remain open. Conversely, not every minor variance forces a stop; weigh impact, scope, mitigations, and acceptance authority.

## 11. Common Mistakes When Setting Objectives and Criteria

**Using vague wording.** "Fast," "stable," "safe," or "handles load" give no guidance for acceptance. Specify outcomes, scopes, and test methods.

**Picking easy-to-measure metrics that miss user outcomes.** Low CPU or green health checks do not prove transactions finish. Start from user journeys and pick matching metrics.

**Omitting numerators, denominators, or measurement points.** Two dashboards will report different percentages. Define measurements, exclusions, retries, and data sources.

**Relying only on average latency.** Averages conceal slow tails. Inspect percentiles and appropriate sample sizes.

**Using a short test to claim a long-term SLO is met.** Pre-release tests validate behavior under test conditions. Long-term SLOs require data across their corresponding windows.

**Omitting test conditions.** Load results missing configuration, duration, traffic profiles, or versions are hard to reproduce and compare.

**Setting thresholds by habit or copying other services.** Thresholds must reflect this service's needs, baselines, architecture, and risk profile.

**Ignoring data correctness indicators.** High request success rates can still accompany duplicate orders or wrong transaction states. Verify business outcomes and reconciliation.

**Failing to define finding closure criteria.** Saying "fixed" is insufficient. Require a retest or concrete evidence proving criteria are met.

**Adjusting criteria post-failure without recording decisions.** Threshold changes demand rationale, impact analysis, and formal approval.

## 12. Practical Checklist

Before placing a quality objective into an ORR record, verify:

- [ ] Objective stems from a concrete user journey or business risk.
- [ ] Quality attribute and expected outcome are clearly described.
- [ ] SLI or verification method accurately reflects the outcome to protect.
- [ ] Metric definitions, units, numerators/denominators, and measurement points are aligned.
- [ ] Scope, version, environment, load, regions, and windows are stated clearly.
- [ ] Acceptance thresholds are grounded in evidence and approved.
- [ ] Test or observation methods fit the objective.
- [ ] Evidence includes sources, timestamps, sample sizes, and needed limitations.
- [ ] Execution owner, verifying reviewer, and decision owner are assigned where needed.
- [ ] Pass / Fail / Inconclusive / Not applicable outcomes are distinguished cleanly.
- [ ] Findings specify impact, owner, deadline, and closure conditions.
- [ ] Exceptions or risk acceptances carry authorized approval, scope, and review expiration.

When applying this checklist, maintain an unbroken link from quality objective to evidence and decision. Objectives become effective readiness tools only when everyone shares the exact same definition of success, knows how to verify it, and can explain results with data. Whenever architecture, load, user journeys, or dependencies change, revisit related objectives and criteria so they continue representing the quality the service must deliver.
