# Distinguishing Coordination Authority from Domain Decision Authority

During a service incident, the **Incident Commander (IC)** must keep teams moving in unison; however, to reduce impact, the team also needs someone **technically qualified** to select engineering measures, someone **authorized to execute** on production, and someone **empowered to accept risk** when an option carries major consequences. Confusing these authorities causes two dangerous outcomes: either the IC turns into a technical dictator issuing commands without sufficient evidence, or multiple specialists deploy conflicting changes while nobody owns global coordination.

This lesson belongs to the **Incident Command** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module spans service incident management from detection, impact assessment and classification, Incident Command organization, investigation, mitigation, and recovery verification to emergency communications, blameless postmortems, runbook improvements, and drills. The focus here is **decision-making boundaries during response**, especially when pressure to recover mounts, data remains incomplete, and teams hold competing priorities.

> **Core principle:** The IC decides **objectives, priority order, coordination cadence, and when to escalate** within delegated bounds. Domain specialists decide or recommend **feasible, safe methods and verification criteria** within their competence and authority. **Risk-acceptance authority** and **system execution authority** are separate powers that do not automatically arise from the first two roles.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish coordination decisions, domain decisions, risk approvals, change execution, and information disclosure.
2. Identify who owns each decision type without relying merely on management rank or the loudest voice on the call.
3. Translate IC-set objectives into evidence-backed technical plans with bounded impact, abort conditions, and verification methods.
4. Coordinate when the IC and specialists disagree, when multiple specialist teams engage, or when an option requires emergency approval.
5. Record decisions, hand off command, and preserve information for a blameless postmortem.

## 1. Why Must Authority Be Separated During an Incident?

Consider a hypothetical scenario: checkout fails to complete after a deployment. The IC says "prioritize restoring payments within safe bounds." The Technical Lead (TL) proposes rolling back to the previous release. The Database Owner spots that the old release may not understand newly written data. An on-call engineer holds production deploy access, while the Business Owner worries that pausing checkout hurts revenue.

If the IC says "I am in command so roll back immediately," the team could corrupt data. If the TL rolls back unilaterally without telling the IC, another team may simultaneously toggle a feature flag or shift traffic, making verification impossible. If the Business Owner simply demands "do not stop sales," the team may keep processing bad transactions. The core issue is not **who holds the higher job title**, but **who holds the right information, competence, authority, and accountability for the specific decision being made**.

Effective Incident Command must achieve four goals simultaneously:

- **Speed:** decisions have owners and deadlines rather than waiting endlessly for universal consensus.
- **Safety:** technical options are evaluated, executed, and approved by properly authorized people.
- **Consistency:** one priority objective is communicated; changes do not collide.
- **Traceability:** decisions carry evidence, decision makers, approvers, outcomes, and re-evaluation timestamps.

## 2. Five Authorities That Must Be Kept Distinct

### 2.1. Coordination Authority

Coordination authority enables the IC to **organize response operations**: declaring or managing the incident per policy, assessing impact severity, summoning teams, assigning roles, locking priorities, scheduling checkpoints, coordinating communications, resolving resource conflicts, requesting re-evaluations, and escalating.

Valid example within delegated scope: "For the next 10 minutes, prioritize verifying safe rollback capability; checkout TL owns the plan, DBA verifies data, Operator makes no production changes until preflight finishes; Comms updates investigating status at 14:20."

The IC is accountable for **the big picture**. That does not require the IC to be the deepest expert in databases, networking, security, or payment services.

### 2.2. Technical / Professional Decision Authority

Relevant specialists—such as TL, DBA, Security Lead, Network Lead, Service Owner, or data leads—are responsible for **evaluating the correctness and safety of solutions within their domain**. Depending on policy, they may decide directly within delegated limits or hold recommendation authority requiring another party's approval.

Example: "Rolling back r42 to r41 is unsafe because r42 already wrote new event structures; propose disabling the feature flag scoped to the new checkout flow, then checking transactions and backlog."

A sound domain assessment must clarify **evidence, uncertainty, options, preconditions, risks, reversibility, and verification methods**. Domain authority does not grant exemption from change management.

### 2.3. Approval / Risk Acceptance Authority

Certain actions require sign-off from organizationally designated roles: system owner, emergency change approver, Data Owner, Security, Privacy/Legal, Business Owner, or authorities empowered to accept financial loss.

Approvers answer a different question than the TL: **"Does the organization authorize executing this change and accepting this specific trade-off?"** The TL proving an operation is technically doable does not prove the organization has accepted the associated risk.

Approval authority may be pre-delegated via runbooks or emergency change policies; even then, the team must verify **applicability conditions, scope, and audit records**. Never infer an exception merely because an incident has a high SEV level.

### 2.4. Execution Authority

The Operator or change executor must hold **access permissions, skills, and specific instructions** to act on the target environment. An instruction from the IC does not grant production access. Even an approved decision does not permit an operator to unilaterally expand to another region, cluster, resource, or version.

The executor is responsible for **scope readback**, verifying targets, initial state, abort conditions, reversibility, logging results, and reporting anomalies immediately. Upon spotting a wrong target, lost permissions, or emerging hazards, the operator must **halt further rollout and notify TL/IC** per safety procedure.

### 2.5. Communication Authority

The Communications Lead organizes updates from facts supplied by IC/TL and domain leads. Rights to **draft**, **approve**, and **publish** must be kept distinct. An IC or TL may reply internally in the incident channel, yet does not automatically hold authority to disclose security incidents, promise compensation, or confirm legal obligations.

| Authority type | Core question | Typical roles involved | Boundary to remember |
| --- | --- | --- | --- |
| Coordination | What priority first, who coordinates, when to re-check? | IC | Cannot authorize risky changes or override domain safety. |
| Domain expertise | Which approach is safe/feasible, with what evidence and verification? | TL, Service Owner, DBA, Security Lead, SME | Cannot unilaterally change overall priorities or skip mandatory approvals. |
| Approval / risk | Who is empowered to authorize this action and consequence? | Approver, Data Owner, Business/Risk Owner | Valid only within delegated scope. |
| Execution | Who may operate on the exact target system? | Operator, authorized on-call | Cannot unilaterally expand scope or declare service recovered. |
| Disclosure | Who may deliver which facts to which audience? | Communications, Security/Legal, authorized spokesperson | Uses only verified facts and shareable content. |

**One person may hold multiple roles**, yet every action must still be evaluated under the corresponding authority type. When policy mandates independent approval or two-person review, dual-hatting never waives that requirement.

## 3. Specific Boundaries Between the IC and Technical Lead

### 3.1. The IC Decides "What Must Be Achieved First"

The IC typically owns:

1. **Response objectives:** reducing user errors, isolating impact, protecting data integrity, or restoring critical business flows.
2. **Priority order:** which option gets evaluated first, which teams must pause changes to reduce noise, where resources focus.
3. **Responders and cadence:** group TLs, track owners, checkpoints, escalation paths, and communications focal points.
4. **Post-outcome coordination decisions:** continue investigation, pivot, reinforce, lower SEV, transition to monitoring, or close incident once criteria are verified.
5. **Cross-team impact alignment:** when options affect different services or stakeholders, the IC maintains consistency and brings in authorized approvers.

Example: "Halt further rollout expansion until TL establishes impact scope; prioritize verifying checkout recovery options, then optimize search latency." Any order to halt deployments or adjust operational cadence must sit within coordination authority granted by the organization.

### 3.2. The TL Decides or Recommends "How to Do It"

The TL typically owns:

1. Gathering telemetry, verifying symptoms, separating **observations** from **hypotheses**.
2. Splitting investigation tracks across specialists and identifying interdependencies between measures.
3. Evaluating options: rollback, traffic isolation, feature flag shutoff, failover, load shedding, restart, config fix, or holding steady while collecting evidence.
4. Confirming technical conditions: data-compatible versions, recoverability, blast radius, guardrails, and stop steps.
5. Specifying expected outcomes and validation evidence: error rate, p95 latency, queue lag, transaction completion rate, data errors.
6. Updating the IC with a clear recommendation: **option, certainty, risks, required approvals, owner, re-evaluation time**.

Example: "We should not roll back the current version because the schema changed incompatibly. I recommend disabling the new feature for the 10% canary traffic slice, checking transaction success, and expanding if thresholds pass." This is the domain input the TL supplies; if disabling the feature impacts revenue or requires change approval, the proper approvers must sign off.

### 3.3. Coordinating Does Not Mean "Ordering Any Method Regardless"

Comparison:

| IC request | Assessment | Better phrasing |
| --- | --- | --- |
| "Safely restore payment flow before deep root cause analysis." | Clear coordination objective. | Keep objective; task TL to propose options and evidence. |
| "Just purge the queue because I am the IC." | Crosses into technical judgment and data risk. | "TL/Queue Owner assess backlog, idempotency, and handling options; report risks and required approvers." |
| "I decide all teams use one shared dashboard, update by 14:30." | Falls under information coordination. | Specify data owner and explicit timestamp/timezone. |
| "DBA must fail over now, skip checking replication lag." | Risks data loss/split-brain; exceeds coordination authority. | "DBA verify failover conditions and propose recovery options by deadline; report immediately if risk exceeds bounds." |
| "Alerts cleared so close the incident." | Lacks business recovery verification. | "TL, Service Owner, and business lead confirm recovery criteria; I will evaluate moving to resolved per policy." |

There is no need to debate terminology mid-emergency when everyone understands accountability. However, when a request **carries major potential impact**, enforcing boundaries is a crucial safety step.

## 4. Sample Authority and Responsibility Matrix

The matrix below is for **drilling decision boundaries** and does not replace a specific organization's RACI or policy. Legend: **CO** = leads coordination; **DM** = leads domain assessment; **EX** = executes; **AP** = approves if delegated; **VF** = supplies/verifies facts; **CM** = drafts/publishes per authority.

| Activity / Decision | IC | TL / SME | Operator | Approver / Risk Owner | Comms / Support |
| --- | --- | --- | --- | --- | --- |
| Declare incident, update SEV per policy | CO | VF impact | VF facts | VF when required by process | Receives status, feeds back impact |
| Lock response objective and priority order | CO | DM on feasibility | VF execution capacity | Consulted on risk when needed | VF user impact |
| Verify suspected cause and technical options | Coordinates checkpoints | DM | VF system state | Consulted if out-of-bounds risk | VF customer signals |
| Approve rollback, failover, or sensitive change | Coordinates approvers | DM and safety checks | Prepares execution | AP per policy | Updates impact if needed |
| Execute change strictly within authorized scope | Monitors plan | Domain oversight | EX | AP when required by process | Receives outcome info |
| Evaluate halting when guardrails breach | CO response & escalate | DM confirms risk | EX authorized stop/revert | AP if new risk decision needed | Updates impact |
| Verify technical and business recovery | Synthesizes | DM, VF metrics | VF change state | VF residual risk | VF reports/tickets |
| Move to resolved per active criteria | CO | VF technicals | VF final state | VF risk per authority | CM announces outcome |
| Publish external information | Syncs status | VF technical copy | VF actual outcome | AP if copy requires sign-off | CM per policy |

In practice, multiple domain authorities may coexist: an application TL **cannot substitute for** a DBA deciding data safety; a Network Lead cannot substitute for a Security Lead deciding intrusion handling. When authorities intersect, **the IC coordinates finding all proper authorities**, calls for cross-domain review, and escalates as needed.

### Separating "Outcome Owner" from "Approval Authority"

For instance, the goal "return checkout to stable operation" has the TL as technical owner and IC holding overall coordination. Yet "production rollback" may require Change Approver sign-off and an Operator with execution access. Multiple roles touch one action without **anyone treating their authority as a substitute for another's**.

## 5. Seven-Step Process to Turn Coordination Goals into Safe Actions

A practical **seven-step** loop applied iteratively during response:

1. **State objective:** IC defines user impact to reduce, risk limits, and deadline for options.
2. **Verify evidence:** TL and specialists record symptoms, scope, data sources, certainty level, and unknowns.
3. **Propose options:** TL describes primary and fallback options, duration, blast radius, and preconditions.
4. **Check authority:** IC/TL identify approvers, execution rights, emergency change policy, data and security risks.
5. **Read back plan:** Operator confirms exact target, version, scope, guardrails, abort conditions, and monitoring source; TL re-confirms.
6. **Execute and observe:** Operator acts with audit trail; TL and business leads evaluate actual results.
7. **Decide next cycle:** IC uses evidence to proceed, pivot, reinforce, lower SEV, or move to monitoring/resolved; Comms updates per procedure.

~~~mermaid
flowchart TD
    A["IC states priority impact and checkpoint"] --> B["TL/SME verify facts, compare options"]
    B --> C{"Sufficient technical basis and safety conditions?"}
    C -- "No" --> D["Run further checks, change option, or escalate"]
    D --> B
    C -- "Yes" --> E{"Mandatory authority/approval valid?"}
    E -- "No" --> F["Locate approver, log blocker, pick in-authority measure"]
    F --> E
    E -- "Yes" --> G["Operator reads back target, limits, and fallback"]
    G --> H["Execute change with audit trail"]
    H --> I{"Results and guardrails pass?"}
    I -- "No" --> J["Halt expansion, notify TL/IC, revert per authorized plan"]
    J --> B
    I -- "Yes" --> K["TL + business verify recovery"]
    K --> L["IC updates priorities, status, and communications"]
~~~

Not every action requires a manual approval meeting. Some measures are **pre-authorized** in runbooks for on-call responders; checking applicability conditions and logging audit trails remain mandatory. Changes risking data loss, security exposure, or exceeding authority require actual designated approvers.

## 6. Deciding Under Uncertainty: What IC Asks, What Specialists Answer

When data is incomplete, the IC must not demand "proven root cause" before every mitigation. Nor should urgency excuse skipping risk review for hard-to-reverse actions.

### Question Set for the IC

- What is the **verified** current impact? Affected cohorts, regions, business flows, and trend?
- What is the smallest objective reducing user pain **without increasing data risk**?
- Which options are viable? Which is safest, reversible, and yields the fastest validation signal?
- Who has competence to assess? Who holds approval authority? Who will execute?
- Which metrics and checkpoint tell us whether the decision succeeded or failed?
- If blockers cannot clear before the deadline, what is the escalation path or fallback?

### Question Set for TL / Specialists

- Which observations support and which **refute** the current hypothesis?
- With this measure, what is the **blast radius**? Does it affect consistency or transactional data?
- Which preconditions are unmet: migrations, replication lag, access permissions, traffic state, runbook?
- Is the action idempotent? Can it be retried or rolled back safely?
- When must we abort? What anomaly signals and response steps apply?
- Is there a **lower-risk** impact-reduction option even if it does not eliminate the cause?
- Which other specialists or role approvals are needed?

### Option Comparison Table at Checkpoints

| Hypothetical option | Expected impact | Key risks | Authority to verify | Verification method |
| --- | --- | --- | --- | --- |
| Disable feature flag for new feature | Quickly isolates a failing flow if safely designed. | In-flight transactions, state stored across both branches. | Service/feature owner; authorized operator; approval if needed. | New transaction success rate, data drift, error rate. |
| Application rollback | Restores previously stable version. | Incompatible schema, message format, cache state, migration. | TL/DBA assess; change approver and authorized operator. | Running release, latency, 5xx, user journey. |
| Shift regional traffic | Avoids failing component. | Backup region overload, version/data skew, sessions, DNS cache. | Network/Platform Lead, Service Owner, relevant approvers. | Traffic split, target region error rate, saturation, transaction success. |
| Data failover | Restores when primary is unavailable. | RPO, replication lag, split-brain risk, loss of latest writes. | DBA/Data Owner and policy risk acceptor. | Read/write consistency, replication, business flow, data audit. |
| Temporarily pause transaction intake | Protects data from duplicates or bad state. | Customers blocked from new transactions; revenue and commitment impact. | Business/Risk Owner, TL/Service Owner, change approver if needed. | Zero new bad records; clear user-facing status. |

This table never claims one option is always "safest"; the choice depends on architecture, timing, impact level, and established authority.

## 7. When the IC and Specialists Disagree

Disagreement can be a healthy signal: someone spotted a **trade-off or risk** others missed. The goal is not winning an argument, but reaching a clear decision matching uncertainty and proper authority.

### 7.1. Resolution Process on the Call

1. **Frame the divergence factually.** "IC prioritizes rollback to shorten impact; TL warns rollback risks schema incompatibility."
2. **Ask for basis and consequences.** TL/DBA present data, certainty, plausible worst-case harm, and how to test.
3. **Generate bounded options.** Perhaps isolate traffic or toggle a flag instead of full rollback; define abort conditions and reversibility.
4. **Identify which authority owns the decision.** IC locks objective and priority; specialists own option assessment; authorized approvers accept out-of-bounds risk.
5. **Set a verification deadline or escalate.** Never argue endlessly; if data is missing, assign a time-boxed test.
6. **Record outcome and owners.** Scribe logs both the dissent, evidence, and final decision in the timeline/decision log.

Sample dialogue:

~~~text
IC: Need to reduce checkout errors before 15:00 if a safe option exists.
TL: Rolling back r42 to r41 carries risk because schema just changed. Cannot confirm compatibility yet.
IC: What is the specific risk and who can verify?
TL: Could misread new transaction data. Need DBA to diff migration; takes 5 minutes to check.
IC: Assign DBA to check and report at 14:45 checkpoint. Meanwhile,
    TL evaluates disabling feature flag to isolate the new flow.
Operator: I am holding rollback until preflight and approval are complete.
Scribe: Logged schema blocker, DBA owner, two options, and re-evaluation time.
~~~

Here the IC still exercises command: **reordering tasks and mobilizing the right specialists**, while respecting technical safety judgment.

### 7.2. Nobody Must Execute an Clearly Unsafe Action

When spotting a wrong production target, out-of-scope change, unassessed data-loss risk, or breached abort condition, the executor must **stop or refrain from expanding the action, preserve a safe state per runbook, and report immediately**. That is fulfilling process-defined system protection, not "insubordination" warranting punishment.

However, halting an in-progress change can also carry risk—particularly for irreversible migrations or failovers. The Operator follows safe-stop conditions for the operation, notifies TL/IC, and summons specialists instead of blindly aborting an atomic procedure halfway.

### 7.3. Escalating Unresolved Disagreements

When risk exceeds bounds or specialists reach opposing conclusions, the IC must locate **the designated domain arbitrator or risk-acceptance authority**. Examples:

- Disagreement on replication lag: engage DBA/Data Owner.
- Disagreement on isolating hosts vs. preserving evidence in suspected intrusion: engage Security Incident Lead.
- Disagreement on pausing checkout impacting business: engage authorized Business/Risk Owner.
- Disagreement across multiple services: engage Service Owners and TLs while IC holds coordination.

While waiting, the team executes actions that are **already authorized and risk-appropriate**; never interpret an approver's silence as consent.

## 8. Authority for Production Changes and Emergency Changes

Incidents often demand rapid changes: rollbacks, routing shifts, feature flag updates, scaling replicas, failovers, permission edits, or component isolation. All must satisfy the **designed emergency change management process**.

### 8.1. Four Authority Verification Questions

| Question | Typical verifier | What to log |
| --- | --- | --- |
| Is the change **technically valid**? | TL, Service Owner, DBA/Security SME per system. | Rationale, preconditions, risks, bounds. |
| Is the change **approved**? | Change Approver/Risk Owner per policy. | Who approved, when, scope/conditions, ticket. |
| Does the operator hold **execution rights**? | Operator/on-call and access controls. | Environment, account, cluster, namespace, access rights, audit. |
| **Who coordinates** across other teams? | IC. | Objective, owner, checkpoint, conflict alerts, comms. |

If any of the four lacks a proper answer, evaluate the blocker and escalate. Safe, pre-authorized actions may proceed per runbook without waiting for redundant approvals outside policy.

### 8.2. Emergency Access Is Not a "Blank Check"

Where organizations provide emergency (*break-glass*) access, it usually requires authentication, time/scope limits, justification, audit logging, and post-incident review. The IC **cannot grant permissions verbally**. Never share tokens or passwords among on-call staff, disable audit logs, paste secrets into incident docs, or use a privileged account to bypass controls.

### 8.3. Accepting Data and Business Risk

Decisions such as "how much data loss is acceptable," "whether to accept orders before reconciliation finishes," or "whether to pause payments" require **Data Owner, Business/Risk Owner, or delegated roles** whenever exceeding normal limits. The TL supplies options and technical risks; the IC coordinates choices and approval paths; nobody should silently push consequences onto users.

## 9. Scenario 1: Fast Rollback with Data Incompatibility Risk

*Hypothetical scenario for drilling authority boundaries; timestamps, metrics, SEV, and approvals are not universal standards.*

### 9.1. Context

At **14:05 ICT**, after deploying r42, checkout HTTP 5xx rises from **0.3% to 28%** in region A. Some customers report incomplete transactions. The IC declares **provisional SEV-2** per internal thresholds and orders focus on restoring checkout. The TL notes the new release correlates with symptoms and proposes rollback. The DBA warns a migration ran such that newly written data may be incompatible with r41.

### 9.2. Decision Boundaries Across the Timeline

| Time (ICT) | Decision / contribution | Authority type |
| --- | --- | --- |
| **14:08** | IC sets goal to reduce payment errors, opens incident, assigns TL, DBA, Operator, Comms. | **Coordination**. |
| **14:12** | TL sees errors confined to one version/region; offers release hypothesis and rollback option. | **Domain assessment**; root cause not concluded. |
| **14:14** | DBA finds backward-incompatible migration; recommends halting rollback plan until safety proven. | **Data domain conclusion/assessment**. |
| **14:15** | IC asks TL to evaluate feature flag and routing, DBA to check write-path isolation; sets 14:20 checkpoint. | **Priority and cadence coordination**. |
| **14:20** | TL confirms feature flag can turn off new function without breaking in-flight orders; proposes region-A-scoped action. | **Technical recommendation with guardrails**. |
| **14:22** | Change authority approves scope; Business Owner confirms temporary feature impact fits delegated bounds. | **Change and business trade-off approval**. |
| **14:24** | Authorized operator disables flag per runbook after target and abort readback. | **Execution**, audited. |
| **14:30** | TL sees 5xx down to 0.8%, latency down; Payments Owner continues reconciling old orders. | **Technical and business verification**. |
| **14:45** | IC transitions to monitoring as interim criteria pass; tracks backlogged orders. | **Evidence-based status coordination**. |

The IC does not "lose authority" when the TL rejects rollback. The IC remains accountable for objectives, cadence, and coordinating alternatives. The TL and DBA are not "taking command" by raising risks; they are fulfilling their duty to protect technical decision quality. The Operator is not "slow" for waiting on approval; that is a mandatory precondition before acting.

### 9.3. If Comms Must Update Before Cause Is Known

Appropriate message:

> "Some payment transactions are failing to complete. Engineering has identified initial impact scope and is deploying controlled mitigation measures. We have not yet confirmed the cause or recovery time. Next update at 14:40 ICT."

Never write "caused by r42" simply because rollback was discussed; nor promise "fixed" just because 5xx dropped before verifying transactions.

### 9.4. Scenario Lessons

- IC **locks objectives and decides who evaluates which option**.
- TL/DBA **demonstrate feasibility and risks** of changes.
- Approver **authorizes** action within defined bounds.
- Operator **executes exact plan** and aborts if guardrails fail.
- TL/Business **verify outcome**; IC decides next coordination step.

## 10. Scenario 2: Database Failover and Data-Loss Trade-Off

*Hypothetical scenario, not an actual failover execution guide.*

Primary database in region A stops responding. Region B replica is alive with roughly **90 seconds** of replication lag. Infrastructure TL proposes failover to cut downtime; DBA warns latest writes could be lost if region B is promoted. The IC faces pressure because the order page is down.

### Three Distinct Decisions

1. **IC coordination objective:** prioritize preserving data correctness and minimizing time users cannot order; seek ways to prevent bad writes while evaluating failover.
2. **DBA/Data Owner domain assessment:** sync capability, actual RPO/RTO, why primary has not recovered, split-brain risk, protecting/reconciling recent transactions, and options like read-only mode.
3. **Risk-acceptance decision:** who in the organization is authorized to accept potentially missing records, financial impact, or refund workflows on failover? If out of limits, escalate.

Wrong directive: "IC orders immediate failover; losing a few minutes of data is fine." The IC title does not automatically carry authority to accept data loss.

Sound coordination plan:

~~~text
IC: Objective is preventing bad writes and safely restoring service.
    DBA, report lag, RPO, failover conditions, and lowest-risk option in 5 minutes.
DBA: Replica B lags 90 seconds. Cannot guarantee zero loss of latest records.
TL: We can temporarily move order intake to the prepared maintenance mode.
Business Owner: I will report business impact and locate the data trade-off approver.
IC: Agreed to prioritize evaluating maintenance mode within granted permissions.
    Hold failover until authority and technical conditions are clear.
Scribe: Logged data risk, approver, interim option, and checkpoint.
~~~

If a **pre-approved automated failover runbook** already exists, the team applies it per actual conditions and controls. If the situation exceeds those conditions, do not extrapolate authority.

### Analysis Questions

- What precisely does **90 seconds** of lag mean for pending transactions and records already confirmed to customers?
- Can we **isolate traffic or enter read-only mode** without creating bad state while waiting?
- If failover runs, what evidence confirms **no second primary exists** and how much data recovered?
- Who owns reconciling and notifying potentially impacted transactions?

No single generic answer exists across all systems; specialists and authorized roles must determine this for the real architecture.

## 11. Scenario 3: Suspected Security Incident Concurrent with an Outage

Suppose the system experiences authentication failures while Security spots anomalous use of a privileged account. App TL wants to restart the cluster for quick recovery; Security Lead worries restarting destroys forensic evidence.

The IC must:

1. **Activate security incident response** and confirm who commands the Security Incident, avoiding two centers issuing conflicting orders.
2. **State shared objective:** protect users and data, isolate threat, recover under control.
3. **Ask TL and Security Lead to evaluate options**: can evidence be captured or isolated before restarting; which action worsens exposure?
4. **Identify approval authority** for evidence-destroying steps, auth changes, revoking credentials, or personal-data notices.
5. **Coordinate Comms** to publish only Security/Privacy/Legal-verified and approved details; never guess "no breach occurred."

The IC does not replace the Security Lead, nor allow open-ended investigation demands to block every safety measure; when trade-offs arise, engage the proper authority and log the decision and bounds.

## 12. Coordinating Multiple Specialist Teams Under One Command Cadence

In complex incidents, Application TL, DBA Lead, Network Lead, Security Lead, Payments Owner, and external vendors may engage simultaneously. The IC needs **one domain owner per investigation track** feeding one synthesis point.

~~~mermaid
flowchart TD
    IC["Incident Commander: objectives, priorities, escalations"]
    IC --> APP["App TL: application hypotheses and mitigation"]
    IC --> DB["DBA/Data Lead: consistency and data"]
    IC --> NET["Platform/Network Lead: traffic, infrastructure"]
    IC --> SEC["Security Lead: safety and security evidence"]
    IC --> BUS["Business/Support: user impact"]
    APP --> SUM["Shared checkpoint: evidence, options, risks"]
    DB --> SUM
    NET --> SUM
    SEC --> SUM
    BUS --> SUM
    SUM --> IC
    IC --> COMMS["Communications Lead: verified updates"]
    IC --> SCRIBE["Scribe: timeline, decisions, tasks"]
~~~

### Rules to Prevent Conflicting Changes

- **Each track has a clear owner**, verification objective, and checkpoint; IC knows which track investigates or modifies which resource.
- **One primary operator controls each resource at a time** when overlapping changes threaten; concurrent changes require TL alignment.
- **One team's hypothesis never overrules another team's facts.** When dashboards and tickets conflict, inspect lag, regions, versions, user samples, and business metrics.
- **Never force artificial specialist consensus.** IC records the divergence, required arbitrator, verification test, and decision deadline.
- **Unified external voice.** Engineering tracks update IC/Comms; never publish competing ETAs or root causes externally.

## 13. Recording Decisions to Preserve Accountability

A solid **decision log** tells readers **who decided what, on what facts, within what authority, and how results were verified**.

### Sample Decision Record

~~~yaml
# Incident record sample, not a deployment configuration.
incident_id: INC-042
decision_id: DEC-09
decided_at: "2026-12-01T14:20:00+07:00"
coordination_owner: "Incident Commander"
goal: "Reduce region A checkout errors without causing transaction drift"
observations:
  - "Region A checkout 5xx ~28%; other regions show no matching symptoms"
  - "New release correlates in time with errors"
unknowns:
  - "Root cause unconfirmed"
  - "Rollback r42 -> r41 may be schema-incompatible"
technical_assessment_owner: "Checkout TL and DBA"
options:
  - "Rollback after proving compatibility"
  - "Disable feature flag scoped to region A"
technical_recommendation: "Prioritize evaluating feature flag shutoff"
decision_scope: "Sets evaluation priority; not execution authorization"
approval_required: "Change approver per process"
executor: "On-call with permissions for region A"
guardrails:
  - "Do not touch region B"
  - "Halt rollout if failed transactions or data drift rise"
verification:
  - "Checkout 5xx/p95 return to operational thresholds"
  - "Test transactions succeed, no new bad states appear"
checkpoint: "2026-12-01T14:30:00+07:00"
evidence_links:
  - "Access-controlled dashboard/traces and change ticket"
~~~

Here, **coordination_owner** does not replace **technical_assessment_owner**, **approval_required**, or **executor**. If the approver has not confirmed, never record the change as approved. If outcomes are insufficient, never record "fully recovered."

### Decision Quality Checklist

| Field | Verification |
| --- | --- |
| **Objective** | Directly tied to user impact or reliability? |
| **Facts** | Includes source, timestamp, scope, and certainty level? |
| **Options** | Covers risks, blast radius, reversibility, alternatives? |
| **Authority** | Separates coordinator, specialist, approver, and operator? |
| **Action** | Exact target, owner, preconditions, and guardrails? |
| **Verification** | Technical metrics, business flow, and monitoring milestone? |
| **Communications** | Designated owner updating stakeholders on time? |
| **Audit trail** | Links to ticket, logs, decision, approval, and outcome? |

## 14. Communicating Decisions Without Misrepresenting Authority

During a crisis, phrasing can falsely suggest **an option was approved** when it is merely proposed. Before publishing, the Communications Lead must confirm exact status with IC and TL:

| Actual state | Appropriate phrasing | Avoid |
| --- | --- | --- |
| Only considering rollback | "The team is evaluating a rollback option and associated risks." | "We have decided to roll back" before approval exists. |
| Approved, not yet deployed | "A mitigation measure has been authorized; team is preparing execution." | "The fix is taking effect" before operating. |
| Operator completed change | "A recovery measure has been deployed; team continues verifying impact." | "Fully recovered" solely from command exit status. |
| Metrics good while backlog remains | "Service for new transactions has improved; earlier cases remain under processing." | "All transactions are normal" before reconciliation. |
| IC confirms resolved | "Core functionality restored; residual backlog has dedicated channel and owner." | Stating root cause or individual blame before postmortem. |

Communicators do not choose technical mitigations; they need **accurate facts, accurate decision state, and the right content approvers**. If security, personal data, or contractual obligations apply, coordinate with Security/Privacy/Legal and authorized spokespersons.

## 15. Handing Off Roles Without Losing Decision Authority

When IC or TL rotates shifts, authority must be **explicitly transferred and confirmed**, especially with multiple incomplete changes.

**IC handoff:** priority objectives, status/SEV, active role holders, investigation tracks, pending decisions, approvers to locate, checkpoints, comms schedule, major risks.

**TL handoff:** verified facts and hypotheses, evaluated options, technical risks/limits, in-flight actions, abort conditions, fallback plan, verification metrics, dependent specialists.

**Operator handoff:** environment/target, current version, executed steps, asynchronous state, approvals/tickets, who may operate next, and non-idempotent commands that must not be retried blindly.

**Scribe/Comms handoff:** sourced recorded decisions, published notices, unapproved drafts, next update time, incident record links.

Short handoff template:

~~~text
INCIDENT: [ID] | SEV / status: [...]
CURRENT COORDINATION OBJECTIVE: [...]
Outgoing IC -> Incoming IC: [...] | command acceptance timestamp: [...]
Outgoing TL -> Incoming TL: [...] | domain scope: [...]
OBSERVATIONS / HYPOTHESES / UNCERTAINTIES: [...]
LOCKED DECISIONS: [ID, decision maker, scope, rationale]
PENDING DECISIONS: [approver, blocker, deadline]
IN-FLIGHT CHANGES: [target, operator, status, abort condition]
VERIFICATION CRITERIA: [...]
NEXT CHECKPOINT: [time and timezone]
NEXT COMMUNICATIONS: [time, drafter/approver/publisher]
RESIDUAL RISKS / OWNERS: [...]
CONFIRMATION: "I assume the role and milestones as of [time]".
~~~

If only the IC changes, **domain authority and approvers do not automatically change**. If the TL changes, the IC must know who owns technical synthesis without picking technical solutions for the TL. If an outgoing responder is executing a sensitive operation, conduct an execution handoff independent of command handoff.

## 16. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| IC assumes "ultimate accountability" means picking and running every command. | Oversteps technical, change, and access authority. | IC sets objectives, asks for assessments, escalates approvals; authorized operator executes. |
| TL orders multiple teams directly without updating IC. | Colliding changes, fragmented global priorities. | TL proposes to IC, announces scope, owners, and verification milestones. |
| Business Owner treats revenue needs as permission to ignore data risk. | Bad transactions or lost data; out-of-bounds liability. | Quantify trade-offs and engage proper risk-acceptance authority. |
| IC forces rollback despite TL/DBA warning of schema incompatibility. | Can trigger a worse outage than current state. | Log blocker, evaluate alternatives, engage proper specialists and approvers. |
| Approver absent so team assumes implied approval. | Breaks controls and destroys audit trail. | Follow emergency approval path, page backup approver; never infer consent from silence. |
| Operator reads "rollback decided" as order to hit all regions. | Unintended blast radius. | Read back target, version, region, guardrails, and approver. |
| Specialist declares root cause and team stops verifying. | Misses other hypotheses or residual impact. | Separate observation/hypothesis/conclusion; require refutation checks. |
| Treating command exit code 0 as recovery. | Misses backlog, failed transactions, or other customer cohorts. | TL/Service Owner/Business verify via metrics and business flows. |
| Viewing disagreement as personal defiance. | Executors hesitate to flag risks, raising error probability. | Encourage evidence-backed dissent and practice blameless postmortems. |
| Failing to record who held authority for tough calls. | Next shift repeats debates; risk acceptance unclear. | Decision log captures decision owner, approver, evidence, deadline. |

## 17. Authority-Separation Practice Checklists

### For the Incident Commander

- [ ] I publicly identified who serves as IC, TL, SMEs, operator, and Communications Lead.
- [ ] I defined **impact and priority objective** without forcing a technical command lacking assessment.
- [ ] Every investigation or mitigation track has an owner, deadline/checkpoint, and expected deliverable.
- [ ] Potentially conflicting changes are coordinated and logged.
- [ ] I know who approves changes, data, business, and security decisions if needed.
- [ ] I required TL to state **risks, assumptions, fallbacks, and abort conditions**.
- [ ] I resolve disagreements via facts, check-in times, and escalations rather than rank-based decrees.
- [ ] I transition statuses only on verified criteria, including business impact.
- [ ] Communications and timeline reflect **exact decision status**.

### For the Technical Lead and Specialists

- [ ] I separate observed facts from unverified hypotheses.
- [ ] I understand the IC's priority objective and risk bounds.
- [ ] I compared options, feasibility, reversibility, and blast radius.
- [ ] I give clear recommendations rather than just saying "no" without cause or alternatives.
- [ ] I know what sits inside my domain authority and when to call DBA, Security, or Data/Business Owner.
- [ ] I do not unilaterally widen production changes or skip mandatory approvals.
- [ ] I defined guardrails and recovery evidence, including data and business flows.
- [ ] I alert the IC early upon spotting conditions making a plan unsafe.

### For Approvers and Operators

- [ ] My approval applies to the exact risk type, scope, and timeframe.
- [ ] Approvals are explicitly recorded with conditions, not vague "OK" remarks.
- [ ] Operator holds valid permissions and verified environment, target, version, scope.
- [ ] Every change has preflight, readback, abort conditions, and abnormal-result response plan.
- [ ] When unsafe or outside authority, operator stops per runbook and notifies the right owner.
- [ ] Results, timestamps, change link, metrics, and residual risks are recorded.

## 18. Scenario Exercises and Suggested Answers

### Exercise A — Who Has Authority to Command?

Checkout is failing 20% of requests. The IC orders "purge all messages in the queue to clear backlog." The TL objects because messages may hold paid transactions not yet recorded as orders. Who holds which authority, and what is the right step?

*Hint:* IC holds authority to set impact-reduction goals and coordinate specialists, not unilaterally delete data. TL/Queue Owner/Payments Owner assess safety, idempotency, and reconciliation ability. If data loss risk exists, authorized approvers must sign off; operator does not purge independently. IC sets a checkpoint and prioritizes non-destructive options while waiting.

### Exercise B — Must an Approved Plan Always Run?

Change Approver authorized region A rollback. While preparing, the operator discovers their session is logged into a region B cluster, then notices migration state changed since preflight. What should the operator do?

*Hint:* Stop before touching the wrong target, verify environment; notify TL/IC of changed conditions. Prior approval does not authorize region B and may no longer fit original conditions. Proceed only once revised plan/preflight/permissions/approval are confirmed.

### Exercise C — Two Specialists Disagree

Network Lead proposes shifting 100% traffic to region B because region A is failing. Database Lead warns replica B lags by ~2 minutes. How should the IC decide over the next 5 minutes?

*Hint:* IC requests assessing lag impact on transactions, clarifying which traffic can shift safely, and locating Data Owner/Risk Owner if data loss is possible, assigning tasks with deadlines. If read-only mode or partial traffic slicing is authorized, evaluate as interim option. Never order full failover solely under time pressure.

### Exercise D — Technical Recovery While Business Remains Unstable

TL reports HTTP 5xx below threshold, yet CS still gets uncreated-order reports and queue lag is rising. May the IC close the incident immediately?

*Hint:* Status coordination authority belongs to IC per policy, yet must follow **agreed recovery criteria**. TL/Service Owner/Business must verify new transactions, backlog, affected cohorts, and residual risks; if insufficient, continue monitoring/response or transition owned items per formal criteria. Never treat one metric as sufficient.

### Exercise E — Communicating Incomplete Decisions

Comms receives "TL is preparing failover; IC wants it soon." Write a 3-sentence stakeholder update without implying failover is approved or finished.

*Hint:* "We are investigating degraded performance in [service]. Specialist teams are evaluating recovery options and safety conditions; no reliable recovery time is available yet. Next update at [time + timezone]."

### Exercise F — Authority-Separation Drill

Use a simulated incident with three tracks: API errors, database bottleneck, and stuck transactions. Assign IC, App TL, DBA, Operator, Change Approver, Business Owner, Communications Lead, and Scribe. Have each write **one decision inside their authority** and **one question/handoff to another authority**. Afterward, audit:

- Did any action lack an owner, approver, or abort condition?
- Did the IC decide in place of specialists, or specialists alter global priority without IC awareness?
- Did any action receive out-of-scope approval or declare recovery unverified?
- Did the decision log capture facts, options, decision owners, timestamps, and outcomes?

## Key Takeaways

**Coordination authority** answers "which goal must we hit, what priority, who coordinates, and when do we re-evaluate?" **Domain decision authority** answers "which approach is sound and safe under current conditions?" **Risk approval**, **execution**, and **disclosure** form distinct accountability layers. Incident Command succeeds when these powers **remain clearly separated yet tightly coordinated**, enabling rapid response while protecting data, users, and organizational learning through blameless postmortems.
