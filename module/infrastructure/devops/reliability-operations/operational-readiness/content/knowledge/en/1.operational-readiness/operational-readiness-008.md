# Treating readiness as a state to maintain across changes

A service can pass its pre-release review and yet become unsafe to operate a few weeks later. The development team might adjust timeout configurations, add a payment provider, raise expected traffic, or transfer on-call responsibilities to another team. Each such change can invalidate assumptions used in the prior assessment.

Therefore, **operational readiness must be treated as a conditional state that must be maintained throughout the service lifecycle**. A service is ready when its accountable team can operate, observe, handle incidents for, and recover the service within accepted risk boundaries. This conclusion must rely on evidence matching the active version, configuration, environment, load, and support model.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, this perspective connects ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. An Operational Readiness Review (ORR) is a structured checkpoint within that lifecycle; ORR does not replace continuous monitoring and status updates once the service enters production.

## 1. Operational readiness is a scoped state

Never simply record that "the service is ready" without stating which service, which version, and under which conditions. An assessment is meaningful only when the scope described by its evidence is clear.

Evaluation scope typically includes:

- **Service and version:** service name, application version, configuration revision, and feature flags affecting operational behavior.
- **Environment:** production, specific deployment region, cluster, or infrastructure account. Staging results do not automatically prove production is ready.
- **Load and usage assumptions:** average traffic, expected peaks, burst patterns, seasonality, quota limits, and critical business flows.
- **Dependencies:** databases, queues, internal services, external providers, identity systems, and network paths involved.
- **Operations team:** service owner, on-call team, contact channels, support tiers, and responsibility boundaries per team.
- **Evaluation timestamp:** inspection date and timestamps of each piece of evidence. Load test results from before an architectural change may no longer represent the current system.

Accordingly, readiness is not an absolute property of a service name. It is a conclusion tied to a concrete configuration and operating model. If a core assumption shifts, the team must determine which parts of the assessment are affected and whether re-evaluation is required.

### Commonly used statuses

Organizations can select status representations suited to internal processes. A simple model might include:

| Status | Operational meaning |
|---|---|
| **Ready** | Mandatory criteria have current evidence; operations teams can receive and handle identified scenarios. |
| **Ready with conditions** | Limited residual risks exist and are accepted by an authorized party, with clear mitigations, owners, and due dates. |
| **Not ready** | A critical control is missing or risks remain that could prevent safe support, monitoring, or recovery. |
| **Unknown or invalidated** | Insufficient evidence to conclude, or recent changes have invalidated previous evaluation outcomes. |

This is an illustrative status convention, not a mandatory set for every organization. What matters is shared understanding, knowing who is authorized to accept exceptions, and knowing which conditions expire the status. "Ready with conditions" must not become a way to legitimize severe omissions: exceptions must have scope, compensating controls, and an end date.

## 2. Why changes can invalidate readiness status

An evaluation only tests assumptions at a point in time. The following changes can directly affect operability:

| Change type | Potential risks introduced | Evidence to re-examine |
|---|---|---|
| Code or business-flow changes | Increased errors, altered latency, new unmonitored code paths | SLIs/SLOs, functional and load tests, dashboards, alerts, runbooks |
| Timeout, retry, pool, or feature flag changes | Load amplification, long-held connections, retry loops, altered failure behavior | Fault testing, resource limits, production configs, alerts, and remediation guides |
| Infrastructure or topology changes | Single points of failure, resource limits, failure zones, or new network paths | Load tests, failover, recovery, quotas, and dependency diagrams |
| Adding or replacing providers | New dependencies, API limits, auth errors, or altered service contracts | Dependency SLOs, timeouts, circuit breakers, fallback plans, and support channels |
| Schema or data changes | Long migrations, table locks, cross-version incompatibility | Migration plans, rollback/roll-forward capability, backups, and restore testing |
| Traffic growth or usage shifts | Saturation of CPU, memory, connections, queues, or quotas | Load forecasts, peak-load tests, headroom, and load-shedding policies |
| Owner or on-call schedule changes | Alerts missing the right person, unclear decision authority | Directories, on-call schedules, escalation paths, access permissions, and knowledge handover |
| Security or data requirement changes | Over-broad access, sensitive data logged, missing audit trails | Service account permissions, secret management, audit logs, and data controls |

Not every minor change warrants a full ORR. Teams must assess impact and refresh affected evidence. For example, changing UI text likely does not affect operability; changing pricing algorithms or payment-gateway retry logic can directly impact SLOs, load, and incident handling.

A sound change-management process should ask proposers to answer three questions:

1. Which assumptions, dependencies, service targets, or operational responsibilities does this change affect?
2. Which existing evidence remains valid, and which evidence needs re-running or updating?
3. If the change causes an incident, can the on-call team detect, mitigate, and recover using current procedures?

If impact cannot be determined, status should be treated as unknown until sufficient information is gathered. Never keep relying on an old approval simply because it passed earlier.

## 3. Capabilities that must be sustained with evidence

Readiness consists of interconnected capabilities. A good dashboard cannot make up for having no on-call responder; a thorough runbook cannot aid recovery if backups were never tested. ORR must inspect overall operability and the links among controls.

### 3.1. Ownership and support model

Every service needs an owner accountable for operational outcomes, alongside clear support boundaries across teams. Ownership records should specify:

- Primary accountable team and individual, backups, and contact channels used during incidents.
- On-call schedules, time zones, coverage hours, and escalation paths when primary responders cannot resolve issues.
- Which team owns each critical dependency, such as databases or payment providers.
- Who holds authority to decide on rollbacks, disabling feature flags, shifting traffic, or triggering recovery plans.
- How after-hours support requests are received and how shift handovers occur.

A list of names in a document is insufficient to prove supportability. Teams must verify active on-call schedules, real access permissions, and working contact paths. A drill or escalation test surfaces outdated phone numbers, wrong chat channels, or missing permissions early.

### 3.2. SLIs, SLOs, and error budgets

An SLI (Service Level Indicator) measures an aspect of service experience or quality. An SLO (Service Level Objective) is an internal target set for that metric over a defined period. An SLA is typically a service commitment to customers or stakeholders and may carry contractual consequences. These three concepts relate yet cannot be used interchangeably.

SLIs should reflect what users actually experience, such as transaction completion rates, successful request rates, or latency of a business flow. Measuring CPU or memory alone is insufficient to conclude whether a service serves users well. Resource metrics remain useful for diagnosis and saturation forecasting.

An SLO suite may consider:

- **Availability:** ratio of valid requests completing successfully within the measurement window.
- **Latency:** percentiles such as p95 or p99 for critical business flows, with appropriate filtering conditions.
- **Correctness:** ratio of valid business outcomes, avoiding counting HTTP success as transaction success if business data is wrong.
- **Processing capacity:** throughput or queue processing time when that forms an important part of the experience.

Each SLO must state its formula, data source, evaluation window, target, owner, and response when breached. Error budgets express allowable degradation under the SLO over that period. When error budgets drain quickly, teams can slow release velocity, prioritize reliability, or focus on fixing error causes. Responses must be agreed upon beforehand rather than debated during an incident.

SLOs support readiness only when teams can observe them in production, know who tracks them, and have concrete actions when trends worsen. Written targets that are unmeasurable or disconnected from operational decisions do not constitute adequate evidence.

### 3.3. System capacity and load limits

Capacity assessment must answer whether the system can serve expected load under normal conditions and when a component degrades. Testing only at average load misses bottlenecks appearing during traffic bursts.

Teams should hold evidence covering:

- Traffic forecasts and peaks by season, campaign, or business event.
- Load test results close to production configuration, including data, machine sizes, connection limits, and real dependencies.
- Remaining headroom across CPU, memory, database connections, workers, queues, bandwidth, and vendor quotas.
- Autoscaling behavior, scale-out times, and maximum bounds of that mechanism.
- Bottlenecks and overload behavior: controlled rejections, queuing, feature degradation, rate limiting, or entering degraded modes.
- Ability to sustain service when a node, zone, or critical dependency fails.

Test results must specify generated load, duration, configuration, version, environment conditions, and acceptance thresholds. A chart showing low CPU during a short run does not prove the system sustains prolonged peak load. Likewise, autoscaling is not an answer if quotas or downstream dependencies cannot scale alongside it.

### 3.4. Observability and actionable alerting

Observability typically combines metrics, logs, and traces. These three sources answer different questions: metrics show what is changing, logs record specific events, and traces show a request's path across multiple components.

Dashboards must help on-call teams see service health and core business flows. Alerts must highlight user-meaningful symptoms or risks of nearing limits, with priority levels, recipients, and next actions. Excessive, duplicate, or unowned alerts weaken response capability regardless of how much telemetry exists.

To confirm alerts are ready for use, verify the entire path: trigger conditions, routers, notification channels, on-call schedules, acknowledgments, and guidance content. Teams can proactively fire a test alert in a controlled environment and window to confirm on-call responders actually receive notifications. For SLO alerts, teams should understand error budget burn rates and corresponding urgency levels.

Logs and traces must also follow data policies: avoid logging secrets, tokens, or unnecessary personal data; enforce appropriate access controls; ensure retention periods and query capabilities meet investigation needs.

### 3.5. Runbooks and incident response capability

Runbooks describe how to handle specific operational scenarios. A useful runbook needs symptoms, initial checks, commands or dashboards to use, escalation conditions, impact-mitigation actions, recovery verification steps, and closure steps.

For each critical scenario, runbooks should clarify:

- Which symptoms trigger the procedure and expected severity level.
- How to determine blast radius and distinguish application, infrastructure, or dependency errors.
- First safe actions, including halt conditions if actions might worsen the situation.
- How to roll back, disable feature flags, shift traffic, or shed load; who is authorized to execute.
- When to page dependency teams, vendors, or incident commanders.
- Criteria to confirm service recovery and how to update stakeholders.
- Where to store timelines, decisions, and data for post-incident analysis.

Runbooks must be tested by someone who might actually use them on call. The author rereading the document does not replace a drill. If steps no longer match the current version, lack access permissions, or reference deleted dashboards, update the runbook before counting it as readiness evidence.

### 3.6. Recovery, deployment, and data protection

Operational readiness also depends on failure recovery and safe change deployment. Teams must understand RTO (target time to restore service) and RPO (maximum acceptable data loss), where those targets apply to the service. Backups hold value only once restoration has been tested and restored data verified.

Evidence may include:

- Backup restore test results, actual duration, and scope of recovered data.
- Failover drill results or losing a critical dependency.
- Rollback or roll-forward plans for applications, configs, and data schemas.
- Phased deployment, canary, or controlled traffic-shifting methods.
- Secret management procedures, least-privilege access, audit logs, and sensitive-data handling.
- Methods to verify compatibility between old and new versions during deployment.

An untested rollback plan may fail when schemas have changed or new data is incompatible. For migrations that cannot simply be reversed, teams must specify recovery strategies, forward-fix conditions, and authorized decision-makers.

## 4. Running an evidence-based Operational Readiness Review

ORR is a structured review to determine whether a service holds needed operational capabilities or still has risks to address. Participants usually include the service owner, on-call team representative, development engineers, operations/platform, and relevant dependency teams. Exact makeup depends on service criticality and risk.

An effective ORR can follow these steps.

### Step 1: Define scope and decision criteria

Record the service, version, environment, business flows, expected load, dependencies, and receiving team. Agree upfront on mandatory criteria, who holds decision authority, and which risk types require escalation. Criteria must be proportional to service impact; a mission-critical transaction service needs different evidence levels than a low-importance internal tool.

### Step 2: Prepare the evidence package

The evidence package typically contains the following documents or links:

| Group | Evidence to prepare | Questions to answer |
|---|---|---|
| Ownership | Service owner, on-call schedule, escalation path, dependency team contacts | Who takes accountability during an incident and how are they contacted? |
| SLIs/SLOs | Metric definitions, dashboards, measurement history, SLO alerts | How does the team know the service is meeting user experience targets? |
| Capacity | Load forecasts, load test results, limits, and quotas | Does the system sustain expected load and know how to degrade gracefully? |
| Observability and alerting | Dashboards, alert rules, notification test results | How are incidents detected and routed to the right people? |
| Runbooks and response | Runbooks, drill results, incident communication channels | Can the on-call team diagnose, mitigate, and coordinate? |
| Recovery | Restore, failover, rollback, or roll-forward results | Can service and data recover within agreed limits? |
| Security and data | Access permissions, secrets, audits, logging policies | Is the service operated with proper permissions and data handling? |
| Deployment | Release plan, canary, migrations, halt criteria | Can the team release and halt changes safely? |

Each piece of evidence should indicate source reference, owner, update timestamp, version scope, and expected outcomes. Prefer links to test results, dashboards, or original operational records so reviewers can re-verify. A statement like "tested backups" is insufficient without test date, data scope, and restore outcome.

### Step 3: Verify evidence relevance and reliability

Reviewers must check:

- **In scope:** does evidence apply to the version, configuration, environment, and dependencies under review?
- **Sufficiently fresh:** have changes occurred since testing that make results unrepresentative?
- **Verifiable:** are there results, logs, links, or accountable owners to confirm?
- **Adequately covered:** does evidence test failure and recovery scenarios, or only the happy path?
- **Owned:** who updates evidence when the system changes and who handles failed criteria?

If evidence is missing or mismatched, record the gap and impact. Do not infer "pass" from having seen no incidents yet; lack of data may simply mean the team has not detected issues yet.

### Step 4: Test critical operational tasks

Depending on risk, ORR may require live verification of certain checks: firing a test alert, confirming the on-call schedule receives notifications, walking through part of a runbook, running an incident drill, testing rollback, or executing a restore in a suitable environment. These tests verify execution capability, not merely document existence.

Operations must be planned, scoped, and governed by clear halt criteria to avoid unintended impact. If production testing is infeasible, specify the substitute environment and limits on what test results prove.

### Step 5: Decide and record exceptions

ORR outcomes can be recorded using agreed statuses. For each gap, specify risk severity, impact, mitigation, owner, and completion deadline. If conditional continuation is approved, an authorized person must explicitly accept the risk; exceptions should carry an expiration date or forced re-evaluation trigger.

Certain gaps commonly block release or require escalation prior to decision, such as having no team receiving alerts, inability to recover critical data, lacking failure handling for a mandatory dependency, or failing agreed safety limits. Risk acceptance authority must follow organizational policy and service impact.

### Step 6: Handover and action tracking

ORR records must retain conclusions, scope, reviewed evidence, participants, decision, exceptions, follow-up actions, and next review date. Upon handover, the operations team must know which dashboards to watch, where runbooks live, whom to contact, and how to trigger incident procedures.

A "ready" decision does not end the development team's responsibilities. The service owner must keep updating docs, monitoring SLOs, fixing alerts, and coordinating closure of open actions.

## 5. Maintaining status after entering production

Post-release, readiness status must stay updated according to operational signals and system changes. A feedback loop can be organized as follows:

```mermaid
flowchart TD
    A[Service or environment change] --> B[Assess impact and assumptions]
    B --> C{Does current evidence still hold?}
    C -->|Yes| D[Retain evidence and monitor]
    C -->|No or unclear| E[Update tests, dashboards, runbooks]
    E --> F[Review affected areas or re-run ORR]
    F --> G{Criteria met?}
    G -->|Yes| H[Update status and hand over]
    G -->|No| I[Mitigate risk or block change]
    H --> J[Monitor SLIs/SLOs and incidents]
    I --> B
    D --> J
    J --> K[Operational signals or new changes]
    K --> B
```

Teams should combine two re-evaluation triggers:

- **Event-driven:** when changing architecture, critical configs, vendors, expected load, ownership, on-call schedules, SLO targets, or following an incident showing old assumptions fail.
- **Periodic:** scheduled reviews suited to service criticality and change velocity. High-risk services or those with frequently changing dependencies need more frequent reviews.

No single fixed interval suits every service. Organizations should set cadences based on risk and rate of change, without waiting for the next scheduled cycle when an event invalidates evidence.

A readiness record can store fields like the following. This is an illustrative example of information structure, not a mandatory schema:

```yaml
service: checkout
environment: production
assessed_version: "2026.12.1"
config_revision: "checkout-prod-42"
assessed_at: "2026-12-01T09:00:00Z"
assessed_by: "platform-operations"
status: ready_with_conditions
scope:
  expected_peak_rps: 1200
  dependencies:
    - payment-provider
    - orders-database
evidence:
  slo_dashboard:
    result: pass
    owner: checkout-team
    verified_at: "2026-11-30"
  alert_delivery_test:
    result: pass
    owner: on-call-team
    verified_at: "2026-11-29"
  database_restore:
    result: pass
    owner: database-team
    verified_at: "2026-11-20"
conditions:
  - action: "Complete payment-provider failover drill"
    owner: checkout-team
    due_date: "2026-12-10"
    mitigation: "Cap traffic percentage routed through new provider"
reassess_on:
  - "Changes to payment-provider timeouts or retries"
  - "Peak traffic exceeding tested scope"
  - "Changes to on-call team or service owner"
```

This record shows recipients exactly which version and configuration the conclusion applies to, which evidence was inspected, open exceptions, and which events force re-evaluation. In real systems, values must point to source evidence and organizational status conventions.

## 6. Example: checkout service changing payment provider

Suppose the checkout service completed its pre-release ORR. The team has an owner and on-call schedule; SLOs track transaction success rate and latency; dashboards show database and provider errors; alerts were tested; runbooks describe switching to degraded mode; database backups were restore-tested.

Later, the team integrates a second payment provider to improve redundancy. This change raises new operational questions:

1. Does the new provider have different request limits, quotas, and response times?
2. Could timeouts and retries cause a transaction to be submitted multiple times or amplify load when the provider slows down?
3. Does the transaction success SLI distinguish internal errors from per-provider errors?
4. Do alerts isolate errors concentrated on the new provider and route them to the right team?
5. Do runbooks explain how to shift traffic, halt the integration, or reconcile in-flight transactions?
6. Does the on-call team have access to the new provider's console and support channels?

Prior ORR results remain valid for unaffected parts, such as general on-call procedures or database restore tests. However, evidence for payment dependencies, SLIs/SLOs, alerts, load limits, and runbooks must be added or re-run. Without verifying behavior when the new provider slows down or returns errors, the team must not assume the service retains its ready state.

Suppose the team decides on a conditional release with capped traffic percentage, live on-call monitoring, dedicated alerts, and a fallback to shift traffic back to the old provider. That condition requires an approver, traffic-ramp criteria, and an expiration date. After completing failover testing and confirming SLOs under the new load scope, the team updates the record and status. If monitoring reveals duplicate transactions or rapid error budget burn, the team must re-evaluate immediately without waiting for the scheduled periodic ORR.

This example demonstrates that readiness status is sustained by keeping assumptions aligned with the live system, refreshing evidence when assumptions shift, and escalating decisions when risk breaches thresholds.

## 7. Mistakes that erode the value of readiness reviews

- **Treating checked checklists as evidence:** every criterion needs test results, source links, scope, and an owner.
- **Evaluating only once before go-live:** post-release changes can invalidate assumptions around load, dependencies, alerts, or support teams.
- **Using stale documents:** runbooks, directories, dashboards, and test results must match active configuration.
- **Testing only the happy path:** readiness must examine dependency failures, overloads, rollbacks, restores, and incident coordination.
- **Equating telemetry with response capability:** alerts must reach the right people and lead to concrete actions.
- **Leaving exceptions unbounded:** accepted risks need an approver, mitigations, deadlines, and re-review conditions.
- **Disconnecting SLOs from decisions:** metrics without monitors or actions upon degradation provide little operational support.
- **Skipping permission and handoff checks:** on-call teams need real access, support channels, and matching decision authority.

When one of these issues appears, the service owner must identify affected readiness areas, update evidence, and decide whether to cap releases, shed load, or escalate. If current state is no longer proven, mark it unknown or not ready until the gap is resolved.

Sustaining readiness is an ongoing responsibility of the service owner and participating operations teams. ORR produces a grounded decision at a point in time; changes, production data, and incident response outcomes continue supplying evidence to keep that decision true to reality.
