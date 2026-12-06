# Building Response Policies and Incident Declaration Criteria

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

A high-CPU alert may clear on its own after a few minutes. However, a sharp drop in successful payments during a sales event, signs of inconsistent order data, or an authentication service failing to issue customer sessions requires an immediate, coordinated response. If each on-call responder decides by gut feel when something "is an incident", the engineering team may be slow to mobilize help, miss communications, or conversely trigger major alarms for every minor event.

An **incident response policy** is an organizationally approved set of rules defining **when to activate the incident workflow, who may declare and triage severity, which roles are mobilized, how communication works, required authorities, recovery criteria, and how to learn from incidents**. The policy must be clear enough for responders to act before knowing root cause, yet flexible enough to adapt as new evidence emerges.

This lesson focuses on **designing and applying** policy in a DevOps/SRE service context. Detection, impact triage, Incident Command organization, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, and runbook improvements all rely on clear decision points established during preparation.

**After this lesson, learners will be able to:**

1. Distinguish alerts, anomalies, incidents, and the act of **incident declaration**.
2. Set activation criteria based on user/business impact, data risk, and technical signals with transparent thresholds.
3. Build a reference severity matrix with mechanisms for handling uncertainty and severity changes over time.
4. Define declaration authority, coordination authority, on-call routes, escalation, and Incident Commander (IC) responsibilities.
5. Specify communication cadences, emergency-change authority boundaries, and incident recovery and closure criteria.
6. Apply policy in realistic scenarios, record verifiable decisions, and run drills to improve.

## 1. What Questions Does the Policy Answer?

During an on-call shift, a newcomer must be able to find answers to the following questions in **one easily searchable policy document**:

| Question | Required policy content |
| --- | --- |
| Is this an incident that must be declared? | Scope definition, quantitative and qualitative activation conditions |
| Do we need to know the exact cause before declaring? | Decision rules when evidence is incomplete; provisional declaration |
| What is the severity level? | Severity matrix based on ongoing impact, not service name alone |
| Who is permitted to declare and adjust severity? | Authority of on-call responders, IC, duty manager, and fallback mechanisms |
| If nobody responds, who remains accountable? | Primary/backup on-call, time limits, and escalation paths |
| Who commands, who investigates, and who communicates? | Roles, delegation principles, and decision authority |
| When must customers or stakeholders be informed? | Activation thresholds, approvers, channels, and update cadence |
| When can severity be downgraded or the incident closed? | End-to-end recovery evidence conditions and remaining work |
| What happens after closure? | Timeline archival, blameless postmortem, and improvement tracking |

Policy provides **shared decision rules and accountability**. Runbooks provide **step-by-step operational instructions** for a failure mode or service. Dashboards, alert rules, the service catalog, and on-call schedules supply the data to execute policy. Link these pieces together without copying volatile information into conflicting sources.

### 1.1. Distinguishing Key Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Signal / Alert** | A monitoring condition crossing a threshold or detected anomalous behavior | 5xx rate exceeds threshold for 5 minutes |
| **Event / Anomaly** | An observable change, potentially normal or warranting investigation | Sudden traffic spike from a marketing campaign |
| **Incident** | A disruption, degradation, or meaningful risk to service delivery, data, or operational obligations | Users cannot place orders; payment data is inconsistent |
| **Incident declaration** | The formal act of activating coordination, logging, and communication workflows per policy | Open an incident, assign an IC, and notify relevant teams |
| **Severity** | Impact/urgency tier of an ongoing incident per organizational criteria | SEV-1, SEV-2, SEV-3 |
| **Priority** | Ordering of work or tickets; may relate to but does not equal severity | P1 in a backlog may not be an active ongoing incident |
| **Major incident** | Large incident class requiring special coordination, communication, or approval workflows | Multi-region outage disrupting a core function |
| **Mitigated / Recovered / Resolved** | Impact reduced / recovery criteria met / incident management closure conditions satisfied | Rollback reduced errors, journey tests pass, timeline closed after verification |

**An alert is not automatically an incident.** Conversely, **an incident can exist before any monitoring alert fires**, such as customers reporting they were charged without receiving an order. Never require knowing root cause before declaring; that delays coordination when it is needed most.

### 1.2. Service Criticality and Severity Are Two Separate Axes

**Service criticality** describes how important a service is in order to determine upfront preparation investments: monitoring depth, on-call coverage, RTO/RPO, runbooks, and drills. **Incident severity** reflects impact, risk, and urgency **at the time of the incident**.

For example, a payment service may be rated C1, yet a failure affecting only a synthetic test account unrepresentative of real traffic may not require declaring a SEV-1. Meanwhile, a C2 reporting service losing the ability to export data before a legal filing deadline can become a severe incident. Policy must allow assessment based on **users, scope, duration, and actual consequences**.

## 2. Principles for Designing a Workable Policy

1. **Prioritize impact and correctness:** User journey completion, safety, and data integrity matter more than red node counts or high CPU.
2. **Decide early when risk is high:** When credible evidence indicates significant risk despite incomplete verification, allow provisional declaration and adjust later.
3. **One clear coordination lead:** Major incidents must have a designated IC; delegation does not block engineers from executing pre-authorized emergency mitigations.
4. **Delegate authority close to detection:** Responders who detect an issue must have a fast path to activate the process without waiting through multiple approval layers.
5. **Ground in timestamped evidence:** Every triage, downgrade, communication, and closure decision requires verifiable rationale.
6. **Safety over speed when risk is high:** Never bypass security, data integrity, or operational controls simply because an incident is active; policy must specify appropriate emergency approvals.
7. **Clear communication cadence:** Even before conclusions exist, share what is known, what is unknown, impact, and the next update time.
8. **Blameless:** Examine how systems, workflows, and signals led to decisions; document real conditions rather than blaming individuals.
9. **Testable:** Every key step must work in tabletops, game days, or simulated scenarios; new on-call responders must be able to read and follow it.

Do not simply copy another organization's policy template. Rules must fit on-call team size, support hours, customer commitments, data characteristics, and organizational risk tolerance.

## 3. Defining Policy Scope and Inputs

### 3.1. Service, User, and Environment Scope

Before setting thresholds, define:

- **Managed services:** Production services, shared platforms, external vendor integrations, and data pipelines impacting business outcomes.
- **Affected users:** Customers, partners, internal staff, external API callers, or consumers of exported data.
- **Environments:** Production is primary; staging/pre-production may also trigger incident workflows if it breaks production recovery capability, blocks emergency releases, or holds protected data.
- **Regions and cohorts:** Region, tenant, payment method, customer tier, app version, and sensitive time windows.
- **Accountability boundaries:** Third-party services still require an internal owner to coordinate; incidents showing security or privacy signs must trigger dedicated channels per separate policy.

The service catalog and journey/dependency maps help determine **owners, affected users, mandatory paths, and shared dependencies**. Where maps are incomplete, policy must handle unclear ownership: the initial responder retains coordination responsibility until a receiving party formally confirms handoff.

### 3.2. Classifying Detection Sources

| Source | Typical signals | Fast verification method |
| --- | --- | --- |
| **Journey SLI monitoring** | Checkout completion rate drops; end-to-end latency exceeds target | Cross-check segments, traffic volume, client/server errors |
| **Dependency alerts** | Payment provider timeouts; DB commit errors; rising queue age | Check upstreams, start time, propagation scope |
| **Synthetic / canary tests** | Login or checkout checks fail | Verify representativeness, avoid real-transaction side effects |
| **Customer support** | Multiple complaints of inability to enter app or double charges | Group reports by symptom, timestamp, and customer cohort |
| **Partners / vendors** | Vendor reports regional outage or overload | Determine internal traffic using that vendor |
| **Security / data integrity** | Suspected leak, accidental deletion, corrupted writes, access-control failure | Trigger specialized escalation path, preserve evidence |
| **Deployment changes** | Rollout or new config correlates with rising errors | Compare before/after, quantify impact, check rollback readiness |

A component-level signal is only **initial evidence**. For instance, a queue depth of 10,000 messages might be normal if consumers drain it within deadlines; queue age exceeding delivery commitments reflects user impact far better.

## 4. Establishing Incident Declaration Criteria

Good policies combine **explicit triggers**, **impact-based assessment**, and **fallback rules when data is missing**. The numeric thresholds below are **design examples for a hypothetical system**, not universal thresholds or industry-standard SLAs.

### 4.1. Conditions Requiring Immediate Activation

These conditions should not wait for a standard observation window:

| Situation | Why activate immediately | First action |
| --- | --- | --- |
| Core journey completely down or severely degraded across a substantial scope | Impact is active and may escalate rapidly | Declare incident, page owners, and assess severity |
| Suspected data corruption, loss, or duplicate payment charges | Consequences can spread and are hard to reverse | Activate coordination and specialized data team; preserve evidence |
| Signs of security breach, data exposure, or broken access controls | Customer, legal, and security risk | Notify security/privacy per dedicated process and coordinate service incident |
| Total loss of a critical shared dependency | Many services may be impacted even before simultaneous alerts fire | Mobilize platform owner, inspect blast radius |
| Rapidly worsening failure risking widespread impact | Delaying verification increases damage | Declare provisionally if reasonable, verify in real time |
| Imminent breach of a critical time-bound obligation | Hard to compensate once processing/reconciliation deadlines pass | Page business owner and IC if multi-team coordination is needed |

The common thread is **major consequences or hard-to-reverse risk**. Do not wait for "three consecutive alerts" when facing suspected data loss or obvious disruption of a core journey.

### 4.2. Commonly Used Quantitative Criteria

| Metric | Example review trigger condition | What must be verified |
| --- | --- | --- |
| **Journey completion rate** | Valid checkout succeeds below 90% over 5 minutes with sufficient traffic | Valid denominator, excluding legitimate declines, user segments, and trend |
| **Error rate** | HTTP 5xx from critical API above 10% of valid requests over 5 minutes | Do errors truly block user outcomes, or do retries mask them? |
| **Latency** | p95 latency exceeds 3x baseline over 10 minutes | Does it break deadlines, client timeouts, or user experience? |
| **Async processing** | Oldest waiting message age exceeds delivery SLA for critical task | Does backlog cause lost or delayed business outcomes? |
| **Geographic scope** | A region cannot serve routed traffic | Is failover actually working and safe? |
| **Data correctness** | Any credible sign of duplicate payments or inconsistent order persistence | How many records are involved and what is actual transaction state? |

Values like 90%, 5 minutes, 10%, and 3x are **examples only**; real thresholds must reflect SLOs, traffic levels, seasonality, error budgets, and the cost of delayed activation. Multiple windows can balance noise against response speed. However, **never let a rigid window stop an on-call responder from declaring when impact is already obvious**.

### 4.3. Combining Qualitative and Quantitative Conditions

Some incidents never generate a high error percentage: miscalculated financial transactions for a small customer subset, dropped partner webhooks, or a month-end batch failure. Alongside alert thresholds, policy should include:

- Evidence from customers/partners showing **wrong business outcomes**.
- Impact on **data, security, or safety** despite low failing request counts.
- Risk of a critical dependency **causing cascading failures**.
- Incidents **lacking complete metrics** whose impact is confirmed by two independent sources or credible evidence.
- Cases with **unclear ownership** requiring multi-team mobilization.

If data is incomplete, open a **provisional incident** clearly marked "verifying scope and severity". The declarer does not need to prove a causal hypothesis; they need to state **which signs make waiting risky**.

### 4.4. Cases Not Requiring Immediate Declaration

Certain situations may continue as alerts or tickets if **user impact is negligible, there is no data/safety risk, an owner is already handling it, and emergency coordination is unnecessary**:

- Brief CPU spikes while journey SLIs and latency remain normal with no exhaustion trend;
- a single synthetic test failure caused by the test runner itself, cross-checked via independent signals;
- non-production environment errors that do not impact production, recovery capability, or data protection duties;
- expected background backlog spikes during scheduled processing that stay within committed deadlines.

**Not declaring** is still a decision worth recording: who evaluated, timestamp, observed data, rationale, and re-evaluation threshold. If new signals appear or thresholds are crossed, re-evaluate immediately. Policy must never incentivize "fewer declared incidents" as a performance goal, as that encourages under-reporting.

## 5. Impact-Based Severity Matrix

Organizations may choose other names such as P0/P1 or Major/Minor, but must clarify **label meanings and required actions**. The three-tier matrix below is an example for training.

| Criterion | **SEV-1 — Critical** | **SEV-2 — Major** | **SEV-3 — Limited** |
| --- | --- | --- | --- |
| User impact | Core journey stopped or widely degraded, high risk of rapid escalation | Significant portion of users or key functionality degraded | Small, localized impact with a verified workaround |
| Data, safety, security | Significant data loss/corruption or high risk requiring emergency activation | Controllable risk requiring rapid coordination and verification | No evidence of severe risk; continued monitoring required |
| Mitigability | No reliable fallback or fallback insufficient | Interim workaround exists, impact persists | Remediation path handled by a single team |
| Coordination | Activate major incident, assign IC and required roles | Assign coordination proportional to impact; expand teams if needed | On-call owner manages, can escalate if it spreads |
| Communication | Urgent internal; assess customer/partner notification duties immediately | Update affected parties per organizational rules | Internal log or targeted notice |
| Tracking | Continuous during acute phase; explicit update cadence | Cadence matching impact | Committed ticket/tracking schedule |

**Severity is not a pure formula from one metric.** Consider simultaneously:

1. **Magnitude of impact:** How many users, transactions, services, regions, or VIP customers are affected?
2. **Type of impact:** Slowness, unavailability, wrong data, safety breach, disrupted mandatory workflow?
3. **Duration and trend:** How long has it lasted, is it improving or spreading, is a business deadline near?
4. **Mitigation availability:** Is there a tested, safe fallback?
5. **Certainty level:** Are metrics accurate, or are there major blind spots?

For example, **5% failing transactions** can be SEV-1 if they are legal filings that cannot be recovered after a few-minute deadline; **30% errors** may need analysis to check whether they are invalid bot requests or synthetic probes. Never downgrade severity merely because "we haven't found the cause yet".

### 5.1. Classification Rules Under Uncertainty

**Pick a reasonable provisional tier to mobilize the right people**, labeling confidence level and a mandatory re-evaluation time. When severe signals appear credible and delay carries high cost, **bias toward activating** and adjust later. If a major function faces high risk without actual impact yet, a **precautionary coordination** mode can be used rather than asserting active disruption, depending on policy.

**Escalate** when blast radius widens, duration exceeds expectations, fallback fails, or data risk emerges. **Downgrade** when sustained evidence shows impact has dropped and risks are controlled, after the IC records rationale and notifies involved teams. Upgrades/downgrades must not erase prior severity history.

### 5.2. Declaration, Triage, and Closure Are Three Distinct Decisions

- **Declaration:** Activating the response process due to meaningful impact or risk.
- **Severity triage:** Setting coordination and communication intensity based on current impact; may change over time.
- **Incident closure:** Confirming recovery conditions and notification duties are met, and remaining items have owners.

An incident may be declared at SEV-2, upgraded to SEV-1 within minutes, reduced to SEV-2 after rollback for monitoring, and then closed once transaction and data checks finish. Do not force stepping down to SEV-3 as mandatory bureaucracy before closure unless organizational policy requires it.

## 6. Declaration Decision Workflow

A concise decision tree keeps responders from waiting for permission under pressure.

~~~mermaid
flowchart TD
    A["Receive signal or report"] --> B{"Credible evidence of major data, security, safety risk or widespread outage?"}
    B -->|"Yes / credible"| C["Declare incident immediately; page specialized paths as appropriate"]
    B -->|"Unclear"| D["Quickly verify user impact and trend"]
    D --> E{"Impact criteria met or urgent coordination needed?"}
    E -->|"Yes"| C
    E -->|"Not yet"| F{"Missing data, yet delay risks major consequences?"}
    F -->|"Yes"| G["Declare provisionally and set re-evaluation checkpoint"]
    F -->|"No"| H["Monitor / handle as alert or ticket with owner and review threshold"]
    C --> I["Record incident ID, initial severity, owner/IC, impact, and update channel"]
    G --> I
    I --> J["Coordinate, investigate, mitigate, communicate"]
    J --> K["Re-evaluate severity and verify recovery"]
    H --> L["If new impact appears, return to assessment"]
    L --> D
~~~

### 6.1. First-Minutes Decision Checklist

1. **What do I know for sure?** Signal, source, timestamp, environment, service, or journey.
2. **Who is affected?** Users, customers, partners, functions, regions, data, or production operations.
3. **Is there a major un-delayable risk?** Data loss/corruption, wrong access permissions, money, safety, or cascading failure.
4. **What does policy say?** Do quantitative/qualitative triggers apply; are observation windows waived for emergencies?
5. **Am I authorized to declare?** If not, who is the backup and provisional activation mechanism?
6. **Who coordinates and who investigates?** Designate primary owner, IC per tier; contact downstreams/upstreams.
7. **What must I record before diving deeper?** Start time, impact, initial severity, certainty level, and next update time.

To prevent prolonged waiting, policy should include a **time limit for initial verification** suited to the system and a "declare first, update details later" right. A window of **a few minutes** works well in drills; the exact number is an organizational choice, not a universal standard.

### 6.2. When Someone Declares by Mistake

An incident opened early and then downgraded/closed as a false alarm is an **opportunity to improve signals and workflows**. Policy must never punish responders for declaring in good faith with available information. Record the rationale, how the false positive was detected, and refine alert rules. Conversely, if incidents are repeatedly declared due to vague definitions, fix thresholds, verification conditions, and training rather than telling responders to "be more careful".

## 7. Authority and Responsibilities Upon Activation

Policy must explicitly distinguish **declaration authority**, **coordination authority**, **technical execution authority**, and **communication approval authority**. These are separate powers.

| Role | Responsibilities during an incident | Authority to clarify in policy |
| --- | --- | --- |
| **Detector / first on-call** | Verify signal, preserve initial facts, activate workflow, page right owners | Under which criteria they can declare and provisionally activate |
| **Incident Commander (IC)** | Maintain shared situational awareness, assign roles, set recovery goals, track time, decide coordination escalations | Assign roles, adjust severity, set update cadence per policy |
| **Technical Lead / Operations Lead** | Investigate and select technical measures, coordinate changes and post-change checks | Which actions are pre-authorized; which require approval |
| **Communications Lead** | Draft and distribute verified updates internally/externally per authority | Channels, cadence, who approves external notices |
| **Scribe / Timeline Keeper** | Record timestamps, hypotheses, evidence, changes, and decisions | Access to ticket/timeline; which data needs protection |
| **Service Owner / Team On-call** | Accountable for service operability, execute within ownership scope | Rollback/failover rights, on-call routes, and backup paths |
| **Product / Business Owner** | Confirm impact and business deadlines, support service trade-off decisions | Authority to accept business risk, user prioritization |
| **Security / Privacy / Legal (as needed)** | Handle security/data risk and notification duties per specialized policy | Activation conditions, access restrictions, and private channels |

For small single-team incidents, one person may hold multiple roles. When an incident crosses teams or demands continuous communication, **separate the IC role from hands-on operators** so engineers are not interrupted during investigation. Policy must designate an **IC backup** if the IC ends shift or becomes unreachable.

### 7.1. Example Authority Allocation

| Decision | Who may initiate | Example final accountable party | Notes |
| --- | --- | --- | --- |
| Declare incident per published triggers | First on-call, owner | IC or delegated duty authority | No waiting for management when emergency criteria are clear |
| Select / change severity | On-call, Technical Lead proposes | IC or delegated authority | Record facts, timestamp, and rationale |
| Safe release rollback per runbook | Technical Lead / owner | Defined change approver | IC coordinates impact, not automatically holding technical rights |
| Isolate or reroute traffic altering data risk | Technical Lead proposes | Authorized operations/change approver | Check failover, consistency, and rollback plan |
| Send external communication | Communications Lead drafts | Approver per comms policy | Avoid leaking sensitive data or speculating cause |
| Verify recovery and close incident | Technical Lead provides evidence | IC / policy-accountable owner | Check journeys, data, and remaining work |

This table **illustrates delegation** and must be approved by the organization. Never treat the "IC" label as blanket permission to bypass infrastructure controls, skip payment safeguards, or override data-safety policies.

### 7.2. On-Call Routes and Escalation

An actionable policy must resolve to an **active on-call schedule**, an acknowledgement channel, and non-response handling. Example configuration for a service requiring 24/7 emergency support:

1. Primary on-call is paged when an alert fires or the first responder declares an incident.
2. If unacknowledged after **5 minutes**, the system pages the backup route.
3. If still unacknowledged after another **5 minutes**, escalate to the duty manager / coordination team.
4. Once picked up, the initial responder performs an **explicit handoff** of context and responsibility rather than silently dropping off.

The **5 + 5 minute timings are examples only**. For non-24/7 services, document **support hours, after-hours activation conditions, emergency handling paths, and contact responsibilities**. An unmonitored group chat or shared email alias is not automatically a reliable paging channel.

## 8. From Declaration to Operating Incident Command

The immediate goal after declaration is creating **one official coordination point** for investigation, mitigation, communication, and subsequent decisions.

### 8.1. Minimum Sequence

~~~mermaid
sequenceDiagram
    participant O as On-call
    participant I as Incident Commander
    participant T as Technical Lead
    participant C as Communications
    O->>I: Declare / hand off incident ID and initial impact
    I->>T: Assign investigation and mitigation proposals
    I->>C: Assign initial status update
    T-->>I: Hypotheses, evidence, operational risks
    I->>I: Assess severity and recovery priorities
    C-->>I: Verified status and update cadence
    T-->>I: Mitigation outcome and journey verification
    I->>C: Update status and remaining backlog items
    I->>O: Confirm recovery criteria, hand off monitoring
~~~

The diagram depicts **roles and coordination points**, not a requirement for four distinct individuals in every incident. For multi-team incidents, the IC should set a crisp operational goal like "safely restore prepaid order creation" and assign **one owner per work item**, avoiding multiple people independently changing related configs at once.

### 8.2. Phases and Decision Points

| Phase | Decisions and input evidence | Output |
| --- | --- | --- |
| **Detect / Triage** | Signals, impact, reliability, spread potential | Recommendation to declare or keep monitoring |
| **Declare** | Trigger criteria and declarer authority | Incident ID, initial severity, timestamp, coordination channel |
| **Mobilize** | Services, dependencies, roles, and access bounds | IC, technical owner, comms, supporting routes |
| **Investigate** | Telemetry, recent changes, customer symptoms | Testable hypotheses and confidence levels |
| **Mitigate** | Impact level, runbook actions, data risk | Controlled impact reduction with recorded decisions |
| **Recover / Verify** | User SLIs, synthetic checks, backlogs, data | Evidence of stable state and remaining issues |
| **Resolve / Close** | Closure criteria, owners for remaining work, final notice | Closure timestamp and post-incident scope |
| **Learn** | Timeline, missing signals, workflow bottlenecks | Blameless postmortem, owned/dated action items |

**Never wait for full root-cause investigation before mitigating** if an approved safe measure exists. However, actions risking duplicate transactions, data deletion, or expanded access must follow defined review and approval workflows.

### 8.3. Timestamps to Record Separately

In the timeline, distinguish:

- **First impact:** Earliest timestamp with evidence that users began experiencing impact.
- **Detected at:** When the team or system detected the issue.
- **Declared at:** When the incident workflow was formally activated; may be later than first impact.
- **Mitigation started / effective:** When mitigation began and when impact visibly dropped with evidence.
- **Recovered at:** When recovery criteria were met.
- **Resolved / Closed at:** When formal closure occurred per policy.

Never backfill timestamps from memory or assume they are all identical. For late-detected incidents, mark **estimated** along with the evidence source. Separating timestamps reveals why alerts were slow, why declaration took time, or why mitigations underperformed.

## 9. What Must an Incident Declaration Record Capture?

So latecomers catch up quickly, create a minimum record upon declaration:

| Field | Requirement |
| --- | --- |
| **incident_id** | Unique ID linked to official channel/ticket |
| **declared_at** | Timestamp with timezone, declarer |
| **trigger / evidence** | Signal or report sufficient to justify activation |
| **affected_services / journeys** | Known services, journeys, user segments, regions; mark areas still under verification |
| **severity / confidence** | Provisional tier, basis, and assessment confidence |
| **IC / technical_owner** | Confirmed coordinator and investigation lead |
| **channels** | Internal coordination channel, dashboard/runbook links, and public status if any |
| **current_impact** | Observed impact, separating hypotheses from facts |
| **next_update_at** | Next update timestamp per committed cadence |
| **actions / decisions** | Active work, assignees, timestamps, and risks to monitor |

### Sample Initial Declaration

> **INC-2026-042 — SEV-2 (provisional)**, declared at 09:08 ICT. Since approximately 09:03, prepaid order completion rate has dropped in Region A; verifying impact by payment provider. Checkout and Payment Adapter have been paged; IC is assigned. Root cause not yet confirmed. Current priority: identify transactions with unknown status and mitigate impact without double charging. Next update at 09:23 ICT.

This sample message **does not require knowing root cause**. It states what is verified and what is missing, names a coordinator, sets a concrete goal, and commits to an update time. In live systems, sensitive transaction or personal details must stay in appropriately restricted channels rather than broad announcements.

## 10. Emergency Communication Policy

Communication is not a final step done after "everything is fixed". Affected stakeholders need to know **what is broken, verified scale, safe workarounds if any, and when the next update arrives**.

### 10.1. Audiences and Channels

| Audience | Core content | Responsibility / channel |
| --- | --- | --- |
| **Response team** | Immediate status, hypotheses, operational commands, evidence, and owners | Incident channel and shared timeline coordinated by IC |
| **Leadership / duty manager** | Impact level, risks, decisions needing support | Concise summary scaled by severity and cadence |
| **Customer support / business** | Affected functions, guidance for handling reports, unverified items | Internal channel with clear source updates |
| **Customers / partners** | Affected experience, estimated start time, safety guidance, next update | Status page, email, or approved channel |
| **Security / privacy / legal** | Evidence and specialized duties, data scope, detection time | Access-restricted channel per relevant policy |

Policy must state **who approves external notices**, independent of whether an engineer has technical login access to the status page. For security or data incidents, coordinate with specialized teams to fulfill applicable notification duties without exposing investigation details.

### 10.2. Example Update Cadences

In a hypothetical organization, you might define:

- **SEV-1:** Initial notice right after declaration, frequent internal updates, and external status on a published schedule, e.g., every 15–30 minutes during the acute phase.
- **SEV-2:** Updates matching situation and key milestones, e.g., every 30–60 minutes.
- **SEV-3:** Inform stakeholders as needed, log progress in the ticket.

These are **design examples**, not universal standards. Real cadences must reflect contracts, regulations, staffing, and response timelines; major incidents require ad-hoc updates whenever scope shifts. When no new facts exist, still update with "investigation continues, impact unchanged, next update at...".

### 10.3. Content Rules

1. **Do not assume causality:** "Reviewing potential impact from Payment Provider" differs from "Payment Provider caused the outage".
2. **Lead with impact:** Which journey is failing, which users/regions, and since when if evidenced.
3. **Separate confirmed from unknown:** Avoid strong assertions without sufficient data.
4. **Never publish a firm recovery ETA** without solid basis; state the next update time instead.
5. **Stay consistent:** Internal teams, CS, and status pages must draw from the same source record; retain past updates in the timeline.
6. **Protect data:** Never share tokens, logs with PII, or attack details in broad channels.

**Sample post-mitigation update:**

> Prepaid order completion rates in Region A have improved following mitigation measures and are being monitored. We continue reconciling transactions with uncertain outcomes; customers who saw payment deducted without receiving an order ID should not repeat payment before checking status via support. Next update per published schedule.

## 11. Emergency Change Approval and Safety Boundaries

Response policy must define **actions allowed immediately per runbook**, **actions requiring approval**, and **how to roll back/verify**. Without this, teams either move too slowly out of uncertainty or inflict damage through uncoordinated critical config changes.

| Measure | Preconditions before execution | Risks to weigh |
| --- | --- | --- |
| **Release rollback** | Known-good version, runbook, and execution rights; schema compatibility verified | Data schema changed; old version cannot read new data |
| **Toggle feature flag** | Clear affected traffic cohort, approver, and side effects | Alters journey, skips mandatory steps, or violates policy |
| **Shift traffic to another region** | Backup region truly ready, data consistent, sufficient capacity | Data loss, split-brain, unexpected load spike |
| **Switch payment provider** | Tested integration, idempotency and transaction states controlled | Double charging, reconciliation complexity, contractual duties |
| **Load shedding / isolation** | Bounded targets, business impact understood | Cuts essential functions or blocks wrong customers |
| **Replay queue / reprocess data** | Idempotency, dead-letter handling, and reconciliation plan | Duplicate processing, wrong ordering, or load-induced recurrence |

**Mitigation decisions must record:** tested hypothesis, expected result, risk bounds, executor, approver, timestamp, monitoring plan, and rollback conditions. The IC coordinates pace and overall risk, but does not automatically supersede data owners, security, or technical approvers.

## 12. Recovery, Downgrade, and Incident Closure Criteria

An incident should never be deemed recovered simply because processes are Running, dashboards turned green, or UI returns HTTP 200. Criteria must tie to **users and outcome correctness**.

### 12.1. Recovery Evidence Set

- **End-to-end SLIs:** Journey completion rate, latency, and errors across affected segments returned to acceptable levels.
- **Live / synthetic checks:** Login, order creation, payment, or relevant business flow completes accurately.
- **Consistency:** No uncontrolled duplicate transactions or lost data; payments collected without orders have a reconciliation plan.
- **Async processing:** Queue age, consumer lag, DLQs, webhooks, or background reports processed within commitments.
- **Geographic / customer scope:** Every previously affected region, tenant, version, and user cohort is verified.
- **Stability:** Observed long enough to catch recurrences or post-mitigation retry storms.
- **Remaining work status:** Open follow-up items have owners and due dates; residual impact is clearly communicated.

### 12.2. When to Downgrade Severity

Consider **de-escalating** when data clearly shows impact has dropped and high-tier triggers no longer hold. The IC must record rationale, recurrence risk assessment, ongoing monitoring tasks, and accountable owners. Never downgrade simply because a shift is ending or to reduce reporting frequency.

### 12.3. Distinguishing Service Recovery from Consequence Cleanup

For example, checkout traffic returns to normal after a rollback, yet 400 transactions remain pending from the outage window. You can declare **new order intake recovered**, while keeping the incident open or transitioning to a **backlog cleanup phase** per policy. Assign a reconciliation team, update affected customers, and state explicit final-closure conditions.

**Close the incident** when impact meets recovery criteria, remaining work has separate plans and assignees, final notices are sent, and the timeline contains key milestones. **Postmortems and preventive action items typically happen after closure**, with concrete due dates and owners; do not hold an incident open waiting for every long-term improvement to finish.

## 13. Example Policy as Structured Configuration

The YAML template below illustrates **how to structure policy** in documentation or internal tooling. It is **not a schema natively parsed by an on-call tool**, and all thresholds are hypothetical. Real adoption requires review by operational owners, product, security, and contract stakeholders.

~~~yaml
policy_id: service-incident-response
version: "1.0-example"
applies_to:
  environments: [production]
  critical_shared_platforms: true
policy_owner: sre-leadership
approved_by:
  - engineering-leadership
  - business-operations
  - security

declaration:
  permitted_initiators:
    - primary-oncall
    - backup-oncall
    - service-owner
    - duty-incident-commander
  allow_provisional_incident: true
  immediate_triggers:
    - credible_customer_data_corruption
    - suspected_security_or_privacy_breach
    - major_core_journey_outage
    - high_risk_shared_dependency_failure
  review_triggers:
    - id: checkout-success
      journey: paid-checkout
      metric: valid_journey_success_ratio
      operator: below
      threshold: 0.90
      observation_minutes: 5
      minimum_sample: "configured_per_service"
    - id: async-deadline
      metric: oldest_critical_message_age
      operator: exceeds
      threshold: "business_deadline_for_journey"
  override_rule: >
    Declare immediately when signs of severe risk appear;
    do not wait for full measurement windows if delay carries high cost.

severity:
  sev1:
    examples: [widespread_core_journey_outage, major_data_integrity_risk]
    require_incident_commander: true
    require_communications_lead: true
  sev2:
    examples: [material_partial_outage, severe_degradation]
    require_incident_commander: "when_multiple_teams_or_required_by_policy"
  sev3:
    examples: [bounded_impact_with_verified_workaround]
    coordination: service_owner

escalation:
  primary_route: "resolve_from_service_catalog"
  backup_after_minutes: 5
  duty_manager_after_additional_minutes: 5
  no_response_rule: "initial_responder_retains_coordination_until_handoff"

communications:
  external_approval_role: communications-authority
  cadence_example_minutes:
    sev1: 15
    sev2: 30
  include:
    - verified_impact
    - what_is_unknown
    - current_action
    - next_update_time
  protect_sensitive_data: true

recovery:
  require_end_to_end_journey_verification: true
  require_data_integrity_review_when_applicable: true
  require_backlog_and_pending_work_review: true
  require_affected_segments_checked: true
  record_remaining_work_owner: true

review:
  after_relevant_incident: true
  scheduled_review_days: 90
  exercise_required_for_major_changes: true
~~~

**How to use the template:** Responders read the policy to understand declaration authority; alert systems only reference **policy_id**, **service_id**, on-call source, and runbook. Routes and timers must stay synced with the live paging system. An alert label of "critical" is a triage hint, **never replacing incident severity decisions**. When updated, archive the policy version active at incident time for post-incident review.

### 13.1. A Practical Implementation Form

For each critical service or journey, maintain at least one **response policy addendum**:

| Field | Example content |
| --- | --- |
| Service / journey | checkout-api / paid-checkout |
| Owner and on-call routes | commerce-reliability / primary–backup routes from on-call system |
| Business expectation | Users can create prepaid orders without being double-charged |
| SLIs and triggers | Valid order completion rate, payment/order mismatch |
| Risk signals requiring immediate declaration | Payment charged without order, suspected duplicate writes |
| Permitted degraded branches | Hide product recommendations, switch provider if tested/approved |
| Operational & approval authority | Technical owner decides within runbook bounds; escalate risky actions |
| Recovery criteria | Sample transaction completes, SLIs recover, pending items reconciled |
| Links | Dependency map, dashboards, runbook, status page, active policy |

## 14. Illustrative Scenario: Peak-Hour Payment Degradation

### 14.1. Context and Initial Facts

An ordering system offers two methods: prepaid via Payment Adapter and cash-on-delivery. At 09:00, a config change occurs in the Payment Adapter layer. By 09:04, dashboards show:

- **Prepaid order completion rate** drops from ~98% to 82% over 5 minutes.
- Timeout rate to one payment provider spikes; some transactions were approved by the partner, yet Checkout failed to return an order ID.
- **Cash-on-delivery** continues operating near baseline.
- Support receives multiple reports of "paid but no order shown".
- It is unclear whether this is a payment provider outage, the config change, or an Order Database write failure.

These facts suffice to indicate **payment/order correctness risk** and core journey impact. No root-cause conclusion is required to declare.

### 14.2. Applying Policy Over Time

| Illustrative time | Decision | Rationale or evidence |
| --- | --- | --- |
| **09:04** | On-call receives alert, cross-checks SLIs and customer reports | Real impact; signs of uncertain transaction states |
| **09:06** | Declares provisional incident, opens ticket/channel, pages Payments and Checkout | Qualitative trigger for transaction mismatch; does not wait for root cause |
| **09:08** | Assigns IC, Technical Lead, and reconciliation tracker; sets initial severity | Impact on one payment method and data risk require coordination |
| **09:12** | Updates internal/CS, checks blast radius by method, region, customer cohort | Fact-based comms, not blaming vendor yet |
| **09:16** | Evaluates rollback/provider switch per runbook, checks idempotency and pending txns | Avoid creating duplicate charges while state is unclear |
| **09:23** | Post-mitigation, new order rate rises; continues monitoring | Impact reduced, not yet meeting full recovery conditions |
| **09:40** | Tests prepaid/COD flows and reconciles pending transactions; reports residual status | End-to-end evidence available; remaining backlog has an owner |
| **Post-recovery** | Decides downgrade/closure per policy, opens blameless postmortem | Focuses on system conditions and runbook/alert gaps |

Timestamps are **training examples**, not SLAs or mandatory targets. If widespread duplicate transactions or severe data corruption emerges, **upgrade severity and pull in data/security or appropriate teams** per policy.

### 14.3. Analyzing Common Bad Decisions

**Mistake 1 — Waiting for exact root cause before declaring.** While waiting, many transactions may be charged without orders. Policy enables declaring on **observed impact and risk**.

**Mistake 2 — Declaring SEV-1 solely because Checkout is C1.** Examine impact rate, transaction consequences, customer segments, and spread; severity adjusts as data arrives.

**Mistake 3 — Retrying every timed-out transaction.** When the provider approved a charge whose response to Checkout timed out, retrying without idempotency can double-charge. Reconcile using transaction IDs and approved workflows.

**Mistake 4 — Closing the incident when 5xx returns to normal.** Pending payments and unrecorded orders continue affecting users. Verify correctness and open follow-ups before closing.

**Mistake 5 — Communicating "vendor caused outage" from the start.** Simultaneous events do not prove causality. Status updates must separate evidence from hypotheses.

## 15. Testing Policy with Tabletops and Game Days

Policies easily breed vague phrases like "notify management if serious" or "inform promptly". Drills uncover where responders interpret rules differently or cannot execute during real shifts.

### 15.1. Sample Tabletop Session

**Participants:** New on-call, service owner, backup IC, communications, and business representative. The facilitator reads scenario injects step by step without revealing everything upfront.

1. **Inject A:** An alert shows 5xx up 8% for 2 minutes, no user complaints yet. Ask initial decision, verification sources, and review checkpoint.
2. **Inject B:** Three minutes later, checkout success drops to 75%, with reports of charges lacking orders. Ask declaration trigger, provisional severity, and who can activate.
3. **Inject C:** Primary on-call does not respond; backup answers but cannot view the runbook. Test escalation path and emergency access.
4. **Inject D:** Technical Lead proposes shifting traffic to the backup region, though replication lag is unknown. Ask who evaluates risk, approval authority, and data protection.
5. **Inject E:** An executive demands a firm recovery time; customers want updates. Ask how to respond without an ETA.
6. **Inject F:** New errors stop, yet queues and pending transactions remain unprocessed. Ask criteria for downgrading, recovering, and closing.
7. **Inject G:** Afterward, review what caused hesitation or overlapping authority; create action items and revise policy/runbooks.

Never use drills to "fail" individuals; the goal is testing **systems and decision rules**. Every finding needs an owner, due date, and re-test.

### 15.2. Executability Scorecard

| Criterion | Pass indicator | Adjustment if failed |
| --- | --- | --- |
| **Distinguish alert vs. incident** | Cites impact/risk triggers rather than single-metric rules | Add edge examples and decision rules |
| **Authorized declaration** | Responders know who has authority and can activate in emergencies | Trim approval layers, add backup authority |
| **Evidence-based severity** | Records tier, impact, confidence, and re-evaluation checkpoint | Revise severity matrix and example scale |
| **Coordination** | Clear IC, technical owner, comms, and backups | Clarify roles and handoffs |
| **Communication** | Updates state known/unknown and next update time | Provide templates and approval paths |
| **Technical decisions** | Runbook, approval authority, and safety checks present | Add preconditions and rollback rules |
| **Recovery** | Uses end-to-end SLIs, data, backlogs, and affected segments | Add recovery verification steps |
| **Post-incident review** | Timeline and owned action items exist | Tie reviews into policy lifecycle |

### 15.3. Policy Improvement Metrics

Metrics should carry denominator definitions and context:

- **Time from detection to declaration:** Declared at – Detected at; check whether delays stem from missing authority, vague criteria, or unstaffed shifts.
- **Time from impact start to detection:** Detected at – First impact; assess observability gaps.
- **Rate of incidents with documented severity rationale:** Includes tier, impact source, decision-maker, and re-evaluation time.
- **Paging success rate:** Required teams acknowledge within the service's support window.
- **Update cadence adherence:** Percentage of updates sent on published schedule with meaningful deltas.
- **Rate of incidents closed with recovery evidence:** Includes user outcomes, data state, and owners for residual issues.
- **Improvement action completion rate:** Tabletop/postmortem action items owned and tested.

Never incentivize reducing **declared incident counts** as an isolated metric: that encourages hiding disruptions. Track **detection quality, coordination speed, user impact, recovery capability, and learning**.

## 16. Governance, Approval, and Policy Updates

An active policy requires:

| Element | Requirement |
| --- | --- |
| **Policy owner** | Person/team responsible for updates and resolving content disputes |
| **Approver** | Authority approving conditions and powers; coordinates with security/business where relevant |
| **Version / effective date** | Know which version governed at incident time; retain history for review |
| **Scope / exceptions** | Covered services and approved exceptions with review dates |
| **Reference links** | Service catalog, severity matrix, on-call, runbooks, status page, and security docs |
| **Review cadence / triggers** | Scheduled reviews and triggers after major changes, incidents, or drills revealing ambiguity |
| **Training and access** | Accessible to new on-call responders, backup ICs, and comms; emergency access available |

Define a process for **policy conflicts**: e.g., separate security incident workflows for suspected data leaks, disaster recovery procedures, and legal/contractual rules. Service response policy must **specify handoff points and parallel coordination**, never unilaterally overriding specialized teams.

When changing severity tiers, comms schedules, or emergency change powers, run a short drill before the effective date. Do not just publish a policy file and expect everyone to memorize it: link directly from alerts, the service catalog, runbooks, and on-call onboarding.

## 17. Applied Exercise

**Context:** You are building a policy for a SaaS platform consisting of **Login, Checkout, Analytics Dashboard, and Notification Worker**. Checkout requires Login for signed-in users; Notification Worker handles async events; Analytics Dashboard serves enterprise reporting. During peak hours, these events occur:

- **A:** Checkout CPU hits 92% for 4 minutes, while journey completion rate and latency remain normal.
- **B:** Login fails for 25% of users in Region A, with no verified fallback.
- **C:** Notification Worker delays emails by 40 minutes; verification codes in emails are mandatory for new users, whereas order confirmation emails are post-processing.
- **D:** Several enterprise customers report wrong numbers on Analytics Dashboard on the last day of the reporting period, while HTTP responses remain 200.
- **E:** A payment provider reports an outage, yet the system cannot measure real impact due to missing per-payment-method metrics.

**Tasks:**

1. Identify which situations require immediate declaration, which require verification with a review checkpoint, and justify using impact/risk.
2. Propose a three-tier severity table for this SaaS without **auto-assigning severity from service names**.
3. Define who can declare, rules when primary on-call fails to respond, and how an IC is assigned when three teams must coordinate.
4. Draft a **provisional declaration record** for situation D, covering known facts, unknowns, assignees, and update cadence.
5. For situation C, explain why the same Notification Worker can **block new signups** without blocking already-succeeded order creation.
6. Define separate recovery criteria for B, C, and D, including data or backlog cleanup requirements.
7. Write a customer update for situation E while it is unclear whether the provider is truly causing failures; do not speculate cause or promise an ETA.
8. Design three tabletop injects testing rollback/failover approval, public communication, and closure decisions.

**Self-check hints:**

- A lacks grounds for declaration without meaningful impact/risk; continue tracking resource trends and SLOs.
- B shows direct login impact requiring activation per policy; severity depends on actual scope and consequences.
- C requires separating **OTP-dependent journeys** from **post-order email journeys**.
- D carries **business data corruption** risk despite HTTP 200; likely requires declaration and mobilizing data/business owners.
- E is a credible vendor warning; assess real user impact, declare provisionally if risk is high, and add per-provider telemetry.

## 18. Acceptance Checklist for a Response Policy

- [ ] Clearly defines **alert, incident, declaration, severity, major incident, recovery, and closure**.
- [ ] Covers **services, environments, user journeys, data, and external dependencies**.
- [ ] Provides **quantitative and qualitative declaration criteria**, including immediate triggers for data/safety/high-risk events.
- [ ] Includes rules for **provisional declaration under incomplete data** and mandatory re-evaluation checkpoints.
- [ ] Severity matrix relies on **actual impact**, includes edge examples, upgrade/downgrade guidance, and avoids confusing criticality.
- [ ] Responders know **who can declare, who assigns IC, who backs up, and escalation paths** on non-response.
- [ ] Distinguishes **coordination, technical execution, emergency change approval, and external communication authority**.
- [ ] Provides a **declaration record template**, incident ID, timeline, evidence, severity, and update cadence.
- [ ] Defines an **emergency communication policy** publishing only verified facts and protecting sensitive info.
- [ ] Defines **mitigation, end-to-end recovery verification, data/backlog checks, and incident closure** criteria.
- [ ] Has dedicated coordination paths for **security, privacy, legal, or disaster recovery** where appropriate.
- [ ] Policy is **approved, versioned, owned, easily searchable, and accessible in emergencies**.
- [ ] Tested via **tabletops/game days**; ambiguities fixed and new responders can apply it independently.
- [ ] Postmortems and quality metrics feed back to **update criteria, runbooks, alerts, and response workflows**.

**Key takeaway:** Declaring an incident is an act of **mobilization and coordination based on impact and risk**, not a root-cause verdict or blame against operators. A strong policy tells responders **when to activate, who is accountable, what info is needed, and which evidence drives mitigation and recovery verification**. That clarity underpins effective Incident Command, trustworthy communication, and blameless learning after every incident.
