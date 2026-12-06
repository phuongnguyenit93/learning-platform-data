# Identifying people, processes, technology, and evidence to prepare

A service is ready for production only when the organization can own, operate, observe, support, and recover it under real-world conditions. Having the application start successfully or pass functional tests proves only a small fraction of that requirement. The team must also know who is accountable when an incident occurs, how to change and roll back versions, how to detect degradation, what load limits the system can handle, and how to recover data and critical dependencies.

An Operational Readiness Review (ORR) is a structured evaluation session to inspect these capabilities prior to release or prior to a high-impact change. ORR relies on verifiable evidence: running configurations, test results, dashboards, alerts, runbooks, drill records, and decisions by accountable parties. An answer of "prepared" holds value only when reviewers can verify it.

This lesson covers four preparation pillars: people, processes, technology, and evidence. These pillars are interconnected. Having alerts without an on-call responder generates no response; having a runbook never tested fails to prove handling capability; having an owner without necessary access permissions still stalls remediation.

## 1. Evaluation goals and scope

When assessing operational readiness, the following questions must be answered:

- **Who owns the service?** Who holds ultimate accountability for reliability, who handles technical work, who is on call after hours, and who holds authority to halt a release?
- **Which processes will the team follow to operate?** How do they deploy, roll back, triage incidents, notify stakeholders, escalate, and conduct retrospectives?
- **Does the system have suitable technical capabilities?** Can the service be observed, withstand load, tolerate dependency failures, protect data, and recover within committed limits?
- **What evidence supports the decision?** Which results have been measured, tested, or drilled; when was the evidence produced, for which version, and who verified it?

Scope must include the service and dependencies capable of significantly affecting its operation. Common dependencies include databases, message queues, caches, identity systems, payment services, DNS, networks, container platforms, cloud services, and external vendors. A service may operate well in isolation yet remain unready if a critical dependency lacks a handling plan during outages.

Evaluation depth should be proportional to risk. A service handling critical transactions, sensitive data, or high traffic requires deeper evidence than a low-user internal tool. Even so, every production service needs an owner, incident contact details, baseline observability, and an appropriate recovery plan.

## 2. People pillar: ownership and response capability

### 2.1. Identifying accountable owners

Every service needs a clear point of accountability across its operational lifecycle. This accountability does not necessarily fall on a single individual, yet roles and backups when primary owners are unavailable must be explicit.

| Role | Primary responsibilities to define |
|---|---|
| Service owner | Holds overall accountability for service health, risk prioritization, and reliability improvement plans |
| Technical owner | Understands architecture, configuration, deployment, dependencies, and technical remediation paths |
| Product or business owner | Determines user impact severity, business priorities, and messaging during disruptions |
| On-call primary | Receives alerts, conducts initial assessment, and coordinates response during on-call shifts |
| On-call secondary or escalation contact | Assists when incidents exceed the primary responder's capacity or authority |
| Platform, security, data, or network owner | Supports platforms and technical domains the service depends on |
| Support or customer-facing team | Receives reports, updates status, and relays structured information to engineering teams |

Not every service requires a separate person for each role. One individual may wear multiple hats in small teams, provided dual roles, authority boundaries, and backups are explicitly documented. Avoid listing a generic group like "Engineering" without concrete contact channels or escalation mechanisms.

### 2.2. Clarifying decision authority and escalation

The team must agree on who can:

- Halt or defer a release when safety conditions are not met.
- Trigger the incident response process and assign severity levels.
- Request support from platform, security, data, or vendor teams.
- Disable features, shed load, shift regions, or apply pre-approved mitigations.
- Approve rollbacks, data restoration, or emergency changes.
- Send status updates to users and stakeholders.

A RACI matrix can clarify responsibilities: Responsible is the person executing the work; Accountable is the person holding final ownership; Consulted are parties providing input; Informed are parties kept updated. Each activity should have one clear Accountable owner. When multiple teams participate, specify handoff points to avoid situations where everyone assumes another team is handling it.

### 2.3. Ensuring on-call coverage and access permissions

On-call schedules must match the service's criticality and committed support hours. Verify that on-call responders know how to receive alerts, can reach support contacts, and hold sufficient access permissions to perform assigned tasks. Access must follow least-privilege principles; privileged actions require controls and audit trails.

Before handover, verify practical details: communication channels are active, on-call rotations have assigned responders, accounts are provisioned, access does not rely on expiring personal credentials, and emergency access request procedures can meet response timeframes. If the service relies on a vendor, maintain contract or support channel details, required service IDs, and escalation paths.

### 2.4. Preparing operational knowledge

On-call engineers do not need to know every implementation detail, but must understand the service's purpose, critical flows, degradation signs, dependency impacts, and safe actions they can take. Teams need handover sessions, guides for accessing dashboards and runbooks, and risk-appropriate drills. A handover is complete only when recipients can locate the right information and perform basic steps without relying on the builder's memory.

## 3. Process pillar: how the team operates the service

### 3.1. Release and change process

Change processes must specify how changes are planned, impact-assessed, tested, approved, deployed, and verified post-deploy. For high-risk changes, pre-define halt conditions, rollback triggers, decision-makers, and notification procedures.

A verifiable release plan typically states:

1. Version, configuration, data schemas, and components changing.
2. Blast radius, relevant dependencies, and potentially affected user cohorts.
3. Required test results before release.
4. Phased deployment approach, such as canary or progressive traffic shifting.
5. Metrics to monitor during and after release.
6. Conditions to proceed, pause, or roll back.
7. Coordinator, executor, and status update channels.

Rollback must be evaluated alongside data changes. Reverting a binary to an older version does not automatically undo a backward-incompatible migration. When safe rollback is impossible, prepare roll-forward fixes, data restoration, or backward-compatible multi-step deployments.

### 3.2. Incident response process

Incident response processes should standardize intake, confirmation, triage, coordination, mitigation, recovery, communication, and closure. Documentation should answer:

- Which events count as incidents and who is authorized to declare one?
- Which user or business impacts define each severity level?
- Who serves as incident commander or lead coordinator during major incidents?
- What are the internal communication channels and user-facing update channels?
- When should incidents escalate to platform, security, data, or vendor teams?
- Who confirms service recovery and monitors for recurrence risk?
- When should a post-incident review be held and corrective actions tracked?

Separate the incident coordinator from hands-on technical responders when incident scale warrants it. This role split keeps one person maintaining the big picture, time management, and communications while engineers focus on investigation.

### 3.3. Related operational processes

Depending on the service, prepare procedures for the following activities:

- **Capacity management:** tracking growth trends, forecasting demand, and acting when nearing quotas or resource limits.
- **Backup and recovery:** specifying data to back up, backup schedules, retention periods, backup access permissions, and how to test recoverability.
- **Disaster recovery:** defining scenarios requiring region failover or full system recovery, recovery sequence, and cross-team coordination.
- **Vulnerabilities and patching:** prioritizing severity, remediation SLAs, emergency patching workflows, and post-patch verification.
- **Certificate and secret management:** tracking expiration, rotating keys, revoking access, and handling exposed secrets.
- **Data management:** handling migrations, retention, deletion, retrieval, and privacy-related requests.
- **Support requests:** receiving, triaging, routing, and responding to routine operational requests.

A lengthy document is unnecessary for every procedure if tasks are simple. What matters is that accountable owners know where procedures live, what triggers them, and what to do next.

## 4. Technology pillar: capabilities to observe, tolerate faults, and recover

### 4.1. Architecture and dependencies

Operational architecture documentation must show core components, data flows, entry points, deployment regions, data stores, and external dependencies. For each critical dependency, identify:

- Purpose and criticality to business flows.
- Owner and contact details when the dependency fails.
- Timeouts, retries, connection limits, and behavior when the dependency is unavailable.
- How failures are detected, impact mitigated, and recovery performed.
- Constraints on quotas, rate limits, deployment regions, or vendor SLAs.

Diagrams must reflect the actual running architecture, including single points of failure and trust boundaries. If a diagram shows planned design only, explicitly mark what is unimplemented or unverified.

### 4.2. System observability and alerting

Observability must help operations answer three questions: is the service working properly, what impact are users experiencing, and where might the root cause lie? The signal set typically includes:

- **Metrics:** request counts, error rates, latency, CPU/memory usage, queue depth, connection counts, and key business metrics.
- **Logs:** structured events with timestamps, severity, correlation IDs, and enough context to investigate without exposing secrets or personal data.
- **Traces:** the path of a request across components, time spent at each hop, and dependency calls.
- **Synthetic checks or health checks:** periodic checks of critical flows and component health, clearly distinguishing liveness, readiness to receive traffic, and business-level checks.

An SLI (Service Level Indicator) is a metric measuring service experience or reliability. An SLO (Service Level Objective) is the target set for an SLI over a period of time. An SLA is a potentially contractual service commitment to users or customers. The three concepts are related yet non-interchangeable: SLI is the measurement, SLO is the internal or operational target, and SLA is the agreed commitment.

For example, an availability SLI can measure the ratio of valid requests handled successfully over total valid requests. An SLO might target 99.9% over a 30-day window. This is only an illustrative example; real targets must reflect business criticality, user expectations, technical capability, and cost to meet that target.

A useful SLO requires clear measurement definitions: which events count, which are excluded, which data source is used, how long the time window is, and who monitors it. If metrics fail to reflect user experience, teams can hit dashboard targets while business operations remain disrupted.

Alerts must tie to actions. Every critical alert should specify trigger conditions, impact severity, recipients, linked runbooks, and how to confirm resolution. Prioritize alerts based on user-impacting symptoms or risk of breaching SLO thresholds. Overly sensitive, duplicate, or unactionable alerts create alert fatigue and weaken detection of real incidents.

Operational dashboards should display overall health, SLI/SLO trends, errors by version, latency, capacity, and status of key dependencies. On-call engineers must know which dashboard is the primary source of truth and which time range is appropriate to inspect.

### 4.3. Capacity, performance, and limits

Capacity assessment must start from a load model: average and peak traffic, read/write ratios, data sizes, concurrent users, seasonality, expected growth, and traffic spikes. Then compare against limits of the application, databases, queues, network links, vendor quotas, and deployment infrastructure.

Capacity evidence may include:

- Load test or stress test results with scenarios close to real behavior.
- p50/p95/p99 latency, throughput, and error rates across load levels.
- Resource utilization, connection limits, queue depth, and observed bottlenecks.
- Autoscaling configurations, resource limits, quotas, and alert thresholds.
- Growth forecasts, safety margins, and plans when hitting limits.

A test run is meaningful only when recording version, configuration, test data, load pattern, duration, and environment conditions. Results from an environment smaller than production cannot automatically prove production has sufficient capacity; explain how extrapolation works and remaining limitations.

### 4.4. Fault tolerance and recovery

Design must define behavior when a component slows down, drops connections, or returns errors. Common mechanisms include timeouts, bounded retries with backoff, circuit breakers, bulkheads, rate limiting, backpressure, idempotent processing, and controlled graceful degradation. Each mechanism must be configured properly; unbounded retries can amplify incidents and overload a weakened dependency.

For data, distinguish:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a time interval.
- **RTO (Recovery Time Objective):** target time to restore the service after disruption.

RPO and RTO must reflect business needs and be proven through testing. Successful backup configuration does not equate to proven recoverability. Test restoring data or systems within an appropriate scope, measure actual durations, and document remaining manual steps.

Test deployment and rollback plans as well: traceable artifacts, reproducible configs, compatible migrations, managed feature flags, and recovery procedures executable within allowable timeframes. For multi-region or multi-cluster systems, test zone-loss, routing-failure, or shared-dependency failure scenarios if risk demands it.

### 4.5. Security and data protection

Operational readiness includes maintaining security controls in daily operations. Verify authentication and authorization, secret management, encryption in transit and at rest, network segmentation, audit logging, patching, vulnerability scanning, and security incident handling procedures.

Logs, traces, and test data must not inadvertently contain passwords, tokens, secret keys, or excessive personal data. Define data classification, storage locations, retention periods, access permissions, and procedures for unauthorized access or disclosure. Specific regulatory or internal policy requirements must be confirmed with appropriate owners.

## 5. Evidence pillar: proving readiness

Evidence shifts an assessment from subjective opinions to verifiable decisions. A strong evidence package ties to the exact service, version, and environment; has a creation timestamp; has an accountable owner; shows outcomes against criteria; and is traceable.

### 5.1. Evaluating evidence quality

Evidence can be evaluated across four maturity levels:

1. **Described:** documentation states the intended design, process, or responsibilities.
2. **Configured:** relevant settings or tools already exist in the target environment.
3. **Tested or drilled:** the team has executed and recorded results in a controlled scenario.
4. **Observed in operation:** live operational data proves the service's behavior.

Not every capability requires production data before its first release. For new services, load tests, synthetic checks, drills, recovery tests, and canary deployments can compensate for the lack of live data. Still, clearly document what has been proven and what remains an assumption to monitor post-release.

Standalone screenshots are generally weaker than links to dashboards, pipeline runs, or traceable test reports. If only screenshots are available, include timestamp, environment, version, and an explanation of observed conditions. Stale documents or evidence from different versions are insufficient to confirm current state.

### 5.2. Reference evidence matrix

| Item | Evidence to prepare | How to verify in ORR |
|---|---|---|
| Ownership | Owner list, on-call schedule, contact channels, and responsibility matrix | Pick an incident scenario and verify who receives, who coordinates, who decides |
| Architecture and dependencies | Flow diagrams, dependency list, owners, and limits | Trace a critical request and state behavior when each dependency fails |
| SLIs/SLOs | Metric definitions, targets, measurement windows, and data sources | Inspect measurements, dashboards, and how risk of breaching targets is detected |
| Alerting | Alert configs, routing paths, severity, and runbook links | Trigger or simulate an alert and confirm the right recipient receives details |
| Runbooks | Diagnosis, mitigation, recovery, and escalation guides | Have an on-call responder execute a scenario without the author's guidance |
| Capacity | Load model, load test reports, limits, and forecasts | Compare expected load against results and identify bottlenecks |
| Releases | Pipelines, deployment plans, post-release checks, and rollback plans | Review a deployment run or rehearse the rollback procedure |
| Backup and DR | Backup policies, RPO/RTO, and restore test results | Inspect backup copies and latest recovery results |
| Security | Access review results, vulnerability scans, secret management, and data controls | Verify critical findings have owners and remediation deadlines |
| Support and comms | Intake procedures, notification templates, and update channels | Simulate sending notifications when the service degrades |

This matrix is a starting point. ORR must add evidence tailored to the service's architecture, criticality, and unique risks. Never mark items complete simply because a document has the right title; reviewers must check content and actual results.

### 5.3. Tracking provenance and gaps

Every piece of evidence should include at minimum: item name, link or storage location, related version or commit, environment, timestamp, owner, result, pass criteria, and known limits. For failed findings, document impact, priority, mitigation, accountable owner, and due date.

Clearly separate three states: **pass** when criteria are proven; **conditional pass** when risk-limiting actions remain with an accountable owner; **fail** when evidence is missing or risk exceeds acceptable thresholds. "Unknown" is also a valid finding and must be treated as a gap rather than defaulting to pass.

## 6. Running an Operational Readiness Review

An effective ORR typically proceeds through the following steps:

### Step 1: Define scope and risk level

Lock in the service, environment, version, critical business flows, processed data, and in-scope dependencies. Assess impact if the service goes down, processes data incorrectly, or suffers unauthorized access. Clear scope avoids missing dependencies and keeps the review from sprawling into unrelated components.

### Step 2: Agree on criteria before inspecting evidence

Define baseline requirements for ownership, on-call operations, SLIs/SLOs, alerting, runbooks, capacity, security, and recovery. Criteria must be verifiable and tied to risk. If criteria change during the review, record the rationale and approver.

### Step 3: Collect and verify evidence

The service owner coordinates evidence collection across involved teams. Reviewers verify version match, freshness, scope, and results. Critical items should be verified directly via dashboards, pipelines, configurations, or drills rather than reading descriptions alone.

### Step 4: Rehearse high-risk scenarios

Select representative scenarios such as slow dependencies, spiking error rates, queue buildup, connection exhaustion, failed deployments, or data restoration. Observe detection, assignment, escalation, mitigation, and recovery capabilities. Record duration, friction points, and missing information.

### Step 5: Record findings and decisions

Each finding needs a description, evidence, impact, priority, remediation action, owner, and deadline. Findings can be grouped into:

- **Release blockers:** severe risks lacking acceptable controls, such as nobody assigned to handle incidents, inability to recover critical data, or exposed active secrets.
- **Conditional items:** release can proceed if specific mitigations are applied, with clear owners and completion deadlines.
- **Post-release improvements:** issues not blocking release yet needing entry into the operational backlog and tracking.

These labels are reference groupings. Organizations must standardize severity definitions and risk acceptance authority. Never downgrade a severe finding to "post-release improvement" just to get a Go decision.

### Step 6: Handover and post-release tracking

A Go decision must state scope, version, conditions, approver, and re-review timing. For conditional Go, actions must have owners and deadlines. Post-release, monitor SLIs/SLOs, alerts, errors by version, and support feedback; re-evaluate if traffic, architecture, dependencies, or criticality change significantly.

## 7. Illustrative example: preparing to bring Order API into production

Suppose an Order API service receives order creation requests, writes data to a database, and publishes events to a queue for downstream systems. Before release, the team can prepare as follows:

**People:** designate a service owner and technical owner; identify primary on-call, backup, and contacts for database, queue platform, and customer support teams. Define who can pause release or shut off processing if duplicate-order risk emerges.

**Processes:** document release steps, post-deployment checks, and rollback. Because orders written to the database may emit events that cannot simply be retracted, the plan must specify how to handle schemas and emitted events. Incident procedures must explain how to identify stuck orders, reconcile state, and who approves data-repair actions.

**Technology:** track order-creation success rate, processing latency, database errors, queue depth, and age of the oldest message. Use idempotency keys or equivalent mechanisms to curb duplicate orders when clients retry. Set timeouts and bounded retries on dependency calls; alert when queues grow persistently or error rates breach thresholds. Load test with read/write ratios and payload sizes close to expectations.

**Evidence:** store load test results tied to commit and configuration; provide dashboards and alert configs; drill a scenario where queue consumers stop; test restoring a database backup in a suitable environment; verify on-call responders can locate runbooks and reach the right teams.

An illustrative SLO might target the ratio of valid order requests processed successfully over a 30-day window. The team can also track the ratio of requests completing within an agreed latency bound. Targets and alert thresholds must be validated by business owners and engineering based on customer experience and measured capacity.

If a drill shows queue alerts reach the right person yet the runbook fails to explain how to inspect failed messages, the ORR must record this gap. If there is no way to prevent duplicate orders during retries, that could be a release blocker depending on business impact. Decisions must rest on impact and evidence, not the count of checked boxes.

## 8. Pre-ORR preparation checklist

### People

- [ ] Service owner, technical owner, and business point of contact exist.
- [ ] On-call schedule, backup, contact channels, and escalation rules exist.
- [ ] On-call responders have proper access and know how to request emergency access.
- [ ] Dependency teams and critical vendors have support contacts.

### Processes

- [ ] Release, post-release verification, and rollback or roll-forward procedures exist.
- [ ] Incident triage, coordination, communication, and closure procedures exist.
- [ ] Backup/restore, DR, capacity, and patching procedures exist where appropriate.
- [ ] Post-incident review recording and corrective action tracking exist.

### Technology

- [ ] Architecture diagram and dependency list reflect the real system.
- [ ] SLIs/SLOs have definitions, data sources, measurement windows, and owners.
- [ ] Dashboards and critical alerts work, have recipients, and link to runbooks.
- [ ] Evidence exists for load, resource limits, and growth plans.
- [ ] Appropriate handling plans exist for dependency failures, load shedding, and recovery.
- [ ] Backups, RPO/RTO, and recovery procedures have been tested.
- [ ] Access permissions, secrets, logs, and data satisfy security requirements.

### Evidence and decisions

- [ ] Evidence ties to the right service, version, environment, and timestamp.
- [ ] Test or drill results record pass criteria and known limits.
- [ ] Findings have priorities, remediation actions, owners, and deadlines.
- [ ] Go/Conditional go/No-go decision has a clear approver and scope.
- [ ] Post-release monitoring plan and re-evaluation schedule exist.

## 9. Common mistakes

**Naming an owner without contactability.** A responsibility list does not help when on-call schedules, contact channels, or backups are missing. Test a concrete scenario to verify the escalation path works.

**Having dashboards without useful alerts.** Dashboards only assist someone actively looking. Alerts must detect actionable conditions, reach the right person, and link to remediation steps.

**Having runbooks nobody has tested.** Instructions may lack permissions, use outdated commands, or make wrong architectural assumptions. Have an on-call responder walk through a scenario and update docs based on findings.

**Having backups without testing restore.** Successful job status does not prove data is readable or the system can recover within RTO. Test restoration and measure duration.

**Running load tests that do not resemble reality.** Results may omit write paths, heavy queries, burst traffic, or dependency limits. State the load model and extrapolation limits clearly.

**Setting SLOs disconnected from user experience.** Infrastructure metrics can look stable while business flows fail. Choose SLIs reflecting what users need to complete.

**Treating ORR as a one-time formality.** Services evolve when adding features, growing traffic, changing vendors, or shifting regions. Trigger re-evaluation when changes alter operational risk.

**Stale or untraceable evidence.** A report from a prior version does not prove the current version is safe. Tie evidence to commit, config, environment, and timestamp so others can verify.

## 10. Operational handover documentation package

After ORR, the operations team needs a centralized, easy-to-find, maintained information package. Depending on service scale, this package typically contains:

1. Service description, critical business flows, criticality tier, and owners.
2. Architecture diagram, dependency list, limits, and support contacts.
3. SLI/SLO definitions, dashboards, alerts, and health verification guides.
4. Diagnosis, mitigation, recovery, escalation, and communication runbooks.
5. Deployment, verification, and rollback or roll-forward procedures.
6. Capacity test results, load forecasts, and resource thresholds.
7. Backup policy, restore test results, RPO/RTO, and DR plans.
8. Security details, authorization, secret management, and security incident handling.
9. Open findings list, risk acceptance decisions, and follow-up actions.

Each document needs an owner and must be updated when architecture or processes change. The package is useful only when on-call responders can locate it quickly under pressure.

## 11. Decision-making principles

Operational readiness decisions must rest on residual risk and supporting evidence. **Go** is appropriate when mandatory criteria pass and residual risks stay within acceptable bounds. **Conditional go** is appropriate only when mitigations are clear, with an owner, deadline, and tracking method. **No-go** is appropriate when severe uncontrolled risks remain or the team has not proven essential capabilities to operate and recover.

Approvers must understand the exact scope of the decision: which service, which version, which environment, which conditions, and which evidence was inspected. When significant changes occur post-ORR—such as altering architecture, dependencies, load patterns, or data handling—re-evaluate affected criteria.

The goal of ORR is to ensure the organization can operate a service responsibly from day one in production and keep improving based on real data. People know their roles, processes are executable, technology is observable and recoverable, and evidence enables all parties to make clear decisions.
