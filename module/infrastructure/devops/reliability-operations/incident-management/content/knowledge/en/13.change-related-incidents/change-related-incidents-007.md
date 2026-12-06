# Executing Emergency Changes with Approvers and Evidence

At 02:17, the payment service is in a severe incident: the completion rate of valid transactions is dropping rapidly, the retry queue is growing, and the payment provider is showing signs of saturation. An engineer identifies a recently modified retry configuration as a likely load-amplifying candidate. The value can be reverted to its previous setting with a short operation, but this is production, with the potential to impact payment data and multiple teams' systems. The on-call responder asks: **"During an emergency incident, do we need to wait for approval? Who is allowed to approve? If there is no time to write a long change request, what evidence must we keep?"**

The mature answer is neither **"every change must go through a lengthy meeting"** nor **"during a SEV1, anyone can fix whatever they want."** A capable response organization designs **pre-authorized emergency change paths or fast risk-based approvals**, containing enough information for the decision-maker to understand **the impact of acting, the impact of not acting, their own authority, and the success verification criteria**. Evidence must be recorded on the timeline before, during, and after the change to prevent a hotfix from becoming the trigger of a new incident.

The lesson **"Executing Emergency Changes with Approvers and Evidence"** belongs to the **Change-Related Incident Response** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its content connects with detection capabilities, severity classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills.

> **Core Principle:** Urgency can **shorten the decision path**, but it does not automatically erase the requirements for **proper authority, safety boundaries, decision evidence, impact verification, and accountability**. Evidence exists to protect users, not to manufacture paperwork to legitimize actions after an incident.

All scenario names, timestamps, metrics, decision templates, and illustrative commands are **academic hypotheticals**; they are not the policy of any specific company. Approval authority, response times, break-glass procedures, and recording obligations must follow your organization's actual policies and systems. This lesson does not instruct bypassing security controls, performing unauthorized data modifications, or concealing audit trails.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **normal changes, pre-approved changes, standard changes, emergency changes, and out-of-process changes** based on risk and actual authority.
2. Recognize when the **speed of impact reduction** is significant enough to warrant an emergency change flow, versus when something is merely a high business priority that can still wait.
3. Identify the **proposer, approver, execution owner, verifier, data owner, and Incident Commander**; understand separation-of-duties principles according to organizational capacity.
4. Prepare a **minimum pre-change evidence packet**: user state, hypothesis, scope, risk, options, authority, stop condition, and expected signal.
5. Record **who approved what, when, through which channel, and under what authority**, including valid pre-authorization or break-glass cases.
6. Execute according to **a controllable plan**, protecting data, security, dependencies, and observability; never treat an approved change as proof that it is safe.
7. Distinguish **decision evidence, execution evidence, effective-state evidence, and outcome evidence**.
8. Handle cases where **the approver is unresponsive, scope expands, the change cannot be rolled back, or telemetry is lost** without concealing unauthorized actions.
9. Communicate transparently, conduct blameless postmortems, and drill emergency approval flows for off-hours on-call shifts.

## 2. What Is an Emergency Change?

An **emergency change** is a change that must be evaluated and executed under an expedited priority process because **delay could cause or prolong severe impact** to services, users, data, operational safety, or security. It may be a config revert, feature flag off, traffic shift, emergency patch, restoration of legitimate permissions, change to isolate a faulty zone, or data protection measure.

Key point: **the "emergency" label describes time-sensitivity and risk urgency; it does not by itself prove an action is safe or authorized.**

| Change Category | Goal | Example | Control Mechanism |
|---|---|---|---|
| **Normal / routine** | Schedulable improvements with full review | Framework upgrade next week | Standard change management process |
| **Standardized, low-risk / standard per policy** | Repeatable operations, pre-designed/tested and pre-authorized | Switching a feature to fallback per standard runbook | Pre-defined trigger conditions, limits, and audit |
| **Emergency** | Reduce ongoing impact or prevent imminent severe risk | Reverting a retry policy causing an outage | Emergency authority, fast decision, strict verification |
| **Emergency security change** | Block exploitation or maintain mandatory protection | Isolating a suspected leaked key, patching an actively exploited rule | Coordination across Security/Incident/Change Authority |
| **Out-of-process change** | Does not meet authority or mandatory conditions | Directly editing a payment table without audit because "it's too urgent" | **Cannot be legitimized simply by calling it an emergency** |

Terms like *standard/normal/emergency* may be defined differently across organizations. Apply your internal classification rather than inventing an apparently valid approval mechanism from wording alone.

### 2.1. Emergency Changes Differ from Routine Incident Response

An incident is **a service state requiring response**. An emergency change is **a decision to alter the environment in order to respond**. Some incidents are mitigated using actions already pre-authorized in a runbook; some emergency changes are performed proactively to prevent a security incident or critical certificate expiration before a visible outage occurs.

Therefore:
- **Not every incident requires opening a new emergency change** if the action already falls under pre-approved authority and runbooks.
- **Not every emergency change implies declaring a SEV1**, since incident severity is classified by impact and risk per policy.
- **One incident may involve multiple changes**, each carrying different risks and requiring different authorities.
- **An approved change does not mean an incident is restored**.

### 2.2. What Makes a Request Truly Urgent?

Ask:
1. If not executed within the current window, **what concrete harm will users, data, or security suffer**?
2. Is the impact spreading, or is there a **hard deadline** such as an expiring certificate, loss of redundant capacity, or active exploitation?
3. Is there a **lower-risk mitigation** or a pre-authorized change available?
4. Can it be safely deferred to the normal process?
5. What **operational risks of the action itself** is the decision-maker accepting compared to the risk of waiting?

"Wanting to make a demo on time," "the release is late," or "a manager asked for it today" does not automatically constitute an emergency without urgent impact meeting policy criteria.

## 3. Why Both an Approver and Evidence Are Needed

An emergency change faces two opposing pressures:
- **Slow decisions:** users continue experiencing errors, error budget burns down, and data may suffer further corruption.
- **Uncontrolled decisions:** an incompatible config revert can introduce new failures, destroy evidence, cause data loss, or dangerously widen security permissions.

The **approver** confirms that the organization has grounds to accept the risk of an operation within their delegated authority. **Evidence** helps the approver understand the choices, the operator execute accurately, and the verification group confirm the outcome afterward.

### 3.1. Four Questions for Every Emergency Change

| Question | Meaning |
|---|---|
| **Why must this be done now?** | Impact of waiting, ongoing user/risk exposure, remaining time window |
| **What is actually changing?** | Scope, artifact/config/route/data, what stays unchanged, and dependencies |
| **Who has authority to approve and who executes?** | Authority by risk category, backup approver, decision audit trail |
| **What evidence shows it is both safe and effective?** | Safety gates, tests, before/after metrics, stop conditions, data integrity |

A bare "OK" in chat without context is often **insufficient to know what was approved**. At a minimum, it must be tied to a change ID/incident ID and specify scope, action, and conditions.

### 3.2. Risk Decisions Differ from Technical Decisions

A specialist may say "this rollback command works," but that does not mean they have the authority to accept the risk of data loss. Conversely, a person with approval authority can accept **a level of risk** but may not be able to verify whether an operation has been tested. A mature process requires **the right person answering the right question**: domain/data/security review according to risk, technical lead assessing feasibility, change authority approving when required, and the IC coordinating overall impact.

## 4. Incident Command Context and Authority

Roles should be established early in an incident; smaller organizations may combine roles, but **final accountability and authority must remain clear**.

| Role | Responsibility for Emergency Changes | Limits |
|---|---|---|
| **Incident Commander (IC)** | Prioritize user protection, coordinate timing, decide actions/checkpoints within incident process boundaries | Does not automatically hold authority to bypass data/security change controls |
| **Technical/Operations Lead** | Propose solutions, assess technical risks, required tests, expected signals, and stop conditions | Cannot substitute for approval authority if policy requires another approver |
| **Change Authority / Emergency Approver** | Approve or deny a change category within authority, weighing risk of acting vs. waiting | Does not replace execution verification and outcome checks |
| **Action/Execution Owner** | Execute the exact approved operation, recording timestamps, status, and results | Must not unilaterally expand scope or swap in a different operation |
| **Release/Platform Owner** | Verify artifacts, rollouts, routing, config precedence, automation, and GitOps/IaC | Does not independently validate business data correctness |
| **Data/Domain Owner** | Verify transaction correctness, migrations, idempotency, source of truth, and data repair rules | Cannot accept data loss outside business authority |
| **Security Lead** | Verify secrets/IAM/WAF, exploitation risk, access controls, and audit | Must not arbitrarily block service recovery without risk balance |
| **Scribe / Timeline Keeper** | Record evidence, approver, scope, timestamps, decisions, versions, and outcomes | Must not alter decision history after the incident |
| **Communications Lead** | Share confirmed facts, unknowns, impact, and next update time | Must not declare restored based solely on approval or job success |
| **Service/Business Owner** | Define core functionality, restored criteria, customer consequences, and obligations | Cannot grant technical/security permissions outside policy |

### 4.1. Approver Is an Authorized Role, Not Just "Whoever Is Online"

Someone may respond quickly yet **lack authority to approve a specific change category**. A manager may own business priorities but not be authorized to approve a database restore. A DBA may be permitted to run a migration but not hold authority to accept losing accounting transactions. For off-hours shifts, the system must have a pre-defined **authority matrix and designated backups**.

### 4.2. "Approve" Does Not Mean "Execute Yourself"

Separating the **reviewer, approver, and executor** enables independent validation of assumptions. When a team is small and lacks personnel to separate all roles, compensating controls permitted by policy are needed: pre-approved runbooks with clear bounds, independent post-action verification, or audited retrospective review. **Do not assert the two-person rule as a universal requirement**; the level of separation depends on the system and actual risk.

## 5. Risk-Based Authority Matrix

The following table is an **analytical template**, not the real authorization policy of any specific company.

| Change Type | Who May Be Authorized to Execute | Authority/SME Checks Required by Risk | Key Evidence |
|---|---|---|---|
| **Pause promotion** | On-call/release owner with standard permissions | IC per process and release owner | Breached guardrail, active stage, pause verification |
| **Rehearsed flag-off** | On-call with pre-authorization | Domain Owner if flag has side effects | Cohort, rollback path, effective evaluation |
| **Scoped config revert** | Config owner | Technical Lead/Change Authority per policy | Before/after values, precedence, data/capacity |
| **Regional traffic shift** | Traffic/platform owner | IC, capacity owner, Data Owner if writers are involved | Capacity, routing, replication, actual traffic |
| **Application hotfix** | Release owner with code SME | Emergency change authority, reviewer/Domain Owner | Artifact, tests, canary, fallback |
| **Schema migration/data repair** | Authorized data operations | Data Owner + corresponding business authority | Snapshot/checkpoint, invariants, dry-run, reconciliation |
| **Restore from backup/PITR** | Authorized data/infra group | Business/Data/DR authority per RPO/RTO | Restore point, potential data loss, fencing |
| **IAM/secret/WAF security action** | Authorized security/platform | Security Lead and corresponding change authority | Threat/risk, least privilege, audit, verification |
| **Break-glass access** | Authorized identity holder per emergency mechanism | Emergency access authority per policy | Reason, expiration, session recording/audit, revocation |

**A single change may fall into multiple categories.** For example, shifting traffic to a backup region is also a write-source change: routing authority alone must not be applied if there is a risk of split-brain.

### 5.1. A Concrete Case Requiring Multiple Perspectives

A SEV1 checkout failure is caused by a retry storm. Proposal: disable the retry policy. If retries only affect idempotent requests, a standard runbook may suffice. If retries involve uncertain payment states, the Data Owner must verify that transactions will not be dropped or double-charged. If rolling back the policy also weakens WAF or API permissions, the Security Lead must be consulted. **Each stakeholder must deliver a conclusion on the risk within their domain**, rather than waiting for everyone to agree on the root cause.

## 6. Principles of Fast Yet Accountable Approval

An effective emergency decision follows this lifecycle:

~~~mermaid
flowchart TD
    A["Confirm impact and SEV/risk"] --> B["Select action likely to reduce harm"]
    B --> C["Identify authority/preapproval and owners"]
    C --> D["Minimal evidence packet: reason, scope, safety, expected"]
    D --> E{"Meets authority and safety gates?"}
    E -- "Yes" --> F["Approve with trace/ID or invoke pre-approved authority"]
    E -- "No" --> G["Block operation, seek safe mitigation, or escalate"]
    F --> H["Execute under control, record audit"]
    H --> I["Verify effective state, SLI, and data invariants"]
    I --> J{"Outcome meets scope?"}
    J -- "No" --> K["Stop/fallback, reopen decision"]
    K --> D
    J -- "Yes" --> L["Report mitigated/restored per evidence"]
    L --> M["Reconcile backlog, postmortem, and action items"]
~~~

### 6.1. Approval Time Is Part of Recovery Capability

If it takes 40 minutes just to find out **who** has authority to approve a standard rollback, the problem is not only the on-call responder: the organization lacks an authority map, backup approvers, or pre-authorization. Improvements should include:
- Clear primary and backup owners for each change category.
- Runbooks with pre-defined safety gates and execution authority.
- A way to display brief evidence directly inside the incident record.
- Escalation mechanisms when the primary approver does not respond.
- Drills conducted during hours with minimal staffing.

A **fixed approval SLA** is not needed for every risk level. Requiring two-party consensus for an irreversible data change may be justified, whereas a pre-authorized pause promotion should not be blocked by an unnecessary meeting.

### 6.2. Pre-Execution Approval Is the Default; Exceptions Must Be Justified

Standard processes usually require an authorized person to decide **before execution**. Some organizations permit:
- **Preapproved emergency actions:** runbook actions authorized in advance under clear conditions.
- **Automated safeguards:** systems that automatically halt rollouts on guardrail breach, pre-designed and audited.
- **Break-glass paths:** special mechanisms for urgent situations when normal paths are unavailable, governed by explicit authority, limits, and audit per policy.

**Retrospective approval does not automatically turn an unauthorized action into a valid one.** If policy provides an emergency exception for immediate danger, the **justification, applicable clause, actor who invoked it, timestamp, audit, and immediate post-notification** must be recorded per procedure. A general incident must never be cited as an excuse to bypass authority and conceal operations.

## 7. What Evidence Is Needed Before Approval?

An approver cannot wait for a 20-page report while the system is failing; they need **a decision-ready evidence packet**, typically readable as a short summary.

| Evidence Piece | Question to Answer | Example |
|---|---|---|
| **Impact** | Who is failing, how severely, and how fast is it evolving? | Checkout good-event rate dropped in region A since 09:12 |
| **Evidence source** | Where do the facts come from, how fresh are they, and what are their limits? | SLI dashboard + synthetic check + support |
| **Working hypothesis** | Which mechanism does the action target, and what is the confidence level? | Retry change may be amplifying provider calls |
| **Urgency** | What additional harm occurs if we wait? | Pending transactions rising, provider near quota |
| **Proposed action** | Exactly which key/route/artifact/process will change? | Revert payment.retry_count from 5 to 2 |
| **Scope** | Which region, service, tenant, cohort, environment, and dependencies? | Checkout API production region A, related adapter |
| **Alternatives** | Is there a lower-risk pause/flag-off/limit? | Pause rollout, temporary load-shed |
| **Safety checks** | Are there data, security, capacity, or stateful side-effect risks? | Idempotency check, downstream capacity |
| **Execution owner** | Who has sufficient authority and skill to operate? | Assigned config on-call |
| **Expected signal** | If right, which metric/journey must improve? | Attempts/transaction drops, success SLI rises |
| **Stop/fallback** | When to halt, revert, degrade, or escalate? | Duplicate state, rising provider saturation |
| **Verification owner** | Who verifies runtime, data, and user impact? | Technical lead + Data Owner |
| **Approval identity** | Who holds authority and via which channel? | Emergency approver in change record |
| **Checkpoint** | When to review evidence and conclude? | After effective time + observation window |

### 7.1. Separating Facts, Hypotheses, and Unknowns

A good packet states:
- **Fact:** "Retry attempts on the adapter increased after 09:12; p95 provider latency rose."
- **Hypothesis:** "The new config revision may be amplifying retries."
- **Unknown:** "Whether the provider also has an independent outage; how many transactions committed despite client timeouts."

If a hypothesis is uncertain, **a low-risk mitigation with a clear verification path** may still be permitted. However, when an action can delete data or widen permissions, the evidence and safety threshold must be higher. **Never turn a hypothesis into a fact just to get faster approval.**

### 7.2. Root Cause Is Not Always Required

Distinguish between:
1. Evidence sufficient to know **users are affected**.
2. Evidence sufficient to **attempt a safe mitigation**.
3. Evidence sufficient to establish **root cause and a permanent fix**.

Incident teams often need to act at step 2 before reaching step 3. However, if it is unknown whether older binary A can safely read newer data, that is missing information **directly tied to the safety of the rollback itself** and cannot be skipped.

## 8. Four Layers of Evidence Across the Change Lifecycle

This section is critical to avoiding the trap of "it was approved, so it's done."

| Layer | Question | Suggested Evidence | Failure If Missing |
|---|---|---|---|
| **A — Decision evidence** | Who approved which decision, and why? | Change ID, scope, approver, time, risk, conditions | Unclear authority or permitted scope |
| **B — Execution evidence** | Who executed what, where, and when? | Audit log, job ID, commit/artifact/config revision | "Clicked the button" without knowing actual operation |
| **C — Effective-state evidence** | Did runtime reach the intended state? | Version labels, effective config, routes, job state, DB state | Job succeeded while instances/traffic did not change |
| **D — Outcome evidence** | Are users and data experiencing less harm? | SLI, traffic, end-to-end journeys, invariants, reconciliation | Treating dashboards as green while transactions remain wrong |

### 8.1. Illustrative Evidence Chain

~~~text
DEC-17: Approver accepted controlled retry policy revert at 02:22
  -> CHANGE-17: Config service saved revision 48 at 02:24
  -> RUNTIME: 24/24 target instances effective revision 48 at 02:26
  -> USER OUTCOME: checkout completion improved by 02:31
  -> DATA: payment pending cases handed to reconciliation owner
  -> STATUS: IC declared restored for new transactions at 02:38
~~~

A count of 24/24 is only meaningful if the inventory has been fully verified; silent instances must not be dropped from the sample. "Checkout improved" must include the SLI definition, traffic volume, and observation window. **Approval does not replace runtime and customer evidence.**

### 8.2. Evidence Is a Traceable Chain, Not a Pile of Screenshots

A valuable audit trail links:
- Incident ID ↔ decision/change ID.
- Plan ↔ commit/revision/job ID.
- Approver ↔ authority, scope, and conditions.
- Operator ↔ runtime events.
- Effective timestamp ↔ SLI/user journeys.
- Data consequences ↔ owner and reconciliation plan.

Sensitive records do not need to be dumped into one shared file. **Linking to access-controlled source systems**, recording non-sensitive hashes or revisions, and preserving retention reduces data leakage risk.

## 9. Approving Under Time Pressure: A Short "Decision Packet"

Below is a sample message usable when allowed by channel policy; **it does not replace formal authorization workflows**:

> **INC-EXAMPLE-707 / Emergency change request, 02:20 UTC+7**  
> **Impact:** checkout success dropping in region A; provider retries rising, pending data under inspection.  
> **Proposal:** revert only payment.retry_count from 5 to 2 on checkout API production region A; no DB schema, IAM, or route changes.  
> **Urgency:** provider load continues rising and users are hitting timeouts.  
> **Safety:** value 2 is verified compatible with current API; Data Owner confirmed no replay of unknown payments; capacity and telemetry are monitored.  
> **Expected:** attempts/business transaction drop; checkout success rises without total traffic dropping.  
> **Stop:** data errors, rising provider saturation, or inability to verify effective state.  
> **Owner:** Config On-call; **Verification:** Technical Lead/Data Owner.  
> **Approval request:** Emergency Change Authority to approve this exact scope or state conditions/denial; decision linked to DEC-17.

The approver should reply with an **identifier-bound scope**:

> **DEC-17, 02:22 UTC+7 — Approved** for changing payment.retry_count 5 → 2, production region A, under the documented safety/stop conditions; executor is Config On-call. Expanding to region B, changing routes, or modifying data requires a separate assessment and decision.

This is an example. In organizations using ITSM/tickets and electronic signatures, information must be recorded in **the policy-recognized approval channel**; a chat message cannot self-qualify when policy forbids it.

## 10. Distinguishing Approval and Denial Outcomes

A decision is not just a binary "OK/NO."

| Status | Meaning | Next Action |
|---|---|---|
| **Approved within scope** | Permitted for the exact action/scope/conditions | Execute and record audit |
| **Preauthorized** | Runbook/policy already granted authority when trigger conditions are met | Verify trigger, record authority usage and outcome |
| **Conditionally approved** | Permitted once conditions are satisfied | Gather required evidence; do not execute until conditions hold |
| **Denied** | Not permitted under current scope | Record reason, switch to safe alternative or escalate |
| **Deferred pending evidence** | Essential information is missing | Collect only needed evidence; apply other mitigation if available |
| **Escalated** | Exceeds recipient's authority | Route to the proper approver/authority per policy |
| **Timed out / unavailable** | Approver did not respond within a reasonable window | Use backup path; never treat silence as consent |
| **Emergency exception invoked** | Special mechanism used under specific policy clauses | Record trigger/actor/expiry/audit and retrospective review as required |

### 10.1. Approval Conditions Are Not Suggestions

If an approver states "region A only and do not touch the database," the action owner must not expand to region B simply because region B is also failing. That is a **scope change**, requiring new impact assessment, authority, and evidence. If an action has already exceeded scope, do not erase history; report the truth immediately and contain any emerging risk.

### 10.2. No Response Is Not Approval

If the primary approver is unavailable:
1. Verify you are contacting the right escalation path.
2. Switch to the backup approver or alternate authority per policy.
3. Check which actions are already preauthorized to reduce harm immediately.
4. Limit blast radius using safe measures within current permissions.
5. If a valid break-glass path exists, use it only when **conditions are met** and immediately record required evidence.
6. Never treat silence as "approved."

### 10.3. Recording Decisions with Accurate Timestamps

Timestamps should include timezone for:
- When proposed.
- When approved/denied/conditioned by the authorized party.
- When execution starts and finishes.
- When runtime becomes effective.
- When impact is verified.
- When decisions are made to expand, roll back, or declare restored.

Record **event time** separately from **log ingestion time** when delays exist; avoid retroactively rewriting chronology after an incident.

## 11. Minimum Safety Gates Before Every Emergency Change

A procedurally approved change is **not necessarily technically safe**. Before execution, the technical lead and system owners must confirm mandatory constraints.

### 11.1. Gate A — Business and Data Correctness

- Can the change **write, delete, or transition state** for data, payments, orders, access rights, or user content?
- If rolling back code/config, can the older version still **read and write** new data, current schemas, and published events accurately?
- Are there timed-out requests that the provider may have completed, requiring **idempotency and reconciliation**?
- Are active migrations, backfills, or queue consumers running that need a **safe checkpoint**?
- Could the operation drop audit logs, purge DLQs, cause duplicate charges, corrupt balances, or trigger invalid state transitions?
- If data restore is needed, are RPO/RTO, replication, single-writer fencing, and accepted data loss clear?

**Never pass this gate by saying "we have backups."** Having a backup does not mean restoring it will avoid losing valid transactions recorded after the backup point.

### 11.2. Gate B — Security and Permissions

- Are old credentials/secrets still valid, uncompromised, and permitted to be reactivated?
- Could reverting an IAM/WAF/network policy reopen overly broad permissions or attack paths?
- Does the action owner hold proper permissions adhering to least privilege?
- If break-glass is used, are expiration, audit, notification, and revocation mechanisms in place?
- Does evidence entered into the record redact private data, tokens, and sensitive payloads?

**Never reactivate a key revoked due to suspected compromise because of an outage** without security authority and assessment.

### 11.3. Gate C — System and Dependency Impact

- Which regions, clusters, services, or tenants are affected directly and indirectly?
- Can the stable pool and database/provider handle traffic after a shift?
- Are **autoscaling, GitOps, scheduled jobs, or retries** continuing to mutate state?
- Is the revert mechanism atomic, or can it leave a partially applied state?
- Is there a canary, staged rollout, load-shedding, or degraded mode to limit blast radius?
- If the action fails, how do we stop, roll back, or fix forward safely?

### 11.4. Gate D — Observability and Verifiability

- Is there a **before-and-after** measurement path for revision, effective config, traffic, error rate, SLIs, and business journeys?
- Is segmentation representative: region, tenant, version, cohort, client?
- Can we detect **data loss risks**, not just HTTP 5xx?
- Are sample sizes valid and measurement sources healthy?
- If a key metric is unavailable, is there an acceptable alternative signal?
- Who holds authority to declare effectiveness and over what observation window?

If the observability gate fails, not every mitigation is banned; however, **you cannot proceed with a high-risk action as if it were verified**. Add signals or pick a lower-risk option.

### 11.5. Gate E — Decision Validity

- Has the **right authority** been identified for this scope?
- Does the approval carry the proper **timestamp and reference**, or is pre-authorization properly invoked?
- Has the action owner read back and understood the approval conditions?
- Is an independent reviewer involved where risk and policy require one?
- Is there an escalation path if the action exceeds scope?
- Is an appropriate internal/customer communication plan in place?

**Do not treat this checklist as a point-scoring exercise.** A single failure on data or security can make an option unacceptable even if every other item is complete.

## 12. Action Risk, Delay Risk, and Reversibility

Emergency decisions must compare **the consequences of acting**, **the consequences of not acting**, and **the consequences if the plan fails**.

| Scenario | If We Wait | If We Act | Decision Condition |
|---|---|---|---|
| **Pause promotion** | Faulty canary spreads to more users | May temporarily delay release, minimal side effects | Often pre-authorized if guardrails are clear |
| **Flag-off secondary flow** | Users keep hitting bug | Loss of certain features or interrupted sessions | Verify fallback and data handling |
| **Revert retry count** | Provider remains congested | May slow transaction completion or raise pending count | Know idempotency, downstream load, and expected signal |
| **Full regional shift** | Users in failed region stay broken | Target region overloaded, split-brain if writes occur | Capacity, replication/fencing, regional authority |
| **Restore database** | Current data corrupted or inaccessible | May lose valid transactions after restore point | Data/Business Authority, RPO/reconciliation |
| **Emergency secret rotation** | Expired or leaked secret keeps creating risk | Unupdated clients hit auth failures | Security review and appropriate fallback |
| **Production hotfix** | Ongoing impact continues | Regressions, untested code, release conflicts | Review/test/canary and stop path |

### 12.1. An Illustrative Delay-Cost Estimate

Suppose there are 1,500 eligible transactions/minute, current failure rate is 8%, and normal baseline is 0.5%. If traffic and failure rate hold steady for 12 minutes:

\[
1\,500 \times (0.08 - 0.005) \times 12
= 1\,350\ \text{failed transactions above baseline}.
\]

This is a **transaction-level estimate**, not a count of distinct customers or verified financial loss. Retries may inflate request counts; transactions with unknown state may have already succeeded at the provider. The calculation helps visualize the impact of waiting, **not justify bypassing data safety gates**.

### 12.2. Reversibility Is a Spectrum, Not an Undo Button

- **Relatively easy to reverse:** tested configuration changes without side effects, pausing a promotion.
- **Partially reversible:** routing with sticky sessions, feature flags that have already generated records or replayed queues.
- **Hard to reverse:** migrations altering schema and data, switching write sources, rekeying.
- **Irreversible as-is:** sent emails/webhooks, committed payments, deleted unbacked data, exposed secrets.

For hard-to-reverse actions, require **higher verification thresholds, authority, and reconciliation plans**, or choose a safer temporary mitigation step.

### 12.3. "Small" by Line Count Is Not Small by Blast Radius

A one-line change:
- Raising retry count from 2 to 10 across millions of requests.
- Opening an IAM policy for an entire bucket.
- Changing the default currency.
- Altering a database connection limit.
- Disabling an authentication rule.

It can harm more users than a long hotfix constrained to a canary. **Assess by execution scope and side effects**, never by diff size alone.

## 13. Risk Profile and Conditional Decisions

When information is incomplete, approvers can issue **conditional decisions**, avoiding the extremes of "rubber-stamp approval" and "waiting for complete root cause."

### 13.1. Example of Conditional Approval

> Approve reducing retry count from 5 to 2 **in region A only**, once the Technical Lead confirms the attempts-per-transaction metric has sufficient data and the Data Owner confirms no replay of unknown payments is running. If provider saturation increases or duplicate transactions appear after taking effect, halt expansion and notify the IC. Do not shift routing to region B under this approval.

Conditions must be **verified prior to execution** or enforced as post-execution guardrails depending on their nature. Never write "approved with conditions" and then treat the conditions as optional.

### 13.2. Separating Uncertainties

| Uncertainty | How Can It Be Handled? |
|---|---|
| Unsure if config change is root cause | Low-risk mitigation as a controlled test, explicitly noting hypothesis |
| Unsure if old binary reads new data | Test old-reader/new-data compatibility; block rollback if safety-critical |
| Unsure if stable pool has enough capacity | Gather load/capacity evidence, use staged routing or degrade |
| Unsure if provider committed payments | Reconcile; do not blindly replay |
| Unsure if all clients received flag-off | Measure effective evaluation, maintain server-side safeguards |
| Missing data-integrity telemetry | Add signal sources or SME checks; avoid operations risking corrupt writes |
| Unclear authority for data restore | Escalate to the proper owner; do not assume authority |

**Not every unknown blocks action**, but every unknown affecting the safety of the action itself must be resolved or isolated.

## 14. Emergency Changes During a Change Freeze

A change freeze declared during an incident must not inadvertently **block the path to recovery**.

| Situation | Allowed During Freeze? | Conditions |
|---|---|---|
| Unrelated feature release | Usually deferred | Do not add variables while system is unstable |
| Reverting a degrading config | May be an emergency exception | Authority, safety gates, scope, and expected signal |
| Rehearsed compatible rollback | May be pre-authorized or fast-approved | Data/runtime compatibility, audit |
| Scaling capacity to protect critical flows | May be necessary | Downstream/quota checks, risks, and verification |
| Long-term schema optimization | Usually deferred | Only if genuinely needed for recovery and approved |
| Rotating expiring certificates | Assess urgency and delay risk | Security owner, propagation verification |
| Backups and monitoring | Usually kept active | Adjust load only if they themselves cause harm, with review |
| Purging DLQs to clear red dashboards | Not a valid mitigation without justification | Risk of losing evidence and data |
| Emergency security isolation | May be needed immediately | Security authority and service impact review |

### 14.1. One Approved Change Does Not Lift the Freeze

Approval for a config rollback **does not** permit another team to deploy a new feature, alter a database, or change routes outside scope. Once the incident is restored, the IC/change authority decides per policy how to **lift the freeze in stages**, checking change backlogs and guardrails.

### 14.2. Halting Unplanned Automation Without Disabling Protections

During an emergency change, check:
- Are CI/CD promotions auto-advancing?
- Might a GitOps controller overwrite a temporary fix?
- Are IaC applies and scheduled jobs actively running?
- Which autoscalers, backups, and alerts must keep running?
- Will a manual change create drift that must be reconciled post-incident?

Do not shut off every controller blindly just to "hold still." Assess **what each mechanism does**, the source of truth, and the path back to normal state.

## 15. Communicating Approval Decisions Over Reliable Channels

For approvers and action owners, communication must be **verifiable and traceable**, not verbose.

### 15.1. Official and Backup Channels

Depending on the organization, channels may include:
- ITSM/change tickets with approval records.
- Incident platforms with integrated approval workflows.
- Emergency chat channels with identity and audit accepted by policy.
- API/runbook pre-authorization mechanisms.
- Break-glass requests with session recording/approval flows.

If chat **is not recognized as an approval medium**, an "OK" in chat is merely advisory and does not replace formal approval. If the ITSM system is down, use the **pre-defined backup channel** rather than fabricating records.

### 15.2. Short Request Template

> "Requesting approval for DEC-17 in INC-707: revert only retry_count 5 → 2 in production region A; do not touch schema or IAM. Impact: rising checkout failures and provider saturation. Data Owner verified limiting retries does not replay unknown transactions. Expected: attempts/transaction drops and checkout success rises; stop on data errors or rising saturation. Executed by Config On-call, verified by Technical Lead. Do you hold authority to approve this exact scope?"

The final sentence **verifies authority**, preventing someone without permission from providing invalid approval evidence.

### 15.3. Read-Back Before Execution

The executor should state briefly:

> "Received approval DEC-17, changing only payment.retry_count 5 → 2 in region A. I will verify revision and scope before applying, monitor attempts/transaction, checkout SLI, and data errors; and stop if condition X appears."

**Read-back** is especially valuable under high stress and when decisions contain similar numbers or region names. Do not turn it into an extra meeting: the confirmation should be precise and brief.

### 15.4. Verbal Approvals on a Call

If process permits verbal approval on an incident bridge:
- Explicitly state name/role and authority.
- State action ID/scope and conditions.
- Scribe records the timestamp and confirming individual.
- If recording is permitted, retain per retention policy.
- Update the official record properly afterward, distinguishing **actual approval time** from **record entry time**.

Never falsely log "approved at 02:00" if approval actually happened at 02:12. Timestamp accuracy matters for audits and postmortems.

## 16. Break-Glass: Time-Bound Special Access, Not an Exemption from All Controls

**Break-glass** is a mechanism designed for access or execution when normal paths are unavailable or urgent risk satisfies policy conditions. It must not become the default shortcut simply because the normal process feels inconvenient.

### 16.1. Recommended Guardrails

| Guardrail | Benefit |
|---|---|
| **Clear triggers/conditions** | Prevents use for convenience rather than true urgency |
| **Verified individual identity** | Identifies who used access; avoids shared accounts |
| **Least privilege within needed scope** | Reduces blast radius even under emergency access |
| **Time-bound elevation / expiration** | Prevents elevated privileges from persisting indefinitely |
| **Audit/session logging** | Reconstructs actions and verifies legitimate use |
| **Independent notification/monitoring** | Detects anomalous usage and provides incident oversight |
| **Revoke/cleanup** | Closes the emergency path once finished |
| **Retrospective review** | Learns and verifies access conditions without altering history |
| **Periodic testing** | Ensures break-glass works when genuinely needed |

### 16.2. When the Approver Cannot Be Reached

There is no blanket rule like "if SEV1, just break-glass." Instead:
1. Try primary and backup approver paths per procedure.
2. Identify actions already preauthorized without privilege elevation.
3. Weigh **the cost of waiting** against **the risk of emergency access**.
4. Check policy clauses specifying when break-glass may be invoked.
5. If conditions are met, record reason, user, scope, duration, and audit; notify authority immediately per policy.
6. After execution, verify recovery and revoke privileges.
7. Open an evidence-backed retrospective review without altering timestamps or what occurred.

### 16.3. What Break-Glass Does Not Legitimize

- Accessing personal data beyond what the incident requires.
- Deleting or modifying audit logs to conceal operations.
- Re-enabling credentials revoked for suspected compromise without review.
- Adjusting customer balances outside data governance procedures.
- Granting org-wide admin rights when only one service requires action.
- Deliberately bypassing an approver because a proposal was denied.

If break-glass is frequently required for day-to-day operations, **improve IAM and delegation processes** rather than normalizing unchecked elevated access.

## 17. Emergency Changes Involving Data or Hard-to-Reverse State

This category carries the highest risk of long-lasting consequences. A decision to "roll back the application" may inadvertently imply data migrations, event replays, or snapshot restores; these **are not the same operation**.

### 17.1. Separating Action Categories

| Action | What Changes | Additional Evidence Needed |
|---|---|---|
| **Redeploy old artifact** | Execution logic | Data/schema/event compatibility, client contracts |
| **Revert config/flag** | Processing behavior | State machine, TTL, side effects, effective scope |
| **Run migration** | Schema or stored data | Checkpoints, invariants, locks, DML effects, backups |
| **Direct data repair** | Specific records | Business rules, audit, idempotency, adjustment evidence |
| **Replay queue** | Re-execution of events/jobs | Ack/commit state, deduplication, outbox/inbox |
| **Restore backup/PITR** | Data at a point in time | RPO/RTO, post-checkpoint transactions, external consistency |
| **Failover writer** | Authoritative write source | Replication, fencing, split-brain prevention, transaction correctness |

Never let a vague "fix checkout" approval cover arbitrary table operations. **Any action exceeding the initial risk requires a new decision** unless explicitly covered by the approved scope.

### 17.2. Example: Client Timeout Does Not Equal Failed Transaction

An HTTP request to a payment provider times out after 2 seconds, yet the provider may have completed it at 2.5 seconds. If service recovery blindly replays all timed-out requests, customers risk being double-charged.

Before approving data handling:
- Identify business transaction IDs and idempotency keys.
- Check the authoritative state source at the provider/ledger.
- Classify into success/failed/pending/unknown.
- Only retry or compensate under approved rules with an audit trail.
- Retain uncertain transactions for reconciliation.

Financial data and legal obligations may require specialized approval authority. **Nothing in this lesson permits directly editing production transaction tables without authorization.**

### 17.3. Dry-Run Is Not Absolute Proof

A data repair script may dry-run cleanly on sample data while production experiences write contention, locks, constraints, and incoming events. If execution is required:
- Use representative data and test boundary cases.
- Define the exact record set in scope; never run unguarded UPDATE statements.
- Account for transaction isolation, concurrency, and partial failures.
- Prepare appropriate before-and-after checksums, counts, and reconciliation.
- Have a stop or compensation plan if irreversible.
- Record the exact actor/authority, timestamp, and scope.

## 18. Emergency Security Changes and the Conflict Between Availability and Security

A WAF rule may be blocking valid payments; reverting the whole old policy boosts SLIs but may reopen an attack vector. A secret rotation may break a service; reverting to the old secret is dangerous if that secret was compromised.

**Never trade away security with an automatic revert button when the consequences are known.**

### 18.1. Example Decision Matrix

| Situation | Viable Options to Consider | Must Not Assume |
|---|---|---|
| WAF false positive on payment endpoint | Narrow exception with TTL/monitoring, Security review | Turning off the entire WAF is the only option |
| New credential causes 401, old credential was leaked | Issue valid new credential, fix identity/permissions properly | Re-enabling the old secret is safe |
| Overly narrow IAM policy causes 403 | Grant minimum needed permission with audit | Reverting to broad admin policy carries no risk |
| Vulnerability actively exploited | Emergency isolation/patch/route-off per authority | Wait until change freeze ends |
| Security monitoring causes overload | Scope adjustments while preserving critical audits | Deleting logs or disabling all detection is safe |

### 18.2. Both Goals Must Appear Together in the Approval

Approval should state **which functionality is being restored** and **which security boundaries must not be crossed**. If an option increases security exposure, confirm the risk with proper authority rather than using "users are hitting errors" as grounds to self-approve broad permissions.

### 18.3. Sensitive Evidence Must Be Protected

Safe to record:
- Rule IDs, policy versions, non-sensitive key versions, service identities, change IDs.
- Allowed/blocked access results within the test scope.
- Trail of who approved, when, and why.

Must not include:
- Private keys, tokens, passwords, customer data dumps.
- Full session cookies, card numbers, or screenshots of secrets.
- Sensitive account lists in public channels.

Audits can reference a dedicated security evidence store with proper access controls; never cause a data leak in the name of "transparency."

## 19. Executing the Change: Prepare, Act, Observe, Re-Decide

An emergency change should be orchestrated as **a controlled experiment to reduce harm**, not an open-ended "let's try this and see if errors stop."

### 19.1. Before Execution

1. Record **baseline impact and scope**: SLI, traffic, data/queues, saturation.
2. Record **exact target**: artifact digest, config keys, current/target values, region/cohort.
3. Confirm **approval ID/authority**, conditions, and executor.
4. Check **other concurrent changes**, including GitOps, IaC, background jobs, and manual actions.
5. Check **preconditions**: backups if needed, capacity, compatibility, security.
6. Specify **expected signal, stop condition, fallback**, and who makes the next decision.
7. Set an **observation window** matching TTLs, request durations, retries, and queues.

### 19.2. During Execution

- One action owner executes within the exact approved scope.
- Use standard/audited mechanisms; avoid manual out-of-band state edits when a managed path exists.
- Announce start time and steps with side effects.
- Record job ID, revision, effective config, or resource generation.
- If tooling reports a partial apply or error, **stop assuming "nothing happened"**; some resources may already have changed.
- Prevent other teams from editing the same resource uncoordinated.
- If parallel actions are needed to save the service, the IC records owners, scopes, and dependencies.

### 19.3. After Execution

- Verify **actual runtime state**, not just pipeline success.
- Track SLIs/traffic by cohort and sample size.
- Check data invariants, provider/DB capacity, queues/DLQs, and pending transactions.
- If signals differ from expectations, **re-evaluate the hypothesis and fallback** rather than blindly repeating the operation.
- Record status by scope: not effective, partially mitigated, mitigated, restored.
- Assign residual risk with an owner and update schedule.

### 19.4. An Action Can Succeed Technically Yet Fail Its Objective

For example: flag-off loads onto all Pods, yet errors keep rising due to an external provider outage. **Execution success** is a fact; **mitigation failure** is also a fact. Do not blame the proposer if the initial decision rested on a sound hypothesis and controlled risk. Use the new facts to adjust the plan.

## 20. When Scope or Hypothesis Changes Mid-Execution

An approval is only valid for the **scope, objective, conditions, and risk** that were accepted. The following situations require additional evaluation:

| Situation | Still Under Same Approval? | Appropriate Response |
|---|---|---|
| Changing only the approved retry count in the right region | Yes, if conditions hold | Execute and verify |
| Need to apply to region B as well | **Scope expansion** | Add impact/capacity checks and obtain approval per policy |
| Switching from config revert to data repair | **Different risk category** | Stop; engage Data/Business Authority and new plan |
| Hotfix starts in one module, later modifies auth | **New security risk** | Additional security review/approval |
| Pipeline auto-deploys an unscheduled stage | Do not assume approved | Halt promotion, investigate control plane and audit |
| Insufficient telemetry to verify post-change | Fails verification gate | Hold limits, obtain signals, do not expand blindly |
| Data corruption stop condition triggered | Must not continue promotion | Halt/mitigate/escalate per policy |
| Approver shift ends while scope stays unchanged | Approval does not auto-expire unless policy states | Hand over owner, checkpoint, authority, and audit clearly |

### 20.1. Do Not Use an Old Approval to Cover a New Change

If severe impact forces rapid expansion, **open a short new decision** linked to the old record: what scope changed, new benefits/risks, who approved, and who executes. Never retroactively edit the old record as if broad scope had been approved from the start.

### 20.2. Do Not Accidentally Extend Emergency Access

Time-bound break-glass access may expire before an incident recovers. Operators must follow proper extension or delegation procedures rather than borrowing another account to bypass expiration. Audits must show **the chain of users and validity windows**, never shared credentials.

## 21. Verifying Recovery: Users, Data, Dependencies, and Stability

An emergency change is considered **fully executed** only when it has a decision, execution, and post-condition verification—not when the change ticket flips to "Implemented" while users still see errors.

| Layer | What to Observe | Must Not Assume |
|---|---|---|
| **Control plane** | Approval, revision/commit/job ID, and deployment status | Job success = all runtimes received it |
| **Runtime effective** | Actual version/config/route on instances and cohorts | Desired state = observed state |
| **User traffic** | Request volume, client/ingress signals, regions/tenants | 0% errors with no traffic = restored |
| **Business journey** | Checkout/login/order creation actually succeeds | HTTP 200 = valid transaction |
| **SLI/SLO** | Good/bad counts by version and current window | 30-day SLO still green = no incident |
| **Data integrity** | Payment states, duplicates/missing, ledger mismatch, pending | No 5xx = no data corruption |
| **Async tasks** | Queue age, lag, DLQ, retries, jobs from old config | New HTTP route = old workers stopped |
| **Capacity/dependency** | DB/provider saturation, routing, replication lag | Traffic shifted = risk gone |
| **Stability** | Observe across TTLs, sessions, retries, batches, business cycles | One passing synthetic probe = whole system healthy |
| **Residual work** | Owner, deadline, reconciliation/customer ticket status | Declared restored = all aftermath resolved |

### 21.1. Separating Status Milestones

- **Approved:** authorized to execute the stated change.
- **Executed:** operation submitted and processed by the system per audit.
- **Effective:** runtime/traffic/state actually updated in the verified scope.
- **Mitigated:** impact significantly reduced or bounded.
- **Restored:** core user journeys recovered within verified scope and conditions.
- **Permanent fix complete:** underlying fault mechanism and long-term defenses fixed and tested.

**Six distinct milestones** that may occur at different times. The Communications Lead must not announce "restored" simply because the approver agreed.

### 21.2. An Execution Decision May Require Monitoring Beyond the Incident

For example, an emergency fix stops new payment failures but leaves 74 transactions in an uncertain state. You may declare **restored for new traffic** if evidenced, while handing the 74 transactions to Payment Operations for reconciliation with clear update milestones. Never close cases simply because dashboards look green.

## 22. Evidence Is Not Sensitive Data and History Must Not Be Altered

Especially during urgent incidents, gathering thorough evidence must **balance privacy and security**.

### 22.1. What Belongs in the Shared Record?

- Incident/change/decision IDs.
- Approver identity/role, timestamp, and policy-valid channel.
- Objective, impact, scope, rationale, hypotheses, and unknowns.
- Artifact hash/digest, config revision, pipeline job IDs.
- Access-controlled links to dashboards and audit logs.
- Data summaries: count of pending transactions, aggregated cohorts/regions, error rate with sample size.
- Expected signals, stop/fallback criteria, before/after results, and follow-up owner.

### 22.2. What Must Stay in Access-Controlled Systems

- PII and individual customer financial details.
- Secrets, keys, tokens, private certificates, session cookies.
- Full database dumps or personal message contents.
- Sensitive security details about unpatched exploits.
- Sensitive recordings/traces governed by separate retention policies.

Reference them via **case ID or secure link** rather than pasting raw data into incident chat. During postmortems, use only authorized data necessary for learning.

### 22.3. Unacceptable Audit Failures

- Backdating approval timestamps to make approval look prior.
- Editing the scope of the initial decision after execution.
- Manually deleting logs out of fear of blame.
- Falsely attributing approval to someone else.
- Claiming "runbook approved" without citing version or applicable conditions.
- Reusing one decision ID for multiple distinct risk categories without recording expansion.

A blameless postmortem **does not mean ignoring the facts**. It encourages stating operations, context, system conditions, and improvements transparently so the next response is better.

## 23. Case Study A: Reverting a Retry Policy During a SEV1

**Hypothetical scenario:** checkout runs a stable application release, but a new remote config raised maximum retries from 2 to 5. Provider latency climbs and many requests time out. The team has a rehearsed config-revert runbook, but because payment transactions can complete despite client timeouts, the Data Owner must confirm replay risks.

### 23.1. Timeline and Decisions

| Time (UTC+7) | Event / Evidence | Sound Decision |
|---|---|---|
| **02:10** | Config revision 47 takes effect in region A | Record marker and scope |
| **02:15** | Checkout success drops, provider attempts/transaction rises | Triage SLI, check traffic/denominator |
| **02:17** | On-call receives alert, support sees pending payments | Classify SEV and assess data risk |
| **02:19** | IC assigned; release owner pauses promotions | Avoid introducing new variables |
| **02:20** | Technical Lead proposes reverting retry 5 → 2 in region A | Prepare evidence packet |
| **02:21** | Data Owner confirms revert does not auto-replay unknown transactions; queues still need monitoring | Data condition met within scope |
| **02:22** | Emergency approver approves exact scope and stop conditions | Decision DEC-17 with timestamp and authority |
| **02:24** | Config Owner creates revision 48 with retry=2 | Execution evidence, not yet restored |
| **02:26** | 24/24 instances in inventory report effective revision 48 | Runtime evidence, check overrides |
| **02:29** | Attempts per business transaction drop, provider saturation drops | Supports technical hypothesis |
| **02:32** | Checkout SLI for new flows recovers, no abnormal traffic drop | Continue observation and verify data |
| **02:38** | IC declares restored for new transactions; 74 pending transactions need reconciliation | Clear status, owner assigned |
| **Later** | Postmortem and guardrail testing before next retry change | Strengthen defenses |

All timestamps and numbers illustrate reasoning only and do not represent a real event.

### 23.2. What the Approver Needed to Know at 02:22

They did **not** need absolute proof that revision 47 was the root cause. They needed to know:
- Current user impact and rate of deterioration.
- Plausible technical mechanism: more retries → higher provider load → timeouts.
- The revert changes only one key to an older value already tested under current conditions.
- The Data Owner checked transaction semantics and no unknown-payment replay occurs.
- An authorized executor, expected metrics, and stop/fallback criteria are ready.
- How to verify region A received revision 48 and user journeys improved.

### 23.3. Why "Saved Revision 48" Is Not Enough

A saved revision may not be loaded on all Pods, an environment override may supersede remote config, and workers started with the old snapshot may still be retrying. Afterward, engineers must measure **effective values in scope, attempts/transaction, SLIs, and data invariants**. Failed outcomes are also evidence to retain rather than looping reverts endlessly.

### 23.4. What If Region B Also Fails?

Approval DEC-17 covers region A only. Update segmented impact and capacity, check if the same mechanism applies, and **request a scope-expansion decision** or invoke a separate pre-authorization if policy permits. Do not retroactively alter DEC-17 to "all regions" after acting.

## 24. Case Study B: Request to Directly Modify Payment Data

**Hypothetical scenario:** after a timeout incident, 380 transactions show status UNKNOWN. An engineer proposes updating all of them to FAILED to "unblock customers to retry." The UI might recover quickly, yet the provider may already have charged some of those transactions.

### 24.1. Risk Flaws in the Initial Proposal

| Assumption | Why It Is Dangerous |
|---|---|
| Timeout means FAILED | Provider may commit after the client times out |
| Updating 380 rows is "just a data hotfix" | It is a hard-to-reverse business state transition |
| Having a backup makes trial edits safe | Restoring can lose valid transactions after the backup |
| IC agreement is enough | Data/Business Authority may be required per policy |
| Green SLI means success | Data can still be corrupted or double-charged |
| Fast commands don't need audit | Impossible to reconcile who modified which records and why |

### 24.2. A Better Process

1. **Deny** bulk transition of all UNKNOWN → FAILED based on timeouts alone.
2. Domain/Data Owner identifies the **authoritative state source** and invariants.
3. Classify succeeded/failed/pending/unknown using transaction IDs and provider references.
4. Use idempotency to prevent double charging if requests are retried.
5. Separate **mitigating new traffic** (e.g., flag-off faulty retry) from **reconciling historical data**.
6. If records genuinely require repair, prepare exact scope, script review, tests, audit, backup/checkpoint, transaction semantics, authority, and verification.
7. Retain unclassifiable cases and assign an owner for manual handling per policy.
8. Communicate to customers that transactions are under check; do not ask them to retry blindly.

### 24.3. Sample Decision

> **DENIED — DEC-21:** Denied converting all UNKNOWN records to FAILED due to unverified authoritative state and risk of erroneous writes or double charges. Authorized **non-data-mutating mitigations** may proceed; Data Owner/Payment Operations to prepare a reconciliation plan and submit a separate approval request for records needing adjustment, complete with evidence and audit.

A decision that **denies a dangerous action** can still be **a great response decision**, especially when paired with a safe path to reduce user harm.

### 24.4. How to Decide Faster Next Time

Pre-design **data repair runbooks for known failure modes** along with preflight automation checking record counts, idempotency, and ledger consistency. Do not solve slowness by stripping Data Owner authority during stressful incidents.

## 25. Case Study C: WAF False Positives and Security Risk

**Hypothetical scenario:** after a WAF policy rollout, 18% of valid login requests in one country are denied. A new rule appears to be misclassifying good traffic, though the prior policy previously allowed a class of risky requests through.

### 25.1. Different Options

| Option | Benefit | Risk |
|---|---|---|
| **Revert entire WAF policy** | May quickly reduce false positives | Reopens multiple needed protective rules; wide blast radius |
| **Narrow exception for false-positive rule** | Preserves most defenses and restores valid traffic | Must verify scope, targeting, and security telemetry |
| **Temporarily restrict login functionality** | Avoids opening an unsafe path | Users remain restricted |
| **Add targeted policy/valid tests** | Can reduce errors while preserving protection | Needs review, deployment, and verification |

### 25.2. Authority and Additional Evidence

The approver needs the Security Lead involved to confirm:
- Which rule is blocking good traffic, confidence level, and scope.
- Are there signs of a real attack coinciding right now?
- Can an exception be scoped by route/cohort/rule instead of disabling everything?
- If granted an exception, what are its TTL, owner, auto-expiry, and re-review?
- How to measure **both** login success **and** anomalous traffic passing through the WAF?

### 25.3. Stop Conditions

- Malicious request volume exceeds defense thresholds.
- Exception takes effect outside intended scope.
- Loss of audit/telemetry needed to assess attack surface.
- Login rate fails to improve even after the rule takes effect.

**Never treat restored login success as the sole proof**. One choice can improve availability while degrading security; both objectives must be verified.

## 26. Case Study D: Approver Unresponsive on Night Shift

**Hypothetical scenario:** at 03:00, a service identity loses access to storage; the on-call engineer knows a small permission change could restore a critical flow. The primary emergency approver's shift ended, the ITSM channel is degraded, and the nearest on-call group has not replied.

### 26.1. Silence Must Not Be Treated as Consent

An effective response:
1. IC confirms actual impact and urgent conditions, opening an incident decision record.
2. Check the authority matrix: **does this change have a preapproved runbook?**
3. Attempt backup approvers and the real escalation path per policy.
4. Security/Platform Owner identifies the minimal action—never open IAM for an entire bucket if only one permission is missing.
5. If policy permits **break-glass** for this exact scenario, invoke the organization's mechanism with identity, expiration, notification, and audit.
6. If conditions are not met, choose mitigation within existing permissions: read-only mode, rerouting valid flows, isolating impact, or another pre-approved option.
7. Record **actual approval timestamps, privilege invocation timestamps, actor, and results**; never fabricate approval records after the fact.

### 26.2. Two Drill Outcomes to Distinguish

**Good outcome:** Backup path is reached; an authorized approver grants a narrow IAM exception, the engineer executes, verifies required access without opening extra scope, and rolls back/cleans up within the defined window.

**Blocker outcome:** No competent authority is reachable, and break-glass conditions are not met. The team records the blocker, applies safe alternative mitigations, and continues escalation. This is not grounds to use a shared admin account or create unaudited credentials.

### 26.3. Systemic Lessons

After the incident, do not just blame "the approver didn't pick up the phone." Check:
- Are rosters and backups kept up to date?
- Do escalation channels still work when ITSM is unavailable?
- Which common emergency actions can be preapproved under clear conditions?
- Can break-glass be tested periodically without over-privileging accounts?
- Do on-call responders know exactly how to prove they acted under valid authority?

## 27. Complete Emergency Change Record Template

The following YAML template is **illustrative data**, not executable configuration or a mandatory form for any specific ITSM tool.

~~~yaml
incident:
  id: INC-EXAMPLE-707
  service: checkout
  severity: SEV1
  commander: incident-commander
  started_at: "2026-12-01T02:17:00+07:00"
  affected_journey: "payment confirmation"
  observed_impact:
    success_sli: "degraded in region-a"
    provider_load: "retry attempts rising"
  uncertainties:
    - "Some client timeouts may already be provider-completed"

change:
  id: CHG-707-01
  classification: emergency
  purpose: "Mitigate checkout failures without replaying unknown payments"
  exact_action: "Revert payment.retry_count from 5 to 2"
  source: "managed configuration service"
  from_revision: 47
  expected_result_revision: 48
  scope:
    environment: production
    region: region-a
    service: checkout-api
    prohibited_in_this_approval:
      - "Modify production payment records"
      - "Change IAM/WAF policy"
      - "Expand to another region"
  alternatives:
    - "Pause rollout promotion"
    - "Reduce request retry or apply safe degraded mode"
  urgency:
    if_delayed: "Checkout failures and provider saturation may continue"
    risk_if_executed: "Some transactions may remain pending"
  safety:
    application_data_compatibility: "validated for config-only revert"
    idempotency: "unknown payments will not be replayed"
    security: "no IAM, WAF or secret change"
    capacity: "monitor provider/DB headroom"
    observation: "SLI, total traffic, attempts per transaction, data errors"
  plan:
    action_owner: config-oncall
    verification_owner: technical-lead
    data_owner: payment-operations
    expected_signals:
      - "Effective retry_count=2 on all targeted instances"
      - "Checkout success improves with comparable traffic"
      - "Provider attempts per business transaction fall"
    stop_conditions:
      - "Duplicate charge or invalid payment state"
      - "Provider/DB saturation increases"
      - "Cannot verify effective config or user impact"
    fallback: "Reassess scoped flag-off/degraded flow with IC"

approval:
  decision_id: DEC-17
  authority_role: emergency-change-approver
  approver_identity: "example-authorized-reviewer"
  recorded_at: "2026-12-01T02:22:00+07:00"
  channel: "approved incident/change record"
  decision: "approved_within_documented_scope"
  conditions:
    - "No payment replay"
    - "Re-evaluate if data integrity fails"

execution:
  owner: config-oncall
  started_at: "2026-12-01T02:24:00+07:00"
  change_job_id: "config-revision-48"
  status: "applied_pending_verification"
  runtime_coverage: "in progress"

verification:
  config_effective: "pending"
  client_traffic: "pending"
  per_region_checkout_sli: "pending"
  data_integrity: "pending"
  outstanding_transactions:
    owner: payment-operations
    status: "reconciliation_required"
  next_review: "after effective revision and representative observation"
  restored_scope: "not_yet_declared"

follow_up:
  reconcile_emergency_change_into_source_of_truth: true
  postmortem_required: true
~~~

### 27.1. What Makes This Template Better Than a "Revert Retry" Ticket?

- Includes **emergency justification** and consequences of waiting.
- Scope and **explicitly prohibited actions** are clearly stated.
- Separates **approval** from **execution/verification**.
- Defines **testing and stop** paths.
- Assigns a **Data Owner** for unknown transactions.
- Refuses to declare restored without evidence.
- Captures approver identity in the example model, while real systems must authenticate identity through appropriate mechanisms.
- Tracks post-incident **cleanup and follow-up verification**.

### 27.2. Why Not Put Everything Into One YAML?

PCI/PII details, raw logs, tokens, and sensitive evidence belong in access-controlled systems. The change record only needs **aggregated metrics, reference IDs, secure links, and the decision trail**. The template must never be used to dump payment records.

## 28. Event Log and Auditable Evidence

A concise event log should make it possible to reconstruct **who decided what, what operation ran, what took effect, and how users were affected**.

~~~text
UTC+7 / Incident INC-EXAMPLE-707

02:17  ALERT    Checkout success degraded in region A.
02:18  TRIAGE   On-call confirms eligible transaction denominator
                and detects rising retries to provider.
02:19  COMMAND  IC assigned; Technical Lead and Data Owner paged.
02:20  PROPOSE  CHG-707-01: retry_count 5 -> 2, region A only.
02:21  SAFETY   Data Owner: no replay of unknown payment attempts.
02:22  APPROVE  DEC-17: authorized approver approves exact scope
                and stop conditions, recorded in approved channel.
02:24  EXECUTE  Config owner saves revision 48; job ID recorded.
02:26  EFFECT   Target instances report revision 48 effective,
                no known overrides within inventory.
02:29  OBSERVE  Attempts per transaction and provider saturation fall.
02:32  VERIFY   Checkout SLI improves; traffic denominator retained.
02:35  DATA     Pending transactions inventoried for reconciliation.
02:38  STATUS   IC declares new checkout flow restored for verified
                region/cohorts; historical pending work remains open.
03:05  CLEANUP  Config source-of-truth reconciled and audit checked.
NEXT DAY REVIEW  Postmortem and action items assigned.
~~~

### 28.1. Event Logs Only Record Grounded Events

An event can be tagged as:
- **Verified fact:** proven by audit or measurement.
- **Reported unverified:** stated by a person/console but not yet cross-checked at runtime.
- **Hypothesis:** working theory for investigation.
- **Decision:** conclusion by an authorized person with conditions.
- **Outcome:** verified effectiveness within tested scope.

Never write "02:26 all 24 Pods on right revision" if telemetry only confirms 22/24 and two nodes lost reporting. State both the measurement and its limitations.

### 28.2. When Approval Is Entered Late

Suppose the approver gave verbal consent at 02:22 per policy and the scribe entered the record at 02:29. **Do not log the approval time as 02:29** as if it occurred when typed, nor pretend the written record existed at 02:22. Record two separate timestamps: *approved_at* and *recorded_at*, along with the policy-valid confirmation source.

### 28.3. A Single Timestamp Cannot Prove Causation

A config change preceding an error is correlation; if the provider degraded simultaneously, you must compare traces/cohorts and post-intervention results. **A good decision log preserves uncertainty** so the postmortem understands what responders knew at the moment of decision.

## 29. Runbook: Requesting, Approving, Executing, and Verifying an Emergency Change

~~~text
RUNBOOK — Emergency change with authorized approval and evidence

PURPOSE
  Mitigate urgent user/service/data/security impact quickly, without
  bypassing authority, data integrity, audit or verification.

TRIGGER
  Significant ongoing incident impact or imminent serious risk where
  waiting for the normal change window would worsen consequences.

1. ASSESS IMPACT AND AUTHORITY
   - Confirm user journey, severity, scope, traffic and data/security risk.
   - Establish Incident Commander and Technical Lead.
   - Identify exact emergency-change category and competent authority.
   - Determine whether action is preauthorized by a verified runbook.

2. BUILD MINIMAL DECISION PACKET
   - Facts, hypotheses, unknowns, urgency and risk if delayed.
   - Exact target: service, config/artifact, region, cohort and resources.
   - Options and safer alternatives (pause/flag-off/degrade).
   - Data/security/capacity compatibility checks and prerequisites.
   - Action owner, verification owner, expected signal, stop/fallback.
   - Incident/change IDs and next decision checkpoint.

3. APPROVE OR ESCALATE
   - Present packet via approved channel to authorized approver.
   - Record approved, conditional, denied or pending-evidence status.
   - Record identity/role, exact scope, conditions and approval time.
   - If absent, follow backup escalation; silence is not approval.
   - Use break-glass only if explicit policy conditions are met.

4. PREPARE EXECUTION
   - Read back scope and limits to the approver/incident bridge.
   - Snapshot relevant runtime/config/version and baseline metrics.
   - Coordinate with concurrent CI/CD, GitOps, IaC and data jobs.
   - Ensure monitoring, capacity, safe rollback/stop and audit work.

5. EXECUTE WITH CONTROL
   - One owner executes exactly the approved operation.
   - Preserve audit: revision, job ID, time, target and observed state.
   - Do not broaden scope or start unrelated changes under same approval.
   - Stop and seek re-approval when risk, scope or action category changes.
   - Treat partial apply as a real state requiring reconciliation.

6. VERIFY STATE AND USER OUTCOME
   - Check actual runtime/config/routing/data state, not just job success.
   - Check SLI by cohort and total traffic, client/synthetic journeys.
   - Check data integrity, pending transactions, queues and providers.
   - Observe sufficient time for TTL, sessions, retries and batch.
   - Invoke stop/fallback on guardrail violation or missing evidence.

7. DECIDE AND COMMUNICATE
   - IC states executed/effective/mitigated/restored by evidence and scope.
   - Communications Lead explains user impact, uncertainty and updates.
   - Record residual effects and owner; avoid guessing an ETA.

8. CLEAN UP AND LEARN
   - Revoke temporary access and reconcile GitOps/config source of truth.
   - Confirm decision/approval/audit trail and preserve secure evidence.
   - Hand off data reconciliation, customer support and follow-up.
   - Run blameless postmortem; improve authority map, runbook and drills.
~~~

This is an **illustrative procedure**, not a mandate for every organization. Some pre-authorized activities do not require a fresh approval in step 3, yet still require checking triggers, scope, audit, and post-conditions per policy. Data-modifying and security operations require specialized authority when applicable.

### 29.1. "One Action Owner" Does Not Mean Everyone Else Stops Working

During an incident, investigation, communication, SLI measurement, and fallback prep can run in parallel. However, **each operation targeting the same production state** needs a single coordinating owner so two responders do not change the same config or route unknowingly. If multiple concurrent actions are needed, the IC must clarify dependencies, ordering, and expected signals.

### 29.2. Pre-Authorized Activities Still Require Evidence

If a runbook authorizes on-call to halt promotion immediately when a canary guardrail fails, there is no need to wait for an individual emergency approver each time. Yet the action owner must still record:
- The guardrail/trigger that fired.
- The runbook/version and authority invoked.
- Timestamp, scope, and operation.
- Proof that runtime/promotion actually stopped.
- Whether users/cohorts are still seeing errors.
- Next mitigation step and escalation if limits are exceeded.

**Preauthorized does not mean no audit or no verification.**

## 30. Communication: Approved, Executed, and Restored Are Three Different Messages

In an emergency, the communications lead must distinguish **an approved operation**, **an effective operation**, and **the user outcome**. Internal updates can cover technical decisions; customer updates focus on impact, safe guidance, and next update times.

### 30.1. Internal Update Upon Approval

> **02:22 (UTC+7) — INC-EXAMPLE-707.** Emergency Change Authority approved DEC-17: revert only the retry_count parameter on checkout region A, conditioned on no replay of unknown-state transactions and monitoring provider saturation. Config On-call is preparing execution; Technical Lead and Data Owner will verify. This is an **action approval**, not a service recovery notice. IC will update status once runtime is effective and SLIs are measured.

### 30.2. Update When Partially Effective

> **02:26 (UTC+7).** Config service applied the new revision; a subset of instances has reported the effective value. The team is checking unconfirmed instances and pending transactions. We have not declared restored in segments lacking sufficient evidence.

If real data proves all 24/24 instances are effective, state that clearly. Never claim **"100% of production received it"** if the inventory sample covers only region A or contains silent nodes missing telemetry.

### 30.3. Customer Update While Errors Continue

> **02:30 (UTC+7) — Investigating / Mitigating.** We have confirmed some users are encountering errors completing checkout payments. Engineering has applied a mitigation and is verifying the outcome. If a transaction still shows an unknown status, please check via support channels before submitting a duplicate request. Next update at **02:45 (UTC+7)**.

Only advise retrying when **business operations confirm it is safe** for the actual payment flow. Never assume a client timeout means no charge occurred. Comply with applicable policies if specialized customer channels or security disclosures are needed.

### 30.4. Update After Verification

> **02:40 (UTC+7) — New transactions restored within verified scope.** We have verified the payment journey and continue monitoring stability. A number of transactions created during the disruption with uncertain outcomes are undergoing reconciliation; support will handle cases needing follow-up.

**Never promise a reconciliation completion ETA** without basis. State the next update time or confirmed progress instead.

### 30.5. If the Change Fails to Achieve Expected Signals

> **02:33 (UTC+7) — Coordination update.** The operation took effect within the approved scope, but SLIs have not improved sufficiently, so the hypothesis is being re-evaluated. The IC has asked to hold non-essential changes while the Technical Lead prepares another harm-reduction option. Do not expand the scope of DEC-17 without a corresponding decision.

This phrasing reflects **an ineffective mitigation test** without assigning moral blame to the proposer of a reasonable hypothesis.

## 31. Drills: Emergency Approval Under Time Pressure

A good tabletop exercise does more than ask participants to fill out a ticket. It must test **who holds authority, what evidence suffices to decide, and whether the next step is safe**.

### 31.1. Eight-Turn Scenario

**Turn 1 — Rapidly rising impact.** Checkout success drops, retry volume climbs. Learners assess SEV, establish IC, identify the user journey, and note unknown pending data.

**Turn 2 — Config revert proposed.** Technical Lead wants to change retry from 5 to 2. Learners prepare a concise evidence packet: scope, urgency, options, safety, expected signal, and stop conditions.

**Turn 3 — Preapproved runbook exists, missing condition.** The runbook allows reverting if payment semantics stay unchanged. Learners ask whether the Data Owner verified that condition before invoking pre-authorization.

**Turn 4 — Primary approver unresponsive.** ITSM goes down mid-incident. Learners locate backup authority and fallback channels without treating silence as approval.

**Turn 5 — Scope expands.** After approving region A, the team sees region B is also failing. Learners must submit a new scope decision with updated data rather than silently stretching the old approval.

**Turn 6 — Job succeeds, runtime uneven.** Half the Pods still hold the old revision due to env overrides/SDK cache. Learners separate execution from effective state, check inventory, and avoid declaring restored.

**Turn 7 — Pending transactions.** 74 timed-out cases may have succeeded at the provider. Someone wants to replay all of them. Learners reject the non-idempotent replay and assign authorized reconciliation.

**Turn 8 — SLI recovers, break-glass still open.** Learners declare restored strictly within verified scope, revoke emergency access, reconcile config source, finalize audits, and capture action items.

### 31.2. Evaluation Rubric

| Capability | Evidence of Mastery |
|---|---|
| **Urgency recognition** | Explains concrete harm of waiting, not just business preference |
| **Incident Command** | Separates IC, technical, data/security, approver, action owner, and scribe |
| **Authority** | Identifies authorized approvers and backups; never self-approves |
| **Preauthorization** | Verifies pre-approval conditions without abusing them |
| **Decision packet** | States impact, scope, action, safety, expected, stop, and checkpoint |
| **Data/security gate** | Refuses blind replays or unconditional permission widening |
| **Audit** | Records decision ID, accurate times, revision/job, identity, and scope |
| **Execution** | Detects partial applies and concurrent change sources |
| **Verification** | Separates runtime effective state from user/data outcomes |
| **Communication** | Accurately distinguishes approved/executed/effective/restored |
| **Cleanup** | Revokes access, reconciles drift, hands off backlog |
| **Learning** | Proposes improvements with owners and verification tests |

### 31.3. Safe Technical Drills

Can be implemented in a sandbox/mock configuration:
1. Simulate a change request scoped to region A.
2. Configure a simulated "approver" matching the exercise authority matrix.
3. Intentionally submit a broader scope to confirm the gate blocks it.
4. Simulate a config service reporting "saved" while one runtime misses it.
5. Emit metrics with insufficient sample size to test the restored decision.
6. Exercise an approval-denied branch and alternative mitigation path.
7. Simulate break-glass with TTL, audit, and revocation without using real production rights.
8. Check whether learners retain failed attempts and explain the reasoning accurately.

Production drills must only run under specific approval, bounded impact, observers, time limits, and safe abort mechanisms. Never ask trainees to use real high-privilege accounts to "test" the workflow.

## 32. Applied Exercises with Solutions

### Exercise A — "SEV1 Needs No Approval"?

A SEV1 service is failing. An engineer wants to modify production firewall rules without knowing who holds authority, saying: "It's SEV1—just do it and file a ticket later."

**Question:** What is the right reasoning?

**Solution:** SEV1 does not automatically grant firewall-modification authority. Locate the proper authority or pre-approved emergency runbook, verify security/capacity and alternatives. If policy provides valid break-glass, follow its triggers and audit; never fabricate retrospective approval.

### Exercise B — Overly Vague Approval

In chat, a manager posts "OK just handle it." The Technical Lead wants to change retries, routing, and schema.

**Question:** Is that sufficient?

**Solution:** No. You must know whether that person holds authority for each change category, and exactly **which scope, action, and conditions** were approved. Three changes with different risk profiles require appropriate decisions; a generic "OK" does not cover everything.

### Exercise C — Preapproved Pause Rollout

A runbook pre-authorizes on-call to pause promotion when a specific error-budget burn guardrail is breached. Canary SLIs cross the threshold and telemetry is trustworthy.

**Question:** Must on-call wait for a new individual approver?

**Solution:** Depends on policy; if the trigger and scope match the pre-authorization, they can act on pre-granted authority without a new individual approval loop. They must still record runbook/version, timestamp, scope, confirmed stopped state, and user impact.

### Exercise D — Region B Scope

An approver approved reverting a timeout in region A. Three minutes later, errors spread to region B.

**Question:** Can the action owner automatically apply it to region B?

**Solution:** Do not expand scope beyond the approval. Gather new impact/evidence and obtain the proper authority or pre-authorization for region B per policy, with capacity/data/safety checks.

### Exercise E — Silence Means Consent?

The primary approver has not answered multiple pages; the on-call engineer assumes that since nobody objected, the action is allowed.

**Question:** How should this be handled?

**Solution:** Silence is not approval. Use backups, escalation, and fallback channels; evaluate mitigations within existing permissions, or break-glass only if policy permits and conditions are met.

### Exercise F — Is a Backup Enough to Edit Data?

An engineer wants to update 400 UNKNOWN transactions to FAILED, noting a backup was taken 15 minutes ago.

**Question:** What is missing?

**Solution:** Authoritative provider state, idempotency, business invariants, record scope, transaction semantics, authority, RPO/data loss if restored, and reconciliation. Do not run bulk updates simply because a backup exists.

### Exercise G — Approval Time Differs from Entry Time

The approver gives verbal approval on a policy-permitted call at 02:22; the scribe enters the record at 02:30.

**Question:** Which timestamp should be recorded?

**Solution:** Distinguish the approval event at 02:22 from the record entry at 02:30, citing the confirmation source. Never backdate the entry or rewrite history to make it look cleaner.

### Exercise H — Change Effective, Yet Users Still Fail

Revision 48 is effective across all Pods, yet payment failures remain at 8%.

**Question:** How should the emergency change be evaluated?

**Solution:** Execution/effective state may have succeeded while mitigation failed. Inspect traffic, SLIs, provider, data, and alternate hypotheses; stop or open a new decision per expected/stop conditions, and never declare restored.

### Exercise I — Zero Error Metric When Traffic Vanishes

After shifting traffic, the failing backend shows a 0% 5xx rate, while overall application traffic fell 85%.

**Question:** Is it recovered?

**Solution:** Not confirmed. Check client/ingress/synthetic signals, request volume, and segmented business success; losing the denominator makes error rates meaningless.

### Exercise J — Old Security Policy

A new policy accidentally blocks a service from reading storage. The old policy granted read access to the entire bucket for all service accounts.

**Question:** Should we revert the whole policy?

**Solution:** Not by default. Security/Platform Owner should assess minimum needed permissions, audit, and verify scoped access; emergency approval must account for both availability and security.

### Exercise K — Break-Glass Expired

An engineer legitimately used elevated access for 15 minutes, after which it expired while the incident was still unrecovered.

**Question:** Can they borrow a colleague's credentials to keep working?

**Solution:** No. Follow policy procedures for renewal/delegation and notification. Never share credentials or bypass TTLs; record clear audit and cleanup.

### Exercise L — No Proven Root Cause Yet

Signs suggest a new retry config increased provider load, though the provider also has an independent issue. A safe runbook revert is available.

**Question:** Must we wait for complete root cause?

**Solution:** Not necessarily. If the action is safe and backed by sufficient authority/evidence, a verified mitigation may proceed while explicitly noting the hypothesis and monitoring provider status in parallel. Never present a hypothesis as proven cause.

### Exercise M — One-Line Hotfix

A developer says they are fixing just one line in billing code and no review or testing is needed given the severe incident.

**Question:** What are the minimum requirements?

**Solution:** A small diff does not prove a small blast radius. Require domain/data review, failure-mode/idempotency tests, traceable artifacts, canary/stop/fallback, and approval matching the risk category.

### Exercise N — Emergency Change Approved During Freeze

A config revert was approved as an exception for checkout in production region A. Another team wants to deploy a new search version at the same time.

**Question:** Is it allowed because "there's already an exception"?

**Solution:** No. Exceptions are scoped; unrelated search releases must follow the freeze policy independently. Keeping recovery paths open does not lift the entire change freeze.

### Exercise O — Only a Screenshot of Approval

After an incident, only a screenshot saying "approved" exists, without approver identity, scope, timestamp, or record link.

**Question:** What evidence should be added?

**Solution:** Decision/change ID, approver identity/role, authority, action/scope/conditions, event time, and policy-valid channel. Supplement with job/runtime/outcome audits without fabricating missing records.

### Exercise P — Partially Applied Operation

An IaC apply updated several network rules before the job was canceled. The action owner reports "canceled, no changes made."

**Question:** Is that assessment accurate?

**Solution:** No. Canceling a job does not guarantee atomic rollback. Audit resources and observed state, engage authorized owners to handle partial state, and monitor client traffic and security.

### Exercise Q — New Transactions Healthy, Old Data Pending

New checkouts recovered after an emergency config revert, yet 74 transactions remain in an unknown state.

**Question:** Can the incident be closed?

**Solution:** Restored can be declared for new flows per policy if evidenced, while explicitly documenting residual impact, Data Owner, reconciliation plan, and support details. Never claim all transactions are resolved.

### Exercise R — Retrospective Approval

An employee performed an unauthorized operation and asked a manager to sign a backdated approval to "complete the paperwork."

**Question:** What is the proper approach?

**Solution:** Never fabricate or backdate approvals. Record the truth about the operation, rationale, scope, timestamp, and outcome; report through the exception/violation process, assess impact, and improve authority/escalation paths. Retrospective review does not turn an unauthorized action into pre-approved.

## 33. Dangerous Reflexes and Better Alternatives

| Reflex | Why It Is Wrong | Better Approach |
|---|---|---|
| "During SEV1, anyone can change production." | SEV does not automatically grant authority | Authority map, preapproval, or valid escalation |
| "Any manager's OK covers every change." | Each risk type requires specific authority/scope | Approve exact actions and conditions |
| "No response means approved." | Silence is not approval | Backups, emergency channels, mitigations within rights |
| "Break-glass is the default shortcut." | Creates unchecked high privileges | Invoke only on trigger, with TTL, audit, and revoke |
| "Backdate a ticket after the incident." | Destroys audit integrity | Record event time and recorded time honestly |
| "Approved means safe." | Approval does not replace testing/data safety | Safety gates and appropriate owners |
| "Ticket Implemented means service restored." | Runtime/users/data may still be broken | Four layers of evidence and verification |
| "Restoring backup always reverses safely." | May lose transactions after restore point | RPO, reconciliation, Data/Business Authority |
| "One line of code needs no test." | Blast radius does not depend on line count | Review, failure-mode tests, canary |
| "We can expand scope for the same goal." | Initial risk and authority changed | Supplemental decision with evidence |
| "One decision covers config, DB, and IAM." | Each surface has a different risk category | Separate actions and scopes, consult proper owners |
| "Use screenshots containing tokens as evidence." | Leaks secrets, violates privacy | Secure links, IDs, hashing/redaction |
| "Disable all automation during a freeze." | Can block autoscaling, backups, audits | Scoped holds and explicit exceptions |
| "Replay all timed-out transactions." | Provider may already have committed | Idempotency and authoritative state source |
| "Only report successful operations." | Loses timeline and failed attempts | Record denied, blocked, and failed tries too |
| "Postmortem must find someone to blame." | Masks systemic conditions and missing guardrails | Blameless yet accountable for improvements |

## 34. Blameless Postmortem: Improving Both Authority and Evidence

A postmortem that merely writes "on-call took 20 minutes to get approval" is insufficient. Ask **why the decision took 20 minutes** and how to improve the process without dropping controls.

### 34.1. Questions to Investigate Systemic Conditions

- Were primary and backup approver rosters accurate and reachable off-hours?
- Is approval authority tiered by actual risk, or do low-risk actions require too many approvers?
- Which runbooks should have been pre-authorized, and why were responders unaware?
- Can decision packets automatically pull impact/SLIs/artifacts/scope?
- Did approvers receive enough facts on data integrity and side effects?
- Can tools clearly distinguish **approved/executed/effective/restored**?
- Is evidence across chat/ITSM/CI-CD/GitOps/config services linked by ID?
- Was there explicit confirmation of authority and scope before acting?
- When ITSM is down, have fallback channels been tested?
- Did break-glass have TTL/audit and get revoked post-incident?
- Did scope expand without being recognized as a new decision?
- Did missing telemetry or segmented SLIs force approvers to guess impact?
- Was protecting pending data predefined, or invented on the night shift?
- Who owns remaining transactions/tickets after restored is declared?

### 34.2. Verifiable Action Items

| Contributing Condition | Improvement Action | Role Owner | Verification Test |
|---|---|---|---|
| Could not reach emergency approver | Authority matrix + backup on-call + escalation | Incident Process Owner | Off-hours tabletop finds right approver/channel |
| Pausing rollout required slow approval | Preauthorize guardrail-triggered promotion pauses | Release/SRE Owner | Drill pauses with valid authority and audit |
| Incomplete request details | Decision packet template with required fields & auto-linked SLIs | Incident Tooling Owner | Drill approver decides from complete facts |
| Chat approvals untraceable | Integrate approval identity/records or valid backup channel | ITSM/Security | Audit reconstructs who approved which scope |
| Unknown effective config | Runtime revision telemetry and drift checks | Platform Owner | Drill detects Pods missing config |
| Single Data Owner bottleneck | SME roster and data safety checklist | Data Platform | Off-hours drill verifies transaction checks |
| Break-glass left unrevoked | TTLs, audit alerts, and cleanup checklist | IAM/Security | Drill confirms auto-expiry and zero leftover sessions |
| Scope expansion lacked gate | Require new decision/approval state when scope widens | Change Process Owner | Test blocks region expansion lacking authority |
| Relying on job success alone | Cohort SLIs, traffic, and data integrity gates | Observability/SRE | Drill blocks restored when job passes but users fail |
| Postmortem lacked denied choices | Log decision timeline including blocked/denied paths | Incident Tooling Owner | Audit retrieves rejected options too |
| Pending data lacked owner | Reconciliation workflow, idempotency, customer support | Domain/Payment Owner | Timeout test with unknown status avoids duplicate replay |
| Concurrent hotfixes clashed | Coordinate change ledger and per-action owners | IC/Technical Lead | Tabletop catches two teams editing same resource |

An item requires an **owner, priority, deadline, and verification method**, not just "update documentation." Only when testing shows stronger decision-making and verification capability is risk demonstrably reduced.

### 34.3. Blameless Does Not Mean Zero Accountability

Postmortems should record **who did what** by role and timestamp to understand how the system operated, without concluding "on-call was careless" solely because outcomes disappointed. Distinguish:
- **Sound decisions given information at the time** that still yielded poor outcomes.
- **Missing guardrails, authority clarity, or telemetry** that made choices hard.
- **Deliberate unauthorized operations**, which must be evaluated transparently under appropriate policy.

Avoid hindsight bias: facts discovered after the incident were not automatically knowable at 02:20. Likewise, never use blamelessness to scrub audit logs or skip improvement accountability.

## 35. On-Call Checklist: Is the Emergency Change Properly Authorized and Evidenced?

Before, during, and after an emergency change:

- [ ] **Impact:** Which users/journeys are failing; are SEV and data/security risks evidenced?
- [ ] **Urgency:** What concrete harm occurs if we wait; can it wait for normal process?
- [ ] **Incident Command:** Are IC, technical lead, action owner, scribe, and data/security SMEs clear?
- [ ] **Classification:** Is this preauthorized, a normal change, or an emergency change needing authority?
- [ ] **Authority:** Does the approver hold authority for this action type and scope?
- [ ] **Backup path:** If the approver is absent, is there a policy-valid escalation/fallback channel?
- [ ] **Break-glass:** If needed, are valid triggers, least privilege, TTL, audit, and revocation ready?
- [ ] **Exact scope:** Are environment, service, region, cohort, key/artifact/resource, and exclusions clear?
- [ ] **Fact/hypothesis:** Are confirmed impacts separated from suspected mechanisms?
- [ ] **Safety:** Have data/schema/event/session, idempotency, security, capacity, and stateful work been checked?
- [ ] **Alternatives:** Are lower-risk measures available: pause, flag-off, rate limit, degrade, read-only?
- [ ] **Cost of delay:** Is ongoing delay harm recognized without using it to bypass safety gates?
- [ ] **Approval evidence:** Are decision ID, approver identity/role, timestamp, channel, scope, and conditions logged?
- [ ] **Read-back:** Did the action owner repeat back the exact approved operation and stop conditions?
- [ ] **Execution plan:** Are baseline, owner, steps, timing, fallback, and partial-failure handling ready?
- [ ] **Change coordination:** Are concurrent CI/CD, GitOps, IaC, batch, or manual overrides checked?
- [ ] **Audit:** Are job/revision/commit IDs, executor, timestamps, and observed states preserved?
- [ ] **Effective state:** Did runtime/config/routes/DB actually reach the intended state, and across which scope?
- [ ] **User SLI:** Did total traffic, sample size, client/ingress/synthetic checks, and business journeys improve?
- [ ] **Data integrity:** Do unknown/pending, duplicate/missing, queue/DLQ, and provider states have an owner?
- [ ] **Stability:** Have we observed across relevant TTLs, caches, retries, sessions, and batches?
- [ ] **Stop conditions:** Does any data/telemetry/capacity signal require halting or reopening the decision?
- [ ] **Scope expansion:** If action/risk/region changed, was supplemental approval obtained per policy?
- [ ] **Communication:** Are approved, executed, effective, mitigated, and restored stated with clear certainty?
- [ ] **Residual work:** Do customer impact, data reconciliation, and follow-ups have owners and update schedules?
- [ ] **Cleanup:** Have temporary privileges been revoked, drift reconciled, and audit records finalized?
- [ ] **Learning:** Do blameless postmortems, runbooks, authority maps, and drills have improvement tests?

Five short questions before pressing execute:

> **Why is this change needed right now, and what happens if we wait?**  
> **Who holds authority to approve this exact action and scope, and where is the decision recorded?**  
> **Have data, security, capacity, and permission gates passed; if something goes wrong, how do we stop?**  
> **What evidence proves the operation took effect and genuinely improved the user experience?**  
> **What residual impacts, temporary privileges, and evidence must be handed off after the service is restored?**

**Executing emergency changes with approvers and evidence is the capability that pairs response speed with accountability.** Incident Command must shorten decision paths through pre-designed delegation, while preserving clear scope, safety constraints, approval trails, execution evidence, and service verification. An organization that learns from every incident turns common recovery actions into practices that are **authorized, rehearsed, observable, and verifiable**, rather than depending on who happens to be online or who dares to edit production at night.
