# Distinguishing Events, Alerts, Incidents, Problems, and Change Requests

In a running system, a "pod restarted" message, an "error rate rising" alert, a customer call saying "cannot pay," an unfixed configuration bug, and a proposal to update configuration may all belong to the same chain of occurrences. However, **they are not the same type of operational entity**. Calling everything an "incident" destroys the team's ability to prioritize responses; treating every alert as proof of a broken system floods the on-call team with noise.

This lesson belongs to the **Overview** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** competency, focusing on how to classify and link five foundational concepts: **event, alert, incident, problem, and change request**. This is the foundation for detection, impact assessment, organizing Incident Command, investigation and mitigation, recovery validation, emergency communication, writing blameless postmortems, improving runbooks, and running response drills.

> **Core principle:** An observation in a system does not necessarily cause impact; an alert is not necessarily an incident; an incident does not require knowing the root cause; a problem can exist before or after an incident; and a change request is how system modifications are governed, with or without an incident.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define and accurately identify the five types of operational records.
2. Explain one-to-many and many-to-one relationships among event, alert, incident, problem, and change request.
3. Make triage decisions based on evidence of **impact on users and services**, rather than message names or how "scary" logs look.
4. Select the appropriate workflow and accountable owner for immediate response, long-term investigation, or executing changes.
5. Record links between records for end-to-end traceability from initial signal through recovery and recurrence prevention.

## 2. Quick Comparison Table

| Concept | Core Question | Nature | When Does It Arise? | Outcome to Manage |
|---|---|---|---|---|
| **Event** | "What just happened or changed state?" | Observable fact | When systems, apps, or tools detect a behavior or state transition | Record, classify, correlate; act only when meaningful |
| **Alert** | "Which signal needs human or automated attention?" | Rule-based or anomaly notification | When an alerting condition is satisfied | Verify, act on, or close with evidence |
| **Incident** | "How is the service disrupted/degraded or facing significant risk?" | Situation needing coordinated response, based on impact | When unwanted impact is confirmed or reasonably grounded | Limit harm, restore service, communicate, and verify stability |
| **Problem** | "What underlying cause or condition could generate one or more incidents?" | Object for root-cause and recurrence management | When error patterns or systemic risks emerge, or after an incident | Clarify cause/contributing conditions, long-term fix, workaround |
| **Change Request** | "What needs to change in the system, with what risk and approval?" | Controlled proposal to modify product, config, or infrastructure | When planning changes to a managed component or operation | Assess, approve per policy, deploy, verify, close |

The most important distinction is **what is being governed**:

- **Event** describes **what was observed**.
- **Alert** describes **what needs attention**.
- **Incident** describes **how services/users are impacted and how to restore them**.
- **Problem** describes **what causes recurring errors or systemic risk to persist**.
- **Change request** describes **how to modify the system and control execution risk**.

Naming, states, and policies may vary across organizations or IT Service Management (ITSM) tools. This lesson uses a consistent DevOps/SRE operational interpretation: **classify by purpose and impact**, then map to your team's internal processes.

## 3. Event: An Observable Fact, Not Yet a Call for Help

An **event** is an occurrence recorded by a system or monitoring tool, typically carrying a timestamp, source, and event type. Examples:

- Kubernetes creates additional replicas as traffic rises.
- A process restarts or a container is OOMKilled.
- A software version has just been deployed.
- A data sync job finishes successfully or runs longer than usual.
- A dependency's health check transitions from *healthy* to *unhealthy*.
- A user performs a failed login attempt.

Events can be **normal**, **informational**, **anomalous**, or **actionable**. By itself, a single event does not tell you whether users are impacted. For instance, a pod restarting during a rolling deployment may be expected behavior; ten pods crashing continuously in the sole region can take the service down.

### 3.1. How Do Events Differ from Logs, Metrics, and Traces?

- **Log:** a message/state record, usually with detailed context. A log line may represent an event.
- **Metric:** a labeled numerical measurement over time, such as request count or latency. A single metric sample is not necessarily an event in an event management system.
- **Trace:** describes an execution path across multiple components; spans and milestones in a trace provide evidence for investigation.
- **Operational event:** typically a meaningful record of a state transition or action, aggregated from logs, metrics, traces, webhooks, and deployment systems.

Do not create an incident ticket for every event. The first job of *event management* is **collecting, filtering, enriching context, and correlating** to surface useful signals. If thousands of restart events stem from one rollout, operations should see the rollout context rather than thousands of isolated notifications.

### 3.2. What Does a Useful Event Contain?

| Field | Example | Purpose |
|---|---|---|
| Timestamp | 10:02:14 UTC+7 | Place on timeline and compare before/after |
| Source | deployment-controller | Know where it originated |
| Target | checkout / region ap-southeast-1 | Scope the component |
| Type | config-deployed | Distinguish intentional change from anomaly |
| Value/context | config version v42 | Correlate with subsequent errors |
| Correlation ID | deploy-742 | Link related records |

An event can be the starting point of an investigation chain, but **must not be treated as the cause merely because it occurred near the incident time**.

## 4. Alert: A Request for Attention, Not a Conclusion of an Incident

An **alert** is the output of a rule or model detecting a condition that needs inspection or action. Alerts typically combine a measurement, threshold, sustained duration, and routing to the right person.

Examples:

- Checkout request failure rate exceeds 5% for 5 minutes.
- Disk space falls below 10% and continues dropping.
- Queue backlog exceeds processing capacity within the target timeframe.
- A synthetic check fails consecutively from multiple locations.
- Evidence that users cannot access a core user journey.

An alert may be accurate by **rule** yet not equal an incident. For instance, CPU on one node exceeds 90% for 2 minutes while remaining replicas maintain service quality. Conversely, an incident can occur before an alert threshold window completes or on a business flow lacking monitoring.

### 4.1. Alerts Must Be Actionable

A useful alert typically answers:

1. **Which signal crossed the condition?** Metric, rule, time window, and scope.
2. **Why does it matter?** Link to service quality, dependencies, or risk.
3. **Who receives it?** On-call team and escalation path if unresponsive.
4. **What to do first?** Dashboard link, runbook, safe verification steps.
5. **When is it considered handled?** Signal recovery condition and impact assessment.

An illustrative alert specification (not a drop-in configuration for a specific monitoring product):

~~~yaml
alert_name: CheckoutHighFailureRate
service: checkout
signal: failed_requests / eligible_requests
condition: ratio > 0.05 for 5 minutes
scope: production
owner: checkout-oncall
runbook: internal-runbook/checkout-failures
first_action: verify impact with dashboard and safe test transaction
escalate_when: core payment flow affected or impact growing
~~~

Production rules must define valid denominators, handle very low/zero traffic, segment by region/user group, and control noise. If thresholds are overly sensitive, alert fatigue can cause responders to miss dangerous signals.

### 4.2. Alert States and Triage Outcomes

A monitoring system may record *firing*, *acknowledged*, *silenced*, or *resolved*. These are **states of the signal**, not necessarily the state of the service. A *resolved* alert only means the rule condition is no longer met; the linked incident may still be open because queues have not drained backlog or data still needs reconciliation.

After triage, an alert can lead to:

- **No incident:** expected behavior, false alert/poor threshold, or risk without impact; record and tune monitoring if needed.
- **Open or link an incident:** user impact exists, or risk is large enough to require coordinated response.
- **Open a problem:** recurring anomaly found needing long-term analysis, even without immediate impact.
- **Propose a change request:** configuration/monitoring/infrastructure change needed under change control to address a risk.

## 5. Incident: Prioritizing Service Restoration

An **incident** is an unexpected service disruption or quality degradation, or a risk serious enough to mobilize an operational response. The goal of *incident management* is to **reduce impact and restore an acceptable level of service as quickly and safely as possible**.

An incident can be opened from multiple sources:

- An alert indicating high error rates, verified to have real impact.
- Customers or support reporting that a payment flow fails even though dashboards are green.
- System detecting serious risk to data integrity, even before corrupted data is proven.
- An engineer noticing a critical dependency is down with cascading failure risk.

The key takeaway: **an incident can and usually should be declared before root cause is found**. Delaying just to investigate root cause slows resource mobilization, communication, and mitigation actions.

### 5.1. What Questions Does an Incident Answer?

| Question | Example Content |
|---|---|
| How are users affected? | 30% of order creation requests fail in region A |
| Since when? | First signs at 10:03; confirmed at 10:08 |
| Impact and urgency? | Core payment flow, no safe workaround |
| Who is coordinating? | IC, technical lead, communications lead, scribe |
| How is it being mitigated? | Config rollback, load shedding, controlled rerouting |
| When is recovery declared? | When SLIs, user flows, and related data meet criteria |

On-call teams can assign **SEV1/SEV2/SEV3** based on organizational policy, scale, and impact severity. There is no universal rule that a "critical" alert automatically means SEV1: alert labels reflect monitoring rules, whereas SEV reflects impact and mobilization.

When multiple alerts stem from one cause, **typically a single incident represents the shared impact and response**, linking alerts as evidence. Conversely, the same alert type appearing on two independent systems may require two incidents if scope, responders, and recovery plans differ.

### 5.2. Closing an Incident Does Not Mean Permanent Remediation

An incident can be closed when service is restored and immediate operational consequences are controlled under clear criteria. The permanent fix may still be incomplete and tracked under a **problem** or **change request**. Closing an incident just because an alert clears, while backlog or data errors still affect users, is an unsubstantiated conclusion.

## 6. Problem: Finding and Managing Causes and Recurrence Conditions

In ITSM practice, a **problem** represents the cause or potential cause of one or more incidents. When opening a problem record, the team **may not yet know the exact cause**; what matters is having clear analytical questions and tracking ownership.

Examples:

- Recurring timeout incidents every end-of-month load spike.
- Rollback restored checkout, but the team does not yet know why tests missed the bad timeout config.
- Data drift between two regions has not caused visible disruption yet, but risks severe errors.
- Operations discovers a dependency single point of failure requiring assessment before an incident happens.

**Incident asks "how do we restore service?"; problem asks "why can this incident arise/recur and how do we prevent it?"** Both workstreams exchange evidence but have different priorities and timelines.

### 6.1. Do Not Confuse Symptoms, Triggers, and Causes

For the checkout system:

- **Symptom:** failing transactions, rising latency.
- **Trigger:** timeout configuration deployment at 10:02.
- **Failure mechanism:** new timeout is shorter than actual backend response time under high load.
- **Contributing conditions:** lack of testing under representative load, missing canary/guardrails, global aggregate alerting slowing detection.

Saying "the engineer set the wrong timeout" ignores systemic conditions and fails to suggest adequate preventive measures. Blameless postmortems focus on conditions, tools, decisions made with available information, and verifiable actions.

### 6.2. Workaround, Known Error, and Permanent Fix

- **Workaround:** a temporary measure to reduce impact, such as routing one transaction type to a limited fallback path.
- **Known error:** a problem analyzed sufficiently to know the failure mechanism and/or workaround, per naming conventions in many ITSM workflows; specific governance varies by organization.
- **Permanent fix:** a long-term change eliminating or reducing recurrence probability/severity, usually going through change management.

One problem can link to multiple incidents; one incident can also relate to multiple problems if multiple independent failure mechanisms were involved. Do not force every incident into a "single root cause" assumption.

## 7. Change Request: Controlled Modification Proposals

A **change request** (often called an RFC – *Request for Change*) is a structured proposal to add, modify, or remove a service component, configuration, infrastructure, or process under change management.

Examples:

- Increasing timeout after inspecting actual latency distributions.
- Adding a circuit breaker and bounded retries for better fault tolerance.
- Setting up canary rollouts with automatic deployment halt conditions.
- Upgrading a database version, rerouting traffic, or scaling infrastructure capacity.
- Tuning alert rules to reduce noise while catching real errors quickly.

A change request is not a record describing current impact. It is a **decision-making mechanism before and during change execution** to weigh benefits, risks, implementation plans, verification, and rollback if things fail.

A useful RFC contains:

1. **Objective and rationale:** what needs changing; linked incident/problem/SLO or development need.
2. **Scope and risks:** systems, users, data, dependencies, compatibility, and impact window.
3. **Implementation plan:** owner, steps, prerequisites, and deployment timing.
4. **Verification method:** metrics/SLIs, functional checks, stop signals.
5. **Backout or contingency plan:** when to roll back, who decides, and potential lingering consequences.
6. **Approval/controls per policy:** right approvers, proportionate to risk level, with audit trail.

### 7.1. Distinguishing Change Request from the Change Itself

A **change** is the action executed on the system; a **change request** is the governance record proposing, evaluating, and coordinating that action. The occurrence "deployed config v42" can be recorded as an event; the RFC is the record confirming why and how the deployment was carried out.

Changes are typically governed by risk level:

| Common Type | Characteristics | Example |
|---|---|---|
| **Standard change** | Repeatable, low risk, procedure and conditions pre-approved | Rotating certificates following a verified runbook |
| **Normal change** | Requires proportionate review/approval before deployment | Changing database topology or timeout policy |
| **Emergency change** | Urgent fix for severe risk/incident; follows expedited emergency approval | Emergency patch or config change to restore service |

Classification and approval authority depend on organizational policy. **Urgency does not mean bypassing all controls**: you still need an accountable owner, rationale, risks, verification results, and post-execution audit trail.

### 7.2. Does an Incident Always Require an RFC?

No. Some incidents recover when an external dependency comes back up, requiring no team config change. Conversely, an RFC may stem from business needs or proactive prevention, completely unrelated to any incident. If rollback is an emergency recovery action, record it in the incident timeline and follow applicable emergency change policy; do not delay urgent recovery by confusing standard RFCs with every rescue operation.

## 8. Relationships Among the Five Entities: Linkable, Not a Mandatory Sequence

~~~mermaid
flowchart LR
    E["Event<br/>Observation"] -->|Notable condition| A["Alert<br/>Needs verification"]
    A -->|Sufficient impact or risk| I["Incident<br/>Restore service"]
    I -->|Investigate cause, recurrence risk| P["Problem<br/>Manage root causes"]
    P -->|Propose long-term fix| C["Change request<br/>Control change"]
    E -.->|User report or other signal| I
    A -.->|No impact yet, but risk exists| P
    I -.->|Needs emergency rollback or hotfix| C
    C -.->|Deployment generates new events| E
    C -.->|Failed change can cause impact| I
~~~

The diagram depicts **common paths**, not mandatory flows. Practical relationships include:

- **Many events → one alert:** multiple samples exceeding error threshold grouped into one alert.
- **Many alerts → one incident:** latency, 5xx, and backlog alerts reflecting one checkout outage.
- **No alert → still an incident:** customers report payment errors not yet captured by infrastructure metrics.
- **Many incidents → one problem:** three outages in a month sharing the same timeout weakness.
- **One problem → many RFCs:** adding canary, adjusting load tests, fixing retry library.
- **RFC → event, sometimes → incident:** planned deployment creates an event; if it causes unexpected disruption, handle as an incident.

Temporal correlation is an investigative clue, not automatic proof of causation. If an alert fires right after a deployment, check the technical path and appropriate empirical evidence before concluding the deployment caused the failure.

## 9. Triage Classification Rules on Intake

On-call responders can apply the following sequence of questions:

| Triage Question | If "Yes" | Recommended Action |
|---|---|---|
| Is this just a record of an observed action/state? | **Event** | Enrich source, timestamp, target; correlate with other states |
| Did a detection rule flag something needing attention? | **Alert** | Verify signal accuracy, scope, and user journey |
| Is the service degraded/disrupted or facing major risk needing immediate response? | **Incident** | Declare, assess SEV, assign roles, mitigate, communicate |
| Is there an error mechanism/weakness needing analysis and recurrence prevention? | **Problem** | Create/link analysis record, log contributing conditions and actions |
| Is there intent to modify a managed system/config/process? | **Change request** | Assess risk, plan, verification, and appropriate approval |

The answers are **not mutually exclusive**. A deployment event can trigger an alert and open an incident; a problem is investigated in parallel; a change request for emergency rollback or permanent fix is linked to the same record.

### 9.1. Quick Classification Scenarios

| Scenario | Reasonable Classification | Explanation |
|---|---|---|
| Kubernetes adds three pods via autoscaling; SLIs stable | Event | Expected state, no alert/incident needed |
| Disk usage hits 85%, no service impact yet, time to handle | Event + Alert if configured threshold crossed | Requires attention and planning; not automatically an incident |
| Synthetic check fails twice while real traffic is healthy; check recovers | Alert, likely false positive | Verify; tune probe if needed; do not force into an incident |
| Users in one region cannot log in, no alert fired | Incident | Verified impact is clear despite monitoring blind spot |
| Every billing close, queue exceeds capacity, causing multiple incidents | Problem, linked to past incidents | Underlying/recurring condition needing long-term resolution |
| Proposal to add queue-depth-based autoscaling | Change request | Needs evaluation of stability, limits, cost, and rollback |
| Deployed hotfix increases errors and requires rollback | Change + deployment event + incident if significant impact | Must record plan/execution as well as consequences |

### 9.2. When Information Is Ambiguous

Do not wait for 100% complete data. Record **confirmed facts**, **hypotheses**, **missing data**, and **re-evaluation time**. If data loss or broad disruption risk is significant, prioritize early declaration and mobilization; you can downgrade SEV or close per process once impact is ruled out.

The purpose of classification is putting actions on the right cadence, not debating naming while users are still affected.

## 10. End-to-End Case Study: Payment Errors After Timeout Change

**Hypothetical context:** An e-commerce system uses a checkout service calling a payment processing backend. A configuration change sets the timeout shorter than actual latency under load. The payment flow shows a high failure rate. The team has monitoring, on-call rotation, and a change request tracking system.

### 10.1. Timeline and Record Assignment

| Time (UTC+7) | What Happened | Record / Decision |
|---|---|---|
| **09:40** | Proposed timeout change to optimize responsiveness | **CHG-044**: RFC, reviewed and approved per policy |
| **10:02** | Deployed configuration v42 | **EVT-101**: deployment event, linked to CHG-044 |
| **10:03** | Checkout failure rate starts rising | Metrics/logs/traces serve as evidence, not every signal needs an incident record |
| **10:06** | Rule for >5% failure rate over 3 minutes triggers | **ALT-201**: alert paged to on-call |
| **10:08** | On-call verifies errors in payment journey, large impact | **INC-301**: open incident, assign SEV by impact; assign IC |
| **10:11** | Communicate confirmed status, set next update time | Update logged under INC-301 |
| **10:16** | Engineering assesses and chooses configuration rollback | Recovery action logged in INC-301; emergency change control if policy requires |
| **10:20** | Execute rollback; generates new deployment event | Deployment event and action log linked |
| **10:26** | Error rate drops; team verifies test payments, queues, and orders | Recovery verification evidence in INC-301 |
| **10:34** | Primary impact ends after checking service criteria | IC confirms recovery and updates incident status |
| **Next day** | Postmortem identifies timeout mechanism and testing gaps | **PRB-401**: problem tracking root cause/contributing conditions |
| **Post-postmortem** | Propose canary, load testing, and auto-rollback | **CHG-045, CHG-046**: preventive RFCs; linked to PRB-401 |

A timeline like this shows the difference between **evidence appearing**, **on-call receiving an alert**, **service confirmed broken**, **team finding root cause**, and **long-term change plan**. Do not replace all of these with a single vague "checkout error" ticket.

### 10.2. Linked Entities Without Overlapping Purposes

- **EVT-101** answers which change occurred right before errors spiked.
- **ALT-201** explains why on-call was paged and alert latency.
- **INC-301** consolidates decisions, SEV, impact scope, mitigation, customer comms, and recovery criteria.
- **PRB-401** tracks why an unsuitable timeout threshold was deployed and why the system did not prevent it.
- **CHG-045/046** govern preventive solutions, implementers, tests, approvals, and rollback plans.

Even when records reference the same system, **each record has its own purpose and closure criteria**. INC-301 can close after recovery, while PRB-401 and CHG-045 remain open to complete improvements.

## 11. Data Model and Linking Operational Records

There is no universal schema across all ITSM tools, but stable identifiers and bidirectional links should be maintained.

~~~yaml
event:
  id: EVT-101
  type: deployment
  service: checkout
  observed_at: "2026-11-30T10:02:00+07:00"
  change_request: CHG-044

alert:
  id: ALT-201
  signal: checkout_failure_ratio
  fired_at: "2026-11-30T10:06:00+07:00"
  related_events: [EVT-101]
  related_incidents: [INC-301]

incident:
  id: INC-301
  service: checkout
  detected_at: "2026-11-30T10:06:00+07:00"
  declared_at: "2026-11-30T10:08:00+07:00"
  impact_started_at: "2026-11-30T10:03:00+07:00"
  restored_at: "2026-11-30T10:34:00+07:00"
  related_alerts: [ALT-201]
  related_problems: [PRB-401]

problem:
  id: PRB-401
  linked_incidents: [INC-301]
  state: investigating
  change_requests: [CHG-045, CHG-046]

change_request:
  id: CHG-045
  purpose: Add canary rollout checks for checkout
  linked_problem: PRB-401
  verification: Canary aborts on unacceptable failure rate
~~~

*Note:* All IDs, timestamps, metrics, and states in this example are hypothetical. This is an **illustrative relationship model**, not a mandatory standard schema. Real systems must enforce retention policies, restrict sensitive data, and maintain field naming consistency.

At minimum, each record should have an **owner, status, created/updated timestamps, system scope, verifiable description, and related links**. Incidents additionally need user impact, SEV, decision timeline, and recovery evidence. Problems need hypotheses, evidence, contributing conditions, and preventive work. RFCs need risks, plan, decision authority, and verification steps.

## 12. Separating Responsibilities Across Processes in the Organization

| Entity / Process | Typical Owner | Practical Completion Criteria |
|---|---|---|
| **Event management** | Platform/observability team, service owners | Signals recorded, enriched with context, properly correlated/filtered |
| **Alert response** | Service on-call | Alert verified, acted upon, or closed with rationale; never left orphaned |
| **Incident management** | Incident Commander, technical lead, communications lead, and SMEs | Impact mitigated/verified, stakeholders informed, remaining work owned |
| **Problem management** | Service owner, SRE, investigating engineers, architecture team | Risks/contributing conditions understood and reduced to acceptable level; action items verified |
| **Change enablement / management** | Proposer, reviewer/approver per risk, implementer | Change executed and verified or rolled back per plan, with audit trail |

One person may wear multiple hats in small teams, but **recovery responders** should be distinguished from **long-term fix owners** so action items are not dropped after firefighting.

In severe incidents, the **Incident Commander (IC)** coordinates priorities, decision authority, execution teams, and communication cadence; the IC does not have to fix the system directly. Upon recovery, problem investigation and change deployment can shift to normal work cadences with clearly confirmed new owners.

## 13. Borderline Cases and How to Resolve Them

### 13.1. "Critical" Alert but No Users Affected Yet

Example: a node's memory usage hits a critical threshold, but the app has redundant replicas and SLIs are normal. This is definitely an **alert requiring verification**, not automatically a SEV1. If there is risk of whole-cluster collapse within minutes with no redundancy, there are still grounds to declare an incident **due to severe risk**, even before user errors appear. State that risk basis explicitly.

### 13.2. No Alert, Yet Users Cannot Log In

An incident still needs declaration when credible support evidence demonstrates impact. After recovery, open a problem/action item to investigate why monitoring missed the business failure; a change request may be needed to add synthetic checks.

### 13.3. A Recurring Failure with a Known Workaround

Each time the service experiences impact meeting declaration criteria, it still needs an appropriate **incident** record. A shared **problem** stores the underlying condition and verified workaround. Having a workaround does not erase real impact, and recurring incidents do not mean opening a brand-new problem each time.

### 13.4. Planned Change Causing Downtime

If maintenance was announced and its scope and duration stay within the approved window, it may be a **planned change** and associated operational event. If it exceeds committed scope, runs unexpectedly long, or breaks service unexpectedly, the team must evaluate declaring an **incident**. Never use a "planned maintenance" label to hide unexpected impact.

### 13.5. Resolving an Incident via Emergency Action

A rollback or config change during response can be both a **technical action within an incident** and fall under **emergency change** governance. Record the rationale, risk, decision-maker, executor, reversal conditions, and outcome. This record helps postmortems see what truly restored the system.

### 13.6. How Does a User Request Differ from a Change Request?

A *service request* is usually a request to provision an existing service, such as granting access per standard workflow; not every service request is an RFC. A new feature request may go to the product backlog; once planned for deployment to a controlled component, the appropriate change request process applies. **Do not call every support ticket an incident or RFC.**

## 14. Appropriate Metrics for Each Entity

Each record type answers a different question, so success should not be measured by one common number.

| Entity | Reference Metrics | Avoid |
|---|---|---|
| Event | Source coverage, ingestion latency, field/correlation completeness | Assuming more events means better monitoring |
| Alert | Actionable alert ratio, time to acknowledge, duplicate/noise ratio, late-detected incidents | Forcing every alert into an incident to prove alerts are "accurate" |
| Incident | Time to detect, time to mitigate, time to restore, actual impact on SLI/SLO/users | Counting only incident volume and discouraging declarations |
| Problem | Recurrence rate, risks mitigated, verified action items | Closing problems without evidence that risk is acceptable |
| Change request | Change success rate, change failure rate, rollbacks, lead time by risk type | Optimizing change throughput by skipping necessary controls |

Time-based metrics need **consistent start and end timestamp definitions**. For example, "time to detect" runs from impact start to detection, differing from "time to acknowledge" which runs from alert delivery to responder pickup. Do not use "MTTR" standalone when teams interpret *repair*, *restore*, and *recover* differently.

## 15. Practice Exercises

Review each scenario and determine **which record types should be created or linked**, then compare with the suggested answer.

### Exercise A — High CPU After Traffic Increase

The system logs multiple scale-up events. CPU on a node group exceeds 85% for 8 minutes; a resource alert pages on-call. Error rate, user latency, and core transactions remain stable.

**Suggested answer:** There are **events** and an **alert**. Continue watching trends and check headroom; not enough evidence to claim an incident. If this is a sustained capacity risk, open a **problem** or improvement item per process; when capacity needs increasing, file a corresponding **change request**.

### Exercise B — Users Report Checkout Errors While Metrics Are Green

Support receives reports from multiple customers in one region unable to complete payment. The aggregate backend dashboard shows no anomalies; end-to-end checks in that region reproduce the error.

**Suggested answer:** Open an **incident** based on verified impact even without an alert. During the incident, check metrics segmented by region and business flow. After recovery, track a **problem** for the observability gap and propose a **change request** if additional tests/monitoring are needed.

### Exercise C — Quick Fix, Weekly Recurrence

Whenever the queue grows large, on-call restarts workers and service stabilizes temporarily. The issue returns the next week. Engineers propose fixing the retry mechanism and deploying with canary.

**Suggested answer:** Each impact occurrence needs a corresponding **incident record**; occurrences link to one **problem** for the recurring cause. Restarting may be a workaround. The retry/canary solution should be governed via a **change request** with testing and a rollback plan.

### Exercise D — New Deployment Completely Normal

An approved update deploys cleanly; post-deploy metrics and business flows show no degradation.

**Suggested answer:** There is a **change request** and a **deployment event**. There is no reason to invent alerts, incidents, or problems when no corresponding signal or risk exists to manage.

## 16. Operations Checklist for On-Call and Coordinators

When receiving a new signal or ticket, verify:

1. **Initial classification:** Is this an observation, an alert, an impact needing recovery, a cause needing long-term work, or a change proposal?
2. **Impact and urgency:** Which users, which journeys, how long, is risk spreading?
3. **Links:** Is there an existing related incident/problem/change request? Should it attach to an existing record to avoid duplication?
4. **Ownership:** Who is on-call, who is IC if needed, who handles comms, who owns the long-term fix?
5. **Decisions and evidence:** What has been verified, what is only a hypothesis, what action was taken, what was the result?
6. **Closure criteria:** Alert condition cleared, incident recovered, problem risk reduced, and RFC deployed/verified each have separate criteria.
7. **Learning:** Are there runbook, monitoring, or coordination gaps to bring into the postmortem and next drill?

Remember the five guiding questions:

> **Event:** What happened? **Alert:** What needs attention? **Incident:** Who is affected and how do we recover? **Problem:** Why did it happen or could it recur? **Change request:** How do we modify the system in a controlled way?

Distinguishing these five concepts helps DevOps teams avoid three common traps: drowning in unactionable signals, delaying response to hunt root cause, and forgetting preventive measures once the service is back up. Records that are **properly linked, clearly owned, and backed by evidence** support the entire incident management lifecycle of a reliable service.
