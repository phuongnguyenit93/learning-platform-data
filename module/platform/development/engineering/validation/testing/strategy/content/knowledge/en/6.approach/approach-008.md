# Approach: Coordinating Static Testing, Dynamic Testing, and Operational Feedback

## 1. Why Coordinate Three Sources of Evidence?

A product may pass source code checks yet behave incorrectly at runtime. A dynamic test suite may pass yet fail to cover rare conditions or production environments. A system running smoothly for several days still does not prove every critical requirement and risk has been verified. Each approach sees a different slice of product quality.

In **VALIDATION_TESTING_STRATEGY**, static testing, dynamic testing, and operational feedback should be organized as a continuous learning loop:

- **Static testing:** analyzing requirements, designs, source code, and configuration without executing the program to detect contradictions, discrepancies, defect patterns, and risks early.
- **Dynamic testing:** executing software with defined data and conditions, observing actual behavior, and comparing against expected criteria.
- **Operational feedback:** using signals from live production or production-like environments to understand how the product behaves under real usage, load, dependencies, and user actions.

The three evidence sources complement one another. Static analysis prevents faults before execution; dynamic testing proves behavior under selected conditions; operational data reveals whether test assumptions reflect reality. Results from each source must feed back into updating requirements, risk models, designs, test suites, and release criteria.

The goal is not running as many tools as possible. The goal is picking the right method for each risk class, knowing what each method proves, and connecting outcomes into traceable evidence.

## 2. Understanding the Three Approaches Properly

### 2.1. Static Testing

Static testing examines products or artifacts without executing the program flow under scrutiny. It can be performed manually or automatically.

Common activities:

- Reviewing requirements, user stories, and acceptance criteria to find ambiguities, contradictions, or missing failure cases.
- Reviewing architecture and design to spot tight coupling, unclear trust boundaries, sensitive data paths, or missing recovery mechanisms.
- Peer code reviews to verify logic, readability, error handling, boundary conditions, and team conventions.
- Static code analysis to catch latent bugs, hard-to-maintain constructs, dangerous APIs, or coding rule violations.
- Static application security testing (SAST), software composition analysis (SCA), secret scanning, and infrastructure-as-code checks.
- Validating schemas, API contracts, deployment configs, migrations, and technical docs.

Static testing is especially valuable when faults can be detected directly in docs or source code before needing an execution environment. However, a static warning does not automatically prove a bug is reachable on every execution path. Teams must examine context, impact severity, exploitability, and corroborating evidence.

### 2.2. Dynamic Testing

Dynamic testing executes software or parts of a system under controlled conditions. Testers supply inputs, set initial states, perform actions, and observe outputs.

Common levels and techniques:

- **Unit/component testing:** confirming functions, classes, modules, or small services with controlled data and dependencies.
- **Integration testing:** confirming interactions across components, such as service-to-database, API-to-message-broker, or consumer-to-provider.
- **Contract testing:** confirming providers and consumers adhere to a shared data and behavioral contract.
- **System/end-to-end testing:** confirming business journeys across system boundaries.
- **Acceptance testing:** evaluating whether the product meets user or business objectives and acceptance criteria.
- **Non-functional testing:** measuring performance, reliability, resilience, accessibility, compatibility, and security under appropriate conditions.
- **Exploratory testing:** testers proactively probing behavior, testing hypotheses, and finding scenarios absent from scripts.

Dynamic testing provides direct behavioral evidence for a specific run and environment. Outcomes hold validity only within the bounds of the data, configuration, version, load, and dependencies used.

### 2.3. Operational Feedback

Operational feedback consists of data gathered once the product is deployed and used. Sources may include:

- Structured logs, metrics, and distributed traces.
- Error rates, latency, throughput, resource usage, and dependency health.
- Alerts, incidents, recovery times, and root-cause investigation findings.
- Feedback from users, customer support, operations teams, and product owners.
- Journey completion rates, abandonment rates, failed transactions, and relevant business metrics.
- Results from canary deployments, progressive delivery, or controlled experiments.

Operational sources uncover live conditions that test environments may not fully simulate: unexpected data distributions, time-of-day load spikes, slow external providers, diverse user devices, or rare event sequences.

Operational feedback does not replace pre-release testing. An alert does not always pinpoint root cause; the absence of alerts does not prove the absence of bugs. Combine telemetry with business criteria, checks, and investigative processes.

## 3. The Three Approaches Catch Different Kinds of Issues

| Aspect | Static Testing | Dynamic Testing | Operational Feedback |
| --- | --- | --- | --- |
| Observation target | Requirements, designs, source code, configs, dependencies | Executing program in test environments | Running product in live usage environments |
| Detection timing | Usually early, before or during development | During build and artifact validation | Post-deployment or during production-like runs |
| Example findings | Missing handling branch, committed secret, incompatible schema | Wrong price calculation, wrong API status, unhandled timeout | Rising latency, peak-hour provider errors, users abandoning checkout |
| Evidence | Review comments, analyzer reports, scan outputs | Test results, logs, traces, output data | Dashboards, alerts, incidents, user feedback, business metrics |
| Limitations | May yield false positives and cannot see all runtime behavior | Covers only executed conditions, data, and environments | Reflects what already happened and was observed; may arrive after users are impacted |
| Response action | Fix requirements, designs, code, or configs | Fix bugs, add tests, update oracles and scope | Create regression tests, adjust design, alert thresholds, and operations |

Never use one source to completely replace another. For example, SAST might flag a risky SQL string concatenation, yet dynamic testing confirms how the app handles a specific payload. Conversely, an API test suite might pass with current datasets while a design review catches missing access controls on an unexercised branch.

## 4. Organizing a Coordinated Testing Lifecycle

A coordinated flow can start at requirements and continue past release:

~~~mermaid
flowchart TD
    REQ["Requirements and acceptance criteria"] --> SR["Review requirements, risks, and design"]
    SR --> CODE["Development and peer review"]
    CODE --> STATIC["Static analysis, SAST, SCA, config checks"]
    STATIC --> G1{"Static results meet<br/>defined thresholds?"}
    G1 -->|"No"| FIX1["Fix docs, design, or code"]
    FIX1 --> SR
    G1 -->|"Yes"| BUILD["Build artifact and deploy to test environment"]
    BUILD --> DYNAMIC["Unit, contract, integration,<br/>system, and acceptance tests"]
    DYNAMIC --> G2{"Dynamic evidence<br/>sufficient and passing?"}
    G2 -->|"No"| FIX2["Analyze defect and fix product / test"]
    FIX2 --> CODE
    G2 -->|"Yes"| RELEASE["Decision and controlled deployment"]
    RELEASE --> OPS["Operational monitoring and user feedback"]
    OPS --> SIGNAL["Analyze telemetry, alerts,<br/>and incidents"]
    SIGNAL --> LEARN["Update risks, requirements,<br/>design, and regression tests"]
    LEARN --> SR
~~~

### 4.1. Before Coding: Using Static Testing to Clarify What Must Be Verified

During requirements and design phases, teams can detect early:

1. Unmeasurable acceptance criteria or undefined outcomes when errors occur.
2. Missing business states or invalid state transitions.
3. API/event contracts missing fields, data types, or compatibility rules.
4. Unclear security boundaries, access permissions, or data responsibilities.
5. Unaddressed performance, resilience, or dependency risks.

Review outcomes must convert into concrete actions: clarification questions, design changes, new acceptance criteria, or risks requiring dynamic testing. Do not leave review feedback trapped in a meeting without tracking resolution.

### 4.2. During Development: Continuous Static Checks

Automated checks can integrate into pull requests or pipelines:

- Formatters and linters to catch formatting and convention issues.
- Compilers or type checkers to catch type and reference errors.
- Static analyzers to uncover latent faults and risky code patterns.
- SAST and secret scanning to catch security flaws in source code.
- SCA to check third-party dependencies, licenses, and known vulnerabilities.
- Schema, migration, and deployment configuration validation.

Split checks by feedback speed. Fast checks can run on every change; deep analysis or comprehensive scans can run on schedule or before release milestones. When pipelines fail, outputs should clearly pinpoint the rule, location, severity, and remediation path.

Do not blindly block on every warning. Teams need to triage true positives, false positives, exploitability, and approved exceptions. Exceptions must document rationale, owner, blast radius, and expiration/review date.

### 4.3. Before Release: Using Dynamic Testing to Validate Behavior

Dynamic testing must run against a specific artifact and a documented environment configuration. Execution typically progresses from fast to broad:

1. Unit and component tests validating core rules.
2. Contract tests validating interfaces between components.
3. Integration tests validating data and state across boundaries.
4. System and end-to-end tests validating critical business journeys.
5. Non-functional testing validating performance, security, and recovery per risk.
6. Acceptance or exploratory testing validating meaningful user scenarios.

Not every change requires running the slowest comprehensive suites. Scope can rely on impact analysis, provided baseline checks remain intact and impacted critical flows are never skipped.

### 4.4. After Release: Using Operational Feedback to Test Assumptions

Post-deployment, the team monitors predefined technical and business metrics against baselines, alert thresholds, and expected behaviors. When deviations appear:

- Identify affected version, timeframe, user segment, and journey.
- Use correlation IDs and traces to follow transactions across services.
- Compare logs and business states against pre-release test outcomes.
- Distinguish product bugs, config errors, dependency outages, and shifting user behavior.
- Document root cause, impact scope, and remediation measures.
- Add reproducing tests and adjust static, dynamic, or operational controls.

If rolling back, toggling feature flags, or throttling traffic is needed, follow agreed operational procedures. After mitigation, continue observing to confirm metrics return to acceptable ranges.

## 5. Connecting Findings Across the Three Sources

The feedback loop succeeds only when outputs from one method drive changes in the others.

| Initial Finding | Static Testing Response | Dynamic Testing Response | Operational Response |
| --- | --- | --- | --- |
| Review spots incomplete order states | Update state model and transition rules | Add valid, invalid, and recovery transition tests | Monitor stuck orders and alert by timeout thresholds |
| SAST flags unsafe input handling | Fix code, add suitable linting rule or guideline | Add valid/invalid payload tests and security checks | Monitor anomalous errors, rejected requests, and exploit attempts |
| Integration test uncovers duplicate callbacks | Review idempotency design and event contracts | Add regression tests for duplicate, delayed, and retried delivery | Track duplicate callbacks, duplicate transactions, and reconciliation |
| Production logs rising latency | Review queries, configs, and dependency design | Add load tests, soak tests, or query plan checks | Set latency, saturation, alert thresholds, and track trends |
| Users report inability to finish flow | Review acceptance criteria and UX design | Create exploratory tests and device/data-specific repros | Analyze funnels, client errors, and support feedback |

### 5.1. Creating Traceability Links

Each critical finding should link to:

- Related requirements or business journeys.
- Risk IDs and affected components/boundaries.
- Source code, artifact, and config versions.
- Relevant static analysis or review outcomes.
- Confirming or reproducing dynamic test scenarios.
- Operational evidence, incidents, or user feedback.
- Remediation decisions, owners, and closure status.

These links enable teams to answer: where was the fault caught, why did earlier controls miss it, what prevents recurrence, and do quality gates need adjustment?

### 5.2. Turning Incidents into Regression Tests

Not every incident maps directly to one automated test. First, identify the failure mode and triggering conditions. Then pick the matching test layer:

- If caused by calculation rules, add unit or property-based tests.
- If caused by contract mismatch, add contract tests.
- If caused by service interaction, add integration tests.
- If visible only in multi-step flows, add targeted system or end-to-end tests.
- If caused by load, timing, or resources, add performance or resilience tests.
- If dependent on environment conditions, add config, deployment, or runbook checks.

Every regression test needs an oracle sensitive enough to fail if the old bug returns. Reproducing the action without verifying final state risks passing even while the defect persists.

## 6. Designing Actionable Operational Feedback

### 6.1. Selecting Signals Tied to Product Objectives

Do not collect every possible metric and wait for incidents. Start from critical journeys and risks, then pick signals reflecting the health of those behaviors.

| Objective or Risk | Technical Signals | Business Signals |
| --- | --- | --- |
| Users can log in | Auth failure rate, identity provider latency | Successful login rate |
| Orders created accurately | API errors, database errors, retries, transaction failures | Order creation success rate, orders in abnormal states |
| Payments not double-recorded | Callback errors, consumer lag, retry counts | Duplicate transaction count, reconciliation discrepancies |
| Notifications delivered | Queue depth, delivery errors, provider latency | On-time notification delivery rate |
| Journeys fast and reliable | p50/p95/p99 latency, error rate, saturation | Journey completion rate and abandonment rate |

Metrics require definitions, data sources, time windows, segmentation, and owners. An alert threshold lacking a follow-up action merely adds noise.

### 6.2. End-to-End Transaction Observability

In distributed systems, a single user action can spawn multiple requests, events, and background jobs. Correlation IDs or trace IDs link these pieces so the team sees where transactions travel and which step slows down or fails.

Order example:

~~~mermaid
sequenceDiagram
    autonumber
    participant USER as User
    participant OPS as Operations Team
    participant API as Order API
    participant PAY as Payment Adapter
    participant EXT as Payment Provider
    participant Q as Event Queue
    participant W as Worker
    participant OBS as Monitoring

    USER->>API: Create order (correlation ID)
    API->>PAY: Payment request
    PAY->>EXT: Payment request
    EXT-->>PAY: Accepted / Pending
    PAY-->>API: Status per contract
    API->>Q: Emit OrderPaymentUpdated
    Q->>W: Deliver event
    W->>API: Update order status
    API->>OBS: Logs, metrics, traces
    PAY->>OBS: Provider call outcome
    W->>OBS: Event handling outcome
    OBS-->>OPS: Dashboard / alert
~~~

In practice, not every component ships telemetry to the same system. Ensure metadata suffices to stitch traces together without leaking sensitive data. Logs should record reference IDs rather than full tokens, payment details, or personal data.

### 6.3. Canary and Controlled Deployments

For high-risk changes, teams can roll out to a small traffic percentage or enable features for a controlled user group. Canaries allow comparing the new version's metrics against baselines or control groups.

Before deploying, define:

- Which metrics evaluate success and failure.
- Which thresholds trigger pausing rollout or rolling back.
- Observation duration sufficient to cover relevant business cycles.
- How to handle sparse data, noisy signals, or external events.
- Who holds authority to advance, pause, or roll back the release.

Canaries are an additional safeguard after pre-release evidence is established. They are inappropriate for reckless experimentation on sensitive flows or data where damage is irreversible.

## 7. Quality Gates and Release Decisions

Quality gates combine evidence from multiple sources based on risk. A gate may examine:

| Source | Example Conditions |
| --- | --- |
| Static testing | Zero unresolved critical alerts; exceptions approved with expiration dates |
| Dynamic testing | Critical scenarios passing; relevant contract and integration tests run; severe defects resolved |
| Non-functional | Key performance, security, or recovery thresholds met |
| Environment and artifact | Exact artifact, config, and data confirmed; deployment is traceable |
| Operations | Dashboards, alerts, runbooks, and on-call coverage ready; rollback or mitigation feasible |
| Residual risk | Documented, assigned an owner, and accepted by authorized stakeholder |

Do not collapse everything into a single overall pass percentage. One severe bug in payment or access control may warrant blocking release even if every other check passes. Conversely, a static alert confirmed as a false positive can be managed via controlled exception rather than eroding pipeline signal trust.

Release decisions must tie to a specific version and evidence bound to that version. If code, config, or dependencies change after testing, re-evaluate affected evidence.

## 8. Role Allocation and Coordination Cadence

| Role | Primary Responsibility in the Coordinated Approach |
| --- | --- |
| Product / Business Owner | Defines objectives, acceptance criteria, and impact of deviations |
| Architect | Reviews boundaries, dependencies, data flows, and design risks |
| Developer | Conducts peer reviews, resolves static alerts, writes component tests, fixes bugs |
| QA / Test Engineer | Designs oracles, runs dynamic tests, analyzes results, traces risks |
| DevSecOps / Security | Configures security checks, triages findings, advises controls |
| SRE / Operations | Designs telemetry, alerts, runbooks, investigates incidents, provides production feedback |
| Release Decision Maker | Reviews evidence, exceptions, and residual risks prior to approving release |

Coordination cadence can include requirement reviews at feature kickoff, automated checks per pull request, dynamic pipeline testing, pre-release risk reviews, and post-deployment operational telemetry reviews. Severe incidents must trigger the feedback loop immediately rather than waiting for scheduled meetings.

## 9. Measuring Quality of the Coordinated Approach

Measure the effectiveness of the control system, not merely execution counts:

| Metric | Meaning |
| --- | --- |
| Defect detection phase | Whether defects are found in requirements, reviews, pipeline, test environments, or production |
| Defect leakage rate | Post-release defects compared to total logged defects within defined scope |
| Actionable static alert rate | Degree to which alerts drive actual code fixes or controls |
| Critical risk coverage | Share of high-priority risks having oracles and matching test evidence |
| Test stability | Flaky result rate and required reruns |
| Time to detect and recover | Time from when deviation starts to detection and restoration |
| Feedback loop closure time | Time from detection until recurrence-prevention measures are confirmed |

Metrics require agreed measurement scopes and definitions. Defect leakage may rise as teams improve detection or refine bug classification; interpret alongside change volume, adoption levels, and test coverage. Never use metrics to encourage hiding alerts or under-reporting defects.

## 10. Complete Example: Detecting and Preventing Recurrence of a Bug

Suppose users report that certain paid orders still display "pending" in the UI. Investigation reveals the payment gateway callback arrives properly, yet the event worker occasionally lags.

**Step 1 – Operational feedback:** dashboards show rising consumer lag at the same timestamps; correlated transaction traces confirm the API received the callback, yet the event remained unprocessed beyond expected thresholds. The team scopes impacted users and orders.

**Step 2 – Root cause analysis:** logs and state records show the worker can reprocess events after timeouts. Current design fails to guarantee idempotent state transitions on one retry branch.

**Step 3 – Static testing:** review state transitions and transaction boundaries; analyzers or peer reviews spot an update branch altering state without checking current version/state. The team fixes the logic and adds review rules for duplicate event processing.

**Step 4 – Dynamic testing:** add integration tests delivering the same event repeatedly, delivering delayed events, and interrupting the worker mid-flight. Confirm the order transitions validly only once, transaction records never duplicate, and retries complete cleanly.

**Step 5 – Controlled release:** run the regression suite on the new artifact, deploy via canary, and watch consumer lag, stuck-order rates, event failure rates, and transaction reconciliation.

**Step 6 – Closing the loop:** after the defined observation window, confirm metrics stay within acceptable bounds, update the risk register, archive the incident review, and link the new regression tests to the past defect.

This example shows operational feedback generating new test scenarios; static testing fixing design and code root causes; and dynamic testing confirming the bug no longer recurs under modeled conditions. Post-release, telemetry keeps checking assumptions and signaling if issues return.

## 11. Checklist for Coordinating Static, Dynamic, and Operational Testing

- [ ] Requirements and acceptance criteria are testable, including key error states.
- [ ] Risks link to components, journeys, and owners.
- [ ] Requirement, design, and code reviews occur at appropriate points.
- [ ] Static analysis, SAST, SCA, and config checks have thresholds and exception processes.
- [ ] Significant static findings convert into changes or confirmation scenarios.
- [ ] Dynamic suites cover necessary layers per risk with clear oracles.
- [ ] Run artifacts, environments, data, and configs are recorded.
- [ ] Telemetry reflects both technical health and key business outcomes.
- [ ] Correlation IDs or equivalents trace transactions across services.
- [ ] Alerts specify thresholds, recipients, and concrete actions.
- [ ] Incidents and user feedback are analyzed to update risks and regression tests.
- [ ] Quality gates evaluate static, dynamic, operational evidence, and residual risks.
- [ ] Exceptions record approvers, rationale, and review expiration dates.
- [ ] Re-evaluation triggers exist when code, config, dependencies, or usage change.

When three evidence sources connect through shared requirements, risks, and product versions, teams catch issues earlier, confirm behavior under concrete conditions, and learn from how the product operates in reality. This underpins keeping a validation testing strategy adaptable to change while preserving traceability and accountability in quality decisions.
