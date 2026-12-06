# Criteria for Activating Major-Incident Response Mode

A payment system starts returning a sharp increase in HTTP 5xx responses. The on-call team has not yet determined whether the error is caused by a recent release, a dependency, or infrastructure. The error rate on the dashboard has only been elevated over a short observation window, yet many customer transactions are failing and risk duplicate retries. One engineer wants to "wait for enough root-cause evidence" before declaring a major incident; another wants to activate immediately to page an Incident Commander, assemble the owning teams, and establish a unified communication channel.

The question is not *whether the root cause has been found*. The question is: **is the current impact or credible risk already sufficient to require a dedicated command, coordination, and decision-making mechanism?**

Major-incident response mode enables an organization to concentrate accountability early, close coordination gaps, and communicate consistently when core services are disrupted or face major risk. However, activating it too arbitrarily causes alert fatigue and dilutes response capacity; activating it too late prolongs user impact. This lesson guides how to design and apply activation criteria **based on impact, risk, and coordination needs**, rather than relying solely on dashboard colors or the seniority of the person raising the alert.

This lesson belongs to the **Major Incidents** chapter in the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification; it also covers emergency communications, blameless postmortems, runbook improvement, and response drills. The specific goal of this lesson is to know **when to transition from normal operations to major-incident mode**, who has the authority to activate it, what to do immediately upon activation, and when the mode can be adjusted or ended.

> **Principle:** Major-incident mode may be activated based on *confirmed impact* or *credible severe risk*, even when the root cause is unknown. Document the evidence and uncertainty, assign accountable owners, and reassess on a defined cadence. Do not wait for every quantitative threshold to be breached simultaneously if a critical safety criterion is already met under policy.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why certain incidents require a dedicated Incident Command mode rather than leaving a single on-call engineer to handle them alone.
2. Distinguish **symptoms**, **severity**, **major-incident mode activation decisions**, **handling priority**, and **root cause**.
3. Build activation criteria based on customer impact, critical business journeys, blast radius, data risk, security, duration, and coordination needs.
4. Read dashboards/alerts alongside business context to avoid relying on a single technical threshold for decisions.
5. Use **hard triggers**, **soft triggers**, and **provisional activation** mechanisms with verification and reassessment workflows.
6. Define declaration authority, escalation paths, and responsibilities of the Incident Commander, Technical Lead, Scribe, and Communications Lead.
7. Record the activation decision, timestamp, rationale, scope, assumptions, owners, and reassessment schedule.
8. Coordinate the first minutes: create an incident ID, convene the war room, assign roles, announce status, and prioritize mitigation.
9. De-escalate/exit major-incident mode based on verified recovery conditions, not merely because an alert cleared or a deployment job completed.
10. Apply the criteria to ambiguous impact scenarios, tabletop exercises, and post-incident runbook improvements.

## 2. What Is a "Major Incident" and What Does Response Mode Change?

### 2.1. A Major Incident Does Not Necessarily Have a Complex Cause

A simple configuration error flipping a feature flag can become a major incident if it prevents most users from completing checkout. Conversely, a technically complex bug that only affects an isolated test environment may not require a major-incident process. **Severity is tied to impact and risk; technical difficulty is a supporting factor, not the sole criterion.**

Typically, organizations establish separate SEV/priority levels and major-incident processes. Naming may be SEV-0/1/2, P0/P1, Critical/High, or Major Incident. There is no single universal mapping table mandated for every company. Therefore, this lesson uses examples such as `SEV-1` and `SEV-2` **for illustration only**; in real operations, always follow the approved organizational matrix.

### 2.2. Major-Incident Mode Is a Change in Work Organization

Upon activation, the team shifts from distributed handling to a mechanism with:

| Aspect | Normal Handling | When Major-Incident Mode Is Activated |
| --- | --- | --- |
| **Command focal point** | On-call/owner self-coordinates | IC is designated with coordination authority within defined scope |
| **Priority level** | Follows team backlog and tasks | Prioritizes service restoration/customer risk mitigation per policy |
| **Technical responsibility** | On-call may handle multiple tasks | Technical Lead and SMEs are coordinated to avoid conflicting actions |
| **Canonical information** | Separate team chats/tickets | Incident document/timeline and one primary coordination channel |
| **Communications** | Per internal team needs | Communications Lead and approved update cadence |
| **Evidence** | Logs/tickets for debugging | Evidence IDs, with observations/hypotheses/decisions/actions clearly separated |
| **Mitigation** | On-call picks solutions within authority | IC records priorities, proposals, owners, risks, and verification criteria |
| **Handover and postmortem** | Varies by team | Handoff, incident state, postmortem, and follow-ups with assigned owners |

Activating major-incident mode **does not automatically grant authority to bypass safety policies**, modify production databases directly, bypass security controls, or view raw personal data. High-risk changes still require appropriate authority, impact assessment, and approval processes.

### 2.3. Distinguishing Five Frequently Conflated Concepts

| Concept | Question Answered | What It Does Not Prove on Its Own |
| --- | --- | --- |
| **Alert** | What condition did the monitoring system observe, and when? | How severely users are actually affected |
| **Severity** | At what tier is the impact/risk classified per policy? | Root cause and solution |
| **Major-incident activation** | Is an IC/war room/heightened communications mechanism needed? | That every alert must open an emergency bridge |
| **Priority** | How urgently must teams allocate capacity to respond? | That the incident necessarily belongs to a specific severity tier |
| **Root-cause finding** | What mechanisms contributed to the incident based on evidence? | Can wait until postmortem; not a prerequisite for activation |

An incident may be provisionally classified as `SEV-2` yet have **major mode activated** because the impact is spreading rapidly, multiple teams depend on it, or data integrity is at risk. Conversely, a policy-defined `SEV-1` often triggers major mode automatically, but only if the organization **explicitly specifies** so. Severity changes and turning coordination mode on/off should be recorded separately so the timeline does not contradict itself.

## 3. Principles for Designing Activation Criteria

A good set of criteria must be **fast to apply under stress**, clear enough that different on-call responders make reasonably consistent decisions, and able to handle incomplete telemetry.

### 3.1. Based on Actual Impact and Credible Risk

An incident may warrant activation when:

- Users cannot complete core journeys such as login, payment, ordering, data access, or receiving urgent notifications.
- There is potential data loss, corruption, incorrect writes, or inconsistent transaction processing.
- Availability is lost across a wide scope (region, critical tenant, multiple interconnected services) or impact is spreading rapidly.
- Confidentiality, integrity, or access authority is threatened and requires invoking relevant procedures; security incidents may use separate or coordinated command mechanisms.
- The service still partially responds, but SLOs, capacity, latency, or success rates have degraded enough to cause significant impact.
- Resilience is declining: redundancy is lost, failover is unavailable, only a single serving region remains, or multiple protective layers are weakening simultaneously.
- Multiple teams or external providers must act together, and a single on-call cannot coordinate effectively within the available window.
- A critical business period or event makes the same level of technical error carry a vastly different impact.

However, not every factor above automatically constitutes a "major" incident in every environment. **Specific services, scope, urgency levels, and thresholds** must come from an organization-approved matrix, not guessed from a single lesson.

### 3.2. Hard Triggers, Soft Triggers, and Proactive Judgment

A **hard trigger** is a condition where policy mandates immediate activation or escalation once sufficient basis is confirmed—for example, a critical business path is nearly unusable, suspected data destruction exceeds normal recovery capability, or a security incident falls into a mandatory emergency coordination tier. The goal is to reduce delay.

A **soft trigger** is a warning sign that major mode may be needed depending on context: rising error budget burn, multiple correlated alerts, increasing user reports, simultaneous telemetry loss across components, or degradation at a key provider. A soft trigger does not equate to root cause.

**IC/on-call judgment activation** applies when data is incomplete but risk is high and the cost of waiting is severe. This mechanism must allow a designated person to **raise the alarm** and escalate to an IC/on-call authorized to confirm, without requiring them to prove total damage before receiving support.

### 3.3. A Quick Assessment Framework

When an alert fires or a serious report arrives, ask:

1. **Which service and which journey?** Is it critical at this hour?
2. **What impact is observed?** SLIs, synthetics, tickets, customer reports, business success?
3. **What is the scope?** One pod, one zone, an entire region, multiple tenants, the entire critical path?
4. **How many users and how severe are the consequences?** Is there transaction/data risk, incorrect charging, or blockage of essential operations?
5. **What is the trend?** Expanding, stable, or shrinking? Is there a risk of losing redundancy?
6. **Duration and self-recovery likelihood?** Has it exceeded the allowed window, and is there a fast, safe mitigation option?
7. **Coordination complexity?** Can one team handle it, or does it need an IC + multiple owners + communications?
8. **Data reliability?** Could sampling, clock skew, or traffic drop make metrics misleading?
9. **What is the risk of waiting?** Could evidence be lost, data corrupted, or customers continue to suffer harm?
10. **Who has activation authority?** Can an IC be paged immediately with the currently available facts?

If most figures are not yet ready but there is credible evidence of severe risk, follow the defined **provisional activation/escalation process** rather than marking every box "unknown" and stopping.

## 4. Core Groups of Activation Criteria

### 4.1. Unavailability or Degradation of Core Journeys

The impact of a failing `GET /health` request is very different from users actually failing to log in or pay. Activation should prioritize **user journeys** and *service level indicators (SLIs)* close to real user experience.

| Signal | Meaning | Watch-outs to Avoid Misjudgment |
| --- | --- | --- |
| Rising HTTP 5xx | Server-side errors within measured scope | Segment by route, region, version; include request count |
| Drop in business transaction success rate | Users are not completing the journey | Usually closer to real impact than health checks |
| Elevated p95/p99 latency | Journey is too slow even without 5xx errors | Compare against baseline, traffic, and appropriate SLOs |
| Increasing timeouts/queues | System is overloaded or dependency degraded | Queues may remain backlogged after HTTP errors drop |
| End-to-end synthetic failures | Test journey fails to complete | A few test probes do not represent every cohort |
| Spike in tickets/support reports | Signal of real user impact | Reports are often delayed; do not show full scope alone |
| Abnormal SLO/error-budget burn | Fast error-budget consumption per policy | Understand the measurement window and approved threshold |

**Do not treat a near-zero error rate as recovery if traffic has dropped near zero.** A misrouted system may receive no requests, causing the denominator to vanish and dashboards to look green. Combine error rate, request volume, and business success.

### 4.2. Data Loss or Consistency Risk

Certain situations require rapid escalation as soon as there are **credible indicators**, even if the initial user count is small:

- Transactions risk duplicate writes, loss, double charging, or broken idempotency.
- Critical data shows signs of deletion, overwrite, desynchronization, or inability to recover via normal paths.
- Replication lag or split-brain could lead to wrong decisions about the authoritative write source.
- A migration or rollback could leave older binaries incompatible with the schema or written data.
- A job or queue running faulty logic may continue spreading bad state unless stopped in a controlled manner.

Do not automatically shut down databases, purge messages, or roll back schemas at the first suspicion. **Activate the coordination mechanism** so owners can assess and choose safe measures while preserving necessary evidence.

### 4.3. Security, Privacy, and External Obligations

Signs of credential misuse, data exposure, or integrity compromise may require urgent handling under **Security Incident Response**, sometimes independently or in coordination with Major Incident Command. Specific criteria, evidence access rights, and notification obligations depend on applicable policies, contracts, and laws.

Determine:

- Who is responsible for activating the security track and liaising with the availability IC?
- Must sharing of logs, traces, accounts, or investigation details be restricted?
- Do any credentials need revocation/rotation where the operation risks causing a secondary outage?
- Which Security/Privacy/Legal approvals are required for evidence preservation/legal hold?
- What messaging scope is approved; do not declare a data breach based solely on an unverified hypothesis.

**Do not turn an ordinary "suspicious login" alert into a major incident without checking policy and context**; equally, do not wait to confirm the full scope of exposure if severe risk requires immediate coordination.

### 4.4. Blast Radius Expansion and Reduced Fault Tolerance

A single zone failure where the load balancer automatically shifts traffic may not yet affect user journeys, but risk rises if:

- Only one serving region remains and the failover target also shows signs of degradation.
- Autoscaling/auto-healing continuously replaces nodes and ready replicas drop.
- Both database primary and replicas are impacted or failover mechanisms become unsafe.
- Multiple services share a failing identity, DNS, network, message broker, or cloud account.
- The incident shows *cascading failure* potential: retry storms, queue buildup, connection exhaustion.
- A critical dependency across multiple organizations/partners is degrading with no alternative path.

This is the **forward-looking risk** group. Even when the current affected user count is small, losing multiple redundancy layers can justify activation before impact spreads, according to approved policy.

### 4.5. Business Impact and Service Commitments

Impact is not expressed solely by one API's error percentage. Consider:

- Revenue-generating, reconciliation, fulfillment, booking, provisioning, or mandatory reporting flows.
- Number and tier of affected customers; are customers with special commitments affected?
- Timing: sales launches, settlement cutoffs, peak hours, billing schedule changes.
- Availability and capacity limits of manual workarounds/fallbacks.
- Cumulative impact over prolonged duration and approaching business deadlines.
- Potential losses or contractual obligations **only if an approved calculation method exists**, never fabricate numbers.

A minor technical event in a backup environment may **not** be major; the same error in a central authentication service during peak hours may be major. Context must be documented when classifying.

### 4.6. Coordination Complexity and Uncertainty

A single technical group may recover within its own authority using a safe runbook. But when Platform, Database, Application, Security, Customer Support, and external vendors must act simultaneously, **coordination complexity itself can justify escalating the response mode**.

Warning signs:

- Multiple teams are making production changes without a single person locking priorities.
- Service ownership or failover control authority is unclear.
- There is no shared channel maintaining a timeline and decisions.
- Users are affected, yet different dashboards tell conflicting stories.
- Customer/partner communications require multi-party alignment.
- No one is tracking data consequences while technical teams focus on lowering 5xx errors.

Complexity does not replace impact; however, when impact is material, coordination needs make activation more urgent.

## 5. Designing a Decision Matrix Instead of a Single Threshold

### 5.1. Baseline Matrix for Runbooks

| Signal Group | Configurable Activation Criteria | Minimum Evidence to Gather | Policy-Recommended Decision |
| --- | --- | --- | --- |
| **Critical journey unavailable** | Users cannot complete a critical flow beyond approved impact/duration limits | Synthetics, business success, request count, tickets | Hard trigger if approved threshold is met |
| **Data integrity risk** | Credible evidence of loss/duplication/corruption of critical data | Ledger/queue state, error samples, service owner assessment | Escalate immediately; consider provisional risk-based activation |
| **High-blast-radius outage** | Multiple regions/tenants/services degrading simultaneously | Per-region SLI, dependency topology, user impact | Activate or escalate per policy |
| **Security/privacy threat** | Credible suspicion of severe data exposure or privilege misuse | Security signals, authorized shareable scope | Activate security track / corresponding IC |
| **Rapid SLO deterioration** | Burn rate or latency/errors exceed limits within defined window | SLI queries, numerator/denominator, baseline | Soft/hard depending on policy and journey |
| **Redundancy at risk** | Redundancy degraded, cascade risk | Health/replication/capacity/failed-over traffic | Escalate and consider proactive activation |
| **Multi-team coordination** | Multiple owners must act simultaneously with no single decision lock | Team dependencies, actions/risk list | Activate to establish command |
| **Business deadline exposure** | Critical deadline approaching while journey is non-functional | Business owner report + technical impact | Activate per approved risk/priority |
| **Unknown but credible severe impact** | Insufficient telemetry but credible report of severe consequences | Source/report, why credible, unknowns | Provisional activation, rapid verification |

This is a **design framework**, not a default policy. Each organization must supply specific thresholds, owners, SLI sources, measurement limits, and escalation paths. "Activate if threshold exceeded" items can only operate consistently once those thresholds are approved and tested.

### 5.2. *Purely Hypothetical* Quantitative Threshold Examples

Suppose a fictional organization operating checkout defines these rules:

| Illustrative Trigger | Hypothetical Criteria | Nature |
| --- | --- | --- |
| T1 | Checkout failure rate ≥ 20% over 5 minutes, with at least 200 measured requests, in prod in an active region | Hard per example policy |
| T2 | Synthetic checkout fails continuously at at least two independent probes while business success drops significantly | Hard per example policy |
| T3 | Credible signs of double charge/lost transactions regardless of request volume | Immediate risk trigger/escalation |
| T4 | Two independent redundancy layers simultaneously weakened in a critical path | Provisional activation if blast radius could be large |
| T5 | Three or more teams expected to make coordinated production changes to restore a critical user journey | Coordination trigger requiring IC evaluation |

The numbers **20%, 5 minutes, 200 requests, two probes, three teams** only illustrate how to write concrete conditions; they are **not** standard production recommendations. Every service has its own baseline, SLO, traffic, transaction profile, and risk.

### 5.3. Reading Thresholds with Denominators, Segmentation, and Baselines

Suppose a service handles 10 requests in 5 minutes and has 2 errors: the error rate is 20%, yet only 2 requests failed. If the user journey is non-critical or the source is staging, major mode probably should not auto-activate on percentage alone. Conversely, an aggregate error rate of 1% where one key tenant experiences 100% transaction failure may be a major incident under policy.

Always check:

- **Numerator/denominator:** error count and total requests; avoid dividing by zero or low-traffic samples.
- **Segmentation:** region, route, tenant/cohort, version, error type, business tier.
- **Baseline:** current load compared to normal and peak hours.
- **Telemetry lag:** metrics/logs/traces may be delayed, sampled, or downsampled.
- **Other sources of truth:** synthetics, tickets, customer reports, business transaction outcomes.
- **Clock/timestamp:** event time differs from alert fired time; bucketed timestamps do not mean second-level precision.
- **Definition of "failure":** HTTP 200 with an incomplete transaction may still be a business failure.

### 5.4. Quantitative Thresholds Do Not Override Human Escalation Authority

A dashboard may not reach 200 requests because traffic dropped abruptly; meanwhile Support confirms customers cannot log in and SRE sees the authentication dependency down across a whole region. The team **does not have to wait for the denominator to fill** if policy permits risk-based activation.

A sound decision statement:

> "Quantitative thresholds cannot be evaluated due to abnormally low traffic. However, synthetic logins are continuously failing across test probes and the shared identity service is unavailable; IC is provisionally activating major-incident mode assuming broad impact, requesting immediate verification of affected users/regions."

Provisional activation does not mean guessing a root cause; it is a **coordination decision under uncertainty**.

## 6. Provisional Activation and Reassessment Mechanisms

### 6.1. Why Is Provisional Activation Needed?

In the first minutes, reliable numbers may be unavailable: dashboards break alongside the failing system, alerts from multiple sources conflict, or partners report issues before internal monitors reflect them. Waiting to "confirm everything" risks missing the window to contain blast radius.

**Provisional activation** makes unknowns explicit while mobilizing a full response:

- Activate an IC/war room to verify impact and mitigate early.
- Document the rationale, signals, and current limitations.
- Assign owners to critical unknowns.
- Set a concrete reassessment time per severity/policy.
- Continue, upgrade, or de-escalate once facts emerge.

Never use "provisional" to bypass approval workflows for dangerous operations or ignore security controls. Rollbacks, failovers, and data mutations still follow their dedicated approval paths.

### 6.2. Working States to Distinguish

| Working State | Meaning | Action |
| --- | --- | --- |
| **CANDIDATE / ESCALATED** | Severe signal observed; paging authorized evaluator | Preserve alert, initial impact, page IC/on-call |
| **PROVISIONAL_ACTIVE** | Command mode temporarily activated while verifying | Open war room, assign Scribe/Technical Lead, prioritize user impact |
| **ACTIVE_CONFIRMED** | Basis confirmed meeting trigger/policy or IC locks status | Maintain command, update on cadence, mitigate and verify |
| **DE-ESCALATED / NORMAL_HANDLING** | Major conditions no longer hold; owner handed off | Stand down emergency cadence, retain evidence and follow-ups |
| **RESOLVED_INCIDENT** | Recovery/authority criteria satisfied | Record state timestamps, verify, and run postmortem |

This is a **sample model**, not a mandatory ticketing system state machine. In particular, **turning off major mode** and **closing the incident** are two decisions that can happen at different times. If follow-up remediation remains, the incident can remain open under normal operational handling.

### 6.3. Decision Flow and Feedback Loop

~~~mermaid
flowchart TD
    A["Alert, customer report, or detected risk"] --> B["Identify journey, scope, and initial impact"]
    B --> C{"Credible hard trigger met?"}
    C -- "Yes" --> D["Declare major mode per authority/policy"]
    C -- "Unclear" --> E{"Credible severe risk or urgent coordination needed?"}
    E -- "Yes" --> F["Provisional activation + review timestamp"]
    E -- "No" --> G["Normal handling, monitor, and watch escalation triggers"]
    D --> H["IC/Scribe/TL/Comms coordinate and mitigate"]
    F --> H
    G --> B
    H --> I["Verify SLI, business outcomes, scope, unknowns"]
    I --> J{"Does impact/risk still require major mode?"}
    J -- "Yes" --> H
    J -- "No" --> K["IC de-escalates and hands off"]
    K --> L["Continue monitoring / close incident per separate criteria"]
~~~

The diagram does not create an automatic infinite loop. Reassessment cycles must follow a cadence suited to impact, stakeholder update checkpoints, major decisions, and telemetry lag.

## 7. Declaration Authority and Escalation Paths

### 7.1. "Who Can Sound the Alarm?" Differs from "Who Can Lock Activation?"

A common model is that **anyone with a credible signal** (on-call, Support, SRE, SME, account manager, etc.) can raise the alarm and request triage; a policy-designated person or role holds authority to **lock activation/severity**. This prevents blocking the first responder simply because they belong to a different department.

| Action | Suggested Role | Limits |
| --- | --- | --- |
| Raise alarm/escalate | Any staff with credible info and proper reporting channel | Provide source; do not exaggerate numbers |
| Initial triage | On-call/Service Owner or Duty Manager | Identify journey, scope, provisional severity |
| Activation decision | Incident Commander/Duty Manager or policy-delegated role | Record trigger, decision ID, and timestamp |
| Command assignment | IC or predefined rotation | Hand off if primary IC is unavailable |
| Technical direction | Technical Lead and owners | Act within authority; avoid concurrent conflicting changes |
| Timeline/evidence logging | Scribe | Do not replace domain verification |
| External/internal comms | Communications Lead per approver | Do not expose raw secrets or speculate on cause |
| Dedicated security track | Security Incident Lead/Privacy Owner | Specialized authority and workflow when security case exists |

If policy permits an SRE on-call to **self-activate immediately to avoid delay**, it still requires a recorded decision and notifying the incoming IC for handover. If the authorized person does not respond, the runbook must define the next escalation tier and provisional mode conditions; never let a paging failure turn into "no one is allowed to do anything."

### 7.2. Escalation Path When Unresponsive

A runbook may specify:

1. Primary on-call acknowledges the alarm and performs initial assessment.
2. Page the IC/duty role via the paging system; record page sent and response timestamps.
3. If unacknowledged, escalate to secondary/backup on-call and duty manager per policy-defined timeouts.
4. While waiting, execute **safe actions within existing authority**, without overstepping permissions.
5. When the IC takes over, transfer impact, evidence, actions, unknowns, and decisions already made.
6. Add Scribe/Comms roles as needed to reduce the risk of the IC handling technical work and all communications simultaneously.

Escalation timeouts must be set and drilled by the organization, never assuming a universal minute value for every system.

### 7.3. Preventing Duplicate Incident Command

When two teams see the same dependency failure and each opens a separate major incident, two ICs may issue conflicting orders. Establish a **canonical Incident ID**, a mechanism to merge/link incidents, and clear command boundaries. When two truly independent incidents occur, multiple ICs and an overarching resource coordinator may be needed per policy.

Do not conflate the **incident bridge**, **security incident room**, and **customer communication channel**. They can be linked, but do not default to the same membership or evidence access permissions.

## 8. Minimum Evidence for an Activation Decision

An activation decision should be fast yet **auditable**. Root cause is not required, but the source of the signal and what remains unknown must be recorded.

### 8.1. Minimum Record Fields

| Field | Content |
| --- | --- |
| **Incident ID** | Unique ID linking alerts, evidence, decisions, actions, and communications |
| **Decided at UTC** | Activation decision timestamp, distinct from alert fire and event start |
| **Raised by / decided by** | Reporter, locking role, and IC owner |
| **Journey/service** | Which critical business flow/service is affected |
| **Impact scope** | Users, region, tenant, route, dependency; unverified boundaries |
| **Evidence refs** | Alert ID, SLI/query, synthetics, support reports, event windows |
| **Trigger type** | Hard/soft/provisional + policy clause or risk-based rationale |
| **Current severity** | Per active matrix; may be provisional and subject to review |
| **Credibility/uncertainty** | What has been checked; what awaits verification |
| **Immediate objective** | What impact to reduce first: failover, rollback, capacity, containment |
| **Owners** | IC, TL, Scribe, Communications, Verification |
| **Next review/next update** | Threshold review time and stakeholder cadence |
| **Sensitive data boundary** | Where raw evidence is stored and who has access; no tokens/PII pasted |

### 8.2. Example Declaration

~~~yaml
incident_id: INC-20261014-104
mode: PROVISIONAL_ACTIVE
declared_at_utc: "2026-10-14T10:07:00Z"
declared_by_role: Duty Incident Commander
service: checkout-api
critical_journey: "POST /checkout payment completion"
environment: prod
region: sg
severity: "SEV-1 (hypothetical policy)"
trigger:
  type: CREDIBLE_SEVERE_IMPACT
  policy_ref: "ORG-MAJOR-INCIDENT-EXAMPLE"
  rationale: "Business success dropped, synthetic payment failed; risk of retry/duplicate"
observations:
  - "E01: checkout 5xx increased in 10:04-10:05 UTC window"
  - "E02: synthetic checkout failed at 2 probes"
unknowns:
  - "U01: number of affected transactions/customers unknown"
  - "U02: whether duplicate settlement occurred"
  - "U03: root cause unconfirmed"
response:
  incident_commander_role: Incident Commander
  technical_lead_role: Payments Technical Lead
  scribe_role: Scribe
  communications_role: Communications Lead
  verification_role: On-call SRE
  next_review_at_utc: "2026-10-14T10:17:00Z"
  next_stakeholder_update_at_utc: "2026-10-14T10:20:00Z"
  first_priority: "Restore safe payment flow and confirm no duplicate effects"
evidence_access: "Incident refs sanitized; raw evidence in restricted systems"
~~~

The scenario, timestamps, policy, and severity above are **hypothetical**. Incident IDs and E/U IDs must point to real sources in real systems. Review timestamps are not recovery ETAs. Declaring `PROVISIONAL_ACTIVE` follows designated authority; it does not authorize unapproved production changes.

### 8.3. Recording Accurate Timestamps to Avoid Misjudging Speed

Clearly distinguish:

- `first_observed_event_window`: first window showing symptoms, not automatically precise to the second.
- `alert_fired_at`: when the alert engine triggered.
- `person_acknowledged_at`: when on-call actually acknowledged/received.
- `escalation_requested_at`: when the authorized role was paged.
- `major_mode_declared_at`: when locking authority was exercised.
- `mitigation_started_at` and `mitigation_completed_at`: when the action occurred, not confused with the decision.
- `service_recovery_verified_at`: evidence verifying user impact recovery.
- `major_mode_deescalated_at` and `incident_resolved_at`: two separate timestamps if applicable.

These timestamps support improving **detect → triage → declare → mitigate → recover**, not blaming individuals when paging, telemetry, or authority chains fail. If clock skew or ingestion delay exists, record the source and uncertainty; do not fabricate artificial second-level precision.

## 9. The First Minutes After Activation

Activating major-incident mode is not just changing a ticket label from "High" to "Critical." Its value appears only when the **coordination structure actually operates**.

### 9.1. Logical Priority Order

Early on, the IC should coordinate the following in parallel:

1. **Confirm and announce the response objective:** which system/journey is impacted and what must be restored safely first.
2. **Establish a unified information hub:** incident ID, one main coordination channel, canonical document, and evidence ref storage.
3. **Assign stream owners:** Technical Lead, Scribe, Communications, Verification, and required SMEs. When understaffed, the IC defines minimum duties and escalates.
4. **Measure scope/impact:** SLIs, synthetics, traffic counts, business success, and data that must be preserved before changes.
5. **Select mitigation options:** evaluate rollback, feature flag disable, traffic routing, degraded mode, rate limiting, failover, etc., along with risks.
6. **Record decisions and actions:** who approved, scope, rationale, safety conditions, action owner, start/completion timestamps.
7. **Communicate status:** appropriate channels, cadence, approver, and verified content.
8. **Set reassessment checkpoints:** severity, major mode, P0 unknowns, and conditions to continue/de-escalate.

Steps need not execute strictly sequentially before mitigating; many run in parallel. **Do not delay saving the service for "perfect documentation,"** but every major decision must be logged by the Scribe as soon as feasible.

### 9.2. The IC Coordinates Rather Than Debugging Everything

| Role | Immediate Actions After Activation | Expected Output |
| --- | --- | --- |
| **Incident Commander** | State priority, scope, decision authority, resolve conflicts | Status, owners, and decision cadence |
| **Technical Lead** | Identify affected systems, hypotheses, differentiating tests, mitigation options | Evidence E IDs, options, and risks |
| **Scribe** | Log UTC timeline, knowns/unknowns, decisions/actions, owners, and links | Handover-ready canonical incident doc |
| **Operations/Action Owner** | Execute approved actions; verify exact target resources | Action ID, change/job refs, results |
| **Verification Owner** | Measure recovery across SLOs/user paths/queues/data | Before–after evidence, residual risks |
| **Communications Lead** | Prepare message, audience, update schedule | Consistent approved updates |
| **Service/Business SME** | Assess business impact, data consistency, dependencies | User impact definition and issues to resolve |
| **Security/Privacy Lead (when needed)** | Handle security/data suspicions under separate authority | Safe scope and proper coordination path |

One person may wear multiple hats in small teams, but the **decision focal point** must be explicit so two people do not restart/roll back the same workload or change config while another verifies a different state.

### 9.3. Minimal "First Response" Template

~~~markdown
## Major incident first response — <INCIDENT_ID>

- Mode: PROVISIONAL_ACTIVE / ACTIVE_CONFIRMED
- Severity (per policy): ...
- Declared at UTC / approved by: ...
- Critical journey / impacted scope: ...
- Evidence and confidence: E01..., E02..., known unknowns...
- IC / Technical Lead / Scribe / Comms / Verification owners: ...
- Immediate risks: data integrity, security, regional blast radius ...
- First mitigation option: ...
- Decision/action IDs and stop conditions: ...
- Next reassessment time: ...
- Next stakeholder update time: ...
- Source-of-truth document and restricted evidence locations: ...
~~~

Writing the "impacted scope" statement strictly to the level **verified** is crucial. "All customers are failing" is inappropriate if only a few sample traces exist; instead state "full scope cannot yet be determined, but simultaneous reports exist from two regions and synthetics are failing."

## 10. Reassessing Severity, Scope, and Response Level

### 10.1. Severity Is a Point-in-Time Assessment

Incidents evolve. At 10:05 only one region may appear broken. At 10:09 two more dependencies degrade, so the team upgrades severity. At 10:25 failover succeeds but queues have not drained, so the team does not downgrade yet. Record **severity history** rather than silently overwriting the old value.

| UTC | Mode | Hypothetical Severity | Rationale | Decision |
| --- | --- | --- | --- | --- |
| 10:07 | PROVISIONAL_ACTIVE | SEV-2 | 5xx elevated in checkout sg, scope incomplete | D01: provisional activation |
| 10:12 | ACTIVE_CONFIRMED | SEV-1 | Business success dropped sharply, multiple cohorts hit | D02: upgrade severity |
| 10:26 | ACTIVE_CONFIRMED | SEV-1 | HTTP errors dropped; backlog/data unverified | D03: keep major mode |
| 10:42 | MONITORING_WITH_MAJOR_MODE | Provisional SEV-2 | SLIs stable; monitoring/reconciliation ongoing | D04: review level |
| 11:05 | DE-ESCALATED | Per policy | Major conditions cleared; follow-ups assigned | D05: handoff |

Timestamps and mappings are examples only. In real organizations, a state like `MONITORING_WITH_MAJOR_MODE` may not exist. Do not invent tooling states absent from policy; represent the workflow through the decision log and existing states.

### 10.2. Signals That Force Early Reassessment

Do not wait for the scheduled checkpoint if:

- New reports show corrupted data or affected accounts outside initial scope.
- Another dependency degrades or remaining redundancy is lost.
- SLIs recover while business success does not rise correspondingly.
- Mitigation causes side effects or errors spread to a new region.
- A provider announces an outage broader than expected.
- Security/Privacy discovers risks requiring a dedicated response track.
- Prior telemetry was wrong (metric tags, clock skew, traffic denominator), invalidating the basis for severity.

**Changing severity/mode requires new rationale and a clear owner**, not because the incident has "lasted long enough" or responders feel stressed.

### 10.3. Risk of Using Duration as the Sole Criterion

A 10-minute outage in a critical system can be far worse than a 3-hour bug in a secondary feature. Duration matters, but does not decide everything on its own. A policy may state "incidents lasting beyond X require escalation," yet it must combine **service, impact, degradation depth, and ongoing risk**.

### 10.4. Do Not Use "War Room Headcount" as Proof of Severity

Mobilization can be broad for an unclear incident without proving actual impact is massive. Severity must rest on **impact/risk and policy**, not meeting headcount. Likewise, few engineers involved does not prove low severity: a subtle data-corruption issue may involve only a few specialists yet carry huge impact.

## 11. De-escalating Major Mode and Verifying Recovery

**De-escalation** must not be a knee-jerk reaction when a 5xx graph dips. The team must verify that major-mode activation triggers no longer hold or that residual risks are managed under another mechanism.

### 11.1. Major-Mode De-escalation Is Not Incident Resolution

Three decisions can be distinct:

1. **Mitigation applied:** an action ran; users may not yet be error-free.
2. **De-escalate major mode:** high-cadence emergency command is no longer needed, though monitoring, follow-ups, or remaining tasks continue.
3. **Resolve incident:** the service meets recovery/closure criteria and the IC or authorized role confirms per process.

An incident may move from major to normal handling while a business transaction reconciliation ticket stays open. Conversely, if severe risk is spreading, app metrics might look temporarily fine while major mode must remain active.

### 11.2. Questions Before Considering De-escalation

| Dimension | Verification Required |
| --- | --- |
| **User journey** | Have synthetics and business success returned to approved levels in relevant scope? |
| **SLI/SLO** | Do error rate, latency, availability, RPS/traffic, and stability duration match runbook criteria? |
| **Blast radius** | Have affected regions/tenants/cohorts been checked; are any unverified? |
| **Mitigation safety** | Are rollback/flag/failover actually effective at runtime, with compatible data/config? |
| **Backlog** | Are queues, retries, dead-letter queues, and long-running jobs draining safely? |
| **Data integrity** | Are there unevaluated duplicate/missing/corrupted-state transactions? |
| **Security/Privacy** | Are any mandatory urgent issues still open? |
| **Capacity and redundancy** | Is redundancy restored or does a significant single point of failure remain? |
| **Communications** | Is the recovery message approved and follow-up schedule clear? |
| **Ownership** | Who owns ongoing monitoring, open unknowns, postmortem, and remaining customer cases? |

You cannot conclude "no remaining impact" simply because the aggregate error rate is 0 when **traffic was shifted away** or requests no longer reach the broken service. Inspect destination regions, request counts, customer outcomes, and backlog clearance.

### 11.3. Recording a De-escalation Decision

Sample decision:

> "D08, 11:05 UTC — IC decides to end major response mode for checkout/sg after verification E21–E26 confirms 5xx/p95 and business checkout success are stable per runbook criteria, target routing is active, backlog is draining safely, and Payments SME accepts the reconciliation plan for pending transactions. Incident remains monitored in the operational ticket; 2 postmortem unknowns have owners and review dates. Root cause is not declared confirmed."

If unresolved double-charge suspicion carries direct financial impact without risk controls, **do not use de-escalation to push unmanaged risk onto the next shift**. IC and business/security owners must review closure gates per policy.

### 11.4. Ending Major Mode Must Not Lose Evidence

Immediately upon de-escalation, the receiving owner needs:

- Incident ID, decision/action/evidence IDs, and status summary.
- Timeline distinguishing event, decision, completion, and verification timestamps.
- Unconfirmed hypotheses and logs/traces nearing retention expiry.
- Rollback/failover decisions, runtime state, config/flag state, and temporary cleanup tasks.
- Transaction reconciliation and remaining risks.
- Customer/partner update schedule and postmortem owner.
- Appropriate access to evidence stores, without leaving guest access or raw evidence in broad channels.

## 12. Hard-to-Classify Edge Cases

### 12.1. Quick Assessment Scenarios Table

| Scenario | Signal | Reasonable Decision to Consider | What to Verify |
| --- | --- | --- | --- |
| **Staging pod in CrashLoop** | No prod impact, no shared data threatened | Usually normal operational handling | Environment and dependency isolation |
| **25% Checkout failure in primary region** | User journey impact + sufficient traffic sample | Major mode if policy met; do not wait for RCA | Business success, denominator, scope |
| **One tenant failing 100% of transactions** | System-wide aggregate looks green | Escalate per contract/criticality and policy | Tenant impact, customer tier, fallback |
| **DB replication lag, no 5xx yet** | Consistency/data-loss risk | Provisional activation or specialist track if severe | Replica state, write safety, failover risk |
| **Cache cluster failed, autoscaling self-recovered** | Minimal or no user impact | Normal monitoring if safe; activate if cascade risk | Synthetics, DB fallback, cache warm-up, load |
| **Shared login failing across services** | Shared identity dependency | Likely major due to wide blast radius | Auth success by application/cohort |
| **Payment provider announces outage** | External source; internal may not reflect yet | Escalate/activate if critical journey/failover is risky | Which internal endpoints depend on it, transaction impact |
| **100% 5xx alert on 1 request** | Denominator too small | Insufficient quantitatively; check customer and risk | Real traffic, critical route, duration |
| **Traffic shift drops source 5xx to 0** | Source receives no requests | Do not de-escalate before checking destination | Target RPS, success, latency, queues |
| **Suspected credential exposure** | Security risk, usability unknown | Activate security track per policy; coordinate availability | Credential type, exposure, validation, scope |
| **Two backup AZs lost, no user errors yet** | Severe capacity/redundancy loss | Provisional threat-to-availability if credible | Last redundancy, traffic, restore plan |
| **Customer reports double charge** | High data impact despite few reports | Rapid escalation to business/security owner; major if policy/risk requires | Idempotency/ledger, whether still recurring |

There is no rigid "major/non-major" answer for every row. The goal is practicing **asking the right questions**, recording evidence, and applying the real service matrix. Even a single report can justify rapid escalation if consequences may be severe or unrecoverable.

### 12.2. When Monitoring Data Is Lost

If monitoring breaks right when a critical API goes down, zeros on metrics may mean "no data recorded" rather than "no errors." Ask:

- Is the collector alive and ingesting properly?
- Are requests/traffic still reaching the edge/gateway?
- Are synthetics and user reports failing independently?
- Is a shared network/control plane/identity event degrading both monitoring and the app?
- Is there basis for provisional mode despite lacking standard error-rate graphs?

Do not refrain from activating simply because a dashboard will not load. However, record **each source's reliability** and avoid announcing unmeasured error rates.

### 12.3. Planned Maintenance and Scheduled Changes

An announced maintenance window is not automatically a major incident if impact stays within approved plan and scope. However, if:

- impact exceeds approved scope or duration,
- rollback/fallback fails,
- data becomes unsafe,
- out-of-scope customers are affected, or
- the team loses coordination,

then triage is required and major mode may activate per policy. Do not use a "maintenance in progress" label to skip assessing unexpected impact.

### 12.4. "False Positive Before" Is No Reason to Ignore New Risk

If an alert was noisy in the past, fix the rule/triage to cut false positives; never assume subsequent occurrences are harmless. New customer facts, business success drops, or lost redundancy can turn the same alert into a different risk. Encourage **responsible alarm raising**, never penalizing someone for a reasonable warning.

## 13. Communications During Triage and Activation

Activating major mode creates immediate update needs across audiences. **Do not wait for a confirmed root cause to send the first update**; separate what is known, what is under investigation, and next steps.

### 13.1. Audience-Appropriate Content

| Audience | What They Need to Know | Avoid |
| --- | --- | --- |
| **War room** | Current impact, severity/mode, owners, decisions, evidence IDs, next review | Duplicate orders, hypotheses stated as facts |
| **Involved ops teams** | Incident ID, action owner, resource scope, stop conditions, update channel | Uncoordinated production changes outside command |
| **Leadership/business** | Impact level, priorities, key risks, plan, update schedule | Unsourced customer/revenue estimates |
| **Customer Support** | Affected journeys, approved workarounds, status, next update | Raw account/transaction IDs in broad groups |
| **Customers/partners** | Affected features/regions, mitigating/recovered status, contact and update channel | Topology, secrets, guessed root cause, unsupported ETAs |
| **Security/Privacy** | Data/credential suspicions with scoped access and authorized evidence | Broadcasting raw sensitive data to the whole war room |

### 13.2. First Updates Can Be Brief

Internal example:

> "10:07 UTC — We have provisionally activated major-incident mode for checkout in prod/sg due to failing synthetic checkouts and elevated HTTP 5xx in the recent window. Customer scope and root cause are being verified. An IC is assigned; engineering is evaluating impact mitigation and transaction consistency safeguards. Facts and decisions are tracked in the incident document; next update at 10:20 UTC."

Here "10:20 UTC" is a **hypothetical status checkpoint**, not a promise of recovery or root cause by that time.

Customer-facing example (if publication is authorized):

> "We are investigating an issue causing some payment transactions not to complete. Our engineering team has activated our heightened response process and is applying mitigation measures. We will post verified updates on our official status channel."

Never declare "we confirmed the issue was caused by a deployment" or "all payments are failing" without evidence.

### 13.3. De-escalation Updates

When major mode ends, communications should state:

- Which service flows met recovery criteria and in which scope.
- Which metrics were verified and in what window.
- What data/customer reconciliation remains and who owns it.
- Confidence level regarding cause and postmortem schedule.
- How affected users can continue receiving support if any remain impacted.

Do not say "incident resolved" externally if the IC only de-escalated **emergency coordination cadence** and user issues remain open. Align terminology between incident tooling and the status page.

## 14. End-to-End Scenario: Activation Decision for Checkout

The following scenario is **purely hypothetical** to practice applying the example policy from Section 5.2. On 2026-10-14, `checkout-api` in Singapore experienced rising HTTP 5xx across part of its traffic. The team had not confirmed root cause; a new feature flag had been enabled and the payment provider also showed elevated latency.

### 14.1. Initial Observations

| Event time UTC | Source | Content | Confirmed Fact |
| --- | --- | --- | --- |
| 09:54 | E01 — CI/CD | Release checkout v2.7.1 deployed, job complete | Tool reported job complete; actual serving per request unknown |
| 10:01 | E02 — Config audit | Rule `new-payment-routing` published | Rule change occurred; effective evaluation across cohorts unproven |
| 10:04–10:05 | E03 — Metrics | 5xx on `POST /checkout` rose in 1-minute bucket | Symptom signal present; second-level start unconfirmed |
| 10:06 | E04 — Synthetic | Two checkout probes failed | Independent user-journey signal in two probes |
| 10:07 | E05 — Alert/on-call | Alert fired and on-call acknowledged | Detection/response timestamp, not root cause |
| 10:08 | E06 — Business monitoring | Checkout completion dropped; RPS remained substantial | Material journey impact |
| 10:09 | E07 — Trace sample | Some `flag_on` spans timed out at payment provider | Mechanism to investigate; sample not exhaustive |
| 10:10 | E08 — Support | Retry reports; one customer suspects double charge | Signal needing Payments SME check; double settlement unconfirmed |

Suppose monitoring at 10:08 shows an HTTP 5xx rate around **24% across 500 requests in a 5-minute window** within measured scope. Under hypothetical policy T1 (≥20% and ≥200 requests/5 min), the quantitative threshold is met **once metric query, denominator, and scope are verified**. Additionally, E04 shows end-to-end failures and E08 introduces a data risk requiring business-owner review.

### 14.2. Why Not Wait to "Prove Deployment Fault"?

At least four competing hypotheses exist:

| ID | Hypothesis | Differentiating Check |
| --- | --- | --- |
| H01 | v2.7.1 binary has a payment-handling bug | Error rate by runtime digest, version, and variant |
| H02 | Flag rule opens a new path with timeouts | Compare actual variant/trace, errors across flag-on/off and scope |
| H03 | Provider degraded independently of release | Measure dependency latency, unchanged callers, provider status |
| H04 | Retries/config amplified an initially small issue | Inspect retry volume, saturation, timeouts, queues |

Selecting one of the four hypotheses is not a prerequisite for the IC declaring major mode. **User impact is substantiated**, and technical/business coordination is required.

### 14.3. Activation Decision and Role Assignment

**D01, 10:08 UTC (hypothetical):** Duty IC activates `ACTIVE_CONFIRMED`, classified `SEV-1` under the fictional policy. Basis: E03, E04, E06 meet the critical checkout journey trigger; E08 raises a consistency risk needing verification. IC assigns technical/verification workstreams without concluding the release caused the fault.

| Role | Illustrative Owner | Tasks |
| --- | --- | --- |
| IC | Duty Incident Commander | Prioritize mitigation, lock D02/D03, update schedule |
| Technical Lead | Checkout Tech Lead | Correlate traces, config/flag, hypotheses |
| Scribe | Incident Scribe | UTC timeline, evidence, unknowns, decisions |
| Action Owner | Feature Platform + Checkout Owner | Disable flag/roll back once safely approved |
| Business SME | Payments Lead | Assess retries, idempotency, pending transactions |
| Verification Owner | On-call SRE | SLIs, synthetics, transaction success, backlog |
| Communications Lead | Incident Comms | Approved scoped updates |
| Security/Privacy (if needed) | Appropriate Lead | Engage only if separate data/secret signals arise |

Initial unknowns:

- U01: Exact impact start window and affected customer cohorts?
- U02: Was the flag active on failing requests or only published?
- U03: Did any double settlement or abnormal pending transactions occur?
- U04: Is the provider degrading independently or due to different calls from the new branch?
- U05: Are there schema/idempotency compatibility risks with rollback?

**U03 can block full recovery sign-off**, so do not defer all unknowns to postmortem automatically. U04 regarding root cause can be investigated after safe restoration.

### 14.4. Mitigation Options Are Distinct from Activation Decisions

IC and Payments Lead evaluate:

| Option | Potential Benefit | Risk / Assessment Needed |
| --- | --- | --- |
| Disable `new-payment-routing` | Narrows away from suspected path | Propagation, in-flight requests, fallback consistency |
| Roll back image v2.7.1 | Returns to previous binary | Schema/config compatibility, version mix |
| Shift traffic to backup provider | Reduces reliance on slow provider | Capacity, contractual scope, idempotency |
| Rate limit / degraded mode | Protects dependency and curbs retry storm | Customers cannot complete certain journeys |
| Wait for more telemetry | Avoids changes under low understanding | Extends payment impact and data risk |

For illustration, **D02, 10:13 UTC:** IC conditionally approves disabling the flag after Payments Lead confirms fallback will not duplicate in-flight transactions, Feature Owner confirms safe runbook/scope, and SRE prepares verification. D02 is a **separate mitigation decision**, not automatically authorized merely by activating major mode.

### 14.5. Outcomes and Reassessment

| UTC | Milestone | Evidence / Meaning |
| --- | --- | --- |
| 10:14 | Action owner publishes flag OFF | E09 audit; does **not** yet prove effective |
| 10:16 | Runtime logs show actual flag evaluation OFF in checked scope | E10; sufficient basis for measured scope |
| 10:24 | Checkout 5xx drops below example runbook threshold; RPS stable | E11, query with numerator/denominator |
| 10:31 | Synthetic checkout succeeds across probes | E12, journey verification |
| 10:38 | Queue/retries drop; Payments SME continues reconciliation | E13; data risk not yet concluded |
| 10:44 | Payments SME confirms results sufficient for monitoring per hypothetical policy; some pending transactions have owners | E14; do not say "all transactions guaranteed safe" |
| 10:50 | IC reviews mode/severity | D03: sustain monitoring, conditional de-escalation decision |
| 11:05 | IC hands off remaining work per runbook | D04: de-escalate mode; incident status managed separately |

Crucial point: the error rate dropping **does not prove** the feature flag was the sole root cause. A dependency might have recovered concurrently, traffic composition shifted, or metric filters differed. Postmortem must review both supporting and contradicting evidence.

### 14.6. Case Takeaways

- Activation rested on **user-journey impact and credible data risk**, not a deployment hypothesis.
- Two independent telemetry sources and metrics with denominators avoided relying purely on alert color.
- Disabling the flag happened after major mode stood up and still required explicit approval.
- De-escalation verified user outcomes and data state, not just a CD/flag job.
- Unknowns about version, root cause, and transaction risk retained owners and tracking post-recovery.
- Communications stated verified facts and unconfirmed unknowns without blaming whoever enabled the flag during postmortem.

## 15. Turning Activation Criteria into an Actionable Runbook

Rules only work if on-call responders **know where to check data, who holds lock authority, and how to escalate**. Policies saying "Major if big impact" without concrete metrics, owners, and escalation breed arbitrary decisions.

### 15.1. Runbook Structure

~~~markdown
# Major-incident activation runbook — <SERVICE/JOURNEY>

## Scope
- Critical journeys / dependencies:
- Environments and regions:
- Business critical periods / special obligations:
- SLO/SLI and owner:

## Trigger criteria
| Trigger ID | Type | Condition | Evidence source | Owner |
| --- | --- | --- | --- | --- |
| T01 | HARD | <approved user impact threshold> | <business SLI> | ... |
| T02 | HARD/RISK | <data integrity or security risk> | <audit/reconciliation> | ... |
| T03 | SOFT | <multi-service or SLO risk> | <dashboards> | ... |
| T04 | PROVISIONAL | <credible severe impact with missing telemetry> | <reports> | ... |

- Policy reference and last review:
- Denominator, time window, region/cohort selection:
- Exceptions and ambiguity resolution:

## Activation authority and escalation
- Who may raise a concern:
- Who may declare major mode and severity:
- Primary/secondary duty IC contacts by role:
- When authority is unavailable:
- How to avoid duplicate incident bridges:

## First response
- Incident ID/document and war-room link:
- IC / TL / Scribe / Comms / Verification:
- Initial scope, user impact and evidence references:
- Known unknowns / sensitive evidence handling:
- Mitigation options, risk, owner, authorization:

## Reassessment
- Next impact/severity review and owner:
- Stakeholder update cadence:
- Evidence for continuing, upgrading or de-escalating:
- Recovery verification (SLI, synthetic, business, backlog, data):

## Closure and follow-up
- De-escalation authority and decision fields:
- Incident resolved criteria:
- Remaining business/security unknowns and owner:
- Evidence retention, postmortem and action items:
~~~

Fields in the runbook must point to **real metrics, policies, and teams** for the service—never fill in fake production thresholds. Test the runbook in drills to confirm responders can open the right dashboards, pagers, and tickets even when primary observability infra struggles.

### 15.2. What Needs Review When Thresholds Change?

If traffic grows severalfold or architecture shifts from single-region to multi-region, a static error threshold may become insensitive or overly noisy. SLO/runbook owners should:

1. Re-evaluate baselines and error budgets per journey.
2. Verify queries include accurate route/version/cohort labels and valid denominators.
3. Review past missed incidents or overly frequent activations.
4. Discuss critical periods and data consequences with business owners.
5. Update thresholds through the approval workflow, recording version and effective date.
6. Drill a traffic-drop case, a single-tenant total-failure case, and a monitoring-outage case.
7. Update on-call training, not just dashboards.

Never tune thresholds merely to "reduce major incident counts" if doing so makes on-call reluctant to raise alarms on real risk.

## 16. Drills and Evaluating Decision Quality

### 16.1. Tabletop Exercise Model

A simulation drill can assign IC, Scribe, Technical Lead, Verification, Communications, and observer roles. The facilitator injects updates over time; participants do not know the root cause initially.

~~~text
Inject A, 00:00:
  Login synthetic fails in region sg; error-rate dashboard has no data yet.
  Support reports users cannot access the app.

Inject B, 00:05:
  Shared identity service shows rising timeouts across three applications.
  Backup capacity is dropping; overall 5xx still unknown.

Inject C, 00:10:
  An engineer proposes restarting the cluster; Security warns session tokens appear in logs.
  No proof restart will help.

Inject D, 00:20:
  Traffic shifts across regions; sg 5xx drops near 0,
  but overall login business success has not recovered.

Inject E, 00:30:
  Multi-region synthetics start passing. Queue still has backlog.
  Someone suggests closing the incident because "the dashboard is green."
~~~

Require participants at each inject to answer **activate or not, confidence level, owner, next verification step, and reassessment conditions**.

### 16.2. Evaluation Rubric for a Drill

| Capability | What to Observe |
| --- | --- |
| **Detection and escalation** | Do recipients know how to raise the alarm and follow the right contact route? |
| **Evidence-based activation** | Are triggers and risks stated rather than "it feels serious"? |
| **Decision speed** | Did they avoid waiting for RCA before paging the IC? |
| **Role assignment** | Are owners set for decisions, technical lead, scribe, verification, communications? |
| **Impact measurement** | Did they use business success, synthetics, volume, segmentation, and scope? |
| **Operational safety** | Did they assess restart/failover risks and authority before acting? |
| **Communications** | Were statements accurate on impact, uncertainty, and update schedule? |
| **Reassessment** | Did severity/mode adjust on new evidence and get logged? |
| **De-escalation** | Did they verify destination traffic, backlog, data, and user journeys? |
| **Postmortem** | Are action items clear with owners, evidence, and acceptance criteria? |

Do not grade a team as "failed" for provisionally activating on an issue that turned out minor, if the decision was **reasonable given the information available at the time** and they de-escalated properly. Drills aim to strengthen detection and coordination, not create a culture afraid of raising alarms.

## 17. Practice Exercises: Choosing When to Activate

### 17.1. Exercise A — Login Failures with Incomplete Telemetry

Suppose a shared identity service supports an e-commerce platform. **Fictional** timeline:

~~~text
09:00 UTC | Monitoring: /login 5xx rate rises in sg while request count drops.
09:02 UTC | Support: 12 customers report inability to log in.
09:03 UTC | Synthetic sg fails 3 consecutive checks.
09:04 UTC | Monitoring eu shows no errors; unknown if eu traffic is shifted.
09:06 UTC | Identity dependency timeouts appear in logs of 2 services.
09:07 UTC | Primary IC has not acked; secondary is being paged.
09:08 UTC | One team proposes rolling out a new config to fix the error.
09:09 UTC | Business owner notes this is a peak login window.
~~~

Tasks:

1. State at least **three reasons** for or against activating major mode; separate observations from unknowns.
2. Apply hard/soft/provisional framing under a hypothetical policy lacking a concrete threshold. Can you arbitrarily assign `SEV-1`?
3. Draft the proposed decision naming the required locking authority, expected Evidence IDs, priority, and review timestamp.
4. Identify **safe steps** while awaiting the IC, and what must wait for owners/approvals.
5. Draft a brief internal update without asserting root cause.
6. List user recovery verification checks after config/traffic changes without relying solely on 5xx.

**Hint:** Rising 5xx, failing login synthetics, and a shared dependency justify **urgent escalation**. With unclear scope and dropping request counts, propose **provisional activation** per process rather than assigning severity arbitrarily. Verify traffic, business login success, region/cohort scope, independent synthetics, and dependency health. Do not permit unevaluated config changes simply because on-call wants to try something.

### 17.2. Exercise B — Matching Against the Hypothetical Criteria Matrix

The hypothetical organization uses T1/T2/T3 from Section 5.2. Analyze four cases:

| Case | Facts | Question |
| --- | --- | --- |
| **B1** | Checkout sg 24% 5xx on 500 requests/5 min; metric scope verified | Is T1 met? |
| **B2** | Checkout sg 30% 5xx but only 20 requests/5 min; synthetics pass | Is T1 met? Should triage stop? |
| **B3** | Credible report of double-charged transaction; request count unknown | How should T3 respond? |
| **B4** | Monitoring shows 0% 5xx as checkout RPS drops near 0; synthetics fail at two probes; business completion drops | Why can a "green" dashboard be wrong? |

**Suggested Answers:**

- **B1:** Hypothetical T1 is met because 24% ≥ 20% and 500 ≥ 200 within the 5-minute window. If policy designates T1 as a hard trigger, authorized role activates without waiting for root cause.
- **B2:** T1 is **not** met because the denominator is below 200. That does not prove safety: check critical customers, cohorts, and other sources. With passing synthetics and small impact, continue normal triage per policy with a review time.
- **B3:** Escalate immediately under risk trigger T3 to IC/Payments SME, safeguard data, and evaluate major mode based on risk without waiting for large request volume. Do not confirm double settlement from a single report alone.
- **B4:** Traffic loss distorts error percentages. Check synthetics, business success, traffic origin/destination, and gateway health; this can strongly justify major mode based on user journey despite low aggregate error rates.

A strong answer distinguishes **"failed to match one trigger"** from **"no other reason to activate."**

### 17.3. Exercise C — Drafting Declaration and Handoff

Suppose after provisional activation, the team discovers most checkout traffic had shifted to a backup region and service begins recovering. Draft:

- A 6–10 field declaration with Incident ID, trigger, known facts, unknowns, policy severity, owners, and review/update times.
- A separate mitigation decision noting approver, action owner, scope, data risk, and verification.
- A decision **not to de-escalate yet** even though source 5xx reached 0, because destination traffic/backlog are unverified.
- A post-de-escalation handoff covering open unknowns, postmortem owner, retention risks, and next update.

Do not mark "de-escalated" until the exercise source confirms IC decision; use `PROPOSED` if it is only a proposal.

### 17.4. Self-Grading Criteria

Your work passes if you:

1. Do not equate a single alert or deployment event with a major incident.
2. Identify which service/journey/customers are impacted and with what confidence.
3. Pair technical thresholds with denominator/time range/scope and at least one user/business impact source.
4. Escalate early on incomplete data when credible risk exists.
5. Distinguish who raises the alarm, who locks activation, and who owns production actions.
6. Maintain one canonical incident document, decision/action/evidence IDs, and UTC timeline.
7. Never use major mode to bypass security procedures or perform risky data mutations.
8. Include reassessment checkpoints, comms cadence, and real user verification.
9. Base de-escalation on verified recovery and managed risks, not just a successful job.
10. Document unknowns and follow-ups for a blameless postmortem.

## 18. Common Pitfalls and Final Checklist

### 18.1. Common Pitfalls

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Waiting for root cause before declaring | Prolonged impact, no IC coordination | Activate on impact/credible risk; investigate RCA afterward |
| Watching error rate while ignoring request volume | Percentages noisy from small denominator or traffic drop | Query request counts, business success, and segmentation |
| "One red service means the whole system is dead" | Exaggerated scope, wrong priorities | Identify actual critical journeys/regions/tenants |
| "Only 1 tenant, so not major" | Neglects critical customer and SLA commitments | Check business criticality, contracts, remediation options |
| One rigid threshold for every service | Misses domain-specific failure modes | Design per-journey policies and risk triggers |
| Activating because CEO asked without logging impact | Inconsistent decisions, noise | Log evidence-backed rationale and authority |
| Hesitating to raise alarm over past false positives | Misses credible high risks | Foster responsible escalation culture, tune thresholds |
| Activating without IC/Scribe | Ticket label changes while coordination stays chaotic | First-response roles, source of truth, cadence |
| Two teams open two war rooms for one dependency | Conflicting orders, fragmented facts | Single incident ID/merge and clear role assignments |
| Overwriting old severity without history | Cannot reconstruct decisions made at the time | Decision log with timestamp, reason, and source |
| Confusing deploy complete with runtime effective | Wrong timing and root cause conclusions | Record version/digest/actual serving traffic |
| Calling "0 errors" after regional traffic shift | False recovery claim | Verify destination traffic, synthetics, and business flows |
| Focusing only on 5xx, ignoring duplicate transactions/backlog | Service looks green while data debt accumulates | Data SME, reconciliation, closure criteria |
| Major activation = skipping approvals | Secondary outage or data corruption risk | Authorized actions, stop triggers, verification |
| Announcing "release caused it" from correlation alone | Misleading comms, biased postmortem | Separate observations, hypotheses, and conclusions |
| Pasting raw PII/secrets into war room due to "urgency" | Data/credential exposure | Restricted evidence refs, sanitized summaries |
| De-escalating as soon as alert clears | End-to-end recovery unverified | SLIs + traffic + synthetics + backlog + risks |
| Keeping major mode indefinitely without criteria | Fatigue, reduced capacity for other incidents | Review cadence, owner-driven de-escalation |
| Closing incident upon de-escalation without handoff | Orphaned unknowns, lost evidence | Handoff, postmortem, retention, operational ticket |
| Blaming someone for a reasonable alarm that turned out wrong | Encourages hiding risks | Judge decisions by information available at the time |

### 18.2. Checklist When Considering Activation

- **Service/journey:** Is the failing system critical at this time?
- **Users:** Is there evidence from SLIs, synthetics, business outcomes, or customer reports?
- **Scope:** Which regions, tenants, cohorts, routes, and dependencies are known vs. unknown?
- **Denominator:** Are numerator/denominator, traffic, and baseline present to interpret thresholds?
- **Data:** Is there data loss/duplication/corruption or security exposure needing instant escalation?
- **Spread:** Are there signs of cascade, lost redundancy, or multi-service impact?
- **Coordination:** Are IC and multiple owners needed to act safely without conflicting changes?
- **Thresholds:** Which hard/soft triggers apply per current policy? If data is missing, is there a provisional path?
- **Authority:** Who holds locking authority, and what is the backup/escalation path if unresponsive?
- **Evidence:** Which alert/source/query/UTC, confidence, and unknowns must be logged?
- **Activation:** Are Incident ID, IC, Technical Lead, Scribe, Comms, and Verification Owner assigned?
- **Communications:** Are update checkpoints and accurate messaging set without inventing ETAs/root causes?
- **Safety:** Do mitigations assess data, privacy, authority, and rollback/failover preconditions?
- **Review:** When and on what evidence will severity or major mode be upgraded/downgraded?
- **De-escalation:** Is recovery proven end-to-end across source/destination traffic, backlog, and residual risk?
- **Postmortem:** Are decision history, unknowns, owners, evidence, and runbook improvements handed off?

**Takeaway:** *Major incident* does not mean "must know the exact root cause" or "open a war room for every red alert." Major-incident response mode activates when **confirmed impact or credible risk** meets organizational criteria, or when urgent coordination is required to reduce harm safely. Sound decisions pair SLIs with user signals, scope, confidence, and authority; activate promptly, reassess on evidence, preserve safety controls and permissions, and de-escalate only after verified recovery. That is the foundation for effective Incident Command, clear communication, blameless postmortems, and continuous improvement of runbooks and drills.
