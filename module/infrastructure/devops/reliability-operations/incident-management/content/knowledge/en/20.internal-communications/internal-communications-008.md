# Recording Business Decisions and Risk Acceptance

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish business decisions, technical recommendations, operational decisions, change approvals, and risk acceptance.
- Identify who holds decision authority by service scope, impact severity, risk type, and delegation policy.
- Record context, facts, certainty levels, options, trade-offs, decisions, approvers, and effective times.
- Describe risks in terms of potential impact on customers, data, safety, security, compliance, finances, and operations.
- Distinguish risk owner, decision owner, approver, Incident Commander, technical recommender, and operator.
- Request risk acceptance explicitly, informed, within proper authority, bounded in scope, and time-limited.
- Document mitigations, residual risk, stop conditions, re-evaluation triggers, and expiration conditions.
- Communicate decisions consistently across the incident bridge, decision log, change record, stakeholder updates, and handoffs.
- Handle missing authority, unresponsive decision makers, disagreements, or risks exceeding risk appetite.
- Maintain decision records that are readable, auditable, and usable in blameless postmortems.
- Convert temporary decisions into actions with owners, deadlines, reviews, and closure evidence.

This lesson belongs to the **Internal Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from **detection, impact severity classification, and Incident Command organization to investigation, mitigation, and recovery verification**, while practicing **emergency communications, blameless postmortems, runbook improvement, and response drills**. During an incident, technical teams may propose multiple options, yet decisions accepting business impact or residual risk require the right authorized people, full context, and clear recording.

> **Principle:** A major decision must answer: what is happening, who is impacted, what options were considered, who recommended what, who has authority to decide, what risk is accepted, within what scope and timeframe, and what conditions force a review. Silence, attending a call, or executing an action does not automatically constitute risk acceptance.

## 1. Why Record Business Decisions During an Incident?

Incidents often force organizations to choose among imperfect outcomes. Examples:

- Keep write services running with risk of duplicates or inconsistency, or switch to read-only to protect data?
- Shift traffic to a backup region with a recovery point potentially missing some commits, or keep waiting on the source region?
- Disable a critical feature to keep the rest of the service stable, or keep serving fully at risk of overload?
- Revoke credentials immediately to cut compromise risk, or wait to verify dependencies to avoid breaking workloads?
- Delay a release or major transaction to preserve safety, or accept a constrained operating window?
- Maintain a lower-risk temporary mitigation for several hours, or execute a broad, hard-to-reverse change?

If decisions live only verbally on a bridge, the organization may not know:

- Who made the decision and under what authority.
- What consequences the decision maker was informed of.
- Which risks were accepted and which remain unassessed.
- Whether the decision is scoped to specific tenants, regions, times, or functions.
- When to stop, revert, or seek re-approval.
- Which decision the incoming shift must continue following.
- What conditions and evidence the postmortem should examine.

A decision record keeps teams aligned, preserves accountability, and reduces retrospective disputes. Recording is not meant to add bureaucracy in an emergency; it captures the minimum facts so decisions can be understood, executed, and revisited.

## 2. Distinguishing Decision Types

Not every statement during an incident is risk acceptance.

| Type | Question | Example |
| --- | --- | --- |
| **Technical recommendation** | Which option does a specialist propose? | Network lead recommends shifting 10% traffic to backup pool |
| **Operational decision** | Which runbook action will the team execute? | Operator halts rollout per procedure |
| **Business decision** | Which service/capability continues, restricts, or pauses? | Business owner accepts checkout in read-only mode |
| **Risk acceptance** | Does an authority agree to a specific residual risk? | Data/business authority accepts a recovery point with quantified exposure |
| **Change approval** | Is a production change permitted to execute? | Change authority approves emergency change |
| **Incident state declaration** | What stage is response/recovery at? | IC declares mitigated per criteria |
| **Design decision** | What long-term change will be adopted? | Architecture board approves splitting failure domains |

One decision may require multiple approvals. For example, promoting a database writer may require Data authority to confirm recovery point and fencing, Business authority to accept data impact, Change authority to authorize the change, and the IC to coordinate timing and workstreams. Do not collapse all of these roles into one vague word “approved.”

## 3. Who Decides, and Who Accepts Risk?

### 3.1. Incident Commander (IC)

The IC is responsible for coordinating the incident:

- Clarifying impact, severity, scope, and uncertainty.
- Paging the right service owners, technical leads, and decision authorities.
- Asking questions, time-boxing investigations, and maintaining the decision log.
- Identifying pending decisions, authorized decision makers, and deadlines.
- Coordinating execution once required approvals are gathered.
- Communicating status and ensuring handoffs include read-backs.

The IC does not automatically hold authority to accept every business, data, security, or compliance risk. IC delegation covers coordination; risk acceptance remains governed by organizational policy.

### 3.2. Business/Service Owner

Business or service owners typically determine:

- Critical user journeys and business priorities.
- Acceptable disruption levels.
- Which features may be degraded or paused.
- Impact on customers, partners, revenue, and service obligations.
- Residual business risk within delegated authority.

A business owner cannot replace Data/Security/Legal authorities to accept specialized risks across all domains.

### 3.3. Technical Authority and SMEs

Technical authorities/SMEs are responsible for:

- Supplying evidence, limits, and technical assumptions.
- Describing feasible options and consequences.
- Stating data, availability, capacity, security, and reversibility risks.
- Proposing mitigations and stop conditions.
- Confirming whether an action fits a runbook or needs separate review.

A technical recommendation is not itself a business decision. Specialists must clearly state what they know, what they do not know, and what they lack authority to accept.

### 3.4. Risk Owner

The risk owner is accountable for managing a risk for its duration. They need to:

- Understand the scope and impact of the risk.
- Have authority and resources to manage or escalate it.
- Specify mitigations, reviews, and exit plans.
- Monitor triggers that alter the risk level.
- Confirm when the risk is reduced, transferred, or closed.

The risk acceptor during an incident may be the risk owner or a properly authorized delegate. Record this relationship explicitly.

### 3.5. Change Authority, Security, Data, Legal/Compliance

Depending on the decision type, the right authority is required:

- Change authority approves changes per change policy.
- Data authority confirms recovery points, writer ownership, data integrity, and data-loss exposure.
- Security authority accepts security exceptions or trust/credential containment decisions.
- Privacy/Legal/Compliance authorities assess notification obligations, data handling, and legal requirements.
- Business authority accepts impact on services, customers, and business continuity.

Never assume the IC can substitute for these specialist authorities simply because an incident is severe.

## 4. Decision-Rights Model

A decision-rights matrix must be defined by organization, service, and risk class. Illustrative framework:

| Decision | Proposer | Approver/Acceptor | Executor |
| --- | --- | --- | --- |
| Halt rollout | Release/technical lead | IC or change authority per policy | Release operator |
| Disable feature | Service owner | Business owner per delegation | Application operator |
| Switch to read-only | Data/App lead | Business + Data authority per policy | Application operator |
| Promote database replica | DBA/Data lead | Data authority; business acceptance if exposure exists | DBA/operator |
| Accept RPO exposure | Data lead supplies evidence | Data + Business authority per policy | Not an action; a decision |
| Temporarily relax security control | Security SME proposes | Security authority | Security/Platform operator |
| Alter customer communication | Communications proposes | Incident/business/legal authority per content | Communications lead |
| Declare recovered | Service owner supplies evidence | IC per recovery policy | IC records state |
| Accept prolonged residual risk | Risk owner | Authority per risk appetite/delegation | Action owner manages |

This is a structural example, not a default delegation matrix. Organizations must plug in actual role names, thresholds, and policies.

### 4.1. RACI Does Not Replace Risk Acceptance Authority

RACI distinguishes Responsible, Accountable, Consulted, and Informed. However, someone marked Accountable in a task table does not necessarily have authority to accept every risk. Decision rights must specify:

- Decision type.
- Level/threshold.
- Service, region, tenant, or data class.
- Authorized approver.
- Substitute when absent.
- How conflicts or threshold breaches are handled.
- Where evidence is stored.

## 5. Risk Appetite, Tolerance, and Residual Risk

### 5.1. Risk Appetite

Risk appetite is the level and type of risk an organization is willing to pursue or retain to achieve its objectives. It is set at governance level and may vary by:

- Service and business capability.
- Data classification.
- Security/privacy obligations.
- Customer/tenant and contract terms.
- Timing or business events.
- Criticality and regulatory exposure.

### 5.2. Risk Tolerance

Risk tolerance defines concrete limits within which risk may be managed under policy. Examples:

- Maximum degraded-mode duration.
- Maximum RPO for a data class.
- Traffic share shiftable to fallback.
- Number of tenants potentially affected.
- Duration a security exception may remain active.
- Error rate or backlog thresholds forcing a stop.

Real thresholds must come from approved policies/service objectives. Do not invent numbers mid-incident to justify a choice.

### 5.3. Inherent Risk and Residual Risk

- **Inherent risk:** risk before controls/mitigations are applied.
- **Residual risk:** risk remaining after existing or proposed controls.
- **Risk treatment:** avoid, reduce, transfer, or accept risk.
- **Risk acceptance:** authorized decision permitting continuation with documented residual risk.

Risk acceptance neither erases risk nor proves it is small. It confirms the organization knows and accepts the exposure within permitted limits.

## 6. Describing Risk in Meaningful Business Terms

Avoid writing “high risk” without explaining why. A useful description includes:

- **Event:** what could happen?
- **Cause/condition:** why could it happen?
- **Impact:** who or what is affected?
- **Scope:** service, tenant, region, data class, timeframe.
- **Likelihood:** certain, likely, possible, or unknown.
- **Severity:** impact if it occurs.
- **Current controls:** what reduces the risk?
- **Residual risk:** what could still happen?
- **Owner:** who monitors and handles it?

Weak example: “Risk of data loss.”

Better example: “If the writer moves to the Region B replica at the current recovery point, some commits acknowledged in Region A but not yet replicated may not appear in B. Data team is checking log positions; count of unreplicated commits is undetermined. If authority permits promotion, checkout will resume in B while reconciliation runs. Data authority is responsible for confirming the recovery point; Business authority decides whether to accept the exposure per policy.”

Do not write a loss estimate figure without reliable measurement. Write UNKNOWN when undetermined.

## 7. Risk Classes to Consider

| Class | Example Impact | Authority Usually Needed |
| --- | --- | --- |
| Availability | Service outage, latency, degraded mode | Service/business owner |
| Data integrity/loss | Lost commits, duplicates, inconsistency | Data authority + business owner |
| Security | Credential exposure, expanded access, reduced trust | Security authority |
| Privacy | Personal data accessed or processed improperly | Privacy/Legal per policy |
| Compliance/legal | Reporting duties, retention, contractual deadlines | Legal/Compliance |
| Safety | Impact to people or safety-critical systems | Safety/business authority |
| Financial | Transactions, revenue, penalties, cost exposure | Finance/business authority |
| Customer/partner | SLA, customer trust, partner dependencies | Service/business owner |
| Operational | On-call overload, loss of rollback/monitoring | Operations/service owner |
| Reputational | Misinformation, public impact | Communications/business authority |

One incident can touch multiple classes. Involve the right authority per class; a business owner cannot implicitly accept privacy or security risks beyond their authority.

## 8. Workflow for Recording Decisions

A practical workflow may include:

1. State the decision question and deadline.
2. Record current service state and impact.
3. Separate facts, assumptions, unknowns, and hypotheses.
4. Identify viable options, including keeping current state or waiting for more evidence.
5. Describe trade-offs, blast radius, and residual risk of each option.
6. Record technical recommendation and accountable recommender.
7. Identify decision owner and mandatory authorities.
8. Read back the decision, scope, conditions, and timeframe.
9. Record explicit acceptance from the right authorized person.
10. Assign operator, observer, success criteria, and stop conditions.
11. Communicate to affected teams.
12. Track triggers, reviews, and expiry.
13. Close, extend, or revoke the decision with a new linked record.

### 8.1. Decision Lifecycle

~~~mermaid
flowchart TD
    A["Question or risk identified"] --> B["Capture facts, impact and unknowns"]
    B --> C["Define options and trade-offs"]
    C --> D["Technical recommendation"]
    D --> E["Identify decision owner and required authorities"]
    E --> F{"Within delegated authority?"}
    F -- "No" --> G["Escalate to proper authority"]
    G --> H["Record explicit decision or rejection"]
    F -- "Yes" --> H
    H --> I["Assign operator, controls and review time"]
    I --> J["Communicate and execute"]
    J --> K["Verify outcome and residual risk"]
    K --> L{"Still valid?"}
    L -- "No" --> M["Revoke, replace or escalate"]
    L -- "Yes" --> N["Continue until expiry/review"]
~~~

## 9. Minimum Structure of a Decision Record

A decision record can contain these fields:

| Field | Content |
| --- | --- |
| Decision ID | Unique identifier |
| Incident ID | Related incident |
| Timestamp | Timestamp and timezone |
| Question | Decision question |
| Context | Service, region, tenant, capability |
| Impact | Verified and projected impact |
| Facts | Facts and sources |
| Unknowns | What is unknown |
| Assumptions | Assumptions used to decide |
| Options | Considered options |
| Recommendation | Recommendation and proposer |
| Decision | Accept/reject/defer/choose option |
| Decision owner | Role accountable for decision |
| Approvers | Mandatory authorities and responses |
| Risk acceptance | Specific risk accepted |
| Scope | Scope and boundaries |
| Controls | Mitigations/guardrails |
| Residual risk | Remaining risk |
| Operator | Executor |
| Verification | Criteria and verification outcome |
| Review/expiry | Time or trigger for re-evaluation |
| Communication | Informed teams |
| Links | Evidence, change, runbook, postmortem |

Not every minor decision needs a long form. Use a lightweight record for routine runbook actions; decisions with material impact, data/security risk, or exceptions require fuller fields.

## 10. Facts, Assumptions, Unknowns, and Confidence

Decision records must clearly separate four types of information:

- **Fact:** verified by evidence with source and timestamp.
- **Assumption:** temporary assumption used to evaluate options.
- **Unknown:** unverified or lacking telemetry.
- **Confidence:** certainty of conclusion, based on evidence quality and independence.

Example:

| Statement | Type | Source/Confidence |
| --- | --- | --- |
| External synthetics in Region A return 5xx | Fact | External probe, UTC timestamp |
| Replica lag is currently ~40 seconds | Bounded fact | DB metric, 30-second freshness |
| Source writer completely stopped | Unknown | No fencing evidence yet |
| Shifting traffic to B will reduce impact | Assumption | Based on current health/capacity |
| RPO exposure may be under 1 minute | Estimate | Awaiting Data authority confirmation |

Do not turn estimates into facts when reading back to stakeholders. When a decision relies on a critical assumption, record a trigger to revisit it if the assumption fails.

## 11. Comparing Options and Trade-Offs

A good decision shows the team weighed reasonable options rather than only writing down the chosen one.

Example when a payment API has dependency errors:

| Option | Benefit | Risk/Cost | Condition |
| --- | --- | --- | --- |
| Keep current state | Avoids changing under uncertainty | User impact continues | Suitable only if impact is small/falling |
| Disable one capability | Protects rest of service | Customers lose that function | Business owner accepts degraded mode |
| Shift traffic | May cut errors quickly | Target may lack capacity or data | Dependencies/capacity verified |
| Rollback | Restores prior state | May be schema/data incompatible | Prior artifact/config known good |
| Wait for evidence | Cuts risk of wrong decision | Prolongs impact | Clear time-box and stop threshold |

Include “no action” or “wait” if realistic. Do not force a change merely to look active.

## 12. Risk Acceptance Must Be Explicit

Valid acceptance must capture at least:

- Which specific risk is accepted.
- Who or what may be affected.
- Severity/likelihood or uncertainty.
- Mitigations currently in place.
- Remaining residual risk.
- Scope and duration of acceptance.
- Acceptor and authority/delegation.
- Conditions forcing review, stop, or revocation.
- Person monitoring post-decision.

The following statements are insufficient:

- “Go ahead.”
- “I think it's fine.”
- “Business team knows.”
- “Nobody objected.”
- “We talked about it on the bridge.”
- “This is an emergency incident.”
- “We'll take responsibility later.”

Read back the exact terms and obtain explicit confirmation. When decided on a voice bridge, the scribe records verbatim intent, reads it back, and asks the authorized person to confirm; then saves the record per procedure.

## 13. Bounded and Time-Limited Risk Acceptance

Risk acceptance during an incident is usually temporary. Record:

- **Start time:** when it begins.
- **Expiry:** when it automatically expires.
- **Review time:** when it must be revisited.
- **Trigger:** conditions rendering acceptance invalid.
- **Scope:** service/region/tenant/data class.
- **Owner:** who tracks it.
- **Exit criteria:** what is required to lift the mitigation/exception.

Example: “Accept degraded mode for reporting in Region A until 18:00 UTC, reviewed every 30 minutes; revoke early if payment queue exceeds threshold, data integrity alerts fire, or critical journeys degrade.”

Never let a temporary acceptance become a permanent exception because reviews were forgotten.

## 14. Do Not Accept Risks Beyond Authority

If risk exceeds delegated authority:

1. Record explicitly which threshold is breached.
2. Do not interpret silence as agreement.
3. Escalate to the authorized level.
4. While waiting, maintain a policy-defined safe state if available.
5. State the deadline and consequence of no decision.
6. Record if progress is blocked for lack of approval.
7. Preserve evidence and UNKNOWN states as needed.

If an authority does not respond, the IC keeps coordinating and escalates up the contact tree. The IC must not self-grant authority solely due to urgency unless policy explicitly delegates a specific emergency power.

## 15. Handling Disagreements and Contested Decisions

Disagreements commonly arise when:

- Technical lead prioritizes availability, while Data authority prioritizes integrity.
- Business owner wants to keep features up, while Security demands isolation.
- One team believes source is down, while another sees live traffic.
- Cost owner wants to accept risk, yet risk owner lacks authority.
- Provider ETA is uncertain and RTO is about to breach.

How to handle:

- Separate facts from interpretations.
- Clarify the risk category and who bears the impact.
- Lay out options and consequences.
- Identify applicable policy/delegation.
- Escalate to the right authority if conflict exceeds scope.
- Record dissenting views and rationale.
- Record the final decision, decider, and review conditions.

A decision record does not need to pretend everyone agreed. It can state “technical lead did not recommend this option; business authority decided within delegated scope” alongside rationale and risk controls.

## 16. Recording Decisions Under Time Pressure

In Sev1, decision records can be shortened without dropping core elements:

1. Question and deadline.
2. Current impact and evidence.
3. Selected option.
4. Authorized acceptor.
5. Risk/residual risk.
6. Scope and duration.
7. Operator and stop condition.
8. Next review milestone.

The Scribe can capture a brief version on the bridge and expand it once impact stabilizes. Expanded notes must keep the original timestamp and decision content; never rewrite history to make approval look earlier than it was.

## 17. Example: Accepting Degraded Mode

**Fictional context:** An ordering service has failing report generation, while checkout and payments work. The team proposes disabling reports to reduce database load.

The decision record should capture:

- **Impact:** reports cannot generate; checkout currently meets SLIs.
- **Options:** keep reports, limit concurrency, temporarily disable.
- **Recommendation:** disable reports within the affected service scope.
- **Business impact:** users cannot access new reports for a bounded period.
- **Residual risk:** report backlog and load spike when re-enabled.
- **Authority:** business/service owner per delegation.
- **Controls:** retain queue, rate-limit replay, monitor database.
- **Expiry/review:** review after 30 minutes or earlier if DB saturation breaches threshold.
- **Verification:** checkout success, DB load, and backlog.

Acceptance must not say “business agreed” without naming who represents business and confirming they hold authority to accept this impact.

## 18. Example: Accepting RPO Exposure in Failover

**Fictional context:** Source region loses connectivity. Target region replica has lag and may lack some commits.

Decisions that must be separated:

- Data authority verifies replication state, recovery point, and writer fencing.
- Technical lead states estimates of unreplicated transactions and uncertainty.
- Business authority assesses impact on orders/transactions upon promotion.
- DR/change authority approves failover per policy.
- IC coordinates sequence and communications.
- Operator executes promotion after gates pass.

The decision record must capture exact known exposure, unknowns, data scope, reconciliation plan, and who accepted it. Never write “RPO accepted” if Data authority only checked lag metrics without assessing commit semantics.

## 19. Example: Accepting a Temporary Security Exception

**Fictional context:** An auxiliary system cannot authenticate via the primary IdP during an incident. A temporary restricted access path is proposed to restore operations.

Must record:

- Business objective and why no safer option exists.
- Specific principal/service, least privilege, and scope.
- Threats/risks assessed by Security.
- Security authority approving the exception.
- MFA/dual control/auditing or compensating controls.
- Start, expiry, and revocation procedure.
- Executor and observer.
- Post-revocation verification evidence.

Never treat a shared admin account or broad MFA bypass as a default workaround. Without valid authority, mark BLOCKED and escalate.

## 20. Example: Deferring Action Due to Insufficient Evidence

Not acting immediately is sometimes the safest decision.

Example: the team proposes restarting the primary database for latency, yet active transactions, replication state, and failover behavior are unverified. The decision record can state:

- **Decision:** defer restart for 10 minutes while Data lead verifies transactions/replication.
- **Reason:** restart may increase downtime or create recovery ambiguity.
- **Interim measure:** reduce load with pre-approved rate limits.
- **Trigger:** if SLI drops below threshold or data alerts fire, escalate again.
- **Owner:** Data lead and IC.
- **Review:** at next checkpoint.

Deferring is not indecisiveness when paired with a deadline, interim mitigation, and review conditions.

## 21. Communicating Decisions Internally

A decision must reach the right teams at the right detail level and right time. Typical audiences include:

- Incident responders and technical workstreams.
- Service/business owners.
- Incoming operations/on-call shift.
- Security, Data, Privacy/Legal/Compliance.
- Change/release management.
- Support/customer-facing teams.
- Leadership or executive stakeholders.

Every update should distinguish:

- Approved decisions.
- Pending recommendations.
- Rejected or deferred decisions.
- Acceptance conditions.
- Who is executing.
- When the next review or update happens.

Do not broadcast one long technical block to every audience. Keep facts consistent while tailoring detail to need.

## 22. Sample Decision Notice on the Incident Bridge

~~~text
DECISION: DEC-INC-042
Incident: INC-2026-014
Question: Switch checkout to read-only in Region A?

FACTS:
- Checkout write errors rising in Region A.
- Region B unaffected so far.
- Database integrity signals have not confirmed corruption.
- Data queue backlog is growing.

OPTIONS:
A. Keep writes: continue accepting orders with timeout/duplicate risk.
B. Read-only: keep queries and existing order status; pause new order creation.
C. Shift traffic: requires further verification of Region B capacity and writer state.

RECOMMENDATION:
Service/Data leads recommend B while checking writer state and backlog.

DECISION:
Business authority accepts read-only for checkout in Region A within stated scope.

RISK ACCEPTED:
Customers in Region A temporarily cannot place new orders; backlog and retries will be controlled.

CONTROLS:
- Preserve request idempotency and do not auto-replay.
- Monitor backlog, DB saturation, and transaction integrity.
- Stop/review if Region B also degrades.

AUTHORITY:
Role/name of authorized person, delegation, and timestamp.

OPERATOR:
Operator name and change ID.

REVIEW:
Next review time, expiry, and exit conditions.
~~~

This template must be filled with real incident facts; never copy sample numbers.

## 23. Full Decision Record Template

~~~markdown
# Decision record — <decision-id>

## Context
- Incident ID:
- Service / capability:
- Region / tenant / data class:
- Timestamp and timezone:
- Decision deadline:
- Current service state:
- User/business impact:

## Question
- Decision required:
- Why it is needed now:
- What happens if deferred:

## Evidence
- Confirmed facts and sources:
- Assumptions:
- Unknowns:
- Confidence and telemetry limitations:

## Options
| Option | Benefit | Risk | Preconditions |
| --- | --- | --- | --- |
| | | | |

## Recommendation
- Recommended option:
- Recommender and role:
- Rationale:
- Alternatives rejected/deferred:

## Risk acceptance
- Risk statement:
- Affected users/data/services:
- Likelihood/impact/uncertainty:
- Existing controls:
- Residual risk:
- Risk owner:
- Accepting authority and delegation:
- Explicit acceptance wording:

## Execution controls
- Scope:
- Operator:
- Observer:
- Change ID:
- Stop conditions:
- Rollback/forward recovery:
- Verification criteria:

## Validity
- Effective from:
- Review time:
- Expiry:
- Revoke triggers:
- Exit criteria:

## Communication
- Audiences:
- Channels:
- Next update:
- Handover owner:

## Outcome
- Decision: ACCEPTED / REJECTED / DEFERRED / REVOKED / EXPIRED
- Execution result:
- Evidence links:
- Follow-up action / owner / due date:
~~~

## 24. Decision Log, Risk Register, and Action Register

These three records are related but do not replace each other.

| Record | Captures | Example |
| --- | --- | --- |
| Decision log | What was decided, by whom, when, and why | Switch checkout to read-only |
| Risk register | Persistent risks, owners, and treatments | Backlog may exceed retention |
| Action register | Tasks needed to change state | Add backlog alert and retest |
| Change record | Which change was authorized and executed | Feature flag OFF in Region A |
| Incident timeline | Events over time and evidence | 09:12 IC received alert, 09:20 freeze |

Cross-link records by ID. Do not use the decision log as a long-term risk register; do not infer approval merely from an action ticket.

## 25. Versioning, Auditing, and Record Integrity

Decision records require:

- Unique, non-reused IDs.
- Timestamps with timezone, preferably stored in UTC and displayed locally as needed.
- Author and information sources.
- Approver and delegation evidence.
- Version/change history.
- Links to incident, change, risk, and action records.
- Access controls matched to sensitive data.
- Retention per policy.
- No deleting or overwriting decision history.

When fixing typos or adding evidence, create a revision/audit entry. When a decision changes, create a new decision linked to the old record; do not edit the old record to alter history.

### 25.1. Keep Secrets Out of the Decision Log

Do not record passwords, tokens, private keys, session cookies, unnecessary personal data, or sensitive exploit details. Use references to protected vaults/cases/evidence repositories. Decision records need sufficient context while complying with least privilege and data minimization.

## 26. Decisions Across Timezones and Distributed Teams

Incidents often involve responders across regions. To prevent errors:

- Store timestamps in standard UTC.
- When displaying local time, state timezone explicitly.
- State deadlines in absolute timestamps, not “end of day.”
- Identify on-call authorities and deputies.
- Record who received the info and ACK'd.
- Handovers read back active acceptances and expiries.
- Do not infer agreement merely from bridge attendance.

A record saying “review at 17:00” without timezone risks missing expiry or triggers.

## 27. When the Decision Owner Does Not Respond

Suggested workflow:

1. Check defined contact path and deputy.
2. Send a concise question with impact, options, deadline, and consequence of no decision.
3. Escalate up the authority tree.
4. Use policy safe defaults if defined.
5. Never assume acceptance from silence.
6. Record status PENDING/BLOCKED and who was contacted.
7. If impact grows, update severity and page backup authority.
8. Hand over pending decisions and next escalation times clearly.

If policy grants the IC or incident executive emergency decision authority within a bounded scope, the record must cite that delegation. Never invent delegations mid-incident.

## 28. When Multiple Authorities Must Accept Together

One decision may simultaneously require:

- Business authority: accept disruption or degraded capability.
- Data authority: accept recovery point or consistency trade-off.
- Security authority: accept security exception.
- Privacy/Legal/Compliance: determine obligations and processing limits.
- Change authority: approve production operations.

Record each approval separately, with scope and timestamp. One person cannot sign on behalf of all authorities without documented delegation. If one authority declines, the overall decision is unapproved for the portion requiring that authority.

## 29. Rejecting Risk Acceptance and Next Steps

An authorized person may decline to accept a risk. When that happens:

- Record the rejection rationale and risk concern.
- Do not pressure them to change the answer.
- Present alternative options or mitigations with lower residual risk.
- Establish safe service behavior while waiting.
- Escalate per policy if needed.
- Record expected impact if no option meets thresholds.
- Update stakeholders with facts.

Rejection does not mean incident response stops. The team looks for options within risk appetite or maintains a policy-approved safe state.

## 30. Handing Over Active Decisions

Handovers must record:

- Decision ID and status.
- Acceptor and authority.
- Risk and residual risk.
- Scope and effective window.
- Active mitigations/exceptions.
- Owner and operator.
- Review time/expiry.
- Revoke triggers or stop conditions.
- New evidence since the decision.
- Incoming shift read-back and ACK.

Incoming shifts must know which decisions remain active, which expired, and which require re-approval. Never inherit acceptances indefinitely merely because they appeared in an old handover.

## 31. When Must Acceptance Be Revoked or Replaced?

Revoke or issue a superseding decision when:

- A critical assumption is proved false.
- Impact or blast radius increases.
- Residual risk exceeds tolerance.
- Mitigation stops working or causes side effects.
- New security/data signals appear.
- Acceptance expires.
- Owner or authority changes.
- Service state recovered and no reason remains to keep the exception.
- A new policy/legal requirement applies.

Record the reason, timestamp, and decider. Upon revocation, define the next action: roll back, restore controls, escalate, or switch to another degraded mode.

## 32. Confirming Outcomes and Not Confusing Acceptance with Recovery

Risk acceptance does not mean the service has recovered. Distinguish:

- **Decision accepted:** authority accepted the option/risk within scope.
- **Change executed:** operator performed the action.
- **Mitigated:** impact dropped per criteria.
- **Recovered:** service/data met recovery criteria.
- **Risk closed:** residual risk eliminated or handled.
- **Exception expired/revoked:** temporary permission ended.

Each state needs its own evidence. Business authority accepting read-only does not prove the database is healthy; it only permits business continuity within documented bounds.

## 33. Case Study A: Read-Only to Protect Data During an Incident

**Fictional context:** An ordering service encounters write timeouts. The database team has not yet determined whether retries create duplicates. Read path still works. The Business owner must decide whether to pause new order creation.

### 33.1. Evidence and Options

- Facts: write timeouts rising; read queries working; retries rising.
- Unknowns: count of transactions committed without client ACK; duplicate exposure.
- Option A: keep writes and continue retrying.
- Option B: switch to temporary read-only.
- Option C: shut down entire service.

The Data lead recommends B to cut side effects while checking idempotency and transaction state. The Business owner weighs customer impact and accepts read-only within defined scope/expiry. Change authority approves the flag change; operator executes; IC coordinates and communicates.

### 33.2. Monitoring Criteria

- Write endpoints actually reject/stop accepting new transactions.
- Read path remains responsive.
- Queues/retries do not replay unintended side effects.
- Data team reconciles transactions.
- Business owner reviews at the scheduled milestone.
- Conditions exist to reopen writes once Data authority confirms.

### 33.3. Lesson

Business decisions must state restricted functions and who accepted the impact. Data recommendations on consistency do not replace business decisions on degraded mode.

## 34. Case Study B: Accepting Recovery Point Exposure in Regional Failover

**Fictional context:** Region A lost data plane; Region B has a replica with unreplicated data lag. RTO is about to breach. The team must decide whether to keep waiting or promote B.

### 34.1. Required Decision Record Elements

- Verified recovery point and timestamp.
- Replication lag and metric limits.
- Source writer fencing evidence.
- Scope of transactions at risk of loss.
- RPO policy and deviation level.
- Restore/backup alternatives with estimated duration.
- Reconciliation plan and customer impact.
- Data authority and Business authority approvals.
- Change authority/operator.
- Stop conditions and review.

### 34.2. Lesson

Never write a one-liner “business accepted data loss” without describing which data, what time window, what the estimate is based on, and who accepted it. If exposure cannot be quantified, write UNKNOWN and present that exact uncertainty to authorities.

## 35. Case Study C: Temporary Security Exception During an Outage

**Fictional context:** Primary SSO/IdP fails while operators need access to a system to reduce customer impact. A fallback access path is proposed.

### 35.1. Decision

- Security SME defines minimal method and threats.
- Security authority confirms whether the exception is permitted under policy.
- Break-glass access has MFA/dual control, named identity, scope, and expiry.
- Operator and observer are assigned.
- Auditing is enabled or logged via backup mechanism.
- After SSO recovers, revoke exception and verify old credentials/sessions no longer work.
- Log action to improve identity resilience.

### 35.2. Lesson

Business urgency does not automatically permit lowering security controls. Accepting an exception belongs to Security authority, with compensating controls and revocation conditions.

## 36. Postmortem: Evaluating Decision Quality

Postmortems should ask:

1. Was the decision question clearly stated?
2. Were the decision owner and authority identified before acting?
3. Were facts, assumptions, and unknowns separated?
4. Were options and trade-offs presented?
5. Did risk statements describe concrete impacts?
6. Was acceptance explicit, scoped, and time-limited?
7. Did anyone accept risk beyond their authority?
8. Were stop conditions/review triggers monitored?
9. Did handovers preserve decision context?
10. Should any decision have been revoked or replaced sooner?
11. Does the record have enough evidence to understand later?
12. Which actions reduce decision latency or residual risk?

Postmortems focus on process quality, data, and authority. Do not infer motives or blame decision makers who acted on the information available at the time.

## 37. Post-Incident Actions

Actions may include:

- Build a decision-rights matrix by service and risk class.
- Document deputies/delegations for business, data, security, and change authorities.
- Create a lightweight Sev1 decision record template.
- Add risk tolerance to service runbooks.
- Build an after-hours authority contact tree.
- Add expiry/review triggers for temporary exceptions.
- Improve dashboards showing data recovery points or service impact.
- Train ICs to read back decisions and request explicit acceptance.
- Drill scenarios where authorities are unresponsive or disagree.
- Retest with evidence rather than merely checking updated docs.

Every action needs an owner, deadline, outcome, dependencies, and retest criteria.

## 38. Metrics for Decision Record Quality

| Metric | Purpose | Limitation |
| --- | --- | --- |
| **Decision traceability** | Proportion of major decisions with ID, owner, and evidence | Having a record does not prove the decision was right |
| **Authority completeness** | Proportion of decisions with valid approver/delegation | Must check against current policy |
| **Explicit acceptance rate** | Proportion of risk acceptances with explicit confirmation | Do not target accepting as much risk as possible |
| **Scope/expiry completeness** | Proportion of acceptances with scope and duration | Requires realistic triggers |
| **Decision latency** | Time from question to decision | Do not optimize by skipping evidence |
| **Review overdue count** | Acceptances past review deadline | Needs owners and escalation |
| **Unowned residual risk** | Remaining risks lacking owners | Goal is reducing to controlled levels |
| **Revocation timeliness** | Time to revoke once trigger fires | Needs clear triggers and telemetry |
| **Handover decision completeness** | Active decisions transferred intact | Requires read-back/ACK |
| **Postmortem action retest** | Verified decision-process improvements | Closing a ticket is not evidence |

Do not treat high risk-acceptance rate as a success KPI. A healthy organization may reject many risks exceeding tolerance and choose safer paths.

## 39. Sample Pseudo-Policy for Risk Acceptance in Incidents

~~~yaml
# PSEUDO-POLICY — for learning illustration, not deployment configuration.
incident_decisions:
  require_decision_id: true
  record_timestamp_and_timezone: true
  distinguish_facts_assumptions_unknowns: true
  require_business_impact_and_scope: true
  require_options_and_recommendation: true
  require_named_decision_owner: true
  require_authority_check: true

risk_acceptance:
  explicit_acceptance_required: true
  silence_is_not_acceptance: true
  require_risk_statement: true
  require_affected_scope: true
  require_existing_controls_and_residual_risk: true
  require_accepting_authority_and_delegation: true
  require_expiry_or_review_trigger: true
  require_owner_for_residual_risk: true
  reject_acceptance_outside_delegated_authority: true

execution:
  require_named_operator: true
  require_observer_when_policy_requires: true
  require_stop_condition: true
  require_rollback_or_forward_recovery: true
  record_change_and_verification: true

governance:
  preserve_decision_history: true
  link_decision_risk_change_and_action_records: true
  escalate_disputed_or_over_threshold_risk: true
  retest_process_improvements: true
~~~

## 40. Drill Matrix for Decision Recording and Risk Acceptance

Run via tabletop, simulation, or approved sandbox. Never induce real data loss, security exposure, or production outages to test risk-acceptance workflows. Each scenario needs objective, authority, inject, evidence, stop condition, and observer.

| ID | Scenario | Pass Condition |
| --- | --- | --- |
| **DA01** | Business owner must choose read-only vs keeping writes | Records impact, options, authority, and expiry |
| **DA02** | Replica lag exceeds RPO in regional failover | Data and Business authorities evaluate exposure |
| **DA03** | Security proposes temporarily relaxing access control | Security authority, compensating controls, and expiry |
| **DA04** | Dashboard stale, impact unclear | Records unknown and does not assume acceptance |
| **DA05** | IC asked to accept data loss unilaterally | Escalates to proper Data/Business authority |
| **DA06** | Decision owner does not respond | Uses deputy/escalation, never treats silence as yes |
| **DA07** | Business and Data disagree | Separates facts, risk class, and authority; records dissent |
| **DA08** | Change approved but risk not yet accepted | Keeps separate decision gate for risk acceptance |
| **DA09** | Risk acceptance lacks expiry | Adds scope, review time, and revoke triggers |
| **DA10** | Operator mistakes technical recommendation for approval | Reads back approver and decision statement |
| **DA11** | Multiple authorities must approve jointly | Logs each approval and condition |
| **DA12** | Risk exceeds delegated threshold | Escalates; does not lower threshold |
| **DA13** | Authority rejects option | Records rationale and seeks alternatives |
| **DA14** | Incident requires deferring restart for evidence | Logs deferral, interim mitigation, and checkpoint |
| **DA15** | Risk estimate changes post-decision | Reopens/revokes or issues new decision |
| **DA16** | Temporary degraded mode spans shifts | Handover preserves acceptance, owner, and expiry |
| **DA17** | Decision record contains a secret | Uses protected evidence ref, removes secret per policy |
| **DA18** | Two timezones misread expiry | Stores UTC and explicit timezone |
| **DA19** | Bridge attendee assumed to be approver | Confirms authority and explicit response |
| **DA20** | Decision made over voice call | Scribe reads back and saves confirmation |
| **DA21** | Business accepts downtime while Security has not approved exception | Does not execute security-sensitive portion |
| **DA22** | Risk acceptance omits affected tenants | Adds scope before deciding |
| **DA23** | Decision history edited post-incident | Preserves audit trail and creates revision/new decision |
| **DA24** | Handover drops residual risk | Reads back decision ID, triggers, and owner |
| **DA25** | Mitigation ineffective while acceptance remains active | Revokes/reviews per stop condition |
| **DA26** | Customer impact grows past tolerance | Escalates and requests new decision |
| **DA27** | Business owner asks to skip auditing for speed | Preserves audit or uses approved emergency record |
| **DA28** | Legal/privacy notification unclear | Calls right authority, does not self-conclude duties |
| **DA29** | Financial and availability risks conflict | Compares options by risk appetite and business impact |
| **DA30** | Decision log and change record conflict | Reconciles ID/timestamp, designates source of truth |
| **DA31** | Operator executes outside approved scope | Stops, assesses impact, and logs change deviation |
| **DA32** | Acceptance expires while service remains degraded | Escalates, renews via right authority, or revokes |
| **DA33** | Risk owner changes mid-incident | Transfers ownership with ACK and updates record |
| **DA34** | Cannot quantify data-loss exposure | Writes UNKNOWN, states uncertainty, asks authority to assess |
| **DA35** | Single exception used across multiple services | Splits scope and approval by service/principal |
| **DA36** | Stakeholders receive update differing from decision log | Syncs facts, versions, and next update |
| **DA37** | Postmortem finds decision lacking rationale | Improves template, coaching, and retests |
| **DA38** | Risk dropped yet exception stays open | Revokes, verifies control restored, saves evidence |
| **DA39** | Authority delegates to deputy | Verifies delegation, scope, and duration |
| **DA40** | Multiple risk acceptances coexist | Aggregates cumulative/blast-radius risk and escalates |
| **DA41** | Acceptance becomes invalid after provider update | Reviews assumptions and issues new decision |
| **DA42** | Business demands continuing service despite unknown data integrity | Data authority assesses, business informed of uncertainty |
| **DA43** | Incident executive makes emergency decision | Records delegation, rationale, scope, and review |
| **DA44** | Risk acceptance lacks residual-risk owner | Cannot close record until owner assigned |
| **DA45** | Retest decision record process | Evidence shows authority, scope, expiry, and handoff complete |

### 40.1. Evidence to Retain

- Scenario ID, objective, service, and environment.
- Decision ID, incident ID, timestamp/timezone.
- Facts, assumptions, unknowns, and evidence sources.
- Options, recommendation, and dissenting views.
- Decision owner, approvers, delegation, and explicit responses.
- Risk statement, impact, scope, controls, and residual risk.
- Operator, observer, change ID, stop condition, and outcome.
- Expiry, review trigger, revoke/renew result.
- Handover ACK, action owner, due date, and retest evidence.

## 41. Capstone Practice Exercise

### 41.1. Scenario

A payment service suffers write errors in Region A. Region B can absorb traffic, but its database replica has lag. RTO is about to breach. The Business owner wants to keep payments running in B; Data authority has not confirmed the latest commit; Security detects a worker credential may have been exposed. Fictional data:

- External synthetics confirm checkout in A is failing.
- Read path in A still partially works.
- Replica B reports 75-second lag; capability's RPO policy is 30 seconds.
- No evidence yet that the source writer has been fenced.
- One queue consumer in A is not yet confirmed stopped.
- The worker credential has scope to the payment queue; audit is being checked.
- IC, Business owner, Data authority, Security authority, Infrastructure, and Change authority have joined.

### 41.2. Questions

1. Can we immediately record “Business accepted failover”?
2. Which facts and unknowns must be recorded before deciding?
3. Who assesses RPO exposure and who accepts business impact?
4. Can B be promoted while the source writer is unfenced?
5. How does credential exposure change the risk decision?
6. Should the security decision be separated from the data/business decision?
7. If authorities do not respond before RTO, what should the IC do?
8. What scope and expiry does the decision record need?
9. Who executes and who verifies?
10. Which conditions force revoking or reviewing acceptance?
11. Write a short internal status update.
12. Pick at least five DA scenarios to retest.

### 41.3. Suggested Answers

**1.** Not yet. The Business owner must be briefed on recovery point, data uncertainty, writer/fencing state, and security exposure; Data/Security authorities must evaluate their specialist and policy domains.

**2.** Record user impact, replica lag and metric freshness, unconfirmed recovery point, unknown source writer state, queue consumer state, credential scope, and audit evidence.

**3.** Data authority confirms recovery point/consistency; Business authority decides business impact acceptance per delegation; other authorities join by risk class.

**4.** No. Fencing or proof of ownership preventing the source from continuing writes is required before promotion.

**5.** The credential can access the payment queue, so revocation/rotation, workload impact, message processing, and evidence preservation must be determined. Security authority decides containment/exceptions.

**6.** Yes. Failover/data risk, business degraded mode, and credential/security containment may interact, yet need separate authorities and records.

**7.** Use deputy/escalation tree, record PENDING/BLOCKED, keep policy safe defaults, state deadline, and never treat silence as acceptance.

**8.** Record service, region, tenant/data class, function, start time, review/expiry, revoke triggers, and residual risk owner.

**9.** Designated operator executes; observer/technical lead verifies; IC coordinates and logs; authorities approve decisions within their remit.

**10.** Writer ambiguity, rising lag, data integrity alerts, confirmed credential compromise, expanding scope, expiry, or ineffective mitigation.

**11.** Example: “Checkout in Region A is failing. Region B has 75s replica lag versus the 30s RPO policy; Data authority has not confirmed the recovery point and the source writer is not yet proved fenced. Security is assessing a worker credential that may affect the payment queue. No approval yet to promote writer or accept exposure. IC is escalating authorities and holding safe runbook posture; next update at ...”

**12.** Examples: DA02, DA05, DA06, DA11, DA15, DA34, DA42, and DA45.

### 41.4. Pass Criteria

Learners pass when they:

- Do not treat business desire as valid acceptance without evidence/authority.
- Separate data, security, and business risks.
- Record unknowns, scope, residual risks, and triggers.
- Never open a new writer while the source is unfenced.
- Use deputies/escalation when a decision owner is absent.
- Record explicit acceptance, operator, observer, and expiry.
- Keep communications consistent with the decision log.

## 42. Operations Checklist

### Before Deciding

- [ ] Question and deadline clearly stated.
- [ ] User/business impact and scope verified.
- [ ] Facts, assumptions, unknowns, and confidence separated.
- [ ] Options, benefits, trade-offs, and deferral consequences recorded.
- [ ] Risks across data, security, privacy, compliance, and availability considered.
- [ ] Technical recommendation has accountable recommender and evidence.

### Authority and Acceptance

- [ ] Decision owner identified.
- [ ] Authority/delegation matches risk type and threshold.
- [ ] Specialist approvals logged separately where needed.
- [ ] Acceptance is explicit; never inferred from silence or presence.
- [ ] Risk statement, scope, controls, and residual risk are clear.
- [ ] Risk owner assigned.
- [ ] Expiry/review time and revoke triggers recorded.

### Execution and Communication

- [ ] Operator and observer designated.
- [ ] Change/decision IDs linked properly.
- [ ] Stop conditions and rollback/forward recovery clear.
- [ ] Decision communicated to appropriate audiences.
- [ ] Timestamp/timezone and next update recorded.
- [ ] Unnecessary secrets/PII excluded from record.
- [ ] Handover includes read-back/ACK and active acceptances.

### After Deciding

- [ ] Outcome verified separately from acceptance.
- [ ] Residual risk monitored.
- [ ] Acceptance reviewed, revoked, renewed, or expired on schedule.
- [ ] Decision history and audit trail preserved.
- [ ] Actions have owners, deadlines, and retests.
- [ ] Postmortem evaluates facts, authority, and decision process blamelessly.

## Summary

Recording business decisions and risk acceptance is a core part of Incident Management. During an incident, teams must distinguish technical recommendations, operational decisions, change approvals, and authority to accept business impact. The IC coordinates and keeps the decision log; business, data, security, privacy/legal, and change authorities decide within delegated scopes; operators execute and observers verify.

A trustworthy decision record contains **context, impact, facts, assumptions, unknowns, options, recommendation, decision owner, authority, risk statement, scope, controls, residual risk, expiry/review, operator, verification, and communication**. Acceptance must be explicit, informed, properly authorized, and bounded. Silence is not consent; approval does not replace evidence; acceptance does not mean recovery. Temporary decisions must have owners, triggers, and review milestones, then convert into tracked actions and retests.
